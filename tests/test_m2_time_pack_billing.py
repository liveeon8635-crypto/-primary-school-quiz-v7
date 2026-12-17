"""M2: 时长包购买、单次核销、余额结转、按剩余退费、对账导出与商城替换验收。"""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from changying.services.tool_accounts import TOOL_TENANT_CODE
from changying.services.tool_billing import MAX_SINGLE_PACK_CENTS, MAX_SINGLE_PACK_UNITS


def _setup_buyer_and_learner(client: TestClient, username: str, learner_username: str):
    reg = client.post(
        "/api/tool/buyers/register",
        json={
            "username": username,
            "password": "BuyerPass123",
            "name": f"购买方-{username}",
            "agreed_terms": True,
            "agreed_children_privacy": True,
        },
    )
    assert reg.status_code == 200, reg.text
    token = reg.json()["token"]
    hdr = {"Authorization": f"Bearer {token}"}

    lr = client.post(
        "/api/tool/buyers/learners",
        headers=hdr,
        json={
            "nickname": "自定使用者",
            "grade": 5,
            "username": learner_username,
            "password": "LearnerPass123",
        },
    )
    assert lr.status_code == 200, lr.text
    learner_id = lr.json()["learner"]["learnerUserId"]

    ltok = client.post("/login", json={"username": learner_username, "password": "LearnerPass123"}).json()["token"]
    return reg.json()["buyer"], hdr, learner_id, {"Authorization": f"Bearer {ltok}"}


def test_m2_catalog_replaces_semester_packs_with_time_packs(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'm2_catalog.sqlite3'}")
    from app import app

    with TestClient(app) as client:
        cat = client.get("/api/tool/billing/catalog")
        assert cat.status_code == 200, cat.text
        c_data = cat.json()
        assert c_data["settlementMode"] == "per_use"
        assert c_data["refundRuleVersion"] == "v1.0"
        assert len(c_data["timePacks"]) == 3
        for tp in c_data["timePacks"]:
            assert tp["units"] <= MAX_SINGLE_PACK_UNITS
            assert tp["priceCents"] <= MAX_SINGLE_PACK_CENTS

        sf = client.get("/public/storefront/catalog")
        assert sf.status_code == 200, sf.text
        sf_data = sf.json()
        assert len(sf_data["timePacks"]) == 3
        assert all(p["packCode"] in {"tp-1", "tp-5", "tp-10"} for p in sf_data["timePacks"])

        welcome = client.get("/welcome")
        assert welcome.status_code == 200
        assert "¥299–¥499" not in welcome.text
        assert "按次时长包" in welcome.text


