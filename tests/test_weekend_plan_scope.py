import pytest
import json, uuid
from fastapi.testclient import TestClient
from sqlalchemy import select
from changying.services.marketplace_billing import register_marketplace_tables
from changying.services.courseware_pack_installer import install_pack_for_school


def test_native_pack_and_schedule_keep_same_plan(monkeypatch, tmp_path):
    from app import app
    import app_v924 as impl

    pack = tmp_path / "five-up"
    pack.mkdir()
    manifest = {"freeDemo": True, "grade": 5, "semester": "2026秋", "lessons": [{
        "schemaVersion": 1, "subject": "数学",
        "items": [{"lessonNo": 18, "title": "独立五年级数学样本"}],
    }]}
    (pack / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setenv("COURSEWARE_PACKS_DIR", str(tmp_path))
    tag = uuid.uuid4().hex[:8]
    with TestClient(app), impl.SessionLocal() as db:
        school = impl.School(name="测试工作室", code="five-" + tag)
        db.add(school)
        db.flush()
        user = impl.User(school_id=school.id, role="teacher", name="老师",
                         username="five_" + tag, password_hash="x", active=True)
        p5 = impl.TeachingProgram(school_id=school.id, grade=5, academic_year=2026, term="秋季")
        p6 = impl.TeachingProgram(school_id=school.id, grade=6, academic_year=2026, term="秋季")
        db.add_all([user, p5]); db.flush()
        db.add(p6); db.commit()
        out = install_pack_for_school(impl, db, register_marketplace_tables(impl), user, "five-up")
        assert out["installedCount"] == 1
        lesson = db.scalar(select(impl.TeachingLesson).where(impl.TeachingLesson.title == "独立五年级数学样本"))
        assert lesson.program_id == p5.id
        assert lesson.program_id != p6.id


@pytest.mark.skip(reason="# H1-isolation: legacy teaching route gated by entry_policy")
def test_selected_install_preview_and_class_grade(monkeypatch, tmp_path):
    from app import app
    import app_v924 as impl

    code = "five-up-select"
    pack = tmp_path / code
    pack.mkdir()
    manifest = {"freeDemo": False, "grade": 5, "semester": "2026秋", "lessons": [
        {"schemaVersion": 1, "subject": subject, "items": [{"lessonNo": 18, "title": subject + "目标课"}]}
        for subject in ("数学", "英语")
    ]}
    (pack / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setenv("COURSEWARE_PACKS_DIR", str(tmp_path))
    tag = uuid.uuid4().hex[:8]
    with TestClient(app) as client, impl.SessionLocal() as db:
        school = impl.School(name="隔离测试机构", code="scope-" + tag)
        db.add(school); db.flush()
        def user(role):
            return impl.User(school_id=school.id, role=role, name=role,
                             username=role + tag, password_hash="x", active=True)
        t, pupil = user("teacher"), user("student")
        db.add_all([t, pupil]); db.flush()
        p5, p6, old = [impl.TeachingProgram(school_id=school.id, grade=grade, academic_year=year, term="秋季")
                       for grade, year in [(5, 2026), (6, 2026), (5, 2025)]]
        c5, c6 = [impl.SchoolClass(school_id=school.id, name=f"{g}年级", grade=g, teacher_id=t.id) for g in (5, 6)]
        db.add_all([p5, p6, old, c5, c6]); db.flush()
        db.add_all([impl.ClassStudent(class_id=c.id, student_id=pupil.id) for c in (c5, c6)])
        ids = p5.id, p6.id, old.id, c5.id, c6.id
        db.commit()
        db.refresh(t); db.expunge(t)
        # Only authentication is injected; the registered routes and database are real.
        app.dependency_overrides[impl.current_user] = lambda: t
        try:
            a, b, old_id, good_class, wrong_class = ids
            url = f"/teacher/store/packs/{code}/install"
            assert client.get(url + "-options").status_code == 403
            ent = register_marketplace_tables(impl)["entitlements"]
            db.execute(ent.insert().values(school_id=t.school_id, pack_code=code))
            db.commit()
            opts = client.get(url + "-options")
            assert opts.status_code == 200, opts.text
            assert [p["id"] for p in opts.json()["programs"]] == [a]
            path = "/teacher/weekend/schedule?subject=英语&programId="
            preview = {"programId": a, "lessonKeys": ["英语:18"], "dryRun": True}
            for invalid in (b, old_id):
                mismatch = client.post(url, json=dict(preview, programId=invalid))
                assert mismatch.status_code == 409, mismatch.text
            r = client.post(url, json=preview)
            assert r.status_code == 200, r.text
            assert [l["action"] for l in r.json()["lessons"]] == ["ready"]
            assert not any(l["lessonId"] for l in client.get(path + str(a)).json()["items"])
            no_receipt = client.post(url, json=dict(preview, dryRun=False))
            assert no_receipt.status_code == 409, no_receipt.text
            r = client.post(url, json=dict(preview, dryRun=False, receipt=r.json()["receipt"]))
            assert r.status_code == 200 and r.json()["installedCount"] == 1, r.text
            results = [l for l in client.get(path + str(a)).json()["items"] if l["lessonId"]]
            assert [(l["lessonNo"], l["workflowLabel"]) for l in results] == [(18, "英语六环节")]
            assert not any(l["lessonId"] for l in client.get(path + str(b)).json()["items"])
            assert not any(l["lessonId"] for l in client.get("/teacher/weekend/schedule?subject=数学&programId=" + str(a)).json()["items"])
            lid = results[0]["lessonId"]
            assert db.get(impl.TeachingLesson, lid).published is False
            stale_receipt = client.post(url, json=dict(preview, dryRun=False, receipt=r.json().get("receipt", "old")))
            assert stale_receipt.status_code == 409
            create = "/teacher/weekend/sessions"
            rejected = client.post(create, json={"lessonId": lid, "classId": wrong_class})
            assert rejected.status_code == 409, rejected.text
            accepted = client.post(create, json={"lessonId": lid, "classId": good_class})
            assert accepted.status_code == 200, accepted.text
            session = create + "/" + str(accepted.json()["id"])
            rejected = client.put(session + "/class", json={"classId": wrong_class})
            assert rejected.status_code == 409, rejected.text
            # Start must recheck a class edited after the teacher planned the session.
            cls = db.get(impl.SchoolClass, good_class); cls.grade = 6; db.commit()
            r = client.post(session + "/start")
            assert r.status_code == 409, r.text
            cls.grade = 5; db.commit()
            r = client.post(session + "/start")
            assert r.status_code == 200, r.text

            # Exact scope persists from the prep-page batch preview through both
            # the batch write and a manual edit of the resulting lesson ID.
            def doc(name, content):
                return [("files", (name, content.encode("utf-8"), "text/plain"))]

            root = "/teacher/weekend/lessons/import"
            content = "# Scoped lesson\n\n## 教学流程\n核对目标计划后保存教案。"
            query = "?programId=" + str(a)
            r = client.post(root + "/preview" + query, data={"subject": "数学"},
                            files=doc("lesson-17.txt", content))
            assert r.status_code == 200 and r.json()["ready"] == 1, r.text
            r = client.post(root + "/batch" + query, data={"subject": "数学"},
                            files=doc("lesson-17.txt", content))
            assert r.status_code == 200 and r.json()["imported"] == 1, r.text
            prep_id = r.json()["items"][0]["lessonId"]
            assert db.get(impl.TeachingLesson, prep_id).program_id == a
            r = client.put("/teacher/weekend/lessons/" + str(prep_id) + query,
                           json={"title": "只改所选五年级课", "coreTarget": "核对计划",
                                 "teacherPlan": "讲解", "examples": [], "ppt": [], "closureTraining": ""})
            assert r.status_code == 200, r.text
            math = "/teacher/weekend/schedule?subject=数学&programId="
            assert any(l["title"] == "只改所选五年级课" for l in client.get(math + str(a)).json()["items"])
            assert not any(l["lessonId"] for l in client.get(math + str(b)).json()["items"])
            zh = "/teacher/weekend/schedule/语文/17/course-type"
            r = client.put(zh + query, json={"courseType": "reading", "expectedRevision": 0})
            assert r.status_code == 200, r.text
            chinese = "/teacher/weekend/schedule?subject=语文&programId="
            assert client.get(chinese + str(a)).json()["items"][16]["courseType"] == "reading"
            assert client.get(chinese + str(b)).json()["items"][16]["courseType"] is None

            history = db.get(impl.TeachingProgram, old_id)
            history.active = False; db.commit()
            r = client.post(root + "/structured?programId=" + str(old_id), json={
                "schemaVersion": 1, "subject": "数学", "items": [{"lessonNo": 17, "title": "不允许写入历史"}],
            })
            assert r.status_code == 409, r.text
        finally:
            app.dependency_overrides.pop(impl.current_user, None)
