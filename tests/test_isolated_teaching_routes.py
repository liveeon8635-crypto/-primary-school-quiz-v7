"""🔒 教学入口隔离回归测试：证明对外产品面（匿名 / buyer / student）在后端路由级不可达（404/403），
且不在落地/商城页面中暴露链接；同时验证内部 teacher 仍可用与 K3 开关可回退。
"""

from __future__ import annotations

from fastapi.testclient import TestClient

ISOLATED_URLS = [
    # classroom
    ("GET", "/v1/classroom-review"),
    ("GET", "/v1/classroom-handouts"),
    ("GET", "/teacher/classroom-sessions/1"),
    ("GET", "/student/classroom-invitations"),
    # weekend
    ("GET", "/v1/weekend"),
    ("GET", "/v1/weekend-board"),
    ("GET", "/v1/weekend-plan"),
    ("GET", "/v1/weekend-practice"),
    ("GET", "/v1/weekend-report"),
    ("GET", "/teacher/weekend/lessons"),
    ("GET", "/student/weekend/current"),
    ("GET", "/weekend/rehearsal/52"),
    # exam_prep
    ("GET", "/v1/exam-prep"),
    ("GET", "/v1/exam-paper"),
    ("GET", "/v1/exam-report"),
    ("GET", "/teacher/exam-goals"),
    # old teaching
    ("GET", "/teaching/program"),
    ("GET", "/student/teaching/overview"),
    ("GET", "/parent/children/1/teaching"),
    # sprints
    ("GET", "/v1/chinese-sprints"),
    ("GET", "/v1/math-sprints"),
    ("GET", "/v1/english-sprints"),
    ("GET", "/student/math-sprints"),
    # teacher-battle
    ("GET", "/v1/teacher-battle"),
    # knowledge-maps / kp-cards / papers / reinforcement / homework notices
    ("GET", "/v1/knowledge-map"),
    ("GET", "/v1/knowledge"),
    ("GET", "/teacher/knowledge-maps"),
    ("GET", "/teacher/kp-cards"),
    ("POST", "/teacher/papers/compose"),
    ("POST", "/teacher/students/1/reinforcement/generate"),
    ("GET", "/v1/homework"),
    ("GET", "/teacher/homework/notices"),
    # v1 school facts / transition / training workbench / historical teaching
    ("GET", "/v1/school-facts"),
    ("GET", "/v1/training-workbench"),
    ("GET", "/v1/training-sandbox"),
    ("GET", "/v1/teaching-cycles"),
    ("GET", "/v1/teacher/history/classrooms"),
    ("GET", "/v1/students/1/transition-plans"),
]


