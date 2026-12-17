"""M1: /api/tool/* 账号与权益接口（购买方注册、自定使用者管理、角色硬守卫）。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from changying.services.guardian_consent import confirm_consent_token, create_consent_token

from changying.services.tool_accounts import (
    TOOL_ROLES,
    add_buyer_learner,
    list_buyer_learners,
    list_buyer_time_packs,
    register_buyer,
    register_tool_account_tables,
)


class BuyerRegisterBody(BaseModel):
    username: str = Field(..., min_length=3, max_length=40)
    password: str = Field(..., min_length=8, max_length=120)
    name: str = Field(..., min_length=1, max_length=50)
    agreed_terms: bool = False
    agreed_children_privacy: bool = False


class BuyerLearnerCreateBody(BaseModel):
    nickname: str = Field(..., min_length=1, max_length=50)
    grade: int | None = None
    relation_label: str = Field(default="监护人自定", max_length=40)
    username: str | None = Field(default=None, max_length=40)
    password: str | None = Field(default=None, max_length=120)


def install_tool_account_views(implementation: Any) -> Any:
    app = implementation.app
    if getattr(app.state, "tool_account_views_installed", False):
        return app

    tables = register_tool_account_tables(implementation)
    router = APIRouter(prefix="/api/tool")
    current_user = implementation.current_user
    get_db = implementation.get_db
    need = implementation.need

    @router.post("/buyers/register")
    def api_register_buyer(body: BuyerRegisterBody, db: Any = Depends(get_db)):
        return register_buyer(
            db,
            implementation,
            tables,
            username=body.username,
            password=body.password,
            name=body.name,
            agreed_terms=body.agreed_terms,
            agreed_children_privacy=body.agreed_children_privacy,
        )

    @router.get("/me")
    def api_tool_me(u: Any = Depends(current_user)):
        if getattr(u, "role", None) not in TOOL_ROLES:
            raise HTTPException(403, "仅效率工具账号可访问")
        return {
            "userId": int(u.id),
            "username": u.username,
            "name": u.name,
            "role": u.role,
            "schoolId": int(u.school_id),
            "schoolIndividual": bool(getattr(u, "school_individual", False)),
        }

    @router.get("/buyers/learners")
    def api_list_buyer_learners(u: Any = Depends(current_user), db: Any = Depends(get_db)):
        need(u, "buyer")
        return {"learners": list_buyer_learners(db, tables, buyer_user_id=int(u.id))}

    @router.post("/buyers/learners")
    def api_add_buyer_learner(
        body: BuyerLearnerCreateBody,
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "buyer")
        item = add_buyer_learner(
            db,
            implementation,
            tables,
            buyer=u,
            nickname=body.nickname,
            grade=body.grade,
            relation_label=body.relation_label,
            username=body.username,
            password=body.password,
        )
        return {"ok": True, "learner": item}

    @router.post("/buyers/learners/{learner_id}/ai-consent")
    def api_buyer_learner_ai_consent(
        learner_id: int,
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "buyer")
        own = db.execute(
            select(tables["buyer_learners"]).where(
                tables["buyer_learners"].c.buyer_user_id == int(u.id),
                tables["buyer_learners"].c.learner_user_id == int(learner_id),
                tables["buyer_learners"].c.active == True,
            )
        ).first()
        if own is None:
            raise HTTPException(403, "仅可为本购买方名下的自定使用者开启 AI 引导授权")
        tok = create_consent_token(
            db,
            implementation,
            teacher=u,
            student_id=int(learner_id),
        )
        return confirm_consent_token(
            db,
            implementation,
            raw_token=tok["token"],
            parent_user=u,
            expected_student_id=int(learner_id),
        )

    @router.get("/buyers/entitlements")
    def api_list_buyer_entitlements(u: Any = Depends(current_user), db: Any = Depends(get_db)):
        need(u, "buyer")
        return {"timePacks": list_buyer_time_packs(db, tables, buyer_user_id=int(u.id))}

    @router.get("/staff/introducer/ping")
    def api_introducer_ping(u: Any = Depends(current_user)):
        need(u, "introducer")
        return {"ok": True, "role": u.role, "userId": int(u.id)}

    @router.post("/staff/safety/release-gate")
    def api_safety_release_gate(u: Any = Depends(current_user)):
        """离场放行守卫端点：独占给 safety_officer。"""
        need(u, "safety_officer")
        return {"ok": True, "role": u.role, "userId": int(u.id)}

    app.include_router(router)
    app.state.tool_account_views_installed = True
    return app


__all__ = ["install_tool_account_views"]
