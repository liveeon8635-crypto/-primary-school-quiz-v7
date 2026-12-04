"""Integration tests for R3 Batch 1 (cross-role auth boundaries & personal workspace mapping)."""

from __future__ import annotations

import base64
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import sys
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert, select

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

COMMERCIAL_KEY = "r3-batch1-commercial-key-0123456789"
PASSWORD = "Password123"
CHANGED = "Password456"
PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+j5WQAAAAASUVORK5CYII="
)


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("r3_batch1") / "app.sqlite3"
    os.environ.setdefault("DATABASE_URL", f"sqlite:///{db_path}")
    os.environ["ENABLE_DEMO_SEED"] = "0"
    os.environ.setdefault("JWT_SECRET", "r3-batch1-jwt-secret-0123456789abcdef")

    import app as app_module
    import app_v924 as legacy

    legacy.COMMERCIAL_ADMIN_KEY = COMMERCIAL_KEY
    legacy.ensure_school_individual_column()

    with TestClient(app_module.app) as c:
        yield c


def _suffix() -> str:
    return uuid.uuid4().hex[:8]


def _login(client: TestClient, username: str, password: str = PASSWORD):
    r = client.post("/login", json={"username": username, "password": password})
    if r.status_code == 401 and password == PASSWORD:
        r = client.post("/login", json={"username": username, "password": CHANGED})
    assert r.status_code == 200, (username, r.status_code, r.text[:300])
    data = r.json()
    if data.get("mustChangePassword"):
        h = {"Authorization": "Bearer " + data["token"]}
        r2 = client.post(
            "/change-password",
            json={"current_password": password, "new_password": CHANGED},
            headers=h,
        )
        assert r2.status_code == 200, r2.text[:300]
        data = client.post("/login", json={"username": username, "password": CHANGED}).json()
    return {"Authorization": "Bearer " + data["token"]}, data


def _create_school(client: TestClient, *, individual: bool = False, prefix: str = "sch"):
    tag = _suffix()
    code = f"{prefix}-{tag}"
    payload = {
        "school_name": f"{'个人工作室' if individual else '机构'}-{tag}",
        "school_code": code,
        "admin_name": "个人教师" if individual else "校管理员",
        "admin_username": code,
        "admin_password": PASSWORD,
    }
    if individual:
        payload["individual"] = True
    else:
        payload["plan_code"] = "school_basic"

    r = client.post(
        "/operator/schools/create",
        headers={"X-Commercial-Key": COMMERCIAL_KEY},
        json=payload,
    )
    assert r.status_code == 200, r.text[:300]
    headers, session = _login(client, code)
    return {
        "code": code,
        "school_id": r.json()["school"]["schoolID"],
        "headers": headers,
        "session": session,
        "user_id": session["userID"],
    }


def _create_user(client: TestClient, admin_headers: dict[str, str], *, name: str, role: str, grade: int = 5):
    username = f"{role}-{_suffix()}"
    body = {"name": name, "username": username, "password": PASSWORD, "role": role}
    if role == "student":
        body["grade"] = grade
    r = client.post("/admin/users", headers=admin_headers, json=body)
    assert r.status_code == 200, r.text[:300]
    user = r.json()
    headers, session = _login(client, username)
    return {"id": user["id"], "username": username, "headers": headers, "session": session}


def _create_class_and_student(
    client: TestClient,
    teacher_headers: dict[str, str],
    *,
    class_name: str,
    student_name: str,
    grade: int = 5,
):
    rc = client.post("/teacher/classes", headers=teacher_headers, json={"name": class_name, "grade": grade})
    assert rc.status_code == 200, rc.text[:300]
    class_id = rc.json()["id"]
    username = f"stu-{_suffix()}"
    rs = client.post(
        "/teacher/students",
        headers=teacher_headers,
        json={
            "name": student_name,
            "username": username,
            "password": PASSWORD,
            "grade": grade,
            "class_id": class_id,
        },
    )
    assert rs.status_code == 200, rs.text[:300]
    stu = rs.json()
    stu_headers, _ = _login(client, username)
    return class_id, {"id": stu["id"], "username": username, "headers": stu_headers}


