import pytest
from types import SimpleNamespace

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from changying.web.v1_training_sandbox import (
    ROLE_FLOW,
    ROLE_MENU_PAGE_IDS,
    SCENARIO_PRESETS,
    STEP_RELATIONSHIPS,
    SandboxSession,
    TrainingSandboxStore,
    apply_training_action,
    install_v1_training_sandbox_routes,
)




def _correct_answers(paper):
    return {
        str(q["id"]): q["correctIndex"] if q.get("answerKind") == "choice" else q.get("correctAnswer", "")
        for q in paper["questions"]
    }

def teacher_session() -> SandboxSession:
    return SandboxSession(
        session_id="training-test",
        owner_user_id=101,
        primary_role="teacher",
        current_role="teacher",
    )


def test_training_routes_are_registered_without_new_schema():
    app = FastAPI()

    def current_user():
        return SimpleNamespace(id=1, role="teacher")

    implementation = SimpleNamespace(app=app, current_user=current_user)
    install_v1_training_sandbox_routes(implementation)
    client = TestClient(app)

    started = client.post("/v1/training-sandbox/start", json={"linked_mode": "choose"})
    assert started.status_code == 200
    payload = started.json()
    assert payload["training"] is True
    assert payload["persistent"] is False

    session_id = payload["sessionID"]
    assert client.get(f"/v1/training-sandbox/{session_id}").status_code == 200
    assert client.post(
        f"/v1/training-sandbox/{session_id}/action",
        json={"action": "visit_step", "payload": {"step": "teacher_dashboard", "status": "done"}},
    ).status_code == 200
    assert client.post(f"/v1/training-sandbox/{session_id}/reset", json={}).status_code == 200


def test_role_flows_cover_each_identity_page_relationship():
    assert len(ROLE_FLOW["teacher"]) >= 16
    assert len(ROLE_FLOW["student"]) >= 8
    assert len(ROLE_FLOW["parent"]) >= 6
    assert len(ROLE_FLOW["admin"]) >= 7

    teacher_ids = {step["id"] for step in ROLE_FLOW["teacher"]}
    for step in (
        "create_class",
        "add_student",
        "paper",
        "assign",
        "student_submission",
        "evidence",
        "targeted",
        "class_review",
        "interactive",
        "points",
        "history",
        "transition",
    ):
        assert step in teacher_ids
        assert step in STEP_RELATIONSHIPS


def test_teacher_can_run_complete_simulated_linked_role_loop():
    s = teacher_session()
    apply_training_action(s, "create_class", {"name": "五年级实验班", "grade": 5})
    apply_training_action(s, "add_student", {"name": "小禾", "username": "xiaohe01"})
    apply_training_action(
        s,
        "create_paper",
        {"subject": "数学", "textbook": "人教版", "knowledge": "小数乘法", "questionCount": 8},
    )
    apply_training_action(s, "review_paper", {})
    apply_training_action(s, "assign", {"due": "本周五"})
    apply_training_action(s, "simulate_student_submission", {"correct": 6})
    apply_training_action(s, "create_targeted_practice", {"questionCount": 6})
    apply_training_action(s, "create_class_review", {})
    apply_training_action(s, "run_interactive_classroom", {"mode": "师生共讲"})
    apply_training_action(s, "review_points", {})
    apply_training_action(s, "archive_history", {})
    apply_training_action(s, "create_transition", {"from": "五年级", "to": "六年级"})

    assert s.current_role == "teacher"
    assert s.data["classes"][0]["name"] == "五年级实验班"
    assert s.data["students"][0]["classID"] == s.data["classes"][0]["id"]
    assert s.data["assignments"][0]["paperID"] == s.data["papers"][0]["id"]
    assert s.data["submissions"][0]["source"] == "simulated_linked_role"
    assert s.data["submissions"][0]["score"] == 75
    assert s.data["targeted_practices"][0]["basedOnSubmissionID"] == s.data["submissions"][0]["id"]
    assert s.data["history"][0]["status"] == "read_only"
    assert s.data["transitions"][0]["studentID"] == s.data["students"][0]["id"]


def test_teacher_can_switch_to_virtual_student_and_return_without_relogin():
    s = teacher_session()
    apply_training_action(s, "create_class", {"name": "练习班", "grade": 5})
    apply_training_action(s, "add_student", {"name": "小禾", "username": "xiaohe01"})
    apply_training_action(s, "create_paper", {"questionCount": 4})
    apply_training_action(s, "review_paper", {})
    apply_training_action(s, "assign", {})

    apply_training_action(s, "switch_to_student", {})
    assert s.primary_role == "teacher"
    assert s.current_role == "student"
    assert s.linked_mode == "switch"

    apply_training_action(s, "student_submit", {"correct": 3})
    assert s.data["submissions"][0]["source"] == "manual_virtual_student"

    apply_training_action(s, "return_primary_role", {})
    assert s.current_role == "teacher"


