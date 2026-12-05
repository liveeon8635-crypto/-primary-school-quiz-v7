import ast
import re
from pathlib import Path


SOURCE_PATH = Path(__file__).resolve().parents[1] / "app_v924.py"


def _source():
    return SOURCE_PATH.read_text(encoding="utf-8")


def _action_names():
    tree = ast.parse(_source())
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "AUDIT_ACTION_NAMES":
                    return ast.literal_eval(node.value)
    raise AssertionError("AUDIT_ACTION_NAMES not found")


def test_every_current_teacher_audit_action_has_a_chinese_label():
    source = _source()
    actions = set(re.findall(r'audit\(db,u,"([^"]+)"', source))
    names = _action_names()

    missing = sorted(actions - set(names))
    assert missing == [], f"这些审计动作缺少中文名称: {missing}"

    for action in sorted(actions):
        label = names[action]
        assert label
        assert label != action
        assert re.search(r"[\u4e00-\u9fff]", label), (action, label)


def test_teacher_audit_endpoint_uses_the_single_shared_dictionary():
    source = _source()
    start = source.index('def teacher_audit_logs(')
    end = source.index('@app.post("/teacher/papers")', start)
    block = source[start:end]

    assert "names=AUDIT_ACTION_NAMES" in block
    assert '"actionName":names.get(x.action,x.action)' in block


def test_readable_summary_prefers_chinese_label_over_raw_technical_detail():
    source = _source()
    start = source.index("def audit_readable(db,row):")
    end = source.index("# ---------------- V7.4 customized teaching module", start)
    block = source[start:end]

    assert "names=AUDIT_ACTION_NAMES" in block
    assert "return names.get(action) or detail or action" in block
    assert "return detail or names.get(action,action)" not in block


def test_newer_actions_that_previously_fell_back_to_english_are_localized():
    names = _action_names()
    expected = {
        "ai.grade.assist": "生成 AI 批改建议",
        "ai.reinforcement.generate": "生成个性化巩固",
        "followup.status": "更新跟进状态",
        "class.todo.status": "更新班级待办状态",
        "points.group.members": "更新积分小组成员",
        "teaching.resource.upload": "上传教学资源",
        "wrong_question.status": "更新错题状态",
    }
    for action, label in expected.items():
        assert names[action] == label


def test_teacher_audit_route_localizes_grade_and_wrong_question_exports(monkeypatch):
    from datetime import datetime
    from types import SimpleNamespace

    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    from sqlalchemy.pool import StaticPool

    from changying.production import app
    import app_v924 as legacy

    school_id, teacher_id = 1, 2
    expected = {
        "student.grade.update": ("更新学生年级", "3:测试学生:4->5"),
        "wrong_question.export_docx": ("导出错题本（Word）", "student=3:count=2"),
        "wrong_question.export_xlsx": ("导出错题本（Excel）", "student=3:count=2"),
    }
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    try:
        legacy.AuditLog.__table__.create(engine)
        with Session(engine) as db:
            db.add_all(
                legacy.AuditLog(
                    school_id=school_id,
                    user_id=teacher_id,
                    action=action,
                    detail=detail,
                    created_at=datetime(2026, 1, 1),
                )
                for action, (_, detail) in expected.items()
            )
            db.commit()

        def get_test_db():
            with Session(engine) as db:
                yield db

        teacher = SimpleNamespace(id=teacher_id, school_id=school_id, role="teacher")
        monkeypatch.setitem(app.dependency_overrides, legacy.current_user, lambda: teacher)
        monkeypatch.setitem(app.dependency_overrides, legacy.get_db, get_test_db)

        client = TestClient(app)
        try:
            response = client.get("/teacher/audit-logs")
        finally:
            client.close()
        assert response.status_code == 200
        rows = {entry["action"]: entry for entry in response.json()}
        assert rows.keys() == expected.keys()
        for action, (label, detail) in expected.items():
            assert rows[action]["actionName"] == label
            assert rows[action]["summary"] == label
            assert rows[action]["detail"] == detail
    finally:
        engine.dispose()
