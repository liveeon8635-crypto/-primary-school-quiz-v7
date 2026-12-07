"""Tests for SlidingWindowRateLimiter on high-cost AI/TTS endpoints."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from changying.security.api_rate import SlidingWindowRateLimiter


def test_sliding_window_rate_limiter_blocks_over_limit() -> None:
    limiter = SlidingWindowRateLimiter(max_requests=3, window_seconds=60, detail="too fast")
    user_a = SimpleNamespace(id=101)
    user_b = SimpleNamespace(id=102)

    limiter.check(user_a, "tts")
    limiter.check(user_a, "tts")
    limiter.check(user_a, "tts")

    with pytest.raises(HTTPException) as exc_info:
        limiter.check(user_a, "tts")
    assert exc_info.value.status_code == 429
    assert exc_info.value.detail == "too fast"

    # Different user or different scope should not be blocked.
    limiter.check(user_b, "tts")
    limiter.check(user_a, "llm")
