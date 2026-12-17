"""Tests for PR-4: marketplace catalog, 16-char cryptographic redeem codes & AI credit wallet."""

from __future__ import annotations

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import select

from changying.services.marketplace_billing import (
    feature_credit_cost,
    generate_redeem_batch,
    generate_redeem_code,
    hash_redeem_code,
    normalize_redeem_code,
    redeem_code_atomic,
    refund_platform_credits,
    register_marketplace_tables,
    reserve_platform_credits,
    verify_redeem_code_format,
)


def test_redeem_code_format_and_hmac_checksum():
    code = generate_redeem_code("ai_credit")
    assert len(code) == 19  # XXXX-XXXX-XXXX-XXXX
    assert code.startswith("AC")
    norm = verify_redeem_code_format(code.lower().replace("-", " "))
    assert len(norm) == 16

    # Flip last checksum char -> rejected before DB lookup
    bad_last = "2" if norm[-1] != "2" else "3"
    with pytest.raises(HTTPException) as exc:
        verify_redeem_code_format(norm[:-1] + bad_last)
    assert exc.value.status_code == 400
    assert "校验位" in exc.value.detail


def test_feature_credit_costs():
    assert feature_credit_cost("connection_test") == 0
    assert feature_credit_cost("homework_help_guide") == 1
    assert feature_credit_cost("weekend_courseware") == 3
    assert feature_credit_cost("homework_parse_vision") == 5
    assert feature_credit_cost("grading_assist", has_images=True) == 5


def test_batch_zero_plaintext_atomic_redeem_and_wallet_refund(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'pr4.db'}")
    import app_v924 as impl
    from app import app

    client = TestClient(app)
    r_cat = client.get("/public/storefront/catalog")
    assert r_cat.status_code == 200
    data = r_cat.json()
    returned_codes = {p["packCode"] for p in data["packs"]}
    for banned in (
        "single-subject-semester",
        "single-grade-all-subjects",
        "studio-all-grades-semester",
        "school-all-grades-annual",
    ):
        assert banned not in returned_codes
    assert len(data["aiCreditTiers"]) == 5
    assert all("bundle_storage_ref" not in p for p in data["packs"])

    tables = register_marketplace_tables(impl)
    db = impl.SessionLocal()
    try:
        batch = generate_redeem_batch(
            db,
            tables,
            code_type="combo_bundle",
            quantity=2,
            pack_code="single-grade-all-subjects",
            credit_points=500,
            entitlement_valid_days=180,
            unit_price_cents=79900,
        )
        assert len(batch["codes"]) == 2
        plain = batch["codes"][0]
        norm = normalize_redeem_code(plain)

        # Verify zero plaintext in DB (only SHA-256 hash + masked string).
        row = db.execute(select(tables["codes"]).where(tables["codes"].c.code_hash == hash_redeem_code(norm))).first()
        assert row is not None
        assert plain not in row.code_masked
        assert "****" in row.code_masked

        # Atomic redeem succeeds once.
        res = redeem_code_atomic(db, tables, raw_code=plain, school_id=901, user_id=77)
        assert res["ok"] is True
        assert res["addedPoints"] == 500
        assert res["unlockedPack"] == "single-grade-all-subjects"
        assert res["balancePoints"] == 500

        # Replay fails with 409 (double-spend prevented).
        with pytest.raises(HTTPException) as dup:
            redeem_code_atomic(db, tables, raw_code=plain, school_id=901, user_id=77)
        assert dup.value.status_code == 409

        # Deduct 5 points for vision call, then refund on error.
        ok, cost, bal = reserve_platform_credits(db, tables, 901, 77, "homework_parse_vision", has_images=True)
        assert ok is True and cost == 5 and bal == 495
        bal_after = refund_platform_credits(db, tables, 901, 77, "homework_parse_vision", cost, reason="模拟超时")
        assert bal_after == 500
    finally:
        db.close()