def test_student_submission_requires_switch_or_simulation():
    s = teacher_session()
    apply_training_action(s, "create_class", {"grade": 5})
    apply_training_action(s, "add_student", {})
    apply_training_action(s, "create_paper", {"questionCount": 4})
    apply_training_action(s, "review_paper", {})
    apply_training_action(s, "assign", {})

    try:
        apply_training_action(s, "student_submit", {"correct": 3})
    except HTTPException as exc:
        assert exc.status_code == 409
        assert "切换到虚拟学生视角" in exc.detail
    else:
        raise AssertionError("student_submit must require linked-role switch")


def test_store_is_owner_isolated_and_reset_discards_training_business_data():
    store = TrainingSandboxStore(ttl_seconds=3600, max_sessions=10)
    s = store.create(1, "teacher")
    apply_training_action(s, "create_class", {"name": "临时班", "grade": 5})

    try:
        store.get(s.session_id, 2)
    except KeyError:
        pass
    else:
        raise AssertionError("sandbox session leaked across owners")

    reset = store.reset(s.session_id, 1)
    assert reset.data["classes"] == []
    assert reset.events == []
    assert reset.progress == {}
    assert reset.primary_role == "teacher"


def test_training_module_has_no_production_database_write_dependency():
    from pathlib import Path

    source = Path("changying/web/v1_training_sandbox.py").read_text(encoding="utf-8")
    assert "from sqlalchemy" not in source.lower()
    assert "import sqlalchemy" not in source.lower()
    assert "get_db" not in source
    assert "db.commit" not in source
    assert "LearningEvidenceEvent" not in source


def test_scenario_presets_support_resume_without_repeating_every_role_step():
    s = teacher_session()
    apply_training_action(s, "load_scenario", {"preset": "assigned"})
    assert s.data["classes"]
    assert s.data["students"]
    assert s.data["papers"][0]["reviewed"] is True
    assert s.data["assignments"]
    assert s.data["submissions"] == []

    apply_training_action(s, "load_scenario", {"preset": "submitted"})
    assert s.data["submissions"]
    assert s.progress["student_submission"] == "done"
    assert "evidence" not in s.progress

    apply_training_action(s, "load_scenario", {"preset": "classroom"})
    assert s.data["class_reviews"]


def test_relationship_map_explains_cross_role_visibility_and_communication():
    assert SCENARIO_PRESETS["empty"]["title"] == "从零开始"
    for step in ("assign", "student_submission", "evidence", "interactive", "points"):
        rel = STEP_RELATIONSHIPS[step]
        assert rel["visible_to"]
        assert rel["other_role_sees"]
        assert rel["communication_tip"]


def test_virtual_student_can_submit_real_question_choices():
    s = teacher_session()
    apply_training_action(s, "create_class", {"grade": 5})
    apply_training_action(s, "add_student", {"name": "小禾", "username": "xiaohe01"})
    apply_training_action(s, "create_paper", {"questionCount": 4})
    apply_training_action(s, "review_paper", {})
    apply_training_action(s, "assign", {})
    apply_training_action(s, "switch_to_student", {})

    paper = s.data["papers"][0]
    answers = _correct_answers(paper)
    apply_training_action(s, "student_submit", {"answers": answers})

    submission = s.data["submissions"][0]
    assert submission["correct"] == 4
    assert submission["total"] == 4
    assert submission["score"] == 100
    assert submission["source"] == "manual_virtual_student"


def test_student_role_is_seeded_with_real_upstream_context_and_can_submit():
    store = TrainingSandboxStore(ttl_seconds=3600, max_sessions=10)
    s = store.create(2, "student")
    assert s.data["classes"]
    assert s.data["students"]
    assert s.data["assignments"]
    assert s.data["submissions"] == []

    paper = s.data["papers"][0]
    answers = _correct_answers(paper)
    apply_training_action(s, "student_submit_self", {"answers": answers})
    assert s.data["submissions"][0]["score"] == 100
    assert s.data["targeted_practices"]
    assert s.progress["answer"] == "done"
    assert "result" not in s.progress
    apply_training_action(s, "visit_step", {"step": "result", "status": "done"})
    assert s.progress["result"] == "done"

    apply_training_action(s, "complete_student_practice", {})
    assert s.data["targeted_practices"][0]["status"] == "completed"


