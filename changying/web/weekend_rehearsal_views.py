"""Teacher-only API for optional weekend lesson rehearsal."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import select

from changying.security.api_rate import AI_SPEECH_LIMITER, AI_TEXT_LIMITER
from changying.services.guardian_consent import (
    TEACHING_DOCUMENT_EGRESS_DENIED_DETAIL,
    teaching_document_ai_egress_approved,
)
from changying.services import weekend_rehearsal as rehearsal
from changying.services.domestic_tts import synthesize_domestic_tts
from changying.services.weekend_course_types import course_type_for
from changying.services.weekend_stages import stages_for
from changying.web.weekend_courseware import items_of, register_courseware_table
from changying.web.weekend_rehearsal_pages import rehearsal_page_html


class StartBody(BaseModel):
    lessonId: int


class StageBody(BaseModel):
    stage: int = Field(ge=1, le=7)


class ReplyBody(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class TTSBody(BaseModel):
    text: str = Field(min_length=1, max_length=1200)


def install_weekend_rehearsal_views(implementation: Any) -> APIRouter:
    app = implementation.app
    if getattr(app.state, "weekend_rehearsal_installed", False):
        return app.state.weekend_rehearsal_router

    router = APIRouter(prefix="/api/weekend/rehearsal")
    current_user, get_db, need = implementation.current_user, implementation.get_db, implementation.need
    Lesson, Program, Question = implementation.TeachingLesson, implementation.TeachingProgram, implementation.TeachingQuestion
    courseware_table = register_courseware_table(implementation)

    @app.get("/weekend/rehearsal/{lesson_id}", response_class=HTMLResponse, include_in_schema=False)
    def rehearsal_page(lesson_id: int):
        return HTMLResponse(
            rehearsal_page_html(lesson_id, teaching_document_ai_egress_approved()),
            headers={"Cache-Control": "no-store"},
        )

    def owner(user: Any, session_id: str) -> dict[str, Any]:
        try:
            return rehearsal.get_rehearsal(session_id, int(user.school_id), int(user.id))
        except (KeyError, TypeError, ValueError):
            raise HTTPException(404, "没有找到这次演练") from None

    def llm(db: Any, user: Any):
        def call(prompt: str, timeout: int) -> str:
            return implementation._ai_call(db, user, "weekend_rehearsal", prompt, timeout=timeout)
        return call

    def require_rehearsal_ai_egress() -> None:
        if not teaching_document_ai_egress_approved():
            raise HTTPException(403, TEACHING_DOCUMENT_EGRESS_DENIED_DETAIL)

    @router.post("/start")
    def start(body: StartBody, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        need(user, "teacher")
        require_rehearsal_ai_egress()
        AI_TEXT_LIMITER.check(user, "rehearsal_text")
        lesson = db.scalar(select(Lesson).where(Lesson.id == body.lessonId, Lesson.school_id == user.school_id))
        if lesson is None:
            raise HTTPException(404, "没有找到这节课")
        program = db.get(Program, lesson.program_id)
        course_type = course_type_for(db, implementation, lesson) or "general"
        questions = db.scalars(select(Question).where(
            Question.school_id == user.school_id, Question.lesson_id == lesson.id,
            Question.active.is_(True), Question.stage != "removed",
        ).order_by(Question.id).limit(12)).all()
        rehearsal_questions = [{"stem": question.stem, "knowledge": question.knowledge} for question in questions]
        written_table = implementation.Base.metadata.tables.get("weekend_written_questions")
        if written_table is not None:
            written_rows = db.execute(select(written_table.c.stem).where(
                written_table.c.school_id == user.school_id,
                written_table.c.lesson_id == lesson.id,
                written_table.c.session_id == 0,
            ).order_by(written_table.c.id).limit(12)).all()
            for row in written_rows:
                if row.stem and str(row.stem).strip():
                    rehearsal_questions.append({"stem": str(row.stem).strip(), "knowledge": getattr(lesson, "core_target", "") or ""})
        if not rehearsal_questions and getattr(lesson, "examples_json", ""):
            try:
                for ex in json.loads(lesson.examples_json or "[]"):
                    stem = ex.get("stem") or ex.get("question") or ex.get("text") if isinstance(ex, dict) else str(ex)
                    if stem and str(stem).strip():
                        rehearsal_questions.append({"stem": str(stem).strip(), "knowledge": getattr(lesson, "core_target", "") or ""})
            except Exception:
                pass
        courseware_rows = db.execute(select(courseware_table).where(
            courseware_table.c.school_id == user.school_id,
            courseware_table.c.lesson_id == lesson.id,
            courseware_table.c.approved_json.isnot(None),
        ).order_by(courseware_table.c.stage_no, courseware_table.c.id)).all()
        approved_courseware = []
        for row in courseware_rows:
            for item in items_of(row, hydrate=False):
                approved = item.get("approved")
                if approved is None:
                    continue
                try:
                    stage_no = int(item.get("stage") or row.stage_no)
                except (TypeError, ValueError):
                    continue
                approved_courseware.append({
                    "stage": stage_no,
                    "page": item.get("page"),
                    "status": item.get("status"),
                    "page_text": str(item.get("approvedPageText") or item.get("pageText") or ""),
                    "content": approved,
                })
        lesson_data = {
            key: getattr(lesson, key, "") for key in (
                "id", "subject", "title", "core_target", "teacher_plan", "ppt_json", "examples_json",
                "reading_plan", "writing_plan", "closure_training",
            )
        }
        lesson_data["course_type"] = course_type
        lesson_data["approved_courseware"] = approved_courseware
        try:
            return rehearsal.start_rehearsal(
                school_id=int(user.school_id), teacher_id=int(user.id), lesson=lesson_data,
                grade=getattr(program, "grade", ""), stages=stages_for(course_type),
                questions=rehearsal_questions,
                llm_call=llm(db, user),
            )
        except rehearsal.RehearsalAIUnavailable as exc:
            raise HTTPException(503, str(exc)) from None
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None

    @router.get("/{session_id}")
    def get_session(session_id: str, user: Any = Depends(current_user)):
        need(user, "teacher")
        return owner(user, session_id)

    @router.post("/{session_id}/stage")
    def change_stage(session_id: str, body: StageBody, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        need(user, "teacher")
        require_rehearsal_ai_egress()
        AI_TEXT_LIMITER.check(user, "rehearsal_text")
        owner(user, session_id)
        try:
            return rehearsal.advance_stage(session_id, body.stage, int(user.school_id), int(user.id), llm(db, user))
        except rehearsal.RehearsalAIUnavailable as exc:
            raise HTTPException(503, str(exc)) from None
        except (KeyError, ValueError) as exc:
            raise HTTPException(400, str(exc)) from None

    @router.post("/{session_id}/reply")
    def reply(session_id: str, body: ReplyBody, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        need(user, "teacher")
        require_rehearsal_ai_egress()
        AI_TEXT_LIMITER.check(user, "rehearsal_text")
        owner(user, session_id)
        try:
            return rehearsal.teacher_reply(session_id, body.text, int(user.school_id), int(user.id), llm(db, user))
        except rehearsal.RehearsalAIUnavailable as exc:
            raise HTTPException(503, str(exc)) from None
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None

    @router.post("/{session_id}/finish")
    def finish(session_id: str, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        need(user, "teacher")
        require_rehearsal_ai_egress()
        AI_TEXT_LIMITER.check(user, "rehearsal_text")
        owner(user, session_id)
        try:
            return rehearsal.finish_and_report(session_id, int(user.school_id), int(user.id), llm(db, user))
        except rehearsal.RehearsalAIUnavailable as exc:
            raise HTTPException(503, str(exc)) from None

    @router.post("/tts")
    async def tts(body: TTSBody, user: Any = Depends(current_user)):
        need(user, "teacher")
        AI_SPEECH_LIMITER.check(user, "rehearsal_tts")
        if not teaching_document_ai_egress_approved():
            return JSONResponse({
                "ok": False,
                "fallback": "browser_speech",
                "detail": "云端语音合成尚未获批，已切换浏览器朗读。",
            })
        try:
            audio = await asyncio.to_thread(synthesize_domestic_tts, body.text, lang="zh-CN", voice="zh-CN-XiaoyiNeural")
            return Response(audio, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})
        except Exception:
            return JSONResponse({"ok": False, "fallback": "browser_speech", "detail": "语音合成暂不可用，请使用浏览器朗读。"})

    @router.post("/stt")
    async def stt(audio: UploadFile = File(...), user: Any = Depends(current_user)):
        need(user, "teacher")
        AI_SPEECH_LIMITER.check(user, "rehearsal_stt")
        allowed = {"audio/webm", "video/webm", "audio/mp4", "video/mp4", "audio/wav", "audio/x-wav", "audio/wave"}
        if audio.content_type not in allowed:
            return JSONResponse({"ok": False, "fallback": "browser_speech", "detail": "支持 webm、mp4 或 wav 音频；请使用浏览器语音输入。"}, status_code=200)
        data = await audio.read(8 * 1024 * 1024 + 1)
        if len(data) > 8 * 1024 * 1024:
            return JSONResponse({"ok": False, "fallback": "browser_speech", "detail": "音频超过 8 MB，请使用浏览器语音输入。"}, status_code=200)
        return JSONResponse({"ok": False, "fallback": "browser_speech", "detail": "尚未配置云端语音识别，请使用浏览器语音输入。"})

    app.include_router(router)
    app.state.weekend_rehearsal_installed = True
    app.state.weekend_rehearsal_router = router
    return router


__all__ = ["install_weekend_rehearsal_views"]
