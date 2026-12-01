"""Tests for PR-3: school brand profile & ES5 Canvas battle poster."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_battle_poster_js_and_button_present(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'pr3.db'}")
    from app import app

    client = TestClient(app)

    r_js = client.get("/v1/battle-poster.js")
    assert r_js.status_code == 200
    assert "cyGenerateBattlePoster" in r_js.text
    assert "toDataURL" in r_js.text

    r_page = client.get("/v1/knowledge-battle")
    assert r_page.status_code == 200
    assert "/v1/battle-poster.js" in r_page.text
    assert 'id="posterBtn"' in r_page.text