def test_r3_01_reconcile_product_feedback_enforces_school_boundary(client: TestClient, monkeypatch):
    import app_v924 as legacy
    import changying.web.v1_product_assistant as pa

    # Mock only external Freeman HTTP callback; DB and auth logic run genuinely.
    monkeypatch.setattr(pa, "_post_feedback_import", lambda token, fid: True)

    school_a = _create_school(client, prefix="fb-a")
    school_b = _create_school(client, prefix="fb-b")
    personal_admin = _create_school(client, individual=True, prefix="fb-ind")
    with legacy.SessionLocal() as db:
        u_ind = db.get(legacy.User, personal_admin["user_id"])
        u_ind.role = "admin"
        db.commit()
    teacher_a = _create_user(client, school_a["headers"], name="A校教师", role="teacher")
    parent_a = _create_user(client, school_a["headers"], name="A校家长", role="parent")

    created = client.post(
        "/v1/product-feedback",
        headers=teacher_a["headers"],
        json={
            "category": "bug",
            "message": "用于验证跨校反馈补偿隔离",
            "page": "/v1/workspace",
        },
    )
    assert created.status_code == 200, created.text[:300]
    mine = client.get("/v1/product-feedback/mine", headers=teacher_a["headers"])
    assert mine.status_code == 200, mine.text[:300]
    feedback_id = mine.json()["records"][0]["id"]

    fu = client.post(
        f"/v1/product-feedback/mine/{feedback_id}/follow-up",
        headers=teacher_a["headers"],
        json={"message": "补充说明"},
    )
    assert fu.status_code == 200, fu.text[:300]

    # Cross-school admin and personal workspace admin account must not see or reconcile School A's feedback.
    res_b = client.post(f"/internal/product-feedback/{feedback_id}/reconcile", headers=school_b["headers"])
    assert res_b.status_code == 404, res_b.text

    res_ind = client.post(f"/internal/product-feedback/{feedback_id}/reconcile", headers=personal_admin["headers"])
    assert res_ind.status_code == 404, res_ind.text

    # Non-admin roles inside School A are rejected with 403.
    assert client.post(f"/internal/product-feedback/{feedback_id}/reconcile", headers=teacher_a["headers"]).status_code == 403
    assert client.post(f"/internal/product-feedback/{feedback_id}/reconcile", headers=parent_a["headers"]).status_code == 403

    # Same-school admin succeeds.
    res_a = client.post(f"/internal/product-feedback/{feedback_id}/reconcile", headers=school_a["headers"])
    assert res_a.status_code == 200, res_a.text
    assert res_a.json() == {"ok": True, "feedbackId": feedback_id, "freemanSynced": True}


def test_r3_02_arena_tasks_isolate_teachers_and_support_personal_workspace(client: TestClient):
    org_a = _create_school(client, prefix="arena-a")
    org_b = _create_school(client, prefix="arena-b")

    t1 = _create_user(client, org_a["headers"], name="张老师", role="teacher")
    t2 = _create_user(client, org_a["headers"], name="李老师", role="teacher")
    t_other_school = _create_user(client, org_b["headers"], name="外校王老师", role="teacher")

    c1_id, stu1 = _create_class_and_student(client, t1["headers"], class_name="五1班", student_name="甲同学", grade=5)
    c2_id, stu2 = _create_class_and_student(client, t2["headers"], class_name="五2班", student_name="乙同学", grade=5)
    c_other_id, _ = _create_class_and_student(
        client, t_other_school["headers"], class_name="外校五1班", student_name="外校生", grade=5
    )

    # 1. Teacher 1 diagnostics with class_id=0 only aggregates Teacher 1's classes/students.
    diag1 = client.get("/teacher/arena/diagnostics?subject=数学&class_id=0&grade=5", headers=t1["headers"])
    assert diag1.status_code == 200, diag1.text[:300]
    d1 = diag1.json()
    assert d1["studentCount"] == 1
    assert [s["studentId"] for s in d1["students"]] == [stu1["id"]]
    assert [c["id"] for c in d1["classes"]] == [c1_id]
    node_key_1 = d1["nodeHeat"][0]["key"]
    node_key_2 = d1["nodeHeat"][1]["key"]

    # Teacher 1 cannot query Teacher 2's class or cross-school class.
    assert client.get(f"/teacher/arena/diagnostics?subject=数学&class_id={c2_id}", headers=t1["headers"]).status_code == 403
    assert client.get(f"/teacher/arena/diagnostics?subject=数学&class_id={c_other_id}", headers=t1["headers"]).status_code == 403
    # School admin querying a cross-school class gets 404 (no cross-school leak).
    assert client.get(f"/teacher/arena/diagnostics?subject=数学&class_id={c_other_id}", headers=org_a["headers"]).status_code == 404

    # 2. Teacher 1 creating a task with class_id=0 only assigns to Teacher 1's students.
    t1_create = client.post(
        "/teacher/arena/tasks",
        headers=t1["headers"],
        json={"subject": "数学", "class_id": 0, "task_kind": "map_node", "target_key": node_key_1, "goal_code": "lit"},
    )
    assert t1_create.status_code == 200, t1_create.text[:300]
    assert t1_create.json()["assignedCount"] == 1
    task1_id = t1_create.json()["taskId"]

    assert len(client.get("/student/arena-tasks", headers=stu1["headers"]).json()["items"]) == 1
    assert len(client.get("/student/arena-tasks", headers=stu2["headers"]).json()["items"]) == 0

    # Teacher 1 cannot dispatch a task to Teacher 2's class or cross-school class.
    assert client.post(
        "/teacher/arena/tasks",
        headers=t1["headers"],
        json={"subject": "数学", "class_id": c2_id, "task_kind": "map_node", "target_key": node_key_1, "goal_code": "lit"},
    ).status_code == 403
    assert client.post(
        "/teacher/arena/tasks",
        headers=t1["headers"],
        json={"subject": "数学", "class_id": c_other_id, "task_kind": "map_node", "target_key": node_key_1, "goal_code": "lit"},
    ).status_code == 404

    # 3. Teacher 2 dispatches node_key_2 with class_id=0; Teacher 1 must not see it in tasks list or diagnostics dispatched flag.
    t2_create = client.post(
        "/teacher/arena/tasks",
        headers=t2["headers"],
        json={"subject": "数学", "class_id": 0, "task_kind": "map_node", "target_key": node_key_2, "goal_code": "lit"},
    )
    assert t2_create.status_code == 200, t2_create.text[:300]
    task2_id = t2_create.json()["taskId"]

    t1_list = client.get("/teacher/arena/tasks?subject=数学", headers=t1["headers"]).json()["items"]
    assert [x["id"] for x in t1_list] == [task1_id]

    diag1_after = client.get("/teacher/arena/diagnostics?subject=数学&class_id=0&grade=5", headers=t1["headers"]).json()
    m_node_2 = next(n for n in diag1_after["nodeHeat"] if n["key"] == node_key_2)
    assert m_node_2["dispatched"] is False

    # 4. Teacher 1 cannot close Teacher 2's task (403); School A admin CAN close School A tasks (200).
    assert client.post(f"/teacher/arena/tasks/{task2_id}/close", headers=t1["headers"]).status_code == 403
    close_admin = client.post(f"/teacher/arena/tasks/{task2_id}/close", headers=org_a["headers"])
    assert close_admin.status_code == 200 and close_admin.json()["status"] == "closed"

    # 5. Personal workspace teacher scope works end-to-end.
    personal = _create_school(client, individual=True, prefix="arena-ind")
    p_stu_uname = f"pstu-{_suffix()}"
    rp = client.post(
        "/teacher/students",
        headers=personal["headers"],
        json={"name": "个人版学生", "username": p_stu_uname, "password": PASSWORD, "grade": 5},
    )
    assert rp.status_code == 200, rp.text[:300]
    p_stu_id = rp.json()["id"]

    p_diag = client.get("/teacher/arena/diagnostics?subject=数学&class_id=0", headers=personal["headers"])
    assert p_diag.status_code == 200, p_diag.text[:300]
    assert [s["studentId"] for s in p_diag.json()["students"]] == [p_stu_id]

    p_task = client.post(
        "/teacher/arena/tasks",
        headers=personal["headers"],
        json={"subject": "数学", "class_id": 0, "task_kind": "map_node", "target_key": node_key_1, "goal_code": "lit"},
    )
    assert p_task.status_code == 200, p_task.text[:300]
    p_tid = p_task.json()["taskId"]
    assert [x["id"] for x in client.get("/teacher/arena/tasks", headers=personal["headers"]).json()["items"]] == [p_tid]
    assert client.post(f"/teacher/arena/tasks/{p_tid}/close", headers=personal["headers"]).status_code == 200


