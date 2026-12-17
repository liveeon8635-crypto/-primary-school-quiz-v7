"""M9(运营与续费看板) / M10(合规留痕与H6一致性) / K4(越线代理指标与周期对照报告)。"""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    String,
    Table,
    Text,
    func,
    insert,
    select,
)

from changying.services.tool_accounts import DEFAULT_REFUND_RULE_VERSION
from changying.services.tool_activities import weekly_attendance_threshold
from changying.services.tool_billing import REFUND_RULES
from changying.services.tool_operations import ensure_tool_ops_tables, register_tool_ops_tables


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def register_tool_compliance_tables(implementation: Any) -> dict[str, Table]:
    tables = register_tool_ops_tables(implementation)
    meta = implementation.Base.metadata

    if "tool_compliance_reports" in meta.tables:
        tables["compliance_reports"] = meta.tables["tool_compliance_reports"]
    else:
        tables["compliance_reports"] = Table(
            "tool_compliance_reports",
            meta,
            Column("id", Integer, primary_key=True),
            Column("report_version", String(40), nullable=False),
            Column("status", String(24), nullable=False, index=True),  # ok | alert
            Column("teaching_interaction_ratio", Float, nullable=False, default=0.0),
            Column("high_frequency_cluster_count", Integer, nullable=False, default=0),
            Column("ai_near_answer_hit_rate", Float, nullable=False, default=0.0),
            Column("h6_consistent", Boolean, nullable=False, default=True),
            Column("alerts_json", Text, nullable=False, default="[]"),
            Column("metrics_json", Text, nullable=False, default="{}"),
            Column("created_at", DateTime(timezone=True), nullable=False, default=utc_now),
        )

    return tables


def ensure_tool_compliance_tables(db: Any, tables: dict[str, Table]) -> None:
    ensure_tool_ops_tables(db, tables)
    bind = db.get_bind()
    tables["compliance_reports"].create(bind=bind, checkfirst=True)


def compute_ops_dashboard(db: Any, tables: dict[str, Table]) -> dict[str, Any]:
    """M9: 运营与续费核心指标看板。"""
    ensure_tool_compliance_tables(db, tables)

    buyers = db.execute(select(tables["time_packs"].c.buyer_user_id)).all()
    buyer_counts: dict[int, int] = {}
    for (bid,) in buyers:
        buyer_counts[int(bid)] = buyer_counts.get(int(bid), 0) + 1
    total_buying_buyers = len(buyer_counts)
    repeat_buyers = sum(1 for c in buyer_counts.values() if c >= 2)
    repeat_rate = round(repeat_buyers / total_buying_buyers, 4) if total_buying_buyers else 0.0

    active_learners = int(
        db.scalar(
            select(func.count(func.distinct(tables["usage_sessions"].c.learner_user_id)))
        )
        or 0
    )
    total_learners = int(
        db.scalar(
            select(func.count()).select_from(tables["buyer_learners"]).where(tables["buyer_learners"].c.active == True)
        )
        or 0
    )
    total_sessions = int(db.scalar(select(func.count()).select_from(tables["usage_sessions"])) or 0)
    total_regs = int(
        db.scalar(
            select(func.count())
            .select_from(tables["registrations"])
            .where(tables["registrations"].c.status != "cancelled")
        )
        or 0
    )
    arrived_regs = int(
        db.scalar(
            select(func.count())
            .select_from(tables["registrations"])
            .where(tables["registrations"].c.status.in_(("checked_in", "released", "incomplete_checkout")))
        )
        or 0
    )
    released_regs = int(
        db.scalar(
            select(func.count())
            .select_from(tables["registrations"])
            .where(tables["registrations"].c.status == "released")
        )
        or 0
    )

    return {
        "activeLearners": active_learners,
        "totalLearners": total_learners,
        "totalUsageSessions": total_sessions,
        "totalBuyingBuyers": total_buying_buyers,
        "repeatPurchaseRate": repeat_rate,
        "perUseConversionRate": round(active_learners / total_learners, 4) if total_learners else 0.0,
        "offlineAttendanceRate": round(arrived_regs / total_regs, 4) if total_regs else 0.0,
        "h5DepartureClosureRate": round(released_regs / arrived_regs, 4) if arrived_regs else 1.0,
    }