def test_isolated_teaching_routes_unreachable_for_public_buyer_and_student(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'isolated_routes.sqlite3'}")
    monkeypatch.setenv("ENABLE_DEMO_SEED", "1")
    from app import app

    with TestClient(app) as client:
        # 注册 buyer 并添加 student (learner)
        reg = client.post(
            "/api/tool/buyers/register",
            json={
                "username": "iso_buyer_1",
                "password": "BuyerPass123",
                "name": "隔离测试买方",
                "agreed_terms": True,
                "agreed_children_privacy": True,
            },
        )
        assert reg.status_code == 200, reg.text
        hdr_buyer = {"Authorization": f"Bearer {reg.json()['token']}"}

        lr = client.post(
            "/api/tool/buyers/learners",
            headers=hdr_buyer,
            json={"nickname": "隔离测试学生", "grade": 5, "username": "iso_stu_1", "password": "LearnerPass123"},
        )
        assert lr.status_code == 200, lr.text
        tok_stu = client.post("/login", json={"username": "iso_stu_1", "password": "LearnerPass123"}).json()["token"]
        hdr_student = {"Authorization": f"Bearer {tok_stu}"}

        # 1. 匿名 / buyer / student 直接请求（含 ?legacy=1 尝试绕过）全部后端直返 404/403
        for method, url in ISOLATED_URLS:
            for label, hdrs in (("anon", {}), ("buyer", hdr_buyer), ("student", hdr_student)):
                r = client.request(method, url, headers=hdrs)
                assert r.status_code in (403, 404), f"{label} {method} {url} -> {r.status_code}"
                r_bypass = client.request(method, f"{url}?legacy=1", headers=hdrs)
                assert r_bypass.status_code in (403, 404), f"{label}+legacy {method} {url} -> {r_bypass.status_code}"

        # 2. 对外落地页 /welcome 与商城页 /v1/store 不包含任何被隔离链接
        for page_url in ("/welcome", "/v1/store"):
            page = client.get(page_url)
            assert page.status_code == 200
            for forbidden_link in (
                "/v1/weekend-plan",
                "/v1/exam-prep",
                "/v1/teacher-battle",
                "/v1/chinese-sprints",
                "/v1/math-sprints",
                "/v1/english-sprints",
                "/v1/classroom-review",
            ):
                assert forbidden_link not in page.text, (page_url, forbidden_link)

        # 3. 线下在用 teacher 仍可访问内部通道（只藏不删）
        t_login = client.post("/login", json={"username": "teacher1", "password": "123456"}).json()["token"]
        client.post(
            "/change-password",
            headers={"Authorization": f"Bearer {t_login}"},
            json={"current_password": "123456", "new_password": "TeacherPass123", "remember": False},
        )
        t_tok = client.post("/login", json={"username": "teacher1", "password": "TeacherPass123"}).json()["token"]
        hdr_teacher = {"Authorization": f"Bearer {t_tok}"}
        assert client.get("/teacher/weekend/lessons", headers=hdr_teacher).status_code == 200
        assert client.get("/v1/weekend-plan", headers=hdr_teacher).status_code == 200

        # 4. K3 一键开关验证：LEGACY_TEACHING_PUBLIC_ACCESS=1 可恢复旧入口
        monkeypatch.setenv("LEGACY_TEACHING_PUBLIC_ACCESS", "1")
        assert client.get("/v1/weekend-plan").status_code == 200


def test_legacy_teaching_routes_remain_accessible_for_teacher_and_admin(tmp_path):
    """正向测试：在默认隔离模式下，线下在用 teacher 与 admin 仍可正常访问保留的 legacy 教学路由。"""
    import os
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    db_path = tmp_path / "legacy_positive.sqlite3"
    script = r'''
from fastapi.testclient import TestClient
from app import app

with TestClient(app) as client:
    for uname, new_pw in (("teacher1", "TeacherPass123"), ("admin", "AdminPass123")):
        t0 = client.post("/login", json={"username": uname, "password": "123456"}).json()["token"]
        assert client.post(
            "/change-password",
            headers={"Authorization": f"Bearer {t0}"},
            json={"current_password": "123456", "new_password": new_pw, "remember": False},
        ).status_code == 200
        tok = client.post("/login", json={"username": uname, "password": new_pw}).json()["token"]
        hdr = {"Authorization": f"Bearer {tok}"}

        urls = (
            (
                "/teacher/weekend/lessons",
                "/teacher/weekend/schedule?subject=数学",
                "/v1/weekend-plan",
                "/v1/classroom-review",
                "/teacher/classroom-reviews/assignments",
            )
            if uname == "teacher1"
            else ("/v1/weekend-plan", "/v1/classroom-review")
        )
        for url in urls:
            r = client.get(url, headers=hdr)
            assert r.status_code == 200, (uname, url, r.status_code, r.text)
        if uname == "admin":
            # admin 可穿透网关直达路由层，由业务 need(u, "teacher") 决定 403 而非网关 404
            assert client.get("/teacher/weekend/lessons", headers=hdr).status_code == 403
'''
    env = os.environ.copy()
    env.update(
        {
            "DATABASE_URL": f"sqlite:///{db_path}",
            "ENABLE_DEMO_SEED": "1",
            "JWT_SECRET": "legacy-pos-jwt-secret-0123456789abcdef0123456789abcdef",
            "PYTHONPATH": str(root),
        }
    )
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=root,
        env=env,
        text=True,
        capture_output=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stdout + "\n" + proc.stderr
