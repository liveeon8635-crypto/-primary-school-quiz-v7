"""Authenticated, non-persistent online TTS endpoint for student arena reading."""
from __future__ import annotations

import asyncio
import threading
import time
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from changying.services.domestic_tts import DomesticTTSNotConfiguredError, synthesize_domestic_tts


VOICE_BY_LANGUAGE = {
    "zh-CN": "zh-CN-XiaoxiaoNeural",
    "en-US": "en-US-JennyNeural",
}
MAX_REQUESTS_PER_MINUTE = 60
REQUEST_TIMES: dict[int, list[float]] = {}
REQUEST_TIMES_LOCK = threading.Lock()


class ArenaTTSRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1200)
    lang: Literal["zh-CN", "en-US"]


def _check_request_rate(user_id: int) -> None:
    now = time.monotonic()
    cutoff = now - 60
    with REQUEST_TIMES_LOCK:
        for key in list(REQUEST_TIMES):
            recent = [stamp for stamp in REQUEST_TIMES[key] if stamp > cutoff]
            if recent:
                REQUEST_TIMES[key] = recent
            else:
                REQUEST_TIMES.pop(key, None)
        recent = REQUEST_TIMES.setdefault(user_id, [])
        if len(recent) >= MAX_REQUESTS_PER_MINUTE:
            raise HTTPException(status_code=429, detail="朗读次数较多，请稍后重试")
        recent.append(now)


async def _render_mp3(text: str, voice: str, lang: str = "zh-CN") -> bytes:
    try:
        return await asyncio.to_thread(synthesize_domestic_tts, text, lang=lang, voice=voice)
    except DomesticTTSNotConfiguredError:
        import edge_tts

        edge_voice = "en-US-JennyNeural" if str(lang).lower().startswith("en") else "zh-CN-XiaoxiaoNeural"
        communicate = edge_tts.Communicate(text, voice=edge_voice)
        chunks: list[bytes] = []
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio" and chunk.get("data"):
                chunks.append(chunk["data"])
        if not chunks:
            raise HTTPException(status_code=502, detail="在线朗读暂不可用，请检查网络后重试")
        return b"".join(chunks)


def install_arena_tts_views(implementation: Any) -> APIRouter:
    app = implementation.app
    if getattr(app.state, "arena_tts_installed", False):
        return app.state.arena_tts_router

    current_user = implementation.current_user
    need = implementation.need
    router = APIRouter()

    @router.post("/student/arena/tts")
    async def render_student_arena_tts(
        body: ArenaTTSRequest,
        user: Any = Depends(current_user),
    ) -> Response:
        need(user, "student")
        user_id = int(getattr(user, "id", 0) or 0)
        if user_id <= 0:
            raise HTTPException(status_code=401, detail="请重新登录后再试")
        _check_request_rate(user_id)
        try:
            audio = await asyncio.wait_for(
                _render_mp3(body.text, VOICE_BY_LANGUAGE[body.lang], body.lang),
                timeout=25,
            )
        except DomesticTTSNotConfiguredError:
            raise HTTPException(status_code=503, detail="在线朗读需先配置国内商用语音合成服务") from None
        except asyncio.TimeoutError:
            raise HTTPException(status_code=504, detail="在线朗读响应较慢，请重试") from None
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail=f"在线朗读暂不可用：{exc}") from None
        except Exception:
            # Do not log or return provider errors: they may contain the submitted text.
            raise HTTPException(status_code=502, detail="在线朗读暂不可用，请检查网络后重试") from None
        return Response(
            content=audio,
            media_type="audio/mpeg",
            headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
        )

    app.include_router(router)
    app.state.arena_tts_installed = True
    app.state.arena_tts_router = router
    return router