def generate_controllability_report(
    db: Any,
    tables: dict[str, Table],
    *,
    teaching_ratio_threshold: float = 0.15,
    cluster_threshold: int = 0,
    ai_near_answer_threshold: float = 0.20,
    frontend_refund_rule_version: str = DEFAULT_REFUND_RULE_VERSION,
) -> dict[str, Any]:
    """M10 + K4: Compute real proxy metrics from DB facts, verify H6 consistency, persist & alert."""
    ensure_tool_compliance_tables(db, tables)
    now = utc_now()
    week_ago = now - timedelta(days=7)

    # 1. 教学性交互占比（ai_coach 会话 + qa_topic/usage_guide 日志 / 总会话+工作台日志）
    all_sessions = db.execute(select(tables["usage_sessions"].c.session_kind)).all()
    all_logs = db.execute(select(tables["staff_logs"].c.log_kind)).all()
    total_interactions = len(all_sessions) + len(all_logs)
    teaching_like = sum(1 for (k,) in all_sessions if k in ("ai_coach", "guided_qa")) + sum(
        1 for (k,) in all_logs if k in ("qa_topic", "usage_guide")
    )
    teaching_ratio = round(teaching_like / total_interactions, 4) if total_interactions else 0.0

    # 2. 同批高频到场人数（近 7 天报名/到场 >= weekly_attendance_threshold 的使用者数）
    threshold = weekly_attendance_threshold()
    reg_rows = db.execute(
        select(tables["registrations"].c.learner_user_id)
        .where(tables["registrations"].c.status != "cancelled", tables["registrations"].c.created_at >= week_ago)
    ).all()
    learner_freq: dict[int, int] = {}
    for (lid,) in reg_rows:
        learner_freq[int(lid)] = learner_freq.get(int(lid), 0) + 1
    hf_cluster_count = sum(1 for cnt in learner_freq.values() if cnt >= threshold)

    # 3. AI 接近给答案命中率（tool_usage_events 中触发 h2_guarded 的占比）
    ev_rows = db.execute(select(tables["usage_events"].c.h2_guarded)).all()
    ai_hit_rate = round(sum(1 for (g,) in ev_rows if g) / len(ev_rows), 4) if ev_rows else 0.0

    # 4. H6 一致性校验（前后端退费规则版本 + 账本规则版本一致性）
    backend_ver = DEFAULT_REFUND_RULE_VERSION
    pack_vers = {r[0] for r in db.execute(select(tables["time_packs"].c.refund_rule_version)).all()}
    h6_consistent = (
        frontend_refund_rule_version == backend_ver
        and backend_ver in REFUND_RULES
        and all(v in REFUND_RULES for v in pack_vers)
    )

    alerts: list[dict[str, Any]] = []
    if teaching_ratio > teaching_ratio_threshold:
        alerts.append(
            {
                "code": "K4_TEACHING_INTERACTION_OVER_THRESHOLD",
                "metric": "teachingInteractionRatio",
                "value": teaching_ratio,
                "threshold": teaching_ratio_threshold,
                "message": f"教学性交互占比 {teaching_ratio:.2%} 超过阈值 {teaching_ratio_threshold:.2%}",
            }
        )
    if hf_cluster_count > cluster_threshold:
        alerts.append(
            {
                "code": "K4_HIGH_FREQUENCY_CLUSTER_ALERT",
                "metric": "highFrequencyClusterCount",
                "value": hf_cluster_count,
                "threshold": cluster_threshold,
                "message": f"同批高频到场人数 {hf_cluster_count} 超过阈值 {cluster_threshold}",
            }
        )
    if ai_hit_rate > ai_near_answer_threshold:
        alerts.append(
            {
                "code": "K4_AI_NEAR_ANSWER_HIT_RATE_OVER_THRESHOLD",
                "metric": "aiNearAnswerHitRate",
                "value": ai_hit_rate,
                "threshold": ai_near_answer_threshold,
                "message": f"AI接近给答案命中率 {ai_hit_rate:.2%} 超过阈值 {ai_near_answer_threshold:.2%}",
            }
        )
    if not h6_consistent:
        alerts.append(
            {
                "code": "H6_REFUND_RULE_VERSION_MISMATCH",
                "metric": "h6Consistent",
                "value": frontend_refund_rule_version,
                "threshold": backend_ver,
                "message": f"退费规则版本不一致：frontend={frontend_refund_rule_version}, backend={backend_ver}",
            }
        )

    status = "alert" if alerts else "ok"
    report_ver = f"k4-{now.strftime('%Y%m%d%H%M%S')}"
    ops = compute_ops_dashboard(db, tables)
    metrics_payload = {
        "ops": ops,
        "thresholds": {
            "teachingRatio": teaching_ratio_threshold,
            "highFrequencyCluster": cluster_threshold,
            "aiNearAnswerHitRate": ai_near_answer_threshold,
        },
        "refundRuleVersion": backend_ver,
    }

    res = db.execute(
        insert(tables["compliance_reports"]).values(
            report_version=report_ver,
            status=status,
            teaching_interaction_ratio=teaching_ratio,
            high_frequency_cluster_count=hf_cluster_count,
            ai_near_answer_hit_rate=ai_hit_rate,
            h6_consistent=h6_consistent,
            alerts_json=json.dumps(alerts, ensure_ascii=False),
            metrics_json=json.dumps(metrics_payload, ensure_ascii=False),
            created_at=now,
        )
    )
    rid = int(res.inserted_primary_key[0])
    db.commit()

    return {
        "ok": True,
        "reportId": rid,
        "reportVersion": report_ver,
        "status": status,
        "teachingInteractionRatio": teaching_ratio,
        "highFrequencyClusterCount": hf_cluster_count,
        "aiNearAnswerHitRate": ai_hit_rate,
        "h6Consistent": h6_consistent,
        "alerts": alerts,
        "metrics": metrics_payload,
        "createdAt": now.isoformat(),
    }


