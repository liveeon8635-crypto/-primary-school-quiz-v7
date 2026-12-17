"""M4/M7: 线下使用活动、买方自愿报名、K1 规模/高频聚集控制、H5 到场/离场一次一签接送交接。"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException
from sqlalchemy import (
    Column,
    DateTime,
    Index,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
    insert,
    select,
    update,
)

from changying.services.tool_accounts import ensure_tool_account_tables
from changying.services.tool_billing import (
    consume_usage_session,
    ensure_tool_billing_tables,
    register_tool_billing_tables,
)

ACTIVITY_KINDS = frozenset({"product_intro", "self_study"})


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def max_activity_capacity() -> int:
    try:
        return max(1, int(os.getenv("TOOL_ACTIVITY_MAX_CAPACITY", "12")))
    except ValueError:
        return 12


def weekly_attendance_threshold() -> int:
    try:
        return max(1, int(os.getenv("TOOL_WEEKLY_ATTENDANCE_THRESHOLD", "3")))
    except ValueError:
        return 3


def register_tool_activity_tables(implementation: Any) -> dict[str, Table]:
    tables = register_tool_billing_tables(implementation)
    meta = implementation.Base.metadata

    if "tool_activities" in meta.tables:
        tables["activities"] = meta.tables["tool_activities"]
    else:
        tables["activities"] = Table(
            "tool_activities",
            meta,
            Column("id", Integer, primary_key=True),
            Column("school_id", Integer, nullable=False, index=True),
            Column("title", String(160), nullable=False),
            Column("activity_kind", String(32), nullable=False, default="self_study"),
            Column("location", String(200), nullable=False),
            Column("start_at", DateTime(timezone=True), nullable=False),
            Column("end_at", DateTime(timezone=True), nullable=False),
            Column("capacity", Integer, nullable=False, default=8),
            Column("introducer_user_id", Integer, nullable=True, index=True),
            Column("safety_officer_user_id", Integer, nullable=True, index=True),
            Column("status", String(24), nullable=False, default="open", index=True),
            Column("created_by_user_id", Integer, nullable=False),
            Column("created_at", DateTime(timezone=True), nullable=False, default=utc_now),
            Column("updated_at", DateTime(timezone=True), nullable=False, default=utc_now),
        )

    if "tool_activity_registrations" in meta.tables:
        tables["registrations"] = meta.tables["tool_activity_registrations"]
    else:
        tables["registrations"] = Table(
            "tool_activity_registrations",
            meta,
            Column("id", Integer, primary_key=True),
            Column("school_id", Integer, nullable=False, index=True),
            Column("activity_id", Integer, nullable=False, index=True),
            Column("buyer_user_id", Integer, nullable=False, index=True),
            Column("learner_user_id", Integer, nullable=False, index=True),
            Column("designated_pickup_name", String(64), nullable=False),
            Column("designated_pickup_phone", String(32), nullable=False),
            Column("guardian_signature", String(120), nullable=False),
            Column("health_declaration", String(255), nullable=False),
            Column("status", String(24), nullable=False, default="registered", index=True),
            Column("usage_session_id", Integer, nullable=True, index=True),
            Column("high_frequency_warning", Integer, nullable=False, default=0),
            Column("created_at", DateTime(timezone=True), nullable=False, default=utc_now),
            Column("updated_at", DateTime(timezone=True), nullable=False, default=utc_now),
            UniqueConstraint("activity_id", "learner_user_id", name="uq_tool_activity_learner"),
        )

    if "tool_activity_checkins" in meta.tables:
        tables["checkins"] = meta.tables["tool_activity_checkins"]
    else:
        tables["checkins"] = Table(
            "tool_activity_checkins",
            meta,
            Column("id", Integer, primary_key=True),
            Column("school_id", Integer, nullable=False, index=True),
            Column("activity_id", Integer, nullable=False, index=True),
            Column("registration_id", Integer, nullable=False, index=True),
            Column("buyer_user_id", Integer, nullable=False, index=True),
            Column("learner_user_id", Integer, nullable=False, index=True),
            Column("checkin_type", String(32), nullable=False, index=True),  # arrival | departure | rejected_pickup_alert
            Column("operator_user_id", Integer, nullable=False),
            Column("pickup_person_name", String(64), nullable=False, default=""),
            Column("pickup_person_phone", String(32), nullable=False, default=""),
            Column("signature_text", String(120), nullable=False, default=""),
            Column("result", String(24), nullable=False, default="signed"),
            Column("note", Text, nullable=False, default=""),
            Column("created_at", DateTime(timezone=True), nullable=False, default=utc_now),
            Index("ix_tool_checkins_act_type", "activity_id", "checkin_type"),
        )

    return tables


def ensure_tool_activity_tables(db: Any, tables: dict[str, Table]) -> None:
    ensure_tool_account_tables(db, tables)
    ensure_tool_billing_tables(db, tables)
    bind = db.get_bind()
    for key in ("activities", "registrations", "checkins"):
        tables[key].create(bind=bind, checkfirst=True)


def create_activity(
    db: Any,
    tables: dict[str, Table],
    *,
    creator: Any,
    title: str,
    activity_kind: str,
    location: str,
    start_at: datetime,
    end_at: datetime,
    capacity: int,
    introducer_user_id: int | None = None,
    safety_officer_user_id: int | None = None,
) -> dict[str, Any]:
    """Create an open offline product-intro / self-study activity with K1 capacity guard."""
    if activity_kind not in ACTIVITY_KINDS:
        raise HTTPException(400, "活动类型仅支持 product_intro 或 self_study")
    cap_limit = max_activity_capacity()
    if int(capacity) < 1 or int(capacity) > cap_limit:
        raise HTTPException(400, f"K1 规模限制：单场名额上限为 1-{cap_limit} 人")
    if end_at <= start_at:
        raise HTTPException(400, "结束时间必须晚于开始时间")

    ensure_tool_activity_tables(db, tables)
    now = utc_now()
    res = db.execute(
        insert(tables["activities"]).values(
            school_id=int(creator.school_id),
            title=(title or "").strip()[:160],
            activity_kind=activity_kind,
            location=(location or "").strip()[:200],
            start_at=start_at if start_at.tzinfo else start_at.replace(tzinfo=timezone.utc),
            end_at=end_at if end_at.tzinfo else end_at.replace(tzinfo=timezone.utc),
            capacity=int(capacity),
            introducer_user_id=int(introducer_user_id) if introducer_user_id is not None else None,
            safety_officer_user_id=int(safety_officer_user_id) if safety_officer_user_id is not None else None,
            status="open",
            created_by_user_id=int(creator.id),
            created_at=now,
            updated_at=now,
        )
    )
    act_id = int(res.inserted_primary_key[0])
    db.commit()
    return {"ok": True, "activityId": act_id, "capacity": int(capacity), "status": "open"}


def register_for_activity(
    db: Any,
    tables: dict[str, Table],
    *,
    buyer: Any,
    activity_id: int,
    learner_user_id: int,
    designated_pickup_name: str,
    designated_pickup_phone: str,
    guardian_signature: str,
    health_declaration: str,
) -> dict[str, Any]:
    """Buyer-only voluntary registration for own learner (H4), with guardian health/signature & K1 checks."""
    ensure_tool_activity_tables(db, tables)
    act = db.execute(select(tables["activities"]).where(tables["activities"].c.id == int(activity_id))).first()
    if act is None:
        raise HTTPException(404, "未找到使用活动")
    if act.status not in ("open", "in_progress"):
        raise HTTPException(400, "当前活动不可报名")

    # H4: 只能由购买方为名下自定使用者报名
    bl = tables["buyer_learners"]
    own = db.execute(
        select(bl).where(
            bl.c.buyer_user_id == int(buyer.id),
            bl.c.learner_user_id == int(learner_user_id),
            bl.c.active == True,
        )
    ).first()
    if own is None:
        raise HTTPException(403, "H4 约束：购买方仅可为名下自定使用者报名")

    if not (designated_pickup_name or "").strip() or not (designated_pickup_phone or "").strip():
        raise HTTPException(400, "H5 约束：必须登记指定接送人姓名与电话")
    if not (guardian_signature or "").strip() or not (health_declaration or "").strip():
        raise HTTPException(400, "必须填写监护人签字与健康告知确认")

    reg_t = tables["registrations"]
    dup = db.execute(
        select(reg_t).where(
            reg_t.c.activity_id == int(activity_id),
            reg_t.c.learner_user_id == int(learner_user_id),
            reg_t.c.status != "cancelled",
        )
    ).first()
    if dup is not None:
        raise HTTPException(409, "该使用者已报名本场活动")

    # K1: 单场人数上限拦截
    current_cnt = int(
        db.scalar(
            select(func.count())
            .select_from(reg_t)
            .where(reg_t.c.activity_id == int(activity_id), reg_t.c.status != "cancelled")
        )
        or 0
    )
    if current_cnt >= int(act.capacity):
        raise HTTPException(409, f"K1 规模拦截：本场名额已满（上限 {act.capacity} 人）")

    # K1: 同批高频聚集监测（近 7 天报名/到场次数）
    now = utc_now()
    week_ago = now - timedelta(days=7)
    weekly_cnt = int(
        db.scalar(
            select(func.count())
            .select_from(reg_t)
            .where(
                reg_t.c.learner_user_id == int(learner_user_id),
                reg_t.c.status != "cancelled",
                reg_t.c.created_at >= week_ago,
            )
        )
        or 0
    )
    hf_warning = 1 if (weekly_cnt + 1) > weekly_attendance_threshold() else 0

    res = db.execute(
        insert(reg_t).values(
            school_id=int(act.school_id),
            activity_id=int(activity_id),
            buyer_user_id=int(buyer.id),
            learner_user_id=int(learner_user_id),
            designated_pickup_name=designated_pickup_name.strip()[:64],
            designated_pickup_phone=designated_pickup_phone.strip()[:32],
            guardian_signature=guardian_signature.strip()[:120],
            health_declaration=health_declaration.strip()[:255],
            status="registered",
            usage_session_id=None,
            high_frequency_warning=hf_warning,
            created_at=now,
            updated_at=now,
        )
    )
    reg_id = int(res.inserted_primary_key[0])
    db.commit()
    return {
        "ok": True,
        "registrationId": reg_id,
        "status": "registered",
        "highFrequencyWarning": bool(hf_warning),
    }


def checkin_arrival(
    db: Any,
    tables: dict[str, Table],
    *,
    safety_officer: Any,
    activity_id: int,
    learner_user_id: int,
    signature_text: str,
) -> dict[str, Any]:
    """H5 arrival check-in by safety_officer + M2 consume_usage_session."""
    if not (signature_text or "").strip():
        raise HTTPException(400, "到场必须完成一次一签")

    ensure_tool_activity_tables(db, tables)
    reg_t = tables["registrations"]
    reg = db.execute(
        select(reg_t).where(
            reg_t.c.activity_id == int(activity_id),
            reg_t.c.learner_user_id == int(learner_user_id),
            reg_t.c.status == "registered",
        )
    ).first()
    if reg is None:
        raise HTTPException(404, "未找到待到场签到的有效报名记录")

    # 复用 M2 consume_usage_session 现场核销 1 次
    usage = consume_usage_session(
        db,
        tables,
        actor=safety_officer,
        learner_user_id=int(learner_user_id),
        units=1,
        session_kind="offline_activity",
        activity_id=int(activity_id),
    )

    now = utc_now()
    db.execute(
        insert(tables["checkins"]).values(
            school_id=int(reg.school_id),
            activity_id=int(activity_id),
            registration_id=int(reg.id),
            buyer_user_id=int(reg.buyer_user_id),
            learner_user_id=int(learner_user_id),
            checkin_type="arrival",
            operator_user_id=int(safety_officer.id),
            pickup_person_name="",
            pickup_person_phone="",
            signature_text=signature_text.strip()[:120],
            result="signed",
            note="到场一次一签完成并核销时长",
            created_at=now,
        )
    )
    db.execute(
        update(reg_t)
        .where(reg_t.c.id == int(reg.id))
        .values(status="checked_in", usage_session_id=int(usage["usageSessionId"]), updated_at=now)
    )
    db.execute(
        update(tables["activities"])
        .where(tables["activities"].c.id == int(activity_id), tables["activities"].c.status == "open")
        .values(status="in_progress", updated_at=now)
    )
    db.commit()
    return {
        "ok": True,
        "registrationId": int(reg.id),
        "status": "checked_in",
        "usageSessionId": int(usage["usageSessionId"]),
    }


def release_gate_departure(
    db: Any,
    tables: dict[str, Table],
    *,
    safety_officer: Any,
    activity_id: int,
    learner_user_id: int,
    pickup_person_name: str,
    pickup_person_phone: str,
    signature_text: str,
) -> dict[str, Any]:
    """H5 departure release gate (safety_officer only). Rejects & alerts non-designated pickup."""
    ensure_tool_activity_tables(db, tables)
    reg_t = tables["registrations"]
    reg = db.execute(
        select(reg_t).where(
            reg_t.c.activity_id == int(activity_id),
            reg_t.c.learner_user_id == int(learner_user_id),
            reg_t.c.status.in_(("checked_in", "incomplete_checkout")),
        )
    ).first()
    if reg is None:
        raise HTTPException(404, "该使用者未处于已到场待离场状态")

    now = utc_now()
    p_name = (pickup_person_name or "").strip()
    p_phone = (pickup_person_phone or "").strip()
    if p_name != reg.designated_pickup_name or p_phone != reg.designated_pickup_phone:
        # H5 硬阻断：非指定接送人 → 记录拒绝告警并 403 拒绝放行
        db.execute(
            insert(tables["checkins"]).values(
                school_id=int(reg.school_id),
                activity_id=int(activity_id),
                registration_id=int(reg.id),
                buyer_user_id=int(reg.buyer_user_id),
                learner_user_id=int(learner_user_id),
                checkin_type="rejected_pickup_alert",
                operator_user_id=int(safety_officer.id),
                pickup_person_name=p_name[:64],
                pickup_person_phone=p_phone[:32],
                signature_text="",
                result="rejected",
                note=f"H5安全告警：非指定接送人 {p_name}({p_phone}) 尝试领人，已拒绝放行",
                created_at=now,
            )
        )
        db.commit()
        raise HTTPException(403, "H5 安全拦截：非指定接送人，严禁放行（已记录安全告警）")

    if not (signature_text or "").strip():
        raise HTTPException(400, "离场放行必须完成接送签字")

    db.execute(
        insert(tables["checkins"]).values(
            school_id=int(reg.school_id),
            activity_id=int(activity_id),
            registration_id=int(reg.id),
            buyer_user_id=int(reg.buyer_user_id),
            learner_user_id=int(learner_user_id),
            checkin_type="departure",
            operator_user_id=int(safety_officer.id),
            pickup_person_name=p_name[:64],
            pickup_person_phone=p_phone[:32],
            signature_text=signature_text.strip()[:120],
            result="signed",
            note="离场接送交接一次一签完成",
            created_at=now,
        )
    )
    db.execute(
        update(reg_t)
        .where(reg_t.c.id == int(reg.id))
        .values(status="released", updated_at=now)
    )
    db.commit()
    return {"ok": True, "registrationId": int(reg.id), "status": "released"}


def complete_activity(
    db: Any,
    tables: dict[str, Table],
    *,
    safety_officer: Any,
    activity_id: int,
) -> dict[str, Any]:
    """H5: Block activity completion if any checked-in learner lacks departure signature."""
    ensure_tool_activity_tables(db, tables)
    reg_t = tables["registrations"]
    unclosed = db.execute(
        select(reg_t).where(
            reg_t.c.activity_id == int(activity_id),
            reg_t.c.status.in_(("checked_in", "incomplete_checkout")),
        )
    ).all()
    if unclosed:
        now = utc_now()
        ids = [int(r.learner_user_id) for r in unclosed]
        db.execute(
            update(reg_t)
            .where(reg_t.c.id.in_([int(r.id) for r in unclosed]))
            .values(status="incomplete_checkout", updated_at=now)
        )
        db.commit()
        raise HTTPException(
            409,
            f"H5 状态不完整，不得结束活动：使用者 {ids} 仍有到场无离场签字记录",
        )

    now = utc_now()
    db.execute(
        update(tables["activities"])
        .where(tables["activities"].c.id == int(activity_id))
        .values(status="completed", updated_at=now)
    )
    db.commit()
    return {"ok": True, "activityId": int(activity_id), "status": "completed"}


def audit_activity(db: Any, tables: dict[str, Table], *, activity_id: int) -> dict[str, Any]:
    ensure_tool_activity_tables(db, tables)
    act = db.execute(select(tables["activities"]).where(tables["activities"].c.id == int(activity_id))).first()
    if act is None:
        raise HTTPException(404, "未找到使用活动")
    regs = db.execute(
        select(tables["registrations"]).where(tables["registrations"].c.activity_id == int(activity_id))
    ).all()
    chks = db.execute(
        select(tables["checkins"]).where(tables["checkins"].c.activity_id == int(activity_id))
    ).all()
    return {
        "activityId": int(act.id),
        "title": act.title,
        "status": act.status,
        "capacity": int(act.capacity),
        "registrations": [
            {
                "id": int(r.id),
                "learnerUserId": int(r.learner_user_id),
                "buyerUserId": int(r.buyer_user_id),
                "status": r.status,
                "usageSessionId": r.usage_session_id,
                "highFrequencyWarning": bool(r.high_frequency_warning),
            }
            for r in regs
        ],
        "checkins": [
            {
                "id": int(c.id),
                "learnerUserId": int(c.learner_user_id),
                "type": c.checkin_type,
                "result": c.result,
                "pickupPersonName": c.pickup_person_name,
                "note": c.note,
            }
            for c in chks
        ],
    }


__all__ = [
    "ACTIVITY_KINDS",
    "audit_activity",
    "checkin_arrival",
    "complete_activity",
    "create_activity",
    "ensure_tool_activity_tables",
    "max_activity_capacity",
    "register_for_activity",
    "register_tool_activity_tables",
    "release_gate_departure",
    "weekly_attendance_threshold",
]
