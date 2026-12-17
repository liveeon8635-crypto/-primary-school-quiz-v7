"""M5/M6/M8 对抗测试：M5 场地匹配 K1 防聚集、M6 工作台 H1 数据层拦截、M8 纯使用档案闭环。"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_m5_m6_m8_ops_and_archive(tmp_path):
    db_path = tmp_path / "m5_m6_m8.sqlite3"
    script = r'''
import json
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient

import app_v924 as impl
from app import app
from changying.services.tool_accounts import create_tool_staff, register_tool_account_tables

tables = register_tool_account_tables(impl)

with TestClient(app) as client:
    db = impl.SessionLocal()
    try:
        create_tool_staff(db, impl, tables, username="m5_intro", password="StaffPass123", display_name="介绍人", staff_role="introducer")
        create_tool_staff(db, impl, tables, username="m5_safety", password="StaffPass123", display_name="安全员", staff_role="safety_officer")
    finally:
        db.close()

    hdr_intro = {"Authorization": f"Bearer {client.post('/login', json={'username': 'm5_intro', 'password': 'StaffPass123'}).json()['token']}"}
    hdr_safety = {"Authorization": f"Bearer {client.post('/login', json={'username': 'm5_safety', 'password': 'StaffPass123'}).json()['token']}"}

    reg_a = client.post("/api/tool/buyers/register", json={"username": "m5_ba", "password": "BuyerPass123", "name": "买方A", "agreed_terms": True, "agreed_children_privacy": True}).json()
    hdr_a = {"Authorization": f"Bearer {reg_a['token']}"}
    l1 = client.post("/api/tool/buyers/learners", headers=hdr_a, json={"nickname": "高频者", "grade": 5, "username": "m5_l1", "password": "LearnerPass123"}).json()["learner"]["learnerUserId"]
    l2 = client.post("/api/tool/buyers/learners", headers=hdr_a, json={"nickname": "普通者", "grade": 4, "username": "m5_l2", "password": "LearnerPass123"}).json()["learner"]["learnerUserId"]
    client.post("/api/tool/billing/packs/purchase", headers=hdr_a, json={"pack_code": "tp-5"})

    reg_b = client.post("/api/tool/buyers/register", json={"username": "m5_bb", "password": "BuyerPass123", "name": "买方B", "agreed_terms": True, "agreed_children_privacy": True}).json()
    hdr_b = {"Authorization": f"Bearer {reg_b['token']}"}

    # M5: 非安全员不得报备场地 (403)
    now = datetime.now(timezone.utc)
    w_s = (now + timedelta(hours=1)).isoformat()
    w_e = (now + timedelta(hours=4)).isoformat()
    assert client.post(
        "/api/tool/venues", headers=hdr_intro,
        json={"venue_name": "自习室1", "address": "1号楼", "max_capacity": 6, "available_window_start": w_s, "available_window_end": w_e, "safety_checked": True, "safety_checklist_note": "消防门禁正常"},
    ).status_code == 403

    v_res = client.post(
        "/api/tool/venues", headers=hdr_safety,
        json={"venue_name": "自习室1", "address": "1号楼", "max_capacity": 6, "available_window_start": w_s, "available_window_end": w_e, "safety_checked": True, "safety_checklist_note": "消防门禁正常"},
    )
    assert v_res.status_code == 200, v_res.text
    venue_id = v_res.json()["venueId"]

    # 让 l1 报名 3 场活动（达到阈值 3），验证匹配侧 K1 防聚集拦截 l1 仅匹配 l2
    for idx in range(3):
        aid = client.post(
            "/api/tool/activities", headers=hdr_intro,
            json={"title": f"活动{idx}", "activity_kind": "self_study", "location": "自习室1", "start_at": w_s, "end_at": w_e, "capacity": 5},
        ).json()["activityId"]
        client.post(
            f"/api/tool/activities/{aid}/register", headers=hdr_a,
            json={"learner_user_id": l1, "designated_pickup_name": "张", "designated_pickup_phone": "13800001111", "guardian_signature": "签", "health_declaration": "正常"},
        )

    matched = client.get(f"/api/tool/venues/{venue_id}/match", headers=hdr_safety)
    assert matched.status_code == 200, matched.text
    m_data = matched.json()
    assert any(x["learnerUserId"] == l2 and x["eligible"] is True for x in m_data["eligibleCandidates"])
    assert any(x["learnerUserId"] == l1 and x["eligible"] is False for x in m_data["k1BlockedCandidates"])

    # M6: 介绍人工作台 H1 对抗（含授课/科目/成绩直接 400 拦截；合规记录正常写入）
    bad_log = client.post(
        "/api/tool/staff/logs", headers=hdr_intro,
        json={"log_kind": "feature_intro", "feature_name": "数学授课与成绩提升", "qa_topic": "科目解答"},
    )
    assert bad_log.status_code == 400, bad_log.text

    ok_log = client.post(
        "/api/tool/staff/logs", headers=hdr_intro,
        json={"log_kind": "feature_intro", "feature_name": "自主查错与步骤拆解功能", "qa_topic": "如何使用提示一步步自查", "usage_summary": "引导使用者完成3次自查"},
    )
    assert ok_log.status_code == 200, ok_log.text
    wb = client.get("/api/tool/staff/workbench", headers=hdr_intro).json()
    assert len(wb["logs"]) == 1

    # M8: 使用档案闭环（核销 + 事件记录 + 跨买方 403 + 不含作业/批改/分数/科目）
    c_res = client.post("/api/tool/billing/sessions/consume", headers=hdr_a, json={"learner_user_id": l2, "units": 1, "session_kind": "self_study"}).json()
    ev_res = client.post(
        "/api/tool/archive/events", headers=hdr_a,
        json={"learner_user_id": l2, "module_name": "比例与算理自查", "duration_minutes": 30, "completed": True, "correct": True, "hint_text": "单位对齐核对通过", "usage_session_id": c_res["usageSessionId"]},
    )
    assert ev_res.status_code == 200, ev_res.text

    arch = client.get(f"/api/tool/buyers/learners/{l2}/archive", headers=hdr_a)
    assert arch.status_code == 200, arch.text
    arch_dump = json.dumps(arch.json(), ensure_ascii=False)
    assert arch.json()["summary"]["totalDurationMinutes"] == 30
    assert arch.json()["summary"]["completedModules"] == 1
    for banned in ("作业", "批改", "科目", "成绩"):
        assert banned not in arch_dump

    assert client.get(f"/api/tool/buyers/learners/{l2}/archive", headers=hdr_b).status_code == 403
'''
    env = os.environ.copy()
    env.update(
        {
            "DATABASE_URL": f"sqlite:///{db_path}",
            "JWT_SECRET": "m5-m6-m8-jwt-secret-0123456789abcdef0123456789abcdef",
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