def test_r3_04_v1_auth_handoff_consume_maps_personal_role_and_school_individual(client: TestClient):
    import app_v924 as legacy

    personal = _create_school(client, individual=True, prefix="handoff-ind")
    # Also verify a personal workspace whose stored DB role is "admin" maps to "teacher" on consume.
    with legacy.SessionLocal() as db:
        u_ind = db.get(legacy.User, personal["user_id"])
        u_ind.role = "admin"
        db.commit()
    p_headers, _ = _login(client, personal["code"])
    personal_admin_session = {**personal, "headers": p_headers}

    org = _create_school(client, individual=False, prefix="handoff-org")

    for account, expected_role, expected_ind in (
        (personal_admin_session, "teacher", True),
        (org, "admin", False),
    ):
        staged = client.post("/v1/auth-handoff", headers=account["headers"])
        assert staged.status_code == 200, staged.text
        consumed = client.post("/v1/auth-handoff/consume")
        assert consumed.status_code == 200, consumed.text
        body = consumed.json()
        assert body["role"] == expected_role
        assert body["schoolIndividual"] is expected_ind


def test_r3_05_personal_workspace_teacher_endpoints_and_org_admin_boundaries(client: TestClient):
    import app_v924 as legacy
    from changying.services.weekend_course_types import register_weekend_course_type_tables
    from changying.web.weekend_views import register_weekend_tables
    from changying.web.weekend_written import register_written_tables

    personal = _create_school(client, individual=True, prefix="r305-ind")
    # Force DB stored role="admin" on the personal workspace owner so R3-05 acting_role/session_role mapping is genuinely exercised.
    with legacy.SessionLocal() as db:
        u_ind = db.get(legacy.User, personal["user_id"])
        u_ind.role = "admin"
        db.commit()
    p_headers, _ = _login(client, personal["code"])
    personal["headers"] = p_headers

    org = _create_school(client, individual=False, prefix="r305-org")
    org_teacher = _create_user(client, org["headers"], name="机构王老师", role="teacher")

    # Add personal student & get personal class id
    p_stu_uname = f"pstu-{_suffix()}"
    r_stu = client.post(
        "/teacher/students",
        headers=personal["headers"],
        json={"name": "张小明", "username": p_stu_uname, "password": PASSWORD, "grade": 5},
    )
    assert r_stu.status_code == 200, r_stu.text[:300]
    p_stu_id = r_stu.json()["id"]

    p_classes = client.get("/teacher/classes", headers=personal["headers"]).json()
    assert len(p_classes) == 1
    p_cid = p_classes[0]["id"]

    # 1. GET /teacher/classes/{cid}/students
    roster = client.get(f"/teacher/classes/{p_cid}/students", headers=personal["headers"])
    assert roster.status_code == 200, roster.text
    assert [x["id"] for x in roster.json()] == [p_stu_id]

    # 2. POST /teacher/papers/import/save (create_paper=True)
    sample_qs = [
        {
            "question_type": "single_choice",
            "text": "1+1 等于几？",
            "options": ["1", "2", "3", "4"],
            "correct_index": 1,
            "knowledge": "加法",
        }
    ]
    save_personal = client.post(
        "/teacher/papers/import/save",
        headers=personal["headers"],
        json={
            "grade": 5,
            "subject": "数学",
            "textbook": "人教版",
            "semester": "上册",
            "unit": "第一单元",
            "title": "个人版随堂卷",
            "questions": sample_qs,
            "class_id": p_cid,
            "create_paper": True,
        },
    )
    assert save_personal.status_code == 200, save_personal.text[:300]
    assert save_personal.json()["assignment"]["classID"] == p_cid

    # Institution real admin still cannot create papers directly.
    save_org_admin = client.post(
        "/teacher/papers/import/save",
        headers=org["headers"],
        json={
            "grade": 5,
            "subject": "数学",
            "textbook": "人教版",
            "semester": "上册",
            "unit": "第一单元",
            "title": "机构管理员非法建卷",
            "questions": sample_qs,
            "create_paper": True,
        },
    )
    assert save_org_admin.status_code == 403, save_org_admin.text

    # 3. GET /global-search
    gs_personal = client.get("/global-search?q=张小明", headers=personal["headers"])
    assert gs_personal.status_code == 200, gs_personal.text
    assert any(item["kind"] == "student" and item["target"] == "classPoints" for item in gs_personal.json()["results"])

    gs_org_admin = client.get(f"/global-search?q={org_teacher['username']}", headers=org["headers"])
    assert gs_org_admin.status_code == 200, gs_org_admin.text
    assert any(item["kind"] == "user" and item["target"] == "users" for item in gs_org_admin.json()["results"])

    # 4. Weekend written photo & weekend writing classroom
    org_c_id, org_stu = _create_class_and_student(
        client, org_teacher["headers"], class_name="机构五1班", student_name="机构学生", grade=5
    )
    assert org_c_id > 0

    t_weekend = register_weekend_tables(legacy)
    t_written = register_written_tables(legacy)
    t_course = register_weekend_course_type_tables(legacy)
    legacy.Base.metadata.create_all(bind=legacy.engine)

    with legacy.SessionLocal() as db:
        now = datetime.utcnow()
        # Personal workspace session + written photo submission + frozen writing package
        res_sess = db.execute(
            insert(t_weekend["sessions"]).values(
                school_id=personal["school_id"],
                teacher_id=personal["user_id"],
                lesson_id=1,
                title="个人版周末作文课",
                status="running",
                current_stage=5,
                covered=False,
                created_at=now,
            )
        )
        p_sid = int(res_sess.inserted_primary_key[0])

        res_wq = db.execute(
            insert(t_written["questions"]).values(
                school_id=personal["school_id"],
                lesson_id=1,
                session_id=p_sid,
                teacher_id=personal["user_id"],
                stem="请写一段观察日记",
                reference="",
                hints_json="[]",
            )
        )
        p_qid = int(res_wq.inserted_primary_key[0])

        res_sub = db.execute(
            insert(t_written["submissions"]).values(
                school_id=personal["school_id"],
                session_id=p_sid,
                question_id=p_qid,
                student_id=p_stu_id,
                answer_text="我的作答",
                photo=PNG_1X1,
                photo_type="image/png",
                revision=1,
                result="pending",
                comment="",
                submitted_at=now,
            )
        )
        p_aid = int(res_sub.inserted_primary_key[0])

        writing_pkg = {
            "writingPackage": {
                "title": "写景作文课",
                "nodes": [
                    {"id": "n1", "kind": "text", "role": "model", "status": "confirmed", "text": "范文", "targets": []},
                    {"id": "n2", "kind": "text", "role": "task", "status": "confirmed", "text": "练笔", "targets": []},
                ],
            },
            "writingState": {"revision": 0, "open": [], "feedback": {}},
        }
        db.execute(
            insert(t_course["frozen"]).values(
                session_id=p_sid,
                school_id=personal["school_id"],
                lesson_id=1,
                course_type="writing",
                revision=1,
                lesson_json=json.dumps(writing_pkg, ensure_ascii=False),
                created_at=now,
            )
        )

        # Institution teacher session + submission (to verify org real admin stays blocked)
        res_org_sess = db.execute(
            insert(t_weekend["sessions"]).values(
                school_id=org["school_id"],
                teacher_id=org_teacher["id"],
                lesson_id=2,
                title="机构周末课",
                status="running",
                current_stage=5,
                covered=False,
                created_at=now,
            )
        )
        org_sid = int(res_org_sess.inserted_primary_key[0])
        res_org_wq = db.execute(
            insert(t_written["questions"]).values(
                school_id=org["school_id"],
                lesson_id=2,
                session_id=org_sid,
                teacher_id=org_teacher["id"],
                stem="机构写作题",
                reference="",
                hints_json="[]",
            )
        )
        org_qid = int(res_org_wq.inserted_primary_key[0])
        res_org_sub = db.execute(
            insert(t_written["submissions"]).values(
                school_id=org["school_id"],
                session_id=org_sid,
                question_id=org_qid,
                student_id=org_stu["id"],
                answer_text="作答",
                photo=PNG_1X1,
                photo_type="image/png",
                revision=1,
                result="pending",
                comment="",
                submitted_at=now,
            )
        )
        org_aid = int(res_org_sub.inserted_primary_key[0])
        db.execute(
            insert(t_course["frozen"]).values(
                session_id=org_sid,
                school_id=org["school_id"],
                lesson_id=2,
                course_type="writing",
                revision=1,
                lesson_json=json.dumps(writing_pkg, ensure_ascii=False),
                created_at=now,
            )
        )
        db.commit()

    # Personal workspace owner can read written submission photo and enter writing classroom as teacher.
    photo_resp = client.get(f"/weekend/written/submissions/{p_aid}/photo", headers=personal["headers"])
    assert photo_resp.status_code == 200
    assert photo_resp.content == PNG_1X1

    wr_resp = client.get(f"/weekend/writing/sessions/{p_sid}", headers=personal["headers"])
    assert wr_resp.status_code == 200, wr_resp.text
    wr_body = wr_resp.json()
    assert wr_body["teacher"] is True
    assert len(wr_body["nodes"]) == 2

    # Institution real admin stays blocked from reading teacher's private photo / writing classroom.
    assert client.get(f"/weekend/written/submissions/{org_aid}/photo", headers=org["headers"]).status_code == 404
    assert client.get(f"/weekend/writing/sessions/{org_sid}", headers=org["headers"]).status_code == 404


