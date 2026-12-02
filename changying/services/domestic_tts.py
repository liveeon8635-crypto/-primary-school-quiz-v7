"""Domestic compliant commercial TTS adapter with local disk cache (replaces edge_tts)."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any

import requests

_CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "tts_cache"


class DomesticTTSNotConfiguredError(RuntimeError):
    """Raised when no domestic commercial TTS API key/endpoint is configured."""


def _tts_config() -> tuple[str, str, str]:
    api_url = (os.getenv("DOMESTIC_TTS_API_URL") or "").strip()
    api_key = (os.getenv("DOMESTIC_TTS_API_KEY") or os.getenv("DEEPSEEK_TTS_API_KEY") or "").strip()
    model = (os.getenv("DOMESTIC_TTS_MODEL") or "cosyvoice-v2").strip()
    return api_url, api_key, model


def _cache_path(text: str, lang: str, voice: str) -> Path:
    digest = hashlib.sha256(f"{lang}|{voice}|{text}".encode("utf-8")).hexdigest()
    return _CACHE_DIR / f"{digest}.mp3"


def synthesize_domestic_tts(text: str, *, lang: str, voice: str, timeout: int = 20) -> bytes:
    """Synthesize MP3 audio via configured domestic commercial TTS API with disk cache."""
    clean = (text or "").strip()
    if not clean:
        raise ValueError("TTS text cannot be empty")
    cache_file = _cache_path(clean, lang, voice)
    if cache_file.is_file():
        return cache_file.read_bytes()

    api_url, api_key, model = _tts_config()
    if not api_url or not api_key:
        raise DomesticTTSNotConfiguredError("尚未配置国内商用语音合成服务（DOMESTIC_TTS_API_URL / DOMESTIC_TTS_API_KEY）")

    effective_voice = (os.getenv("DOMESTIC_TTS_VOICE") or "").strip()
    if not effective_voice:
        if "siliconflow" in api_url.lower() and ":" not in voice:
            effective_voice = f"{model}:anna"
        else:
            effective_voice = voice

    resp = requests.post(
        api_url,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={"model": model, "input": clean, "voice": effective_voice, "response_format": "mp3"},
        timeout=timeout,
    )
    if not resp.ok or not resp.content:
        raise RuntimeError(f"Domestic TTS upstream failed: HTTP {resp.status_code} {resp.text[:160]}")

    try:
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache_file.write_bytes(resp.content)
    except OSError:
        pass
    return resp.content


__all__ = ["DomesticTTSNotConfiguredError", "synthesize_domestic_tts"]
