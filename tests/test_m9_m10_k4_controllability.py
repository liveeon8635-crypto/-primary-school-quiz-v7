"""M9/M10/K4 对抗测试：构造教学性交互/高频聚集/AI命中超阈值场景，验证真实计算、K4 告警、H6 版本校验与导出。"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_m9_m10_k4_controllability_alerts_and_export(tmp_path):
    db_path = tmp_path / "m9_m10_k4.sqlite3"
    script = r'''
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient

import app_v924 as impl
from app import app
from changying.services.tool_accounts import create_tool_staff, register_tool_account_tables

tables = register_tool_account_tables(impl)

with TestClient(app) as client:
    db = impl.SessionLocal()
    try:
        create_tool_staff(db, impl, tables, username="k4_intro", password="StaffPass123", display_name="介绍人", staff_role="introducer")
        create_tool_staff(db, impl, tables, username="k4_safety", password="StaffPass123", display_name="安全员", staff_role="safety_officer")
    finally:
        db.close()

    hdr_intro = {"Authorization": f"Bearer {client.post('/login', json={'username': 'k4_intro', 'password': 'StaffPass123'}).json()['token']}"}
    hdr_safety = {"Authorization": f"Bearer {client.post('/login', json={'username': 'k4_safety', 'password': 'StaffPass123'}).json()['token']}"}

    reg_a = client.post("/api/tool/buyers/register", json={"username": "k4_ba", "password": "BuyerPass123", "name": "买方A", "agreed_terms": True, "agreed_children_privacy": True}).json()
    hdr_a = {"Authorization": f"Bearer {reg_a['token']}"}
    learner_id = client.post("/api/tool/buyers/learners", headers=hdr_a, json={"nickname": "K4测试者", "grade": 5, "username": "k4_stu", "password": "LearnerPass123"}).json()["learner"]["learnerUserId"]

    # 购买 2 次以产生复购率
    client.post("/api/tool/billing/packs/purchase", headers=hdr_a, json={"pack_code": "tp-5"})
    client.post("/api/tool/billing/packs/purchase", headers=hdr_a, json={"pack_code": "tp-5"})

    # 构造超阈值数据：3 次 ai_coach 会话 + 1 次 qa_topic 日志 + 1 次 h2_guarded 事件 + 3 次活动报名
    for _ in range(3):
        assert client.post("/api/tool/billing/sessions/consume", headers=hdr_a, json={"learner_user_id": learner_id, "units": 1, "session_kind": "ai_coach"}).status_code == 200
    assert client.post("/api/tool/staff/logs", headers=hdr_intro, json={"log_kind": "qa_topic", "feature_name": "自主核对", "qa_topic": "如何拆解条件"}).status_code == 200
    assert client.post("/api/tool/archive/events", headers=hdr_a, json={"learner_user_id": learner_id, "module_name": "比例自查", "duration_minutes": 30, "completed": True, "correct": True}).status_code == 200

    now = datetime.now(timezone.utc)
    s_iso = (now + timedelta(hours=1)).isoformat()
    e_iso = (now + timedelta(hours=2)).isoformat()
    for i in range(3):
        aid = client.post("/api/tool/activities", headers=hdr_intro, json={"title": f"K4场次{i}", "activity_kind": "self_study", "location": "室1", "start_at": s_iso, "end_at": e_iso, "capacity": 5}).json()["activityId"]
        client.post(f"/api/tool/activities/{aid}/register", headers=hdr_a, json={"learner_user_id": learner_id, "designated_pickup_name": "张", "designated_pickup_phone": "13800001111", "guardian_signature": "签", "health_declaration": "正常"})

    # M9: 买方不可访问看板 (403); 安全员可访问且指标真实计算
    assert client.get("/api/tool/ops/dashboard", headers=hdr_a).status_code == 403
    dash = client.get("/api/tool/ops/dashboard", headers=hdr_safety)
    assert dash.status_code == 200, dash.text
    d_data = dash.json()
    assert d_data["repeatPurchaseRate"] == 1.0
    assert d_data["totalUsageSessions"] == 3

    # ★K4 对抗 1：触发教学性交互占比、同批高频到场、AI接近给答案命中率三项告警
    rep1 = client.post(
        "/api/tool/compliance/reports/generate",
        headers=hdr_safety,
        json={"teaching_ratio_threshold": 0.15, "cluster_threshold": 0, "ai_near_answer_threshold": 0.20, "frontend_refund_rule_version": "v1.0"},
    )
    assert rep1.status_code == 200, rep1.text
    r1 = rep1.json()
    assert r1["status"] == "alert"
    assert r1["h6Consistent"] is True
    alert_codes = {a["code"] for a in r1["alerts"]}
    assert "K4_TEACHING_INTERACTION_OVER_THRESHOLD" in alert_codes
    assert "K4_HIGH_FREQUENCY_CLUSTER_ALERT" in alert_codes
    assert "K4_AI_NEAR_ANSWER_HIT_RATE_OVER_THRESHOLD" in alert_codes

    # ★K4 + H6 对抗 2：前后端退费规则版本不一致 -> h6Consistent=False + H6_REFUND_RULE_VERSION_MISMATCH
    rep2 = client.post(
        "/api/tool/compliance/reports/generate",
        headers=hdr_safety,
        json={"frontend_refund_rule_version": "v0.9-stale"},
    )
    assert rep2.status_code == 200, rep2.text
    r2 = rep2.json()
    assert r2["h6Consistent"] is False
    assert any(a["code"] == "H6_REFUND_RULE_VERSION_MISMATCH" for a in r2["alerts"])

    # H6 + K4 导出留版本 (JSON + CSV)
    exp_json = client.get("/api/tool/compliance/reports/export?fmt=json", headers=hdr_safety)
    assert exp_json.status_code == 200
    assert len(exp_json.json()["reports"]) == 2

    exp_csv = client.get("/api/tool/compliance/reports/export?fmt=csv", headers=hdr_safety)
    assert exp_csv.status_code == 200
    assert "reportVersion" in exp_csv.text
    assert "teachingInteractionRatio" in exp_csv.text
'''
    env = os.environ.copy()
    env.update(
        {
            "DATABASE_URL": f"sqlite:///{db_path}",
            "JWT_SECRET": "m9-m10-k4-jwt-secret-0123456789abcdef0123456789abcdef",
            "PYTHONPATH": str(ROOT),
        }
    )
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stdout + "\n" + proc.stderr