def test_r3_06_questions_bank_blocks_parent_and_allows_teaching_roles(client: TestClient):
    org = _create_school(client, prefix="qbank")
    personal = _create_school(client, individual=True, prefix="qbank-ind")
    teacher = _create_user(client, org["headers"], name="题库教师", role="teacher")
    parent = _create_user(client, org["headers"], name="题库家长", role="parent")
    _, student = _create_class_and_student(client, teacher["headers"], class_name="五3班", student_name="题库学生", grade=5)

    # Seed one question as teacher so response list is non-empty.
    q_add = client.post(
        "/questions",
        headers=teacher["headers"],
        json={
            "grade": 5,
            "subject": "数学",
            "textbook": "人教版",
            "semester": "上册",
            "unit": "第一单元",
            "knowledge": "小数乘法",
            "text": "0.5×4 等于多少？",
            "options": ["1", "2", "3", "4"],
            "correct_index": 1,
            "explanation": "0.5×4=2",
        },
    )
    assert q_add.status_code == 200, q_add.text

    # Parent is blocked with 403.
    r_parent = client.get("/questions", headers=parent["headers"])
    assert r_parent.status_code == 403, r_parent.text

    # Admin, teacher, student, and personal workspace owner are allowed.
    for hdrs in (org["headers"], teacher["headers"], student["headers"], personal["headers"]):
        resp = client.get("/questions", headers=hdrs)
        assert resp.status_code == 200, resp.text



