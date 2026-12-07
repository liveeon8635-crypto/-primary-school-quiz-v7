"""Lightweight in-memory sliding-window rate limiter for high-cost AI/TTS endpoints."""
from __future__ import annotations

import threading
import time
from typing import Any

from fastapi import HTTPException


class SlidingWindowRateLimiter:
    """Thread-safe per-user sliding-window rate limiter."""

    def __init__(self, *, max_requests: int, window_seconds: int = 60, detail: str = "请求过于频繁，请稍后重试") -> None:
        self.max_requests = max(1, int(max_requests))
        self.window_seconds = max(1, int(window_seconds))
        self.detail = detail
        self._hits: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def check(self, user: Any, scope: str = "default") -> None:
        """Record one request for `user` in `scope`, or raise HTTP 429 if limit exceeded."""
        uid = getattr(user, "id", None)
        key = f"{scope}:{uid if uid is not None else id(user)}"
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            for existing_key in list(self._hits):
                recent = [t for t in self._hits[existing_key] if t > cutoff]
                if recent:
                    self._hits[existing_key] = recent
                else:
                    self._hits.pop(existing_key, None)
            bucket = self._hits.setdefault(key, [])
            if len(bucket) >= self.max_requests:
                raise HTTPException(status_code=429, detail=self.detail)
            bucket.append(now)


AI_TEXT_LIMITER = SlidingWindowRateLimiter(
    max_requests=20,
    window_seconds=60,
    detail="AI 助教调用过于频繁，请稍后再试",
)

AI_SPEECH_LIMITER = SlidingWindowRateLimiter(
    max_requests=40,
    window_seconds=60,
    detail="语音合成/识别调用过于频繁，请稍后再试",
)