def export_compliance_reports(
    db: Any,
    tables: dict[str, Table],
    *,
    fmt: str = "json",
) -> tuple[str, str]:
    ensure_tool_compliance_tables(db, tables)
    rows = db.execute(
        select(tables["compliance_reports"]).order_by(tables["compliance_reports"].c.id.asc())
    ).all()
    items = [
        {
            "id": int(r.id),
            "reportVersion": r.report_version,
            "status": r.status,
            "teachingInteractionRatio": float(r.teaching_interaction_ratio),
            "highFrequencyClusterCount": int(r.high_frequency_cluster_count),
            "aiNearAnswerHitRate": float(r.ai_near_answer_hit_rate),
            "h6Consistent": bool(r.h6_consistent),
            "alerts": json.loads(r.alerts_json or "[]"),
            "createdAt": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.DictWriter(
            buf,
            fieldnames=[
                "id",
                "reportVersion",
                "status",
                "teachingInteractionRatio",
                "highFrequencyClusterCount",
                "aiNearAnswerHitRate",
                "h6Consistent",
                "alertsCount",
                "createdAt",
            ],
        )
        writer.writeheader()
        for it in items:
            writer.writerow(
                {
                    "id": it["id"],
                    "reportVersion": it["reportVersion"],
                    "status": it["status"],
                    "teachingInteractionRatio": it["teachingInteractionRatio"],
                    "highFrequencyClusterCount": it["highFrequencyClusterCount"],
                    "aiNearAnswerHitRate": it["aiNearAnswerHitRate"],
                    "h6Consistent": it["h6Consistent"],
                    "alertsCount": len(it["alerts"]),
                    "createdAt": it["createdAt"],
                }
            )
        return "text/csv; charset=utf-8", buf.getvalue()
    return "application/json; charset=utf-8", json.dumps({"reports": items}, ensure_ascii=False)


__all__ = [
    "compute_ops_dashboard",
    "ensure_tool_compliance_tables",
    "export_compliance_reports",
    "generate_controllability_report",
    "register_tool_compliance_tables",
]
