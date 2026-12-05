"""End-to-end tests for /v1/store, native schemaVersion:1 pack install & strict validator gates."""

from __future__ import annotations

import base64
import json
import uuid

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
    assert "预检装课" in r_store.text

    r_js = client.get("/v1/store-client.js")
    assert r_js.status_code == 200
    assert "/teacher/store/packs/" in r_js.text
    assert "/install-options" in r_js.text
    assert "dryRun: true" in r_js.text
    assert "payload.receipt = check.receipt" in r_js.text

    r_cat = client.get("/public/storefront/catalog")
    assert r_cat.status_code == 200
    packs = r_cat.json()["packs"]
    demo = [p for p in packs if p["packCode"] == "starter-demo-pack"]
    assert len(demo) == 1 and demo[0]["readyLessonsOnDisk"] == 3


def test_validator_hard_gates_reject_webp_oversize_leak_and_bad_steps():
    import scripts.validate_courseware_pack as validator

    # 1. WebP data URL rejected (Safari 12 gate)
    bad_webp = {
        "schemaVersion": 1,
        "subject": "语文",
        "items": [{"lessonNo": 1, "title": "测试课", "img": "data:image/webp;base64,UklGRh4AAABXRUJQ"}],
    }
    errs, _ = validator.validate_native_envelope(bad_webp, "bad_webp.json")
    assert any("image/webp" in e for e in errs)

    # 2. Oversize PNG (>250KB) rejected
    big_b64 = base64.b64encode(b"x" * (260 * 1024)).decode("ascii")
    bad_size = {
        "schemaVersion": 1,
        "subject": "数学",
        "items": [{"lessonNo": 2, "title": "大图课", "img": f"data:image/png;base64,{big_b64}"}],
    }
    errs2, _ = validator.validate_native_envelope(bad_size, "bad_size.json")
    assert any("250KB" in e for e in errs2)

    # 3. Answer leakage in problem & 1-step steps rejected
    bad_leak = {
        "schemaVersion": 1,
        "subject": "数学",
        "items": [
            {
                "lessonNo": 3,
                "title": "透答案课",
                "problem": "1+1=?【答案】2",
                "steps": ["直接得出2"],
            }
        ],
    }
    errs3, _ = validator.validate_native_envelope(bad_leak, "bad_leak.json")
    assert any("leaks answer" in e for e in errs3)
    assert any("2-5 items" in e for e in errs3)


def test_one_click_install_demo_and_native_schema_v1_pack(monkeypatch, tmp_path):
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

        # 1. Demo lightweight pack install / skip / overwrite
        r1 = install_pack_for_school(impl, db, tables, teacher, "starter-demo-pack", on_conflict="skip")
        assert r1["ok"] is True and r1["installedCount"] == 3 and r1["skippedCount"] == 0
        r2 = install_pack_for_school(impl, db, tables, teacher, "starter-demo-pack", on_conflict="skip")
        assert r2["installedCount"] == 0 and r2["skippedCount"] == 3
        r3 = install_pack_for_school(impl, db, tables, teacher, "starter-demo-pack", on_conflict="overwrite")
        assert r3["overwrittenCount"] == 3

        # 2. Native schemaVersion: 1 pack loaded from custom COURSEWARE_PACKS_DIR
        custom_root = tmp_path / "custom_packs"
        pack_dir = custom_root / "native-v1-sample"
        pack_dir.mkdir(parents=True)
        native_lesson = {
            "schemaVersion": 1,
            "subject": "数学",
            "items": [
                {
                    "lessonNo": 15,
                    "unit": "多边形面积",
                    "title": "第 15 课 · 组合图形面积（原生整包）",
                    "coreTarget": "掌握分割法与添补法求组合图形面积",
                    "teacherPlan": "一、情景引入\n二、分割法探究\n三、添补法对比",
                    "ppt": ["情景导入", "分割法", "添补法", "分层练习", "总结"],
                }
            ],
        }
        (pack_dir / "lesson_15.json").write_text(json.dumps(native_lesson, ensure_ascii=False), encoding="utf-8")
        (pack_dir / "manifest.json").write_text(
            json.dumps(
                {
                    "packCode": "native-v1-sample",
                    "title": "原生 schemaVersion 1 测试包",
                    "subject": "数学",
                    "freeDemo": True,
                    "lessons": ["lesson_15.json"],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        monkeypatch.setenv("COURSEWARE_PACKS_DIR", str(custom_root))
        rn = install_pack_for_school(impl, db, tables, teacher, "native-v1-sample", on_conflict="skip")
        assert rn["ok"] is True
        assert rn["installedCount"] == 1
        assert rn["lessons"][0]["nativeSchema"] == 1
        assert rn["lessons"][0]["lessonNo"] == 15

        # 3. English templates registered & multi-grade TeachingProgram isolation
        from changying.services import weekend_courseware as cw_svc

        assert "英语" in cw_svc.TEMPLATES
        assert "slide" in cw_svc.TEMPLATES["英语"]
        assert "steps" in cw_svc.TEMPLATES["英语"]

        for grade_no, code in ((3, "g3-fall-en"), (4, "g4-fall-en")):
            pdir = custom_root / code
            (pdir / "assets").mkdir(parents=True)
            (pdir / "assets" / "scene1.jpg").write_bytes(b"\xff\xd8\xff" + b"0" * 1024)
            (pdir / "lesson_01.json").write_text(
                json.dumps(
                    {
                        "subject": "英语",
                        "lessonNo": 1,
                        "title": f"{grade_no}年级英语第1课",
                        "coreTarget": "掌握核心句型",
                        "coursewarePages": [
                            {
                                "stageNo": 1,
                                "page": 0,
                                "kind": "steps",
                                "title": "句型拆解",
                                "problem": "How are you?",
                                "steps": ["听音跟读", "同伴对话"],
                                "answer": "I'm fine, thank you.",
                            }
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (pdir / "manifest.json").write_text(
                json.dumps(
                    {
                        "packCode": code,
                        "title": f"{grade_no}上英语包",
                        "subject": "英语",
                        "grade": grade_no,
                        "semester": "2026秋",
                        "freeDemo": True,
                        "lessons": ["lesson_01.json"],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
        import scripts.validate_courseware_pack as validator

        assert validator.validate_pack("g3-fall-en") == []
        (custom_root / "g3-fall-en" / "assets" / "bad.webp").write_bytes(b"RIFF")
        assert any("bad.webp" in e for e in validator.validate_pack("g3-fall-en"))
        (custom_root / "g3-fall-en" / "assets" / "bad.webp").unlink()

        r_g3 = install_pack_for_school(impl, db, tables, teacher, "g3-fall-en", on_conflict="skip")
        r_g4 = install_pack_for_school(impl, db, tables, teacher, "g4-fall-en", on_conflict="skip")
        assert r_g3["installedCount"] == 1 and r_g4["installedCount"] == 1
        assert r_g3["lessons"][0]["lessonId"] != r_g4["lessons"][0]["lessonId"]
    finally:
        db.close()