def test_r3_07_and_r3_08_parent_confirmed_grading_and_sync_views(client: TestClient):
    import app_v924 as legacy

    org = _create_school(client, prefix="r307")
    teacher = _create_user(client, org["headers"], name="批改教师", role="teacher")
    parent = _create_user(client, org["headers"], name="同步家长", role="parent")
    other_parent = _create_user(client, org["headers"], name="未绑定家长", role="parent")
    cid, stu = _create_class_and_student(
        client, teacher["headers"], class_name="五4班", student_name="同步学生", grade=5
    )

    rb = client.post(
        f"/teacher/students/{stu['id']}/parent",
        headers=teacher["headers"],
        json={"parent_id": parent["id"]},
    )
    assert rb.status_code == 200, rb.text

    # Create paper & assignment and confirmed AIGradingReview without Submission row
    with legacy.SessionLocal() as db:
        q = legacy.Question(
            school_id=org["school_id"], grade=5, subject="数学", textbook="人教版",
            semester="上册", unit="第一单元", knowledge="小数乘法",
            text="0.2*5=", options_json='["1","2","3","4"]', correct_index=0, explanation="1",
        )
        db.add(q)
        db.flush()
        paper = legacy.Paper(
            school_id=org["school_id"], teacher_id=teacher["id"], title="拍照作业卷",
            grade=5, subject="数学", question_ids_json=json.dumps([q.id]),
        )
        db.add(paper)
        db.flush()
        asgn = legacy.Assignment(
            school_id=org["school_id"], class_id=cid, paper_id=paper.id,
            title="周末拍照作业", due_date="2026-12-31",
        )
        db.add(asgn)
        db.flush()
        db.add(legacy.AssignmentRecipient(
            school_id=org["school_id"], assignment_id=asgn.id, class_id=cid, student_id=stu["id"]
        ))
        db.add(legacy.AIGradingReview(
            school_id=org["school_id"], assignment_id=asgn.id, student_id=stu["id"],
            teacher_id=teacher["id"], status="confirmed", suggested_score=88,
            confirmed_score=93, teacher_feedback="步骤清晰，继续保持！",
            confirmed_at=datetime.utcnow(),
        ))
        db.commit()

    # R3-07: parent sees confirmed_score + teacherFeedback + gradedAt
    res_a = client.get(f"/parent/children/{stu['id']}/assignments", headers=parent["headers"])
    assert res_a.status_code == 200, res_a.text
    items = res_a.json()
    assert len(items) == 1
    assert items[0]["score"] == 93
    assert items[0]["teacherFeedback"] == "步骤清晰，继续保持！"
    assert items[0]["gradedAt"]

    # R3-08: new read-only parent sync endpoints + ParentStudent boundary check
    for ep in ("wrong-questions", "knowledge-map", "homework-today"):
        r_ok = client.get(f"/parent/children/{stu['id']}/{ep}", headers=parent["headers"])
        assert r_ok.status_code == 200, (ep, r_ok.text)
        r_deny = client.get(f"/parent/children/{stu['id']}/{ep}", headers=other_parent["headers"])
        assert r_deny.status_code == 403, (ep, r_deny.text)


