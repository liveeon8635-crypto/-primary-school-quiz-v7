"""Teacher and room-PIN APIs for classroom copilot."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote, urlsplit

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field

from changying.security.api_rate import AI_TEXT_LIMITER
from changying.services import classroom_copilot as copilot
from changying.services.qr_svg import render_qr_svg
from changying.web.classroom_remote_pages import remote_page_html


class CueBody(BaseModel):
    schoolId: int | None = None
    lessonId: int | str
    stage: int | str = 1
    page: int | str = 1
    subject: str = ""
    grade: Any = ""
    lessonTitle: str = ""
    pageText: str = ""
    existingCue: dict[str, Any] | None = None


class RoomBody(BaseModel):
    state: dict[str, Any] = Field(default_factory=dict)


class StateBody(BaseModel):
    state: dict[str, Any] = Field(default_factory=dict)


class CommandBody(BaseModel):
    type: str
    payload: dict[str, Any] = Field(default_factory=dict)
    pin: str | None = None


class AckBody(BaseModel):
    upToId: int


class RescueBody(BaseModel):
    subject: str = ""
    grade: Any = ""
    lessonTitle: str = ""
    pageText: str = ""
    teacherCue: Any = ""
    question: str = Field(min_length=1, max_length=1000)
    roomId: str | None = None
    pin: str | None = None


def install_classroom_copilot_views(implementation: Any) -> APIRouter:
    app = implementation.app
    if getattr(app.state, "classroom_copilot_installed", False):
        return app.state.classroom_copilot_router
    router = APIRouter(prefix="/api/weekend/copilot")
    current_user, get_db, need = implementation.current_user, implementation.get_db, implementation.need

    def llm(db: Any, user: Any):
        def call(prompt: str, timeout: int) -> str:
            return implementation._ai_call(db, user, "classroom_copilot", prompt, timeout=timeout)
        return call

    def teacher(user: Any) -> None:
        need(user, "teacher")

    def room_error(exc: Exception) -> None:
        if isinstance(exc, KeyError):
            raise HTTPException(404, str(exc)) from None
        if isinstance(exc, PermissionError):
            raise HTTPException(403, str(exc)) from None
        if isinstance(exc, ValueError):
            raise HTTPException(400, str(exc)) from None

    @router.post("/cue")
    def cue(body: CueBody, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        teacher(user)
        AI_TEXT_LIMITER.check(user, "copilot_text")
        return copilot.resolve_teacher_cue(
            int(user.school_id), body.lessonId, body.stage, body.page, body.subject, body.grade,
            body.lessonTitle, body.pageText, body.existingCue, llm(db, user),
        )

    @router.post("/rescue")
    def rescue(
        body: RescueBody, request: Request, db: Any = Depends(get_db),
        authorization: str | None = Header(default=None),
    ):
        user = None
        if body.roomId and body.pin:
            try:
                room = copilot.get_room_snapshot(body.roomId, body.pin)
            except (KeyError, PermissionError) as exc:
                room_error(exc)
            state = room.get("state") or {}
            school_id, teacher_id = copilot.get_room_teacher(body.roomId, body.pin)
            user = db.get(implementation.User, teacher_id)
            if user is None or int(user.school_id) != school_id:
                raise HTTPException(404, "房间教师不可用")
            AI_TEXT_LIMITER.check(user, "copilot_rescue")
            return copilot.ai_rescue(
                body.subject or str(state.get("subject") or ""), body.grade or state.get("grade", ""),
                body.lessonTitle or str(state.get("lessonTitle") or ""), body.pageText or str(state.get("pageText") or ""),
                body.teacherCue or state.get("teacherCue", ""), body.question,
                lambda prompt, timeout: implementation._ai_call(
                    db, user, "classroom_copilot_rescue", prompt, timeout=timeout
                ),
            )
        try:
            user = implementation.authenticated_user(authorization, db)
            user = implementation.current_user(request, user, db)
        except HTTPException:
            raise
        teacher(user)
        return copilot.ai_rescue(
            body.subject, body.grade, body.lessonTitle, body.pageText, body.teacherCue,
            body.question, llm(db, user),
        )

    @router.post("/rooms")
    def rooms(body: RoomBody, user: Any = Depends(current_user)):
        teacher(user)
        room = copilot.create_room(int(user.school_id), int(user.id), body.state)
        return {**room, "remoteUrl": f"/weekend/remote/{room['roomId']}?pin={quote(room['pin'])}"}

    @router.post("/rooms/{room_id}/state")
    def state(room_id: str, body: StateBody, user: Any = Depends(current_user)):
        teacher(user)
        try:
            return copilot.update_room_state(room_id, int(user.school_id), int(user.id), body.state)
        except (KeyError, PermissionError, ValueError) as exc:
            room_error(exc)

    @router.get("/rooms/{room_id}")
    def snapshot(
        room_id: str, request: Request, pin: str | None = Query(default=None),
        authorization: str | None = Header(default=None), db: Any = Depends(get_db),
    ):
        if pin:
            try:
                return copilot.get_room_snapshot(room_id, pin)
            except (KeyError, PermissionError) as exc:
                room_error(exc)
        user = implementation.authenticated_user(authorization, db)
        user = implementation.current_user(request, user, db)
        teacher(user)
        try:
            return copilot.get_room_snapshot(room_id, school_id_or_none=int(user.school_id))
        except (KeyError, PermissionError) as exc:
            room_error(exc)

    @router.get("/rooms/{room_id}/qr.svg")
    def room_qr(
        room_id: str, request: Request, pin: str = Query(...),
        url: str | None = Query(default=None),
    ):
        try:
            copilot.get_room_snapshot(room_id, pin)
        except (KeyError, PermissionError) as exc:
            room_error(exc)
        path = f"weekend/remote/{room_id}"
        if url is not None:
            parsed = urlsplit(url)
            if parsed.scheme or parsed.netloc or not parsed.path.startswith("/") or parsed.path.startswith("//"):
                raise HTTPException(400, "url must be a same-origin path")
            path = parsed.path.lstrip("/")
        full_url = f"{request.base_url}{path}?pin={quote(pin)}"
        if url is not None and parsed.query:
            full_url += f"&{parsed.query}"
        return Response(
            render_qr_svg(full_url),
            media_type="image/svg+xml",
            headers={"Cache-Control": "no-store"},
        )

    @router.post("/rooms/{room_id}/command")
    def command(
        room_id: str, body: CommandBody, request: Request,
        pin: str | None = Query(default=None), authorization: str | None = Header(default=None),
        db: Any = Depends(get_db),
    ):
        if body.pin or pin:
            try:
                return copilot.push_command(room_id, body.pin or pin, None, body.type, body.payload)
            except (KeyError, PermissionError, ValueError) as exc:
                room_error(exc)
        user = implementation.authenticated_user(authorization, db)
        user = implementation.current_user(request, user, db)
        teacher(user)
        try:
            return copilot.push_command(room_id, None, int(user.school_id), body.type, body.payload)
        except (KeyError, PermissionError, ValueError) as exc:
            room_error(exc)

    @router.post("/rooms/{room_id}/ack")
    def ack(room_id: str, body: AckBody, user: Any = Depends(current_user)):
        teacher(user)
        try:
            return copilot.ack_commands(room_id, int(user.school_id), int(user.id), body.upToId)
        except (KeyError, PermissionError, ValueError) as exc:
            room_error(exc)

    @app.get("/weekend/remote/{room_id}", response_class=HTMLResponse)
    def remote(room_id: str):
        return HTMLResponse(remote_page_html(room_id))

    app.include_router(router)
    app.state.classroom_copilot_installed = True
    app.state.classroom_copilot_router = router
    return router


__all__ = ["install_classroom_copilot_views"]
