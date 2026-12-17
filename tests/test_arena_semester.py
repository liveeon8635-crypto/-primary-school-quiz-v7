"""上册 / 下册学期切分测试：纯函数 + 三科 HTTP 端到端（星图与专项）."""
from __future__ import annotations
import pytest

import importlib.util
from datetime import date
from pathlib import Path
import sys

from changying.services import arena_semester as asem
from changying.services import chinese_builtin_map as cbm
from changying.services import english_builtin_map as ebm
from changying.services import math_builtin_map as mbm

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("semester_helpers", ROOT / "tests" / "test_homework_solve.py")
helpers = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = helpers
spec.loader.exec_module(helpers)


def test_normalize_and_suggest():
    assert asem.normalize_semester("上学期") == "上册"
    assert asem.normalize_semester("2") == "下册"
    assert asem.normalize_semester("all") == "" and asem.normalize_semester(None) == ""
    assert asem.normalize_semester("乱写") == ""
    assert asem.suggest_semester(date(2026, 10, 1)) == "上册"
    assert asem.suggest_semester(date(2026, 1, 10)) == "上册"
    assert asem.suggest_semester(date(2026, 3, 1)) == "下册"
    assert asem.suggest_semester(date(2026, 7, 1)) == "下册"


def test_every_map_splits_into_two_halves():
    for g in range(1, 7):
        for nodes in (
            mbm.get_builtin_math_map(g)["nodes"],
            cbm.get_map_blueprint(g)["nodes"],
        ):
            ann = asem.annotate_nodes(nodes)
            up = asem.filter_by_semester(ann, "上册")
            down = asem.filter_by_semester(ann, "下册")
            assert up and down and len(up) + len(down) == len(ann)
            assert {n["key"] for n in up}.isdisjoint({n["key"] for n in down})
    for g in (3, 4, 5, 6):
        ann = asem.annotate_nodes(ebm.get_map_blueprint(g)["nodes"])
        assert asem.filter_by_semester(ann, "上册") and asem.filter_by_semester(ann, "下册")


def test_annotate_sequence_odd_count():
    out = asem.annotate_sequence([{"slug": str(i)} for i in range(5)])
    assert [o["semester"] for o in out] == ["上册", "上册", "上册", "下册", "下册"]


FLOW = r'''
with TestClient(app) as client:
    th, sh, sid, school_id = setup(client)
    with legacy.SessionLocal() as db:
        db.get(legacy.User, sid).grade = 5
        db.commit()

    for subj, path_map, path_sp in (
        ("math", "/student/math-star-map", "/student/math-sprints"),
        ("chinese", "/student/chinese-star-map", "/student/chinese-sprints"),
        ("english", "/student/english-star-map", "/student/english-sprints"),
    ):
        g = 4
        full = client.get(f"{path_map}?grade={g}", headers=sh).json()
        up = client.get(f"{path_map}?grade={g}&semester=上册", headers=sh).json()
        down = client.get(f"{path_map}?grade={g}&semester=下册", headers=sh).json()
        assert full["semester"] == "" and up["semester"] == "上册" and down["semester"] == "下册"
        assert len(up["nodes"]) + len(down["nodes"]) == len(full["nodes"]) > 0
        assert all(n["semester"] == "上册" for n in up["nodes"])
        assert all(n["semester"] == "下册" for n in down["nodes"])
        assert up["summary"]["totalNodes"] == len(up["nodes"])
        assert [p["label"] for p in up["availableSemesters"]] == ["全学年", "上册", "下册"]
        assert up["availableSemesters"][1]["active"] is True
        assert up["suggestedSemester"] in ("上册", "下册")
        # 单元 / 知识域也被切分且与节点一致
        groups = up.get("units") or up.get("domains")
        assert groups and all(x["semester"] == "上册" for x in groups)

        sfull = client.get(f"{path_sp}?grade={g}", headers=sh).json()
        sup = client.get(f"{path_sp}?grade={g}&semester=上册", headers=sh).json()
        sdown = client.get(f"{path_sp}?grade={g}&semester=下册", headers=sh).json()
        key = "items" if "items" in sfull else "sprints"
        assert len(sup[key]) + len(sdown[key]) == len(sfull[key]) > 1
        assert all(i["semester"] == "上册" for i in sup[key])
        assert sup["availableSemesters"][0]["count"] == len(sfull[key])

    # 非法学期值回退到全学年，不报错
    bad = client.get("/student/math-star-map?grade=4&semester=xxx", headers=sh)
    assert bad.status_code == 200 and bad.json()["semester"] == ""
    print("OK")
'''


SCOPE_FLOW = r'''
with TestClient(app) as client:
    th, sh, sid, school_id = setup(client)
    with legacy.SessionLocal() as db:
        teacher = db.scalar(select(legacy.User).where(legacy.User.username == "teacher1"))
        db.add(legacy.User(school_id=school_id, username="outsider_x", password_hash="x", name="越权学生X",
                           role="student", grade=4, active=True))
        db.commit()
        own_ids = set(db.scalars(
            select(legacy.ClassStudent.student_id)
            .join(legacy.SchoolClass, legacy.SchoolClass.id == legacy.ClassStudent.class_id)
            .where(legacy.SchoolClass.school_id == school_id, legacy.SchoolClass.teacher_id == teacher.id)
        ).all())
    for subj in ("math", "english", "chinese"):
        items = client.get(f"/teacher/{subj}-arena/overview", headers=th).json()["items"]
        blob = json.dumps(items, ensure_ascii=False)
        assert "越权学生X" not in blob, subj
        assert len(items) == len(own_ids), (subj, len(items), len(own_ids))
    print("OK")
'''


@pytest.mark.skip(reason="# H1-isolation: legacy teaching route gated by entry_policy")
def test_semester_split_http_end_to_end(tmp_path: Path):
    helpers.run_isolated(tmp_path, helpers.COMMON + FLOW, {})


def test_teacher_overview_limited_to_own_classes(tmp_path: Path):
    helpers.run_isolated(tmp_path, helpers.COMMON + SCOPE_FLOW, {})
