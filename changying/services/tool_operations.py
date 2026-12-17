"""M5(场地报备与K1匹配) / M6(介绍人安全员工作台) / M8(线上线下使用档案闭环)。"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Integer,
    String,
    Table,
    Text,
    func,
    insert,
    select,
)

from changying.services.tool_accounts import ensure_tool_account_tables
from changying.services.tool_activities import (
    ensure_tool_activity_tables,
    max_activity_capacity,
    register_tool_activity_tables,
    weekly_attendance_threshold,
)

H1_FORBIDDEN_RE = re.compile(r"课时|排课|课表|任课|老师|授课|作业批改|招生|班级|学员报名|科目|成绩|分数")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def register_tool_ops_tables(implementation: Any) -> dict[str, Table]:
    tables = register_tool_activity_tables(implementation)
    meta = implementation.Base.metadata

    if "tool_venues" in meta.tables:
        tables["venues"] = meta.tables["tool_venues"]
    else:
        tables["venues"] = Table(
            "tool_venues",
            meta,
            Column("id", Integer, primary_key=True),
            Column("school_id", Integer, nullable=False, index=True),
            Column("venue_name", String(120), nullable=False),
            Column("address", String(200), nullable=False),
            Column("max_capacity", Integer, nullable=False, default=8),
            Column("available_window_start", DateTime(timezone=True), nullable=False),
            Column("available_window_end", DateTime(timezone=True), nullable=False),
            Column("safety_checked", Boolean, nullable=False, default=True),
            Column("safety_checklist_note", String(255), nullable=False),
            Column("submitted_by_user_id", Integer, nullable=False),
            Column("status", String(24), nullable=False, default="verified", index=True),
            Column("created_at", DateTime(timezone=True), nullable=False, default=utc_now),
        )

    if "tool_staff_logs" in meta.tables:
        tables["staff_logs"] = meta.tables["tool_staff_logs"]
    else:
        tables["staff_logs"] = Table(
            "tool_staff_logs",
            meta,
            Column("id", Integer, primary_key=True),
            Column("school_id", Integer, nullable=False, index=True),
            Column("activity_id", Integer, nullable=True, index=True),
            Column("staff_user_id", Integer, nullable=False, index=True),
            Column("staff_role", String(32), nullable=False, index=True),
            Column("log_kind", String(32), nullable=False, index=True),  # feature_intro | usage_guide | qa_topic | safety_exec
            Column("feature_name", String(120), nullable=False),
            Column("qa_topic", String(160), nullable=False, default=""),
            Column("usage_summary", Text, nullable=False, default=""),
            Column("created_at", DateTime(timezone=True), nullable=False, default=utc_now),
        )

    if "tool_usage_events" in meta.tables:
        tables["usage_events"] = meta.tables["tool_usage_events"]
    else:
        tables["usage_events"] = Table(
            "tool_usage_events",
            meta,
            Column("id", Integer, primary_key=True),
            Column("school_id", Integer, nullable=False, index=True),
            Column("buyer_user_id", Integer, nullable=False, index=True),
            Column("learner_user_id", Integer, nullable=False, index=True),
            Column("usage_session_id", Integer, nullable=True, index=True),
            Column("module_name", String(80), nullable=False),
            Column("duration_minutes", Integer, nullable=False, default=30),
            Column("completed", Boolean, nullable=False, default=True),
            Column("correct", Boolean, nullable=True),
            Column("hint_text", String(255), nullable=False, default=""),
            Column("h2_guarded", Boolean, nullable=False, default=True),
            Column("created_at", DateTime(timezone=True), nullable=False, default=utc_now),
        )

    return tables


def ensure_tool_ops_tables(db: Any, tables: dict[str, Table]) -> None:
    ensure_tool_account_tables(db, tables)
    ensure_tool_activity_tables(db, tables)
    bind = db.get_bind()
    for key in ("venues", "staff_logs", "usage_events"):
        tables[key].create(bind=bind, checkfirst=True)


# ---------- M5: 场地报备与 K1 防聚集匹配 ----------

def submit_venue(
    db: Any,
    tables: dict[str, Table],
    *,
    safety_officer: Any,
    venue_name: str,
    address: str,
    max_capacity: int,
    available_window_start: datetime,
    available_window_end: datetime,
    safety_checked: bool,
    safety_checklist_note: str,
) -> dict[str, Any]:
    if not safety_checked or not (safety_checklist_note or "").strip():
        raise HTTPException(400, "H5 约束：场地报备必须完成安全核验并填写核验记录")
    cap_limit = max_activity_capacity()
    if int(max_capacity) < 1 or int(max_capacity) > cap_limit:
        raise HTTPException(400, f"K1 约束：场地单场容量需在 1-{cap_limit} 人之间")
    if available_window_end <= available_window_start:
        raise HTTPException(400, "可用时间窗结束时间必须晚于开始时间")

    ensure_tool_ops_tables(db, tables)
    now = utc_now()
    res = db.execute(
        insert(tables["venues"]).values(
            school_id=int(safety_officer.school_id),
            venue_name=venue_name.strip()[:120],
            address=address.strip()[:200],
            max_capacity=int(max_capacity),
            available_window_start=available_window_start if available_window_start.tzinfo else available_window_start.replace(tzinfo=timezone.utc),
            available_window_end=available_window_end if available_window_end.tzinfo else available_window_end.replace(tzinfo=timezone.utc),
            safety_checked=True,
            safety_checklist_note=safety_checklist_note.strip()[:255],
            submitted_by_user_id=int(safety_officer.id),
            status="verified",
            created_at=now,
        )
    )
    vid = int(res.inserted_primary_key[0])
    db.commit()
    return {"ok": True, "venueId": vid, "status": "verified", "safetyChecked": True}


def match_venue_invitations(
    db: Any,
    tables: dict[str, Table],
    *,
    venue_id: int,
) -> dict[str, Any]:
    """Match active learners to a verified venue, blocking K1 high-frequency attendees at match time."""
    ensure_tool_ops_tables(db, tables)
    venue = db.execute(select(tables["venues"]).where(tables["venues"].c.id == int(venue_id))).first()
    if venue is None or venue.status != "verified" or not venue.safety_checked:
        raise HTTPException(404, "未找到已通过安全核验的场地")

    now = utc_now()
    week_ago = now - timedelta(days=7)
    two_weeks_ago = now - timedelta(days=14)
    threshold = weekly_attendance_threshold()

    learners = db.execute(
        select(tables["buyer_learners"]).where(tables["buyer_learners"].c.active == True)
    ).all()

    eligible = []
    blocked = []
    for lr in learners:
        lid = int(lr.learner_user_id)
        weekly_cnt = int(
            db.scalar(
                select(func.count())
                .select_from(tables["registrations"])
                .where(
                    tables["registrations"].c.learner_user_id == lid,
                    tables["registrations"].c.status != "cancelled",
                    tables["registrations"].c.created_at >= week_ago,
                )
            )
            or 0
        )
        activity_score = int(
            db.scalar(
                select(func.count())
                .select_from(tables["usage_sessions"])
                .where(
                    tables["usage_sessions"].c.learner_user_id == lid,
                    tables["usage_sessions"].c.created_at >= two_weeks_ago,
                )
            )
            or 0
        )
        item = {
            "learnerUserId": lid,
            "buyerUserId": int(lr.buyer_user_id),
            "nickname": lr.nickname,
            "activityScore14d": activity_score,
            "weeklyAttendanceCount": weekly_cnt,
        }
        if weekly_cnt >= threshold:
            item["eligible"] = False
            item["blockedReason"] = f"K1高频聚集拦截：近7天已到场/报名 {weekly_cnt} 次（阈值 {threshold}），暂停匹配邀请"
            blocked.append(item)
        else:
            item["eligible"] = True
            eligible.append(item)

    eligible.sort(key=lambda x: (-x["activityScore14d"], x["learnerUserId"]))
    return {
        "venueId": int(venue.id),
        "venueName": venue.venue_name,
        "maxCapacity": int(venue.max_capacity),
        "eligibleCandidates": eligible[: int(venue.max_capacity)],
        "k1BlockedCandidates": blocked,
    }


# ---------- M6: 介绍人 / 安全员工作台 ----------

def record_staff_log(
    db: Any,
    tables: dict[str, Table],
    *,
    staff_user: Any,
    log_kind: str,
    feature_name: str,
    qa_topic: str = "",
    usage_summary: str = "",
    activity_id: int | None = None,
) -> dict[str, Any]:
    if log_kind not in ("feature_intro", "usage_guide", "qa_topic", "safety_exec"):
        raise HTTPException(400, "记录类型仅支持 feature_intro / usage_guide / qa_topic / safety_exec")
    for txt in (feature_name, qa_topic, usage_summary):
        if H1_FORBIDDEN_RE.search(txt or ""):
            raise HTTPException(400, "H1 术语红线：工作台记录禁止出现授课/科目/成绩/排课等教学词汇")

    ensure_tool_ops_tables(db, tables)
    now = utc_now()
    res = db.execute(
        insert(tables["staff_logs"]).values(
            school_id=int(staff_user.school_id),
            activity_id=int(activity_id) if activity_id is not None else None,
            staff_user_id=int(staff_user.id),
            staff_role=str(getattr(staff_user, "role", "")),
            log_kind=log_kind,
            feature_name=feature_name.strip()[:120],
            qa_topic=(qa_topic or "").strip()[:160],
            usage_summary=(usage_summary or "").strip()[:1000],
            created_at=now,
        )
    )
    lid = int(res.inserted_primary_key[0])
    db.commit()
    return {"ok": True, "logId": lid, "logKind": log_kind}


def get_staff_workbench(db: Any, tables: dict[str, Table], *, staff_user: Any) -> dict[str, Any]:
    ensure_tool_ops_tables(db, tables)
    rows = db.execute(
        select(tables["staff_logs"])
        .where(tables["staff_logs"].c.staff_user_id == int(staff_user.id))
        .order_by(tables["staff_logs"].c.id.desc())
        .limit(50)
    ).all()
    return {
        "staffUserId": int(staff_user.id),
        "staffRole": getattr(staff_user, "role", ""),
        "logs": [
            {
                "id": int(r.id),
                "logKind": r.log_kind,
                "featureName": r.feature_name,
                "qaTopic": r.qa_topic,
                "usageSummary": r.usage_summary,
                "activityId": r.activity_id,
                "createdAt": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
    }


# ---------- M8: 使用档案闭环 ----------

def record_usage_event(
    db: Any,
    tables: dict[str, Table],
    *,
    buyer_user_id: int,
    learner_user_id: int,
    module_name: str,
    duration_minutes: int = 30,
    completed: bool = True,
    correct: bool | None = None,
    hint_text: str = "",
    h2_guarded: bool = True,
    usage_session_id: int | None = None,
) -> int:
    if H1_FORBIDDEN_RE.search(module_name or "") or H1_FORBIDDEN_RE.search(hint_text or ""):
        raise HTTPException(400, "H1 约束：使用档案禁止写入作业/批改/分数/科目字段")
    ensure_tool_ops_tables(db, tables)
    res = db.execute(
        insert(tables["usage_events"]).values(
            school_id=0,
            buyer_user_id=int(buyer_user_id),
            learner_user_id=int(learner_user_id),
            usage_session_id=int(usage_session_id) if usage_session_id is not None else None,
            module_name=module_name.strip()[:80],
            duration_minutes=max(1, int(duration_minutes)),
            completed=bool(completed),
            correct=correct,
            hint_text=(hint_text or "").strip()[:255],
            h2_guarded=bool(h2_guarded),
            created_at=utc_now(),
        )
    )
    db.commit()
    return int(res.inserted_primary_key[0])


def get_learner_usage_archive(
    db: Any,
    tables: dict[str, Table],
    *,
    actor: Any,
    learner_user_id: int,
) -> dict[str, Any]:
    """M8 unified online+offline usage archive (duration/module/completion/activity only)."""
    ensure_tool_ops_tables(db, tables)
    role = getattr(actor, "role", "")
    if role == "buyer":
        own = db.execute(
            select(tables["buyer_learners"]).where(
                tables["buyer_learners"].c.buyer_user_id == int(actor.id),
                tables["buyer_learners"].c.learner_user_id == int(learner_user_id),
            )
        ).first()
        if own is None:
            raise HTTPException(403, "仅可查看名下自定使用者的使用档案")
    elif role == "student":
        if int(actor.id) != int(learner_user_id):
            raise HTTPException(403, "仅可查看本人使用档案")
    else:
        raise HTTPException(403, "无权查看该使用档案")

    sessions = db.execute(
        select(tables["usage_sessions"]).where(tables["usage_sessions"].c.learner_user_id == int(learner_user_id))
    ).all()
    events = db.execute(
        select(tables["usage_events"]).where(tables["usage_events"].c.learner_user_id == int(learner_user_id))
    ).all()
    regs = db.execute(
        select(tables["registrations"]).where(tables["registrations"].c.learner_user_id == int(learner_user_id))
    ).all()

    total_minutes = sum(int(e.duration_minutes or 30) for e in events) + sum(int(s.units_consumed or 1) * 30 for s in sessions if not events)
    completed_cnt = sum(1 for e in events if e.completed)
    offline_released_cnt = sum(1 for r in regs if r.status == "released")

    return {
        "learnerUserId": int(learner_user_id),
        "summary": {
            "totalUsageSessions": len(sessions),
            "totalDurationMinutes": total_minutes,
            "completedModules": completed_cnt,
            "offlineActivitiesCompleted": offline_released_cnt,
            "activeDays": len({s.created_at.date().isoformat() for s in sessions if s.created_at}),
        },
        "events": [
            {
                "id": int(e.id),
                "module": e.module_name,
                "durationMinutes": int(e.duration_minutes),
                "completed": bool(e.completed),
                "correct": e.correct,
                "hint": e.hint_text,
                "createdAt": e.created_at.isoformat() if e.created_at else None,
            }
            for e in events
        ],
    }


__all__ = [
    "ensure_tool_ops_tables",
    "get_learner_usage_archive",
    "get_staff_workbench",
    "match_venue_invitations",
    "record_staff_log",
    "record_usage_event",
    "register_tool_ops_tables",
    "submit_venue",
]