def test_m2_purchase_consume_carryover_refund_reconcile_and_export(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'm2_flow.sqlite3'}")
    import app_v924 as impl
    from app import app

    with TestClient(app) as client:
        buyer_a, hdr_a, learner_a_id, hdr_learner_a = _setup_buyer_and_learner(client, "m2_buyer_a", "m2_learner_a")
        _, hdr_b, _, _ = _setup_buyer_and_learner(client, "m2_buyer_b", "m2_learner_b")

        # 无余额时消费返回 402
        no_bal = client.post(
            "/api/tool/billing/sessions/consume",
            headers=hdr_learner_a,
            json={"units": 1, "session_kind": "self_study"},
        )
        assert no_bal.status_code == 402, no_bal.text

        # 购买 5 次轻量时长包 (6900 分)
        pur = client.post(
            "/api/tool/billing/packs/purchase",
            headers=hdr_a,
            json={"pack_code": "tp-5", "payment_ref": "PAY-M2-001"},
        )
        assert pur.status_code == 200, pur.text
        pack1 = pur.json()["timePack"]
        assert pack1["totalUnits"] == 5
        assert pack1["remainingUnits"] == 5
        assert pack1["refundableCents"] == 6900
        assert pack1["refundRuleVersion"] == "v1.0"

        # 购买方与使用者各核销 1 次（共 2 次），剩余 3 次，可退余额 = 6900 * 3 // 5 = 4140
        c1 = client.post(
            "/api/tool/billing/sessions/consume",
            headers=hdr_a,
            json={"learner_user_id": learner_a_id, "units": 1, "session_kind": "self_study"},
        )
        assert c1.status_code == 200, c1.text
        c2 = client.post(
            "/api/tool/billing/sessions/consume",
            headers=hdr_learner_a,
            json={"units": 1, "session_kind": "self_study"},
        )
        assert c2.status_code == 200, c2.text
        assert c2.json()["timePack"]["remainingUnits"] == 3
        assert c2.json()["timePack"]["refundableCents"] == 4140

        # 跨买方越权隔离：buyer_b 不可核销/结转/退费 buyer_a 的资源
        assert client.post(
            "/api/tool/billing/sessions/consume",
            headers=hdr_b,
            json={"learner_user_id": learner_a_id, "units": 1},
        ).status_code == 403
        assert client.post(
            f"/api/tool/billing/packs/{pack1['id']}/carryover",
            headers=hdr_b,
            json={"extend_days": 30},
        ).status_code == 403
        assert client.post(
            f"/api/tool/billing/packs/{pack1['id']}/refund",
            headers=hdr_b,
            json={"reason": "越权测试"},
        ).status_code == 403

        # 余额结转
        co = client.post(
            f"/api/tool/billing/packs/{pack1['id']}/carryover",
            headers=hdr_a,
            json={"extend_days": 45},
        )
        assert co.status_code == 200, co.text
        new_pack = co.json()["newPack"]
        assert new_pack["remainingUnits"] == 3
        assert new_pack["refundableCents"] == 4140

        # 结转后再消费 1 次，剩余 2 次，可退余额 = 4140 * 2 // 3 = 2760
        c3 = client.post(
            "/api/tool/billing/sessions/consume",
            headers=hdr_learner_a,
            json={"units": 1, "session_kind": "ai_coach"},
        )
        assert c3.status_code == 200, c3.text
        assert c3.json()["timePack"]["remainingUnits"] == 2
        assert c3.json()["timePack"]["refundableCents"] == 2760

        # 按剩余退款（H6）
        rf = client.post(
            f"/api/tool/billing/packs/{new_pack['id']}/refund",
            headers=hdr_a,
            json={"reason": "不再使用申请退余"},
        )
        assert rf.status_code == 200, rf.text
        rf_data = rf.json()
        assert rf_data["refundedUnits"] == 2
        assert rf_data["refundedCents"] == 2760
        assert rf_data["refundRuleVersion"] == "v1.0"

        # 重复退费拦截
        assert client.post(
            f"/api/tool/billing/packs/{new_pack['id']}/refund",
            headers=hdr_a,
            json={"reason": "重复退费"},
        ).status_code == 400

        # 对账校验（purchased = 6900, consumed = 4140, refunded = 2760, remaining = 0, balanced = True）
        rec = client.get("/api/tool/billing/reconcile", headers=hdr_a)
        assert rec.status_code == 200, rec.text
        rec_data = rec.json()
        assert rec_data["purchasedCents"] == 6900
        assert rec_data["consumedCents"] == 4140
        assert rec_data["refundedCents"] == 2760
        assert rec_data["remainingRefundableCents"] == 0
        assert rec_data["balanced"] is True

        # 留痕导出（JSON + CSV）
        exp_json = client.get("/api/tool/billing/ledger/export?fmt=json", headers=hdr_a)
        assert exp_json.status_code == 200
        assert exp_json.json()["reconcile"]["balanced"] is True
        assert len(exp_json.json()["entries"]) >= 6

        exp_csv = client.get("/api/tool/billing/ledger/export?fmt=csv", headers=hdr_a)
        assert exp_csv.status_code == 200
        assert "refundRuleVersion" in exp_csv.text
        assert "v1.0" in exp_csv.text

        # 反证：全程不建任何 SchoolClass
        db = impl.SessionLocal()
        try:
            tenant = db.scalar(select(impl.School).where(impl.School.code == TOOL_TENANT_CODE))
            assert tenant is not None and tenant.individual is False
            cls_cnt = db.scalar(
                select(func.count()).select_from(impl.SchoolClass).where(impl.SchoolClass.school_id == tenant.id)
            )
            assert int(cls_cnt or 0) == 0
        finally:
            db.close()
