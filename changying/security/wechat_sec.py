"""WeChat Mini Program content security (msgSecCheck v2) helper."""
from __future__ import annotations

import os
import threading
import time
from typing import Any

import httpx

_TOKEN_CACHE: dict[str, Any] = {"token": "", "expires_at": 0.0}
_TOKEN_LOCK = threading.Lock()


def is_wechat_sec_configured() -> bool:
    """Return True when both WECHAT_APP_ID and WECHAT_APP_SECRET are set."""
    return bool(os.getenv("WECHAT_APP_ID", "").strip() and os.getenv("WECHAT_APP_SECRET", "").strip())


def get_wechat_access_token() -> str:
    """Fetch and cache WeChat Mini Program access_token."""
    appid = os.getenv("WECHAT_APP_ID", "").strip()
    secret = os.getenv("WECHAT_APP_SECRET", "").strip()
    if not appid or not secret:
        return ""
    now = time.monotonic()
    with _TOKEN_LOCK:
        if _TOKEN_CACHE["token"] and now < float(_TOKEN_CACHE["expires_at"]) - 60:
            return str(_TOKEN_CACHE["token"])
        resp = httpx.get(
            "https://api.weixin.qq.com/cgi-bin/token",
            params={"grant_type": "client_credential", "appid": appid, "secret": secret},
            timeout=5.0,
        )
        resp.raise_for_status()
        data = resp.json()
        token = str(data.get("access_token") or "")
        expires_in = int(data.get("expires_in") or 7200)
        if token:
            _TOKEN_CACHE["token"] = token
            _TOKEN_CACHE["expires_at"] = now + expires_in
        return token


def check_text_safety(text: str, *, openid: str = "", scene: int = 2) -> tuple[bool, str]:
    """Check text with WeChat msgSecCheck v2.

    Returns (is_safe, reason). When WeChat credentials are not configured,
    returns (True, "unconfigured") so local/web flows remain unblocked.
    """
    cleaned = str(text or "").strip()
    if not cleaned:
        return True, "empty"
    if not is_wechat_sec_configured():
        return True, "unconfigured"
    token = get_wechat_access_token()
    if not token:
        return True, "token_unavailable"
    payload: dict[str, Any] = {
        "content": cleaned[:2500],
        "version": 2,
        "scene": int(scene),
    }
    if openid:
        payload["openid"] = openid
    resp = httpx.post(
        "https://api.weixin.qq.com/wxa/msg_sec_check",
        params={"access_token": token},
        json=payload,
        timeout=5.0,
    )
    resp.raise_for_status()
    data = resp.json()
    suggest = str((data.get("result") or {}).get("suggest") or "pass").lower()
    if suggest in ("risky", "review"):
        return False, f"wechat_{suggest}"
    return True, "pass"