@pytest.mark.parametrize("consent_metadata_source", ["guardian", "base"])
def test_r3_09_transfer_clears_unsubmitted_and_rebind_revokes_consent(client: TestClient, monkeypatch, consent_metadata_source):
    import app_v924 as legacy
    from changying.services import guardian_consent as gc

    org = _create_school(client, prefix="r309")
    teacher = _create_user(client, org["headers"], name="班主任", role="teacher")
    p1 = _create_user(client, org["headers"], name="原家长", role="parent")
    p2 = _create_user(client, org["headers"], name="新家长", role="parent")
    c1, stu = _create_class_and_student(
        client, teacher["headers"], class_name="五5班", student_name="转班学生", grade=5
    )
    rc2 = client.post("/teacher/classes", headers=teacher["headers"], json={"name": "五6班", "grade": 5})
    assert rc2.status_code == 200
    c2 = rc2.json()["id"]

    assert client.post(f"/teacher/students/{stu['id']}/parent", headers=teacher["headers"], json={"parent_id": p1["id"]}).status_code == 200

    with legacy.SessionLocal() as db:
        q = legacy.Question(
            school_id=org["school_id"], grade=5, subject="数学", textbook="人教版",
            semester="上册", unit="第一单元", knowledge="小数乘法",
            text="1+1=", options_json='["1","2"]', correct_index=1, explanation="2",
        )
        db.add(q)
        db.flush()
        paper = legacy.Paper(
            school_id=org["school_id"], teacher_id=teacher["id"], title="旧班作业",
            grade=5, subject="数学", question_ids_json=json.dumps([q.id]),
        )
        db.add(paper)
        db.flush()
        asgn = legacy.Assignment(
            school_id=org["school_id"], class_id=c1, paper_id=paper.id,
            title="旧班未交作业", due_date="2026-12-31",
        )
        db.add(asgn)
        db.flush()
        db.add(legacy.AssignmentRecipient(
            school_id=org["school_id"], assignment_id=asgn.id, class_id=c1, student_id=stu["id"]
        ))
        tbls = gc.register_guardian_consent_tables(legacy)
        now = datetime.utcnow()
        db.execute(tbls["consents"].insert().values(
            school_id=org["school_id"], student_id=stu["id"], guardian_user_id=p1["id"],
            status="active", scope="student_ai_all", policy_version="v1",
            verification_method="parent_bind", valid_until=now + timedelta(days=1), retention_until=now + timedelta(days=30),
            created_at=now, updated_at=now,
        ))
        db.commit()

    # Transfer student to c2 -> unsubmitted recipient in c1 should be removed
    rx = client.post(
        f"/teacher/students/{stu['id']}/transfer",
        headers=teacher["headers"],
        json={"target_class_id": c2},
    )
    assert rx.status_code == 200, rx.text
    assert client.get(f"/parent/children/{stu['id']}/assignments", headers=p1["headers"]).json() == []

    # Adding another guardian preserves existing links and consent.
    rb2 = client.post(
        f"/teacher/students/{stu['id']}/parent",
        headers=teacher["headers"],
        json={"parent_id": p2["id"]},
    )
    assert rb2.status_code == 200, rb2.text
    assert {p["id"] for p in rb2.json()["parents"]} == {p1["id"], p2["id"]}
    for parent in (p1, p2):
        assert client.get(f"/parent/children/{stu['id']}/assignments", headers=parent["headers"]).status_code == 200
    with legacy.SessionLocal() as db:
        assert gc.has_student_ai_consent(db, legacy, school_id=org["school_id"], student_id=stu["id"])

    with legacy.SessionLocal() as db:
        db.execute(tbls["consents"].insert().values(
            school_id=org["school_id"], student_id=stu["id"], guardian_user_id=p2["id"],
            status="active", scope="homework_help", policy_version="v1", verification_method="parent_bind",
            valid_until=now + timedelta(days=1), retention_until=now + timedelta(days=30),
            created_at=now, updated_at=now,
        ))
        db.commit()

    # Explicit unbinding removes all guardians and revokes their consent.
    with monkeypatch.context() as patch:
        if consent_metadata_source == "base":
            from types import SimpleNamespace

            patch.setattr(gc, "CONSENT_METADATA", SimpleNamespace(tables={}))
            patch.setattr(legacy.Base, "metadata", SimpleNamespace(tables={
                **legacy.Base.metadata.tables, "guardian_ai_consents": tbls["consents"],
            }))
        unbind = client.post(
            f"/teacher/students/{stu['id']}/parent",
            headers=teacher["headers"],
            json={"parent_id": None},
        )
    assert unbind.status_code == 200, unbind.text
    assert unbind.json()["parents"] == []
    assert client.get(f"/parent/children/{stu['id']}/assignments", headers=p1["headers"]).status_code == 403
    assert client.get(f"/parent/children/{stu['id']}/assignments", headers=p2["headers"]).status_code == 403
    with legacy.SessionLocal() as db:
        tbls = gc.register_guardian_consent_tables(legacy)
        row = db.execute(select(tbls["consents"]).where(
            tbls["consents"].c.student_id == stu["id"],
            tbls["consents"].c.guardian_user_id == p1["id"],
        )).first()
        assert row is not None and row.status == "revoked"
        assert row.revoked_by == teacher["id"] and row.revoked_at is not None
        consent_rows = db.execute(select(tbls["consents"]).where(tbls["consents"].c.student_id == stu["id"])).all()
        assert {r.guardian_user_id for r in consent_rows} == {p1["id"], p2["id"]}
        assert all(r.status == "revoked" for r in consent_rows)
        assert not gc.has_student_ai_consent(db, legacy, school_id=org["school_id"], student_id=stu["id"])

    rebound = client.post(
        f"/teacher/students/{stu['id']}/parent",
        headers=teacher["headers"], json={"parent_id": p2["id"]},
    )
    assert rebound.status_code == 200, rebound.text
    assert client.get(f"/parent/children/{stu['id']}/assignments", headers=p1["headers"]).status_code == 403
    assert client.get(f"/parent/children/{stu['id']}/assignments", headers=p2["headers"]).status_code == 200
    with legacy.SessionLocal() as db:
        assert not gc.has_student_ai_consent(db, legacy, school_id=org["school_id"], student_id=stu["id"])