def test_parent_role_gets_read_only_linked_child_context():
    store = TrainingSandboxStore(ttl_seconds=3600, max_sessions=10)
    s = store.create(3, "parent")
    assert s.data["students"][0]["name"] == "小禾"
    assert s.data["guardian_links"]
    assert s.data["assignments"]
    assert s.data["submissions"]
    assert s.data["points"]
    assert s.data["history"]


def test_admin_role_can_practice_account_class_points_and_system_settings():
    store = TrainingSandboxStore(ttl_seconds=3600, max_sessions=10)
    s = store.create(4, "admin")
    initial_accounts = len(s.data["accounts"])
    apply_training_action(s, "admin_create_account", {"name": "林老师", "username": "teacher02", "role": "teacher"})
    assert len(s.data["accounts"]) == initial_accounts + 1

    apply_training_action(s, "admin_create_class", {"name": "五年级二班", "grade": 5})
    assert any(x["name"] == "五年级二班" for x in s.data["classes"])

    apply_training_action(s, "admin_set_point_rule", {"name": "课堂参与", "points": 3})
    assert any(x["name"] == "课堂参与" and x["points"] == 3 for x in s.data["point_rules"])

    apply_training_action(s, "admin_set_system", {"key": "trainingFeature", "value": "开启"})
    assert s.data["system_settings"]["trainingFeature"] == "开启"
    assert len(s.data["audit"]) >= 4


def test_teacher_can_rewind_one_training_step_without_losing_upstream_context():
    s = teacher_session()
    apply_training_action(s, "create_class", {"name": "练习班", "grade": 5})
    apply_training_action(s, "add_student", {"name": "小禾", "username": "xiaohe01"})
    apply_training_action(s, "create_paper", {"questionCount": 4})
    apply_training_action(s, "review_paper", {})
    apply_training_action(s, "assign", {})
    apply_training_action(s, "simulate_student_submission", {"correct": 3})
    apply_training_action(s, "rewind_step", {"step": "student_submission"})
    assert s.data["assignments"]
    assert s.data["submissions"] == []
    assert s.data["points"] == []


def test_student_can_rewind_answer_step_and_submit_again():
    store = TrainingSandboxStore(ttl_seconds=3600, max_sessions=10)
    s = store.create(22, "student")
    paper = s.data["papers"][0]
    answers = _correct_answers(paper)
    apply_training_action(s, "student_submit_self", {"answers": answers})
    assert s.data["submissions"]
    apply_training_action(s, "rewind_step", {"step": "answer"})
    assert s.data["submissions"] == []
    assert s.data["wrong_questions"] == []
    assert s.data["points"] == []
    apply_training_action(s, "student_submit_self", {"answers": answers})
    assert s.data["submissions"][0]["score"] == 100


def test_training_flow_covers_every_visible_role_menu_page():
    for role, page_ids in ROLE_MENU_PAGE_IDS.items():
        flow_pages = {step["page"] for step in ROLE_FLOW[role]}
        native_pages = {"knowledgeBattle": "/v1/knowledge-battle"}
        missing = {
            page_id for page_id in page_ids
            if native_pages.get(page_id) not in flow_pages
            and not any(page.endswith(f"page={page_id}") for page in flow_pages)
        }
        assert not missing, (role, missing)


def test_every_training_step_has_role_relationship_context_or_is_core_action():
    core_actions = {
        "create_class", "add_student", "student_profile", "paper", "review", "assign",
        "student_submission", "evidence", "targeted", "class_review", "interactive",
        "points", "history", "transition", "hub", "answer", "result", "practice",
        "progress", "rewards", "wrongbook", "users", "classes", "audit", "system",
    }
    for role, steps in ROLE_FLOW.items():
        for step in steps:
            assert step["id"] in STEP_RELATIONSHIPS or step["id"] in core_actions, (role, step["id"])


def test_training_paper_uses_mixed_types_and_matching_answer_modes():
    s = teacher_session()
    apply_training_action(s, "create_class", {"grade": 5})
    apply_training_action(s, "create_paper", {"subject": "数学", "knowledge": "小数乘法", "questionCount": 8})
    questions = s.data["papers"][0]["questions"]
    assert {"单选", "判断", "填空", "计算", "简短应用题"}.issubset({q["type"] for q in questions})
    assert all(q["answerKind"] in {"choice", "text"} for q in questions)
    assert all(("options" in q) == (q["answerKind"] == "choice") for q in questions)


