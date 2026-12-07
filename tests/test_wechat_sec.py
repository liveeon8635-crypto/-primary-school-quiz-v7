"""Tests for WeChat msgSecCheck v2 helper."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

from changying.security import wechat_sec


def test_check_text_safety_unconfigured_passes(monkeypatch) -> None:
    monkeypatch.delenv("WECHAT_APP_ID", raising=False)
    monkeypatch.delenv("WECHAT_APP_SECRET", raising=False)
    ok, reason = wechat_sec.check_text_safety("今天学习小数乘法")
    assert ok is True
    assert reason == "unconfigured"


def test_check_text_safety_pass_and_risky(monkeypatch) -> None:
    monkeypatch.setenv("WECHAT_APP_ID", "wx_test_id")
    monkeypatch.setenv("WECHAT_APP_SECRET", "wx_test_secret")
    wechat_sec._TOKEN_CACHE["token"] = ""
    wechat_sec._TOKEN_CACHE["expires_at"] = 0.0

    token_resp = MagicMock()
    token_resp.json.return_value = {"access_token": "tok_123", "expires_in": 7200}

    pass_resp = MagicMock()
    pass_resp.json.return_value = {"errcode": 0, "result": {"suggest": "pass"}}

    risky_resp = MagicMock()
    risky_resp.json.return_value = {"errcode": 0, "result": {"suggest": "risky"}}

    with patch("changying.security.wechat_sec.httpx.get", return_value=token_resp), patch(
        "changying.security.wechat_sec.httpx.post", side_effect=[pass_resp, risky_resp]
    ):
        ok1, reason1 = wechat_sec.check_text_safety("正常教学文本")
        ok2, reason2 = wechat_sec.check_text_safety("违规测试文本")

    assert (ok1, reason1) == (True, "pass")
    assert (ok2, reason2) == (False, "wechat_risky")