def test_guardian_unbind_revokes_only_current_school_student_consents(client: TestClient):
    import app_v924 as legacy
    from changying.services import guardian_consent as gc

    org = _create_school(client, prefix="unbindscope")
    other_org = _create_school(client, prefix="unbindother")
    teacher = _create_user(client, org["headers"], name="授权教师", role="teacher")
    parent = _create_user(client, org["headers"], name="授权家长", role="parent")
    _, student = _create_class_and_student(client, teacher["headers"], class_name="授权班", student_name="解绑学生")
    _, other_student = _create_class_and_student(client, teacher["headers"], class_name="保留班", student_name="保留学生")
    route = f"/teacher/students/{student['id']}/parent"
    assert client.post(route, headers=teacher["headers"], json={"parent_id": parent["id"]}).status_code == 200
    with legacy.SessionLocal() as db:
        table = gc.register_guardian_consent_tables(legacy)["consents"]
        now = datetime.utcnow()
        cases = [
            (org["school_id"], student["id"], "active", "revoked"),
            (org["school_id"], student["id"], "pending_verification", "revoked"),
            (org["school_id"], student["id"], "revoked", "revoked"),
            (org["school_id"], other_student["id"], "active", "active"),
            # A differently scoped row must remain untouched even if its student ID matches.
            (other_org["school_id"], student["id"], "active", "active"),
        ]
        ids = []
        for school_id, student_id, status, _ in cases:
            result = db.execute(table.insert().values(
                school_id=school_id, student_id=student_id, guardian_user_id=parent["id"],
                status=status, scope="student_ai_all", policy_version="v1", verification_method="parent_bind",
                valid_until=now + timedelta(days=1), retention_until=now + timedelta(days=30),
                created_at=now, updated_at=now,
            ))
            ids.append(result.inserted_primary_key[0])
        db.commit()
    response = client.post(route, headers=teacher["headers"], json={"parent_id": None})
    assert response.status_code == 200, response.text
    with legacy.SessionLocal() as db:
        rows = {row.id: row for row in db.execute(select(table).where(table.c.id.in_(ids)))}
        for row_id, (_, _, original_status, expected_status) in zip(ids, cases):
            row = rows[row_id]
            assert row.status == expected_status
            if original_status != expected_status:
                assert row.revoked_by == teacher["id"]
                assert row.revoke_reason == "parent_unbound" and row.revoked_at is not None
            else:
                assert row.revoked_at is None


