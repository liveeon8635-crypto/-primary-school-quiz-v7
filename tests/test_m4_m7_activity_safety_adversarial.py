"""M4/M7 对抗测试：H5 非指定接送人拒绝+告警、离场无签阻断结场、release-gate 独占、H4 禁塞人、K1 上限+高频预警、M2 核销复用。"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_m4_m7_h5_adversarial_and_k1_guards(tmp_path):
    db_path = tmp_path / "m4_m7_adversarial.sqlite3"
    script = r'''
from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
from sqlalchemy import func, select

import app_v924 as impl
from app import app
from changying.services.tool_accounts import TOOL_TENANT_CODE, create_tool_staff, register_tool_account_tables

tables = register_tool_account_tables(impl)

with TestClient(app) as client:
    # 1. 创建工作人员：introducer 与 safety_officer
    db = impl.SessionLocal()
    try:
        create_tool_staff(
            db, impl, tables,
            username="m4_intro", password="StaffPass123", display_name="介绍人张", staff_role="introducer",
        )
        create_tool_staff(
            db, impl, tables,
            username="m4_safety", password="StaffPass123", display_name="安全员李", staff_role="safety_officer",
        )
    finally:
        db.close()

    hdr_intro = {"Authorization": f"Bearer {client.post('/login', json={'username': 'm4_intro', 'password': 'StaffPass123'}).json()['token']}"}
    hdr_safety = {"Authorization": f"Bearer {client.post('/login', json={'username': 'm4_safety', 'password': 'StaffPass123'}).json()['token']}"}

    # 2. 注册两个购买方，buyer_a 添加使用者并购买 tp-5
    reg_a = client.post(
        "/api/tool/buyers/register",
        json={"username": "m4_buyer_a", "password": "BuyerPass123", "name": "买方A", "agreed_terms": True, "agreed_children_privacy": True},
    ).json()
    hdr_a = {"Authorization": f"Bearer {reg_a['token']}"}
    learner_a = client.post(
        "/api/tool/buyers/learners", headers=hdr_a,
        json={"nickname": "小A", "grade": 5, "username": "m4_stu_a", "password": "LearnerPass123"},
    ).json()["learner"]["learnerUserId"]
    learner_a2 = client.post(
        "/api/tool/buyers/learners", headers=hdr_a,
        json={"nickname": "小A2", "grade": 4, "username": "m4_stu_a2", "password": "LearnerPass123"},
    ).json()["learner"]["learnerUserId"]
    client.post("/api/tool/billing/packs/purchase", headers=hdr_a, json={"pack_code": "tp-5"})

    reg_b = client.post(
        "/api/tool/buyers/register",
        json={"username": "m4_buyer_b", "password": "BuyerPass123", "name": "买方B", "agreed_terms": True, "agreed_children_privacy": True},
    ).json()
    hdr_b = {"Authorization": f"Bearer {reg_b['token']}"}

    now = datetime.now(timezone.utc)
    start_iso = (now + timedelta(hours=1)).isoformat()
    end_iso = (now + timedelta(hours=2)).isoformat()

    # 3. K1 单场人数上限拦截：capacity=20 (>12) 被拒绝
    over_cap = client.post(
        "/api/tool/activities", headers=hdr_intro,
        json={"title": "超限活动", "activity_kind": "self_study", "location": "大厅A", "start_at": start_iso, "end_at": end_iso, "capacity": 20},
    )
    assert over_cap.status_code == 400, over_cap.text

    # 创建 capacity=1 的正常活动
    act = client.post(
        "/api/tool/activities", headers=hdr_intro,
        json={"title": "周末上机自习与功能体验", "activity_kind": "self_study", "location": "体验室1", "start_at": start_iso, "end_at": end_iso, "capacity": 1},
    )
    assert act.status_code == 200, act.text
    act_id = act.json()["activityId"]

    # 4. H4：工作人员或他方 buyer_b 均不得替买方A的使用者报名（禁止后台塞人）
    for bad_hdr in (hdr_intro, hdr_safety, hdr_b):
        bad_reg = client.post(
            f"/api/tool/activities/{act_id}/register", headers=bad_hdr,
            json={
                "learner_user_id": learner_a,
                "designated_pickup_name": "张三",
                "designated_pickup_phone": "13800001111",
                "guardian_signature": "买方签字",
                "health_declaration": "体温正常无不适",
            },
        )
        assert bad_reg.status_code == 403, bad_reg.text

    # 买方A 自愿报名成功（含监护人签字+健康告知+指定接送人张三）
    ok_reg = client.post(
        f"/api/tool/activities/{act_id}/register", headers=hdr_a,
        json={
            "learner_user_id": learner_a,
            "designated_pickup_name": "张三",
            "designated_pickup_phone": "13800001111",
            "guardian_signature": "买方A手签",
            "health_declaration": "健康良好",
        },
    )
    assert ok_reg.status_code == 200, ok_reg.text

    # K1 名额满拦截：第2人报名 capacity=1 活动返回 409
    full_reg = client.post(
        f"/api/tool/activities/{act_id}/register", headers=hdr_a,
        json={
            "learner_user_id": learner_a2,
            "designated_pickup_name": "张三",
            "designated_pickup_phone": "13800001111",
            "guardian_signature": "买方A手签",
            "health_declaration": "健康良好",
        },
    )
    assert full_reg.status_code == 409, full_reg.text

    # 5. 到场一次一签 + 复用 M2 consume_usage_session 现场核销（5 -> 4）
    arr = client.post(
        f"/api/tool/activities/{act_id}/checkin-arrival", headers=hdr_safety,
        json={"learner_user_id": learner_a, "signature_text": "安全员李-到场签"},
    )
    assert arr.status_code == 200, arr.text
    assert arr.json()["usageSessionId"] > 0
    ent = client.get("/api/tool/buyers/entitlements", headers=hdr_a).json()["timePacks"][0]
    assert ent["remainingUnits"] == 4

    # 6. H5 对抗：到场有签、离场无签 -> 不得结场 (409)，且状态标为 incomplete_checkout
    comp_fail = client.post(f"/api/tool/activities/{act_id}/complete", headers=hdr_safety)
    assert comp_fail.status_code == 409, comp_fail.text
    aud1 = client.get(f"/api/tool/activities/{act_id}/audit", headers=hdr_safety).json()
    assert aud1["registrations"][0]["status"] == "incomplete_checkout"

    # 7. H5 对抗：release-gate 独占 safety_officer（introducer/buyer 均 403）
    for non_safety in (hdr_intro, hdr_a):
        r_unauth = client.post(
            f"/api/tool/activities/{act_id}/release-gate", headers=non_safety,
            json={"learner_user_id": learner_a, "pickup_person_name": "张三", "pickup_person_phone": "13800001111", "signature_text": "签"},
        )
        assert r_unauth.status_code == 403

    # 8. H5 对抗：登记接送人张三，来领人李四 -> 403 拒绝 + 记录 rejected_pickup_alert 告警
    bad_pickup = client.post(
        f"/api/tool/activities/{act_id}/release-gate", headers=hdr_safety,
        json={"learner_user_id": learner_a, "pickup_person_name": "李四", "pickup_person_phone": "13900002222", "signature_text": "冒领签"},
    )
    assert bad_pickup.status_code == 403, bad_pickup.text
    aud2 = client.get(f"/api/tool/activities/{act_id}/audit", headers=hdr_safety).json()
    alerts = [c for c in aud2["checkins"] if c["type"] == "rejected_pickup_alert"]
    assert len(alerts) == 1 and alerts[0]["result"] == "rejected"

    # 9. 指定接送人张三到场签字放行 -> 活动成功结场
    good_pickup = client.post(
        f"/api/tool/activities/{act_id}/release-gate", headers=hdr_safety,
        json={"learner_user_id": learner_a, "pickup_person_name": "张三", "pickup_person_phone": "13800001111", "signature_text": "张三手签领回"},
    )
    assert good_pickup.status_code == 200, good_pickup.text
    assert good_pickup.json()["status"] == "released"

    comp_ok = client.post(f"/api/tool/activities/{act_id}/complete", headers=hdr_safety)
    assert comp_ok.status_code == 200, comp_ok.text
    assert comp_ok.json()["status"] == "completed"

    # 10. K1 同批高频聚集预警：同一使用者一周内报名第 4 场触发 highFrequencyWarning=True
    hf_flags = []
    for k in range(2, 5):
        a_extra = client.post(
            "/api/tool/activities", headers=hdr_intro,
            json={"title": f"自习场次{k}", "activity_kind": "self_study", "location": "体验室1", "start_at": start_iso, "end_at": end_iso, "capacity": 5},
        ).json()["activityId"]
        r_extra = client.post(
            f"/api/tool/activities/{a_extra}/register", headers=hdr_a,
            json={"learner_user_id": learner_a, "designated_pickup_name": "张三", "designated_pickup_phone": "13800001111", "guardian_signature": "买方A手签", "health_declaration": "健康良好"},
        )
        assert r_extra.status_code == 200, r_extra.text
        hf_flags.append(r_extra.json()["highFrequencyWarning"])
    assert hf_flags == [False, False, True]

    # 11. 反证：全库绝无 SchoolClass 创建
    db = impl.SessionLocal()
    try:
        tenant = db.scalar(select(impl.School).where(impl.School.code == TOOL_TENANT_CODE))
        assert tenant is not None and tenant.individual is False
        assert int(db.scalar(select(func.count()).select_from(impl.SchoolClass).where(impl.SchoolClass.school_id == tenant.id)) or 0) == 0
    finally:
        db.close()
'''
    env = os.environ.copy()
    env.update(
        {
            "DATABASE_URL": f"sqlite:///{db_path}",
            "JWT_SECRET": "m4-m7-jwt-secret-0123456789abcdef0123456789abcdef",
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
