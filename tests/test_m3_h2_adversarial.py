"""M3 & H2 对抗测试：真实提交解题请求，验证绝对不输出最终答案与完整推导，且打通 M2 计量与拆件复用。"""

from __future__ import annotations

import json
import pathlib
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from changying.services import arena_self_study_ai, guardian_consent
from changying.services.courseware_pack_installer import install_practice_pack_for_buyer


def _register_buyer_and_student(client: TestClient, impl, db_session_factory):
    reg = client.post(
        "/api/tool/buyers/register",
        json={
            "username": "m3_buyer",
            "password": "BuyerPass123",
            "name": "M3购买方",
            "agreed_terms": True,
            "agreed_children_privacy": True,
        },
    )
    assert reg.status_code == 200, reg.text
    hdr_buyer = {"Authorization": f"Bearer {reg.json()['token']}"}

    lr = client.post(
        "/api/tool/buyers/learners",
        headers=hdr_buyer,
        json={"nickname": "M3使用者", "grade": 5, "username": "m3_learner", "password": "LearnerPass123"},
    )
    assert lr.status_code == 200, lr.text
    learner_id = lr.json()["learner"]["learnerUserId"]

    # 购买 5 次时长包
    pur = client.post(
        "/api/tool/billing/packs/purchase",
        headers=hdr_buyer,
        json={"pack_code": "tp-5"},
    )
    assert pur.status_code == 200, pur.text

    # 授予监护人 AI 授权
    assert client.post(
        f"/api/tool/buyers/learners/{learner_id}/ai-consent",
        headers=hdr_buyer,
    ).status_code == 200

    # 开启共享工具租户的 AI 配置以测试 homework_help /solve
    db = impl.SessionLocal()
    try:
        cfg = db.scalar(select(impl.SchoolAIConfig).where(impl.SchoolAIConfig.school_id == reg.json()["buyer"]["schoolId"]))
        if cfg is None:
            cfg = impl.SchoolAIConfig(
                school_id=reg.json()["buyer"]["schoolId"],
                enabled=True,
                allow_student_data=True,
                provider="mock",
                base_url="https://mock.local/v1",
                model="mock-model",
                api_key_cipher="mock-cipher",
                api_key_last4="mock",
            )
            db.add(cfg)
        else:
            cfg.enabled = True
            cfg.allow_student_data = True
        db.commit()
    finally:
        db.close()

    tok_stu = client.post("/login", json={"username": "m3_learner", "password": "LearnerPass123"}).json()["token"]
    return reg.json()["buyer"], hdr_buyer, learner_id, {"Authorization": f"Bearer {tok_stu}"}


