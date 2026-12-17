"""M5/M6/M8: /api/tool/venues/*、/api/tool/staff/*、/api/tool/archive/* 路由。"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from changying.services.tool_operations import (
    get_learner_usage_archive,
    get_staff_workbench,
    match_venue_invitations,
    record_staff_log,
    record_usage_event,
    register_tool_ops_tables,
    submit_venue,
)


class VenueSubmitBody(BaseModel):
    venue_name: str = Field(..., min_length=2, max_length=120)
    address: str = Field(..., min_length=2, max_length=200)
    max_capacity: int = Field(default=8, ge=1)
    available_window_start: datetime
    available_window_end: datetime
    safety_checked: bool = True
    safety_checklist_note: str = Field(..., min_length=2, max_length=255)


class StaffLogBody(BaseModel):
    log_kind: str = Field(..., max_length=32)
    feature_name: str = Field(..., min_length=1, max_length=120)
    qa_topic: str = Field(default="", max_length=160)
    usage_summary: str = Field(default="", max_length=1000)
    activity_id: int | None = None


class UsageEventBody(BaseModel):
    learner_user_id: int
    module_name: str = Field(..., min_length=1, max_length=80)
    duration_minutes: int = Field(default=30, ge=1, le=240)
    completed: bool = True
    correct: bool | None = None
    hint_text: str = Field(default="", max_length=255)
    usage_session_id: int | None = None


def install_tool_operations_views(implementation: Any) -> Any:
    app = implementation.app
    if getattr(app.state, "tool_operations_views_installed", False):
        return app

    tables = register_tool_ops_tables(implementation)
    router = APIRouter(prefix="/api/tool")
    current_user = implementation.current_user
    get_db = implementation.get_db
    need = implementation.need

    # M5: 场地报备与匹配
    @router.post("/venues")
    def api_submit_venue(
        body: VenueSubmitBody,
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "safety_officer")
        return submit_venue(
            db,
            tables,
            safety_officer=u,
            venue_name=body.venue_name,
            address=body.address,
            max_capacity=body.max_capacity,
            available_window_start=body.available_window_start,
            available_window_end=body.available_window_end,
            safety_checked=body.safety_checked,
            safety_checklist_note=body.safety_checklist_note,
        )

    @router.get("/venues/{venue_id}/match")
    def api_match_venue(
        venue_id: int,
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "safety_officer", "introducer")
        return match_venue_invitations(db, tables, venue_id=venue_id)

    # M6: 介绍人/安全员工作台
    @router.post("/staff/logs")
    def api_record_staff_log(
        body: StaffLogBody,
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "introducer", "safety_officer")
        return record_staff_log(
            db,
            tables,
            staff_user=u,
            log_kind=body.log_kind,
            feature_name=body.feature_name,
            qa_topic=body.qa_topic,
            usage_summary=body.usage_summary,
            activity_id=body.activity_id,
        )

    @router.get("/staff/workbench")
    def api_staff_workbench(u: Any = Depends(current_user), db: Any = Depends(get_db)):
        need(u, "introducer", "safety_officer")
        return get_staff_workbench(db, tables, staff_user=u)

    # M8: 使用档案闭环
    @router.post("/archive/events")
    def api_record_usage_event(
        body: UsageEventBody,
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "buyer", "student")
        buyer_id = int(u.id) if getattr(u, "role", "") == "buyer" else 0
        if buyer_id == 0:
            from sqlalchemy import select
            row = db.execute(
                select(tables["buyer_learners"]).where(tables["buyer_learners"].c.learner_user_id == int(u.id))
            ).first()
            buyer_id = int(row.buyer_user_id) if row else 0
        eid = record_usage_event(
            db,
            tables,
            buyer_user_id=buyer_id,
            learner_user_id=body.learner_user_id,
            module_name=body.module_name,
            duration_minutes=body.duration_minutes,
            completed=body.completed,
            correct=body.correct,
            hint_text=body.hint_text,
            usage_session_id=body.usage_session_id,
        )
        return {"ok": True, "eventId": eid}

    @router.get("/buyers/learners/{learner_id}/archive")
    def api_learner_archive(
        learner_id: int,
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "buyer", "student")
        return get_learner_usage_archive(db, tables, actor=u, learner_user_id=learner_id)

    app.include_router(router)
    app.state.tool_operations_views_installed = True
    return app


__all__ = ["install_tool_operations_views"]
