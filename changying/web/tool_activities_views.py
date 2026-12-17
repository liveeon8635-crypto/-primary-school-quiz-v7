"""M4/M7: /api/tool/activities/* 线下使用活动、买方自定报名、K1 阈值与 H5 签到放行接口。"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select

from changying.services.tool_activities import (
    audit_activity,
    checkin_arrival,
    complete_activity,
    create_activity,
    ensure_tool_activity_tables,
    register_for_activity,
    register_tool_activity_tables,
    release_gate_departure,
)


class CreateActivityBody(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    activity_kind: str = Field(default="self_study", max_length=32)
    location: str = Field(..., min_length=2, max_length=200)
    start_at: datetime
    end_at: datetime
    capacity: int = Field(default=8, ge=1)
    introducer_user_id: int | None = None
    safety_officer_user_id: int | None = None


class ActivityRegisterBody(BaseModel):
    learner_user_id: int
    designated_pickup_name: str = Field(..., min_length=1, max_length=64)
    designated_pickup_phone: str = Field(..., min_length=3, max_length=32)
    guardian_signature: str = Field(..., min_length=1, max_length=120)
    health_declaration: str = Field(..., min_length=1, max_length=255)


class ArrivalCheckinBody(BaseModel):
    learner_user_id: int
    signature_text: str = Field(..., min_length=1, max_length=120)


class ReleaseGateBody(BaseModel):
    learner_user_id: int
    pickup_person_name: str = Field(..., min_length=1, max_length=64)
    pickup_person_phone: str = Field(..., min_length=3, max_length=32)
    signature_text: str = Field(default="", max_length=120)


def install_tool_activity_views(implementation: Any) -> Any:
    app = implementation.app
    if getattr(app.state, "tool_activity_views_installed", False):
        return app

    tables = register_tool_activity_tables(implementation)
    router = APIRouter(prefix="/api/tool/activities")
    current_user = implementation.current_user
    get_db = implementation.get_db
    need = implementation.need

    @router.get("")
    def api_list_activities(db: Any = Depends(get_db)):
        ensure_tool_activity_tables(db, tables)
        rows = db.execute(
            select(tables["activities"]).order_by(tables["activities"].c.id.desc())
        ).all()
        return {
            "activities": [
                {
                    "id": int(r.id),
                    "title": r.title,
                    "activityKind": r.activity_kind,
                    "location": r.location,
                    "capacity": int(r.capacity),
                    "status": r.status,
                    "startAt": r.start_at.isoformat() if r.start_at else None,
                    "endAt": r.end_at.isoformat() if r.end_at else None,
                }
                for r in rows
            ]
        }

    @router.post("")
    def api_create_activity(
        body: CreateActivityBody,
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "introducer", "safety_officer", "admin")
        return create_activity(
            db,
            tables,
            creator=u,
            title=body.title,
            activity_kind=body.activity_kind,
            location=body.location,
            start_at=body.start_at,
            end_at=body.end_at,
            capacity=body.capacity,
            introducer_user_id=body.introducer_user_id,
            safety_officer_user_id=body.safety_officer_user_id,
        )

    @router.post("/{activity_id}/register")
    def api_register_activity(
        activity_id: int,
        body: ActivityRegisterBody,
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "buyer")
        return register_for_activity(
            db,
            tables,
            buyer=u,
            activity_id=activity_id,
            learner_user_id=body.learner_user_id,
            designated_pickup_name=body.designated_pickup_name,
            designated_pickup_phone=body.designated_pickup_phone,
            guardian_signature=body.guardian_signature,
            health_declaration=body.health_declaration,
        )

    @router.post("/{activity_id}/checkin-arrival")
    def api_checkin_arrival(
        activity_id: int,
        body: ArrivalCheckinBody,
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "safety_officer")
        return checkin_arrival(
            db,
            tables,
            safety_officer=u,
            activity_id=activity_id,
            learner_user_id=body.learner_user_id,
            signature_text=body.signature_text,
        )

    @router.post("/{activity_id}/release-gate")
    def api_release_gate(
        activity_id: int,
        body: ReleaseGateBody,
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        """H5 离场放行守卫：独占给 safety_officer。"""
        need(u, "safety_officer")
        return release_gate_departure(
            db,
            tables,
            safety_officer=u,
            activity_id=activity_id,
            learner_user_id=body.learner_user_id,
            pickup_person_name=body.pickup_person_name,
            pickup_person_phone=body.pickup_person_phone,
            signature_text=body.signature_text,
        )

    @router.post("/{activity_id}/complete")
    def api_complete_activity(
        activity_id: int,
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "safety_officer")
        return complete_activity(
            db,
            tables,
            safety_officer=u,
            activity_id=activity_id,
        )

    @router.get("/{activity_id}/audit")
    def api_audit_activity(
        activity_id: int,
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "safety_officer", "introducer")
        return audit_activity(db, tables, activity_id=activity_id)

    app.include_router(router)
    app.state.tool_activity_views_installed = True
    return app


__all__ = ["install_tool_activity_views"]
