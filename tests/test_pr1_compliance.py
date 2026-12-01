"""Tests for PR-1 compliance suite: curfew, children privacy, copy softening, AI mark."""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from changying.services.compliance_copy import (
    ai_synthesis_mark,
    compliance_meta,
    soften_public_html,
)
from changying.services.minor_protection import (
    battle_curfew_state,
    enforce_student_battle_curfew,
)


def _utc_for_cst(hour: int, minute: int = 0) -> datetime:
    # UTC+8 -> UTC = hour - 8
    day = 2
    utc_hour = hour - 8
    if utc_hour < 0:
        utc_hour += 24
        day -= 1
    return datetime(2026, 12, day, utc_hour, minute, tzinfo=timezone.utc)


def test_curfew_time_boundaries(monkeypatch):
    monkeypatch.setenv("MINOR_CURFEW_ENABLED", "1")
    monkeypatch.delenv("MINOR_CURFEW_START_HOUR", raising=False)
    monkeypatch.delenv("MINOR_CURFEW_END_HOUR", raising=False)

    assert battle_curfew_state(_utc_for_cst(21, 59))["active"] is False
    assert battle_curfew_state(_utc_for_cst(22, 0))["active"] is True
    assert battle_curfew_state(_utc_for_cst(23, 30))["active"] is True
    assert battle_curfew_state(_utc_for_cst(7, 59))["active"] is True
    assert battle_curfew_state(_utc_for_cst(8, 0))["active"] is False

    student = SimpleNamespace(role="student")
    teacher = SimpleNamespace(role="teacher")
    with pytest.raises(HTTPException) as exc:
        enforce_student_battle_curfew(student, _utc_for_cst(22, 15))
    assert exc.value.status_code == 403
    assert "22:00-08:00" in exc.value.detail

    # Teachers are never blocked by student curfew.
    enforce_student_battle_curfew(teacher, _utc_for_cst(22, 15))
    # Students are allowed at 08:00.
    enforce_student_battle_curfew(student, _utc_for_cst(8, 0))


def test_soften_public_html_preserves_attributes_and_scripts(monkeypatch):
    monkeypatch.setenv("PUBLIC_COMPLIANCE_COPY_MODE", "1")
    html = (
        '<a href="/v1/math-sprints" data-label="应试专项">应试专项</a>'
        '<p>强应试全真模考助力冲刺提分</p>'
        '<script>var raw="应试专项";</script>'
    )
    out = soften_public_html(html)
    assert 'data-label="应试专项"' in out
    assert ">素养阶段自测</a>" in out
    assert "单元综合限时挑战助力薄弱点巩固" in out
    assert 'var raw="应试专项";' in out


def test_ai_synthesis_mark_and_compliance_meta(monkeypatch):
    monkeypatch.setenv("ICP_FILING_NO", "沪ICP备2026000001号-1")
    monkeypatch.setenv("PSB_FILING_NO", "沪公网安备 31010000000001号")
    meta = compliance_meta()
    assert meta["icpFilingNo"] == "沪ICP备2026000001号-1"
    assert meta["psbFilingNo"] == "沪公网安备 31010000000001号"
    assert meta["legalLinks"]["childrenPrivacy"] == "/legal/children-privacy"

    mark = ai_synthesis_mark("dashscope_qwen")
    assert mark["generatedByAI"] is True
    assert "人工智能生成合成" in mark["label"]
    assert mark["modelProvider"] == "dashscope_qwen"


def test_compliance_routes_and_signup_children_privacy(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'pr1.db'}")
    from app import app

    client = TestClient(app)

    r_legal = client.get("/legal/children-privacy")
    assert r_legal.status_code == 200
    assert "儿童个人信息保护规则" in r_legal.text
    assert "/v1/compliance-shell.js" in r_legal.text

    r_meta = client.get("/public/compliance-meta")
    assert r_meta.status_code == 200
    assert r_meta.json()["legalLinks"]["childrenPrivacy"] == "/legal/children-privacy"

    r_js = client.get("/v1/compliance-shell.js")
    assert r_js.status_code == 200
    assert "__cyComplianceShellLoaded" in r_js.text

    r_signup_page = client.get("/signup")
    assert r_signup_page.status_code == 200
    assert 'name="agreed_children_privacy"' in r_signup_page.text

    r_fail = client.post(
        "/signup",
        json={
            "name": "测试老师",
            "username": "teacher_pr1_test",
            "password": "Password123",
            "workspace_name": "测试工作室",
            "agreed_terms": True,
            "agreed_children_privacy": False,
            "challenge_id": "x",
            "challenge_answer": "1",
        },
    )
    assert r_fail.status_code == 400
    assert "儿童个人信息保护规则" in r_fail.json()["detail"]