@pytest.mark.parametrize("failure_mode", ["write_failure", "missing_metadata"])
def test_guardian_unbind_rolls_back_links_when_revocation_fails(client: TestClient, monkeypatch, failure_mode):
    import app_v924 as legacy
    from changying.services import guardian_consent as gc
    from sqlalchemy.sql.dml import Update

    org = _create_school(client, prefix="unbindatomic")
    teacher = _create_user(client, org["headers"], name="事务教师", role="teacher")
    parents = [_create_user(client, org["headers"], name=f"事务家长{i}", role="parent") for i in range(2)]
    _, student = _create_class_and_student(client, teacher["headers"], class_name="事务班", student_name="事务学生")
    route = f"/teacher/students/{student['id']}/parent"
    for parent in parents:
        assert client.post(route, headers=teacher["headers"], json={"parent_id": parent["id"]}).status_code == 200
    with legacy.SessionLocal() as db:
        table = gc.register_guardian_consent_tables(legacy)["consents"]
        now = datetime.utcnow()
        for parent in parents:
            db.execute(table.insert().values(
                school_id=org["school_id"], student_id=student["id"], guardian_user_id=parent["id"],
                status="active", scope="student_ai_all", policy_version="v1", verification_method="parent_bind",
                valid_until=now + timedelta(days=1), retention_until=now + timedelta(days=30),
                created_at=now, updated_at=now,
            ))
        db.commit()
    session_class = legacy.SessionLocal.class_
    original_execute = session_class.execute

    def fail_revocation(self, statement, *args, **kwargs):
        if isinstance(statement, Update) and statement.table.name == "guardian_ai_consents":
            self.flush()  # Ensure pending link deletions have reached the transaction.
            raise RuntimeError("simulated consent storage failure")
        return original_execute(self, statement, *args, **kwargs)

    with monkeypatch.context() as patch:
        if failure_mode == "write_failure":
            patch.setattr(session_class, "execute", fail_revocation)
            with pytest.raises(RuntimeError, match="simulated consent storage failure"):
                client.post(route, headers=teacher["headers"], json={"parent_id": None})
        else:
            from types import SimpleNamespace

            patch.setattr(gc, "CONSENT_METADATA", SimpleNamespace(tables={}))
            patch.setattr(legacy.Base, "metadata", SimpleNamespace(tables={
                key: value for key, value in legacy.Base.metadata.tables.items() if key != "guardian_ai_consents"
            }))
            response = client.post(route, headers=teacher["headers"], json={"parent_id": None})
            assert response.status_code == 503
            assert "未解除关联" in response.json()["detail"]
    with legacy.SessionLocal() as db:
        links = db.scalars(select(legacy.ParentStudent).where(legacy.ParentStudent.student_id == student["id"])).all()
        assert {link.parent_id for link in links} == {parent["id"] for parent in parents}
        consent_rows = db.execute(select(table).where(table.c.student_id == student["id"])).all()
        assert {row.guardian_user_id for row in consent_rows} == {parent["id"] for parent in parents}
        assert all(row.status == "active" and row.revoked_at is None for row in consent_rows)
        assert gc.has_student_ai_consent(db, legacy, school_id=org["school_id"], student_id=student["id"])
        assert not db.scalar(select(legacy.AuditLog.id).where(
            legacy.AuditLog.school_id == org["school_id"], legacy.AuditLog.action == "parent.unbind",
        ))
    for parent in parents:
        assert client.get(f"/parent/children/{student['id']}/assignments", headers=parent["headers"]).status_code == 200


def test_r1_sync_and_r3_10_client_sync_markers(client: TestClient):
    org = _create_school(client, prefix="r1sync")
    teacher = _create_user(client, org["headers"], name="学期教师", role="teacher")
    parent = _create_user(client, org["headers"], name="学期家长", role="parent")
    _, stu = _create_class_and_student(
        client, teacher["headers"], class_name="四1班", student_name="学期学生", grade=4
    )
    assert client.post(f"/teacher/students/{stu['id']}/parent", headers=teacher["headers"], json={"parent_id": parent["id"]}).status_code == 200

    d_full = client.get("/teacher/arena/diagnostics?subject=数学&grade=4", headers=teacher["headers"]).json()
    d_up = client.get("/teacher/arena/diagnostics?subject=数学&grade=4&semester=上册", headers=teacher["headers"]).json()
    d_dn = client.get("/teacher/arena/diagnostics?subject=数学&grade=4&semester=下册", headers=teacher["headers"]).json()
    assert d_up["semester"] == "上册" and d_dn["semester"] == "下册"
    assert d_up["totalNodes"] + d_dn["totalNodes"] == d_full["totalNodes"] > 0

    p_up = client.get("/parent/arena-summary?subject=数学&grade=4&semester=上册", headers=parent["headers"]).json()
    p_dn = client.get("/parent/arena-summary?subject=数学&grade=4&semester=下册", headers=parent["headers"]).json()
    assert p_up["children"][0]["semester"] == "上册"
    assert p_up["children"][0]["subjects"][0]["totalNodes"] + p_dn["children"][0]["subjects"][0]["totalNodes"] == d_full["totalNodes"]

    # R3-10 client sync markers present in classic HTML
    html = client.get("/classic").text
    assert "visibilitychange" in html and "v717Token" in html
    assert "classroom-quick-checks" in html