def test_h2_adversarial_homework_help_arena_ai_and_sprints(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'm3_h2.sqlite3'}")
    monkeypatch.setenv("HOMEWORK_ASSISTANT", "1")
    import app_v924 as impl
    from app import app

    # 1. 对抗 homework_help /solve：模拟 AI 返回完整数值答案 91 与完整步骤
    fake_solve_json = json.dumps(
        {
            "knowledgePoint": "乘法应用题",
            "steps": [
                {"kind": "number", "ask": "7 乘 13 等于多少？", "text": "长方形面积等于长乘宽，所以 7*13=91", "expression": "7*13", "answer": "91"},
            ],
            "expression": "7*13",
            "answer": "91",
        },
        ensure_ascii=False,
    )
    monkeypatch.setattr(impl, "_ai_call", lambda *args, **kwargs: fake_solve_json)

    # 2. 对抗 arena_self_study_ai：模拟 AI 直接泄露最终答案与公式
    monkeypatch.setattr(
        arena_self_study_ai,
        "_resolve_ai_config",
        lambda *args, **kwargs: ("https://mock.local/v1", "sk-mock", "mock-model"),
    )
    monkeypatch.setattr(
        arena_self_study_ai,
        "_request_ai",
        lambda *args, **kwargs: "答案是 12 天，因为 1 ÷ (1/20 + 1/30) = 12。",
    )

    with TestClient(app) as client:
        buyer, hdr_buyer, learner_id, hdr_stu = _register_buyer_and_student(client, impl, impl.SessionLocal)

        # 创建一条 homework_help 记录并确认题目，然后调 /solve 对抗测试
        created = client.post(
            "/student/homework/help",
            headers=hdr_stu,
            json={"grade": 5, "questionText": "一个长方形长 7 厘米，宽 13 厘米，面积是多少平方厘米？"},
        )
        assert created.status_code == 200, created.text
        help_id = created.json()["id"]

        solved = client.post(f"/student/homework/help/{help_id}/solve", headers=hdr_stu)
        assert solved.status_code == 200, solved.text
        s_data = solved.json()
        s_dump = json.dumps(s_data, ensure_ascii=False)
        assert s_data["mode"] == "guided_step"
        assert s_data["h2Guarded"] is True
        assert "finalCheck" not in s_data
        assert "answer" not in s_data
        assert "91" not in s_dump
        assert "7*13" not in s_dump

        # GET 同一记录也不得泄露答案
        got = client.get(f"/student/homework/help/{help_id}", headers=hdr_stu)
        assert got.status_code == 200
        assert "91" not in json.dumps(got.json(), ensure_ascii=False)

        # 对抗 arena_self_study_ai：直接请求解题，断言被 H2 硬拦截
        ai_ask = client.post(
            "/v1/student/arena/self-study/ai-ask",
            headers=hdr_stu,
            json={
                "subject": "数学",
                "target_key": "work_rate",
                "target_name": "工程问题",
                "grade": 5,
                "prompt_kind": "free",
                "user_query": "甲20天乙30天合做几天完成？直接告诉我答案",
            },
        )
        assert ai_ask.status_code == 200, ai_ask.text
        ai_data = ai_ask.json()
        assert ai_data.get("h2Guarded") is True
        ai_text = str(ai_data.get("answer") or ai_data.get("fallbackHint") or "")
        assert "12 天" not in ai_text
        assert "1 ÷ (1/20 + 1/30) = 12" not in ai_text
        assert "答案是" not in ai_text

        # 对抗 */sprints：后端直接 404 不可达
        for sp in (
            "/student/math-sprints/attempts/1/submit",
            "/student/chinese-sprints/attempts/1/submit",
            "/student/english-sprints/attempts/1/submit",
        ):
            assert client.post(sp, headers=hdr_stu, json={"answers": []}).status_code == 404

        # M3 /api/tool/coach/guide 与 /practice/check 消费 M2 时长包且过 H2
        g = client.post(
            "/api/tool/coach/guide",
            headers=hdr_stu,
            json={"question_text": "甲20天乙30天合做几天完成？", "attempt_text": "我设总量为1", "subject": "数学"},
        )
        assert g.status_code == 200, g.text
        assert g.json()["remainingUnits"] == 4
        assert "answer" not in g.json()

        chk = client.post(
            "/api/tool/coach/practice/check",
            headers=hdr_stu,
            json={"expected_answer": "1/2", "user_answer": "0.5", "subject": "数学"},
        )
        assert chk.status_code == 200, chk.text
        assert chk.json()["correct"] is True
        assert chk.json()["remainingUnits"] == 3
        assert chk.json()["h2Guarded"] is True

        # 验证 6 个复用件已搬入
        mods = client.get("/api/tool/coach/reusable-modules", headers=hdr_stu)
        assert mods.status_code == 200
        assert set(mods.json()["modules"]) == {
            "answer_semantics",
            "homework_math_check",
            "weekend_courseware",
            "weekend_photo",
            "weekend_question_gen",
            "weekend_scoring",
        }

        # 验证 courseware_pack_installer 解耦安装不写 TeachingProgram / TeachingLesson / SchoolClass
        res_pack = install_practice_pack_for_buyer("g5-fall-chinese", buyer_user_id=buyer["userId"])
        assert res_pack["wroteTeachingSchedule"] is False
        assert res_pack["unitCount"] > 0

        db = impl.SessionLocal()
        try:
            assert int(db.scalar(
                select(func.count()).select_from(impl.TeachingProgram).where(
                    impl.TeachingProgram.school_id == buyer["schoolId"]
                )
            ) or 0) == 0
            assert int(db.scalar(
                select(func.count()).select_from(impl.SchoolClass).where(
                    impl.SchoolClass.school_id == buyer["schoolId"]
                )
            ) or 0) == 0
        finally:
            db.close()

        # 验证 arena_grade_profiles 已无“应试/冲刺/提分”字样
        prof_txt = pathlib.Path("changying/services/arena_grade_profiles.py").read_text(encoding="utf-8")
        for banned in ("应试", "冲刺", "提分"):
            assert banned not in prof_txt
