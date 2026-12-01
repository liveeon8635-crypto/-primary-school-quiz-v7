"""Tests for PR-2: three-role landing page & free-tier parent report/communication."""

from __future__ import annotations

from fastapi.testclient import TestClient

from changying.domain.commercial import COMMERCIAL_PLANS


def test_free_plan_unlocks_growth_report_and_parent_communication():
    free = COMMERCIAL_PLANS["free"]["features"]
    assert free["growth_profile"] is True
    assert free["growth_report"] is True
    assert free["parent_communication"] is True


def test_unauthenticated_root_redirects_to_welcome_and_renders_three_roles(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'pr2.db'}")
    from app import app

    client = TestClient(app, follow_redirects=False)
    r_root = client.get("/")
    assert r_root.status_code == 307
    assert r_root.headers["location"] == "/welcome"

    r_authed = client.get("/", headers={"Authorization": "Bearer dummy"})
    assert r_authed.status_code == 307
    assert r_authed.headers["location"] == "/v1"

    r_welcome = client.get("/welcome")
    assert r_welcome.status_code == 200
    assert "托管机构 / 个体工作室老师" in r_welcome.text
    assert "小学生自主练习端" in r_welcome.text
    assert "家长透明共育端" in r_welcome.text
    assert "3D 神话知识对战" in r_welcome.text
    assert "/v1/compliance-shell.js" in r_welcome.text
