"""M3: /api/tool/coach/* 任务式引导（AI 教练）与自查核对接口。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from changying.services.tool_coach import (
    REUSABLE_COMPONENTS,
    check_practice_attempt,
    run_coach_guidance,
)


class CoachGuideBody(BaseModel):
    learner_user_id: int | None = None
    question_text: str = Field(..., min_length=1, max_length=2000)
    attempt_text: str = Field(default="", max_length=1000)
    subject: str = Field(default="数学", max_length=32)


class PracticeCheckBody(BaseModel):
    learner_user_id: int | None = None
    expected_answer: str = Field(..., min_length=1, max_length=500)
    user_answer: str = Field(..., max_length=500)
    subject: str = Field(default="数学", max_length=32)


def install_tool_coach_views(implementation: Any) -> Any:
    app = implementation.app
    if getattr(app.state, "tool_coach_views_installed", False):
        return app

    router = APIRouter(prefix="/api/tool/coach")
    current_user = implementation.current_user
    get_db = implementation.get_db
    need = implementation.need

    @router.get("/reusable-modules")
    def api_reusable_modules(u: Any = Depends(current_user)):
        need(u, "buyer", "student", "introducer", "safety_officer")
        return {"modules": sorted(REUSABLE_COMPONENTS.keys())}

    @router.post("/guide")
    def api_coach_guide(
        body: CoachGuideBody,
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "buyer", "student")
        return run_coach_guidance(
            db,
            implementation,
            actor=u,
            learner_user_id=body.learner_user_id,
            question_text=body.question_text,
            attempt_text=body.attempt_text,
            subject=body.subject,
        )

    @router.post("/practice/check")
    def api_practice_check(
        body: PracticeCheckBody,
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "buyer", "student")
        return check_practice_attempt(
            db,
            implementation,
            actor=u,
            learner_user_id=body.learner_user_id,
            expected_answer=body.expected_answer,
            user_answer=body.user_answer,
            subject=body.subject,
        )

    app.include_router(router)
    app.state.tool_coach_views_installed = True
    return app


__all__ = ["install_tool_coach_views"]
