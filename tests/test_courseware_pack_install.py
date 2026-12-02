"""End-to-end tests for /v1/store, starter-demo-pack validation & one-click pack install."""

from __future__ import annotations

from fastapi.testclient import TestClient

from changying.services.courseware_pack_installer import install_pack_for_school, list_disk_packs
from changying.services.marketplace_billing import register_marketplace_tables


def test_disk_pack_validator_and_store_pages(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'store.db'}")
    from app import app
    import scripts.validate_courseware_pack as validator

    assert validator.validate_pack("starter-demo-pack") == []
    disk = list_disk_packs()
    assert "starter-demo-pack" in disk
    assert disk["starter-demo-pack"]["readyLessonsOnDisk"] == 3
    assert disk["starter-demo-pack"]["freeDemo"] is True

    client = TestClient(app)
    r_store = client.get("/v1/store")
    assert r_store.status_code == 200
    assert "/v1/store-client.js" in r_store.text
    assert "一键装课" in r_store.text

    r_js = client.get("/v1/store-client.js")
    assert r_js.status_code == 200
    assert "/teacher/store/packs/" in r_js.text

    r_cat = client.get("/public/storefront/catalog")
    assert r_cat.status_code == 200
    packs = r_cat.json()["packs"]
    demo = [p for p in packs if p["packCode"] == "starter-demo-pack"]
    assert len(demo) == 1 and demo[0]["readyLessonsOnDisk"] == 3


def test_one_click_install_demo_pack_skip_and_overwrite(monkeypatch, tmp_path):
    import uuid
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'install.db'}")
    import app_v924 as impl

    impl.Base.metadata.create_all(bind=impl.engine)
    impl.ensure_school_individual_column()
    tables = register_marketplace_tables(impl)
    db = impl.SessionLocal()
    try:
        tag = uuid.uuid4().hex[:8]
        school = impl.School(name=f"装课测试工作室{tag}", code=f"pack-test-{tag}", individual=True)
        db.add(school)
        db.flush()
        teacher = impl.User(
            school_id=school.id,
            role="teacher",
            name="装课老师",
            username=f"pack_teacher_{tag}",
            password_hash="x",
            active=True,
        )
        db.add(teacher)
        db.commit()

        # First install -> 3 lessons installed with prepared courseware pages
        r1 = install_pack_for_school(impl, db, tables, teacher, "starter-demo-pack", on_conflict="skip")
        assert r1["ok"] is True
        assert r1["installedCount"] == 3
        assert r1["skippedCount"] == 0
        assert sum(x["coursewarePages"] for x in r1["lessons"]) >= 7

        # Second install with skip -> 3 skipped, 0 installed
        r2 = install_pack_for_school(impl, db, tables, teacher, "starter-demo-pack", on_conflict="skip")
        assert r2["installedCount"] == 0
        assert r2["skippedCount"] == 3

        # Third install with overwrite -> 3 overwritten
        r3 = install_pack_for_school(impl, db, tables, teacher, "starter-demo-pack", on_conflict="overwrite")
        assert r3["overwrittenCount"] == 3
    finally:
        db.close()
