"""M1: 工具账号权限矩阵、行级隔离、旧订阅豁免与反证测试。"""

from __future__ import annotations

from datetime import datetime, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import func, insert, select

from changying.services.tool_accounts import (
    TOOL_TENANT_CODE,
    create_tool_staff,
    register_tool_account_tables,
)


def _register_buyer(client: TestClient, username: str, name: str) -> dict:
    resp = client.post(
        "/api/tool/buyers/register",
        json={
            "username": username,
            "password": "BuyerPass123",
            "name": name,
            "agreed_terms": True,
            "agreed_children_privacy": True,
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_m1_buyer_never_triggers_teacher_or_class_creation(monkeypatch, tmp_path):
    """反证测试：buyer 落入共享 individual=False 租户，不触发 admin->teacher 映射，不自动建班，豁免旧订阅 402。"""
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'm1_counterproof.sqlite3'}")
    import app_v924 as impl
    from app import app

    with TestClient(app) as client:
        reg = _register_buyer(client, "buyer_cp_1", "张家长")
        token = reg["token"]
        headers = {"Authorization": f"Bearer {token}"}
        assert reg["buyer"]["role"] == "buyer"
        assert reg["buyer"]["schoolIndividual"] is False

        # 验证 /api/tool/me 与 /session 均保持 buyer，绝不映射为 teacher
        me = client.get("/api/tool/me", headers=headers)
        assert me.status_code == 200, me.text
        assert me.json()["role"] == "buyer"
        assert me.json()["schoolIndividual"] is False

        sess = client.get("/session", headers=headers)
        assert sess.status_code == 200, sess.text
        assert sess.json()["role"] == "buyer"

        # 即使共享工具租户存在 expired 旧订阅，buyer 在 /api/tool/* 写操作也豁免 402
        db = impl.SessionLocal()
        try:
            tenant = db.scalar(select(impl.School).where(impl.School.code == TOOL_TENANT_CODE))
            assert tenant is not None
            assert tenant.individual is False
            sub = db.scalar(
                select(impl.SchoolSubscription).where(impl.SchoolSubscription.school_id == int(tenant.id))
            )
            if sub is None:
                sub = impl.SchoolSubscription(
                    school_id=int(tenant.id),
                    plan_code="free",
                    status="expired",
                    trial_ends_at=datetime.utcnow() - timedelta(days=1),
                )
                db.add(sub)
            else:
                sub.status = "expired"
                sub.trial_ends_at = datetime.utcnow() - timedelta(days=1)
            db.commit()
        finally:
            db.close()

        # 添加 2 名自定使用者
        for idx, nick in enumerate(("大宝", "二宝"), start=1):
            add_r = client.post(
                "/api/tool/buyers/learners",
                headers=headers,
                json={"nickname": nick, "grade": 3 + idx, "relation_label": "子女"},
            )
            assert add_r.status_code == 200, add_r.text
            assert add_r.json()["learner"]["role"] == "student"

        # 反证1：全库绝不因 buyer 或添加使用者而创建任何 SchoolClass / ClassStudent
        db = impl.SessionLocal()
        try:
            tenant = db.scalar(select(impl.School).where(impl.School.code == TOOL_TENANT_CODE))
            class_cnt = db.scalar(
                select(func.count()).select_from(impl.SchoolClass).where(impl.SchoolClass.school_id == tenant.id)
            )
            assert int(class_cnt or 0) == 0
            ps_cnt = db.scalar(
                select(func.count()).select_from(impl.ParentStudent).where(
                    impl.ParentStudent.parent_id == reg["buyer"]["userId"]
                )
            )
            assert int(ps_cnt or 0) == 2
        finally:
            db.close()

        # 反证2：buyer 访问任何 /teacher/* 接口一律 403（已隔离路由直返 404）
        for path in ("/v2/teacher/evidence-coverage", "/teacher/billing/overview"):
            r_forbidden = client.get(path, headers=headers)
            assert r_forbidden.status_code == 403, (path, r_forbidden.status_code, r_forbidden.text)
        assert client.get("/teacher/weekend/lessons", headers=headers).status_code == 404


def test_m1_tool_role_matrix_and_row_isolation(monkeypatch, tmp_path):
    """M1 角色权限矩阵与按 buyer_user_id 行级隔离验收。"""
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'm1_matrix.sqlite3'}")
    import app_v924 as impl
    from app import app

    tables = register_tool_account_tables(impl)

    with TestClient(app) as client:
        buyer_a = _register_buyer(client, "buyer_a", "买方A")
        buyer_b = _register_buyer(client, "buyer_b", "买方B")
        hdr_a = {"Authorization": f"Bearer {buyer_a['token']}"}
        hdr_b = {"Authorization": f"Bearer {buyer_b['token']}"}

        # 买方A 添加 1 名使用者；买方B 不可见
        add_a = client.post(
            "/api/tool/buyers/learners",
            headers=hdr_a,
            json={"nickname": "A的使用者", "grade": 5, "username": "learner_a1", "password": "Learner123"},
        )
        assert add_a.status_code == 200, add_a.text

        list_a = client.get("/api/tool/buyers/learners", headers=hdr_a)
        list_b = client.get("/api/tool/buyers/learners", headers=hdr_b)
        assert len(list_a.json()["learners"]) == 1
        assert len(list_b.json()["learners"]) == 0

        # 写入买方A 的 tool_time_packs；买方B 不可见
        db = impl.SessionLocal()
        try:
            db.execute(
                insert(tables["time_packs"]).values(
                    school_id=buyer_a["buyer"]["schoolId"],
                    buyer_user_id=buyer_a["buyer"]["userId"],
                    pack_code="tp-10",
                    title="10次使用时长包",
                    total_units=10,
                    remaining_units=10,
                    paid_cents=9900,
                    refundable_cents=9900,
                    refund_rule_version="v1.0",
                    status="active",
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow(),
                )
            )
            db.commit()
        finally:
            db.close()

        ent_a = client.get("/api/tool/buyers/entitlements", headers=hdr_a)
        ent_b = client.get("/api/tool/buyers/entitlements", headers=hdr_b)
        assert len(ent_a.json()["timePacks"]) == 1
        assert ent_a.json()["timePacks"][0]["refundRuleVersion"] == "v1.0"
        assert len(ent_b.json()["timePacks"]) == 0

        # 创建 introducer 与 safety_officer，登录并验证各自硬守卫
        db = impl.SessionLocal()
        try:
            create_tool_staff(
                db, impl, tables,
                username="intro_1", password="StaffPass123", display_name="介绍人小王", staff_role="introducer",
            )
            create_tool_staff(
                db, impl, tables,
                username="safety_1", password="StaffPass123", display_name="安全员小李", staff_role="safety_officer",
            )
        finally:
            db.close()

        tok_intro = client.post("/login", json={"username": "intro_1", "password": "StaffPass123"}).json()["token"]
        tok_safety = client.post("/login", json={"username": "safety_1", "password": "StaffPass123"}).json()["token"]
        tok_learner = client.post("/login", json={"username": "learner_a1", "password": "Learner123"}).json()["token"]

        hdr_intro = {"Authorization": f"Bearer {tok_intro}"}
        hdr_safety = {"Authorization": f"Bearer {tok_safety}"}
        hdr_learner = {"Authorization": f"Bearer {tok_learner}"}

        # 介绍人守卫：仅 introducer 通过
        assert client.get("/api/tool/staff/introducer/ping", headers=hdr_intro).status_code == 200
        for h in (hdr_a, hdr_safety, hdr_learner):
            assert client.get("/api/tool/staff/introducer/ping", headers=h).status_code == 403

        # 离场放行守卫：独占给 safety_officer
        assert client.post("/api/tool/staff/safety/release-gate", headers=hdr_safety).status_code == 200
        for h in (hdr_a, hdr_intro, hdr_learner):
            assert client.post("/api/tool/staff/safety/release-gate", headers=h).status_code == 403

        # 工作人员均不得越权进入购买方与 /teacher/*
        for h in (hdr_intro, hdr_safety):
            assert client.get("/api/tool/buyers/learners", headers=h).status_code == 403
            assert client.get("/v2/teacher/evidence-coverage", headers=h).status_code == 403