def test_training_text_answers_accept_normalized_units_and_reject_missing_unit():
    s = teacher_session()
    apply_training_action(s, "create_class", {"grade": 5})
    apply_training_action(s, "add_student", {})
    apply_training_action(s, "create_paper", {"subject": "数学", "questionCount": 5})
    apply_training_action(s, "review_paper", {})
    apply_training_action(s, "assign", {})
    apply_training_action(s, "switch_to_student", {})
    paper = s.data["papers"][0]
    answers = _correct_answers(paper)
    app = next(q for q in paper["questions"] if q["type"] == "简短应用题")
    answers[str(app["id"])] = "10 元"
    apply_training_action(s, "student_submit", {"answers": answers})
    assert s.data["submissions"][0]["score"] == 100

    s2 = teacher_session()
    apply_training_action(s2, "create_class", {"grade": 5})
    apply_training_action(s2, "add_student", {})
    apply_training_action(s2, "create_paper", {"subject": "数学", "questionCount": 5})
    apply_training_action(s2, "review_paper", {})
    apply_training_action(s2, "assign", {})
    apply_training_action(s2, "switch_to_student", {})
    paper2 = s2.data["papers"][0]
    answers2 = _correct_answers(paper2)
    app2 = next(q for q in paper2["questions"] if q["type"] == "简短应用题")
    answers2[str(app2["id"])] = "10"
    apply_training_action(s2, "student_submit", {"answers": answers2})
    assert s2.data["submissions"][0]["score"] < 100


def test_training_subject_default_knowledge_stays_coherent():
    s = teacher_session()
    apply_training_action(s, "create_class", {"grade": 5})
    apply_training_action(s, "create_paper", {"subject": "英语", "knowledge": "小数乘法", "questionCount": 4})
    paper = s.data["papers"][0]
    assert paper["knowledge"] == "基础词汇与句型"
    assert all(q["knowledge"] == "基础词汇与句型" for q in paper["questions"])


def test_teacher_submission_does_not_auto_complete_evidence_review():
    s = teacher_session()
    apply_training_action(s, "create_class", {"grade": 5})
    apply_training_action(s, "add_student", {})
    apply_training_action(s, "create_paper", {"questionCount": 4})
    apply_training_action(s, "review_paper", {})
    apply_training_action(s, "assign", {})
    apply_training_action(s, "simulate_student_submission", {})
    assert s.progress["student_submission"] == "done"
    assert "evidence" not in s.progress
    apply_training_action(s, "visit_step", {"step": "evidence", "status": "done"})
    assert s.progress["evidence"] == "done"


def test_manual_virtual_student_must_return_before_teacher_flow_advances():
    s = teacher_session()
    apply_training_action(s, "create_class", {"grade": 5})
    apply_training_action(s, "add_student", {})
    apply_training_action(s, "create_paper", {"questionCount": 4})
    apply_training_action(s, "review_paper", {})
    apply_training_action(s, "assign", {})
    apply_training_action(s, "switch_to_student", {})
    paper = s.data["papers"][0]
    apply_training_action(s, "student_submit", {"answers": _correct_answers(paper)})
    assert s.current_role == "student"
    assert "student_submission" not in s.progress
    apply_training_action(s, "return_primary_role", {})
    apply_training_action(s, "visit_step", {"step": "student_submission", "status": "done"})
    assert s.current_role == "teacher"
    assert s.progress["student_submission"] == "done"


def test_simulated_linked_submission_can_complete_teacher_submission_step_directly():
    s = teacher_session()
    apply_training_action(s, "create_class", {"grade": 5})
    apply_training_action(s, "add_student", {})
    apply_training_action(s, "create_paper", {"questionCount": 4})
    apply_training_action(s, "review_paper", {})
    apply_training_action(s, "assign", {})
    apply_training_action(s, "simulate_student_submission", {})
    assert s.current_role == "teacher"
    assert s.progress["student_submission"] == "done"


def test_training_covers_the_homework_assistant_for_teachers_and_students():
    teacher = [step["id"] for step in ROLE_FLOW["teacher"]]
    student = [step["id"] for step in ROLE_FLOW["student"]]
    assert "teacher_homework" in teacher and teacher.index("teacher_homework") < teacher.index("hub")
    assert "student_homework" in student
    for step_id in ("teacher_homework", "student_homework"):
        rel = STEP_RELATIONSHIPS[step_id]
        assert rel["who"] and rel["creates"] and rel["visible_to"] and rel["other_role_sees"] and rel["next"]
    # The page the step points to is the real one, and parents are not told they can see it.
    assert {s["page"] for s in ROLE_FLOW["teacher"] + ROLE_FLOW["student"] if s["id"].endswith("_homework")} == {"/v1/homework"}
    assert "家长暂时看不到" in STEP_RELATIONSHIPS["student_homework"]["other_role_sees"]


