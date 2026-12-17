"""End-to-end tests for /v1/store, native schemaVersion:1 pack install & strict validator gates."""

from __future__ import annotations
import pytest

import base64
import importlib.util
import json
import sys
import uuid
from pathlib import Path

from fastapi.testclient import TestClient

from changying.services.courseware_pack_installer import install_pack_for_school, list_disk_packs
from changying.services.marketplace_billing import register_marketplace_tables


@pytest.mark.skip(reason="# H1-isolation: legacy teaching route gated by entry_policy")
def test_installed_chinese_and_english_audio_survives_route_readback(tmp_path):
    helper_path = Path(__file__).with_name("test_homework_solve.py")
    helper_spec = importlib.util.spec_from_file_location("courseware_audio_test_helpers", helper_path)
    helpers = importlib.util.module_from_spec(helper_spec)
    sys.modules[helper_spec.name] = helpers
    helper_spec.loader.exec_module(helpers)

    pack_root = tmp_path / "audio_packs"
    helpers.run_isolated(tmp_path, r'''
import json
import uuid
from pathlib import Path

from fastapi.testclient import TestClient

import app_v924 as impl
from app import app
from changying.services.marketplace_billing import register_marketplace_tables

root = Path(r"PACK_ROOT")
root.mkdir(parents=True, exist_ok=True)
audio_url = "data:audio/mpeg;base64,SUQz"
for code, subject in (("audio-en", "英语"), ("audio-zh", "语文")):
    pack = root / code
    (pack / "lessons").mkdir(parents=True)
    lesson = {
        "schemaVersion": 1,
        "subject": subject,
        "items": [{
            "lessonNo": 1 if subject == "英语" else 2,
            "title": subject + "音频回读测试",
            "coreTarget": "核对安装后音频保留",
            "teacherPlan": "听读与练习",
            "readingPlan": "音频回读测试页",
            "courseType": "reading" if subject == "语文" else None,
            "ppt": [],
            "examples": [],
            "questions": [],
            "writtenQuestions": [],
        }],
        "courseware": {"pages": [{
            "stageNo": 2 if subject == "语文" else 1,
            "page": None,
            "expectedPageText": "音频回读测试页",
            "kind": "slide",
            "params": {
                "title": subject + "听力",
                "slides": [{"heading": "试听", "audioUrl": audio_url}],
            },
        }]},
    }
    (pack / "lessons" / "lesson_01.json").write_text(
        json.dumps(lesson, ensure_ascii=False), encoding="utf-8"
    )
    (pack / "manifest.json").write_text(json.dumps({
        "packCode": code,
        "title": subject + "音频回读测试包",
        "subject": subject,
        "grade": 5,
        "semester": "2026秋",
        "freeDemo": True,
        "lessons": ["lessons/lesson_01.json"],
    }, ensure_ascii=False), encoding="utf-8")

impl.Base.metadata.create_all(bind=impl.engine)
impl.ensure_school_individual_column()
marketplace = register_marketplace_tables(impl)
marketplace["entitlements"].create(bind=impl.engine, checkfirst=True)
with TestClient(app) as client:
    try:
        for code in ("audio-en", "audio-zh"):
            with impl.SessionLocal() as db:
                tag = uuid.uuid4().hex[:8]
                school = impl.School(name="课件音频回读测试" + tag, code="audio-" + tag)
                db.add(school)
                db.flush()
                teacher = impl.User(
                    school_id=school.id, role="teacher", name="测试老师",
                    username="audio-" + tag, password_hash="x", active=True,
                )
                db.add(teacher)
                db.commit()
                db.refresh(teacher)
                db.expunge(teacher)
            app.dependency_overrides[impl.current_user] = lambda: teacher
            installed = client.post(f"/teacher/store/packs/{code}/install", json={})
            assert installed.status_code == 200, installed.text
            assert installed.json()["installedCount"] == 1, installed.text
            lesson_id = installed.json()["lessons"][0]["lessonId"]
            assert lesson_id > 0, installed.text
            readback = client.get(f"/teacher/weekend/lessons/{lesson_id}/courseware")
            assert readback.status_code == 200, readback.text
            items = readback.json()["items"]
            assert len(items) == 1
            assert items[0]["params"]["slides"][0]["audioUrl"] == audio_url
            plan = client.get("/v1/weekend-plan")
            assert plan.status_code == 200
            assert "media-src 'self' data: blob:;" in plan.headers.get("content-security-policy", "")
    finally:
        app.dependency_overrides.pop(impl.current_user, None)
print("OK")
'''.replace("PACK_ROOT", str(pack_root).replace("\\", "\\\\")),
                         extra_env={"COURSEWARE_PACKS_DIR": str(pack_root)})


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
    assert "按次时长包" in r_store.text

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