TOUR_STEPS = {
    "teacher": ["teacher_weekend_plan", "teacher_weekend_class", "teacher_weekend_report", "teacher_knowledge_map",
                "teacher_textbook_map", "teacher_knowledge_class", "teacher_exam_prep", "teacher_exam_goal", "teacher_kp_cards"],
    "student": ["student_weekend", "student_knowledge_map", "student_exam_paper", "student_knowledge_battle"],
    "parent": ["parent_weekend_brief", "parent_exam_report"],
}


def test_training_tours_cover_weekend_knowledge_map_and_exam_prep_for_every_role():
    teacher_steps = {step["id"]: step for step in ROLE_FLOW["teacher"]}
    rehearsal = teacher_steps["teacher_weekend_rehearsal"]
    assert "模拟课堂" in rehearsal["title"]
    assert "课件页" in rehearsal["title"]
    rehearsal_tip = STEP_RELATIONSHIPS["teacher_weekend_rehearsal"]["communication_tip"]
    assert "切页" in rehearsal_tip
    assert "每页只使用本页对话" in rehearsal_tip
    for role, ids in TOUR_STEPS.items():
        flow = [step["id"] for step in ROLE_FLOW[role]]
        last = "hub" if role == "teacher" else "account"
        for step_id in ids:
            assert step_id in flow and flow.index(step_id) < flow.index(last), (role, step_id)
            rel = STEP_RELATIONSHIPS[step_id]
            assert all(rel[k] for k in ("who", "creates", "visible_to", "other_role_sees", "communication_tip", "next")), step_id
    # A tour step may be visited and completed like any other step.
    s = teacher_session()
    apply_training_action(s, "visit_step", {"step": "teacher_weekend_plan", "status": "done"})
    assert s.progress["teacher_weekend_plan"] == "done"


def test_evidence_tour_distinguishes_sandbox_results_from_map_mastery():
    teacher_flow = {step['id']: step for step in ROLE_FLOW['teacher']}
    assert teacher_flow['evidence']['title'] == '普通作业结果与学习证据回流'
    assert '不模拟周末课或地图掌握度' in STEP_RELATIONSHIPS['evidence']['communication_tip']
    assert '不直接改变地图掌握度' in STEP_RELATIONSHIPS['teacher_knowledge_class']['communication_tip']
    assert '不会直接改变地图颜色' in STEP_RELATIONSHIPS['student_knowledge_map']['communication_tip']
    battle_tip = STEP_RELATIONSHIPS['student_knowledge_battle']['communication_tip']
    assert '幽灵难度' in battle_tip and '失败扣 10 杯' in battle_tip


TOUR_ROUTES = r'''
with TestClient(app) as client:
    from changying.web.v1_training_sandbox import ROLE_FLOW
    pages = {s["page"] for role in ROLE_FLOW for s in ROLE_FLOW[role] if s["id"] in TOURS}
    assert len(pages) == 10
    assert {"/v1/math-star-map", "/v1/math-sprints", "/v1/knowledge-map", "/v1/exam-prep", "/v1/knowledge-battle"} <= pages
    bad = {p: client.get(p).status_code for p in sorted(pages)}
    assert all(code == 200 for code in bad.values()), bad
    html = client.get("/v1/training").text
    for t in ("const TOURS=", "function tourPage(", "这是导览：沙盒不模拟这个模块", "teacher_knowledge_map:", "parent_exam_report:", "幽灵难度", "初级幽灵答题正确率较低"):
        assert t in html, t
print("OK")
'''


@pytest.mark.skip(reason="# H1-isolation: legacy teaching route gated by entry_policy")
def test_tour_steps_point_to_pages_the_app_really_serves(tmp_path):
    import importlib.util
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("training_tour_helpers", root / "tests" / "test_homework_solve.py")
    helpers = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = helpers
    spec.loader.exec_module(helpers)
    tours = sorted(i for ids in TOUR_STEPS.values() for i in ids)
    helpers.run_isolated(tmp_path, helpers.COMMON + f"TOURS = {tours!r}\n" + TOUR_ROUTES, {"KNOWLEDGE_MAP": "1"})
