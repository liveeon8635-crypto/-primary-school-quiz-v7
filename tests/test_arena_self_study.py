# -*- coding: utf-8 -*-
"""Unit and integration tests for Arena Self-Study Mechanism (超本级自学机制).

Covers:
1. build_self_study_card: 零空页 (1-6 年级全覆盖，三段式结构完整), 2道确定性例题与正式题池严格隔离 (exclude_ids), 低年级 ttsText.
2. AI 启发式辅导: 未授权/无Key/超额 返回 {"available":False,"reason":..,"fallbackHint":..}，不抛 500.
3. 鉴权与 API 路由: GET card, POST complete, POST ai-ask, GET summary.
4. 发奖与幂等: complete 不给分, 只有测试通过 (>=80% 或 sprint L1+) 才 +2 分且幂等 (重复通过不重复发奖).
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import pytest

from changying.services import arena_self_study as ss
from changying.services import arena_self_study_ai as ss_ai
from changying.services import math_builtin_map as mbm
from changying.services import chinese_builtin_map as cbm
from changying.services import english_builtin_map as ebm

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("arena_self_study_test_helpers", ROOT / "tests" / "test_homework_solve.py")
helpers = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = helpers
spec.loader.exec_module(helpers)


def test_self_study_card_zero_empty_page_and_structure():
    """验证 1-6 年级三科自学导读卡零空页，三段式结构完整，且低年级带 ttsText."""
    # 数学 1-6 年级
    for g in range(1, 7):
        nodes = mbm.get_builtin_math_map(g)["nodes"]
        assert len(nodes) > 0, f"Math grade {g} has no nodes"
        first_node = nodes[0]
        card = ss.build_self_study_card("数学", "map", first_node["key"], g)
        assert card["subject"] == "数学"
        assert card["targetKey"] == first_node["key"]
        assert "guide" in card and card["guide"]["concept"]
        assert isinstance(card["guide"]["pitfalls"], list) and len(card["guide"]["pitfalls"]) > 0
        assert len(card["examples"]) == 2
        for ex in card["examples"]:
            assert ex["text"] and ex["answer"] and ex["explanation"]
        assert "prereqs" in card
        if g <= 2:
            assert card.get("ttsText"), f"Math grade {g} should have ttsText"

    # 语文 1-6 年级
    for g in range(1, 7):
        nodes = cbm.get_map_blueprint(g)["nodes"]
        assert len(nodes) > 0, f"Chinese grade {g} has no nodes"
        card = ss.build_self_study_card("语文", "map", nodes[0]["key"], g)
        assert len(card["examples"]) == 2
        assert card["guide"]["concept"]
        if g <= 2:
            assert card.get("ttsText")

    # 英语 3-6 年级
    for g in range(3, 7):
        nodes = ebm.get_map_blueprint(g)["nodes"]
        assert len(nodes) > 0
        card = ss.build_self_study_card("英语", "map", nodes[0]["key"], g)
        assert len(card["examples"]) == 2
        assert card["guide"]["concept"]


def test_examples_isolated_from_official_question_pool():
    """验证自学导读示范例题使用 exclude_ids 与正式题池隔离，且种子确定性."""
    card1 = ss.build_self_study_card("数学", "map", "G6-M1-1", 6)
    card2 = ss.build_self_study_card("数学", "map", "G6-M1-1", 6)
    # 确定性种子生成相同例题
    assert [e["id"] for e in card1["examples"]] == [e["id"] for e in card2["examples"]]

    ex_ids = {e["id"] for e in card1["examples"]}
    assert len(ex_ids) == 2

    # 使用 generate_node_questions 排除这些例题
    official_pool = mbm.generate_node_questions("G6-M1-1", 5, exclude_ids=ex_ids, seed=42)
    official_ids = {q["id"] for q in official_pool}
    assert official_ids.isdisjoint(ex_ids), "Official quiz pool contained excluded example IDs!"


def test_ai_tutor_degradation_not_500():
    """验证 AI 辅导在未授权/超额/无Key时降级返回 available=False 与 fallbackHint，不抛异常."""
    res = ss_ai.ask_self_study_tutor(
        db=None,
        implementation=None,
        user=None,
        subject="数学",
        target_kind="map",
        target_key="G6-M1-1",
        target_name="分数乘法核心算理",
        grade=6,
        prompt_kind="life_example",
    )
    assert isinstance(res, dict)
    assert res.get("available") is False
    assert res.get("fallbackHint")
    assert "生活" in res["fallbackHint"]

    # 测试为什么需要这一步
    res_why = ss_ai.ask_self_study_tutor(
        db=None,
        implementation=None,
        user=None,
        subject="数学",
        target_kind="map",
        target_key="G6-M1-1",
        target_name="分数乘法核心算理",
        grade=6,
        prompt_kind="why_step",
    )
    assert res_why.get("available") is False
    assert res_why.get("fallbackHint")

    # 测试易错点
    res_pitfall = ss_ai.ask_self_study_tutor(
        db=None,
        implementation=None,
        user=None,
        subject="数学",
        target_kind="map",
        target_key="G6-M1-1",
        target_name="分数乘法核心算理",
        grade=6,
        prompt_kind="common_pitfall",
    )
    assert res_pitfall.get("available") is False
    assert res_pitfall.get("fallbackHint")


SELF_STUDY_FLOW = r'''
with TestClient(app) as client:
    th, sh, sid, school_id = setup(client)
    with legacy.SessionLocal() as db:
        stu = legacy.User(
            school_id=school_id,
            username="stu_self_study_1",
            name="自学探索生",
            role="student",
            grade=5,
            password_hash=legacy.hash_password("123456"),
        )
        db.add(stu)
        db.commit()
        stu_id = int(stu.id)

    stu_token = login_and_change(client, "stu_self_study_1", "123456", "StudentSelf123")
    headers = {"Authorization": f"Bearer {stu_token}"}

    # 1. 鉴权测试: 未登录不可访问
    unauth_resp = client.get("/v1/student/arena/self-study/card?subject=数学&target_kind=map&target_key=G6-M1-1")
    assert unauth_resp.status_code == 401

    # 2. 正常获取卡片 (六年级超本级自学)
    card_resp = client.get(
        "/v1/student/arena/self-study/card?subject=数学&target_kind=map&target_key=G6-M1-1&grade=6",
        headers=headers,
    )
    assert card_resp.status_code == 200
    c_json = card_resp.json()
    assert c_json.get("card") and c_json["card"]["targetKey"] == "G6-M1-1"

    # 3. AI 辅导接口不抛 500
    ai_resp = client.post(
        "/v1/student/arena/self-study/ai-ask",
        headers=headers,
        json={
            "subject": "数学",
            "target_kind": "map",
            "target_key": "G6-M1-1",
            "target_name": "分数乘法核心算理",
            "prompt_kind": "life_example",
        },
    )
    assert ai_resp.status_code == 200
    ai_json = ai_resp.json()
    assert "available" in ai_json and "fallbackHint" in ai_json

    # 4. 点"我学会了"完成自学: 记录自学状态，但不发积分 (reward_claimed=0)
    comp_resp = client.post(
        "/v1/student/arena/self-study/complete",
        headers=headers,
        json={"subject": "数学", "target_kind": "map", "target_key": "G6-M1-1", "target_grade": 6},
    )
    assert comp_resp.status_code == 200
    assert comp_resp.json().get("status") == "completed"

    # 查询 summary
    sum_resp = client.get("/v1/student/arena/self-study/summary?subject=数学", headers=headers)
    assert sum_resp.status_code == 200
    s_items = sum_resp.json().get("items", [])
    matched = [it for it in s_items if it["target_key"] == "G6-M1-1"]
    assert len(matched) == 1
    assert matched[0]["status"] == "completed"
    assert matched[0]["reward_claimed"] == 0

    # 此时学生自学奖励日志应为 0（complete 不给分）
    with legacy.SessionLocal() as db:
        PL = legacy.PointLedger
        logs_init = db.query(PL).filter(
            PL.student_id == stu_id,
            PL.source == "self_study",
        ).all()
        assert len(logs_init) == 0

    # 5. 模拟微测提交（答对 5 题，100% 满分通过）
    quiz_init = client.post("/student/math-star-map/nodes/G6-M1-1/quiz", headers=headers)
    assert quiz_init.status_code == 200, quiz_init.text
    q_data = quiz_init.json()
    questions = q_data["questions"]

    # 查出正确答案并提交
    with legacy.SessionLocal() as db:
        t_quizzes = legacy.Base.metadata.tables["math_node_quizzes"]
        q_rows = db.execute(
            t_quizzes.select().where(
                t_quizzes.c.id == q_data["quizId"]
            )
        ).first()
        raw_qs = json.loads(q_rows.items_json)
        ans_map = {q["id"]: q["answer"] for q in raw_qs}

    answers = []
    for q in raw_qs:
        if q["questionType"] in ("single_choice", "true_false"):
            answers.append({"question_id": q["id"], "selected_index": q["correctIndex"]})
        else:
            answers.append({"question_id": q["id"], "text_answer": str(q["answer"])})

    sub_resp = client.post(
        "/student/math-star-map/nodes/G6-M1-1/quiz/submit",
        headers=headers,
        json={"quiz_id": q_data["quizId"], "answers": answers, "elapsed_seconds": 15},
    )
    assert sub_resp.status_code == 200, (sub_resp.status_code, sub_resp.text)
    sub_json = sub_resp.json()
    assert sub_json.get("litUp") is True or sub_json.get("accuracy", 0) >= 80

    # 检查自学记录的 reward_claimed 是否已置为 1
    sum_resp2 = client.get("/v1/student/arena/self-study/summary?subject=数学", headers=headers)
    matched2 = [it for it in sum_resp2.json().get("items", []) if it["target_key"] == "G6-M1-1"]
    assert matched2[0]["reward_claimed"] == 1

    with legacy.SessionLocal() as db:
        PL = legacy.PointLedger
        logs = db.query(PL).filter(
            PL.student_id == stu_id,
            PL.source == "self_study",
        ).all()
        # 确认 source="self_study" 的积分日志恰好 1 条，且分数为 2
        assert len(logs) == 1
        assert logs[0].points == 2

    # 6. 幂等性测试: 再次提交微测，自学积分不会重复发放
    quiz_init2 = client.post("/student/math-star-map/nodes/G6-M1-1/quiz", headers=headers)
    q_data2 = quiz_init2.json()
    with legacy.SessionLocal() as db:
        t_quizzes = legacy.Base.metadata.tables["math_node_quizzes"]
        q_rows2 = db.execute(
            t_quizzes.select().where(
                t_quizzes.c.id == q_data2["quizId"]
            )
        ).first()
        raw_qs2 = json.loads(q_rows2.items_json)
        ans_map2 = {q["id"]: q["answer"] for q in raw_qs2}

    answers2 = []
    for q in raw_qs2:
        if q["questionType"] in ("single_choice", "true_false"):
            answers2.append({"question_id": q["id"], "selected_index": q["correctIndex"]})
        else:
            answers2.append({"question_id": q["id"], "text_answer": str(q["answer"])})
    sub_resp2 = client.post(
        "/student/math-star-map/nodes/G6-M1-1/quiz/submit",
        headers=headers,
        json={"quiz_id": q_data2["quizId"], "answers": answers2, "elapsed_seconds": 15},
    )
    assert sub_resp2.status_code == 200

    with legacy.SessionLocal() as db:
        PL = legacy.PointLedger
        logs_after = db.query(PL).filter(
            PL.student_id == stu_id,
            PL.source == "self_study",
        ).all()
        # 仍然恰好 1 条，完全幂等！
        assert len(logs_after) == 1
print("OK")
'''


def test_api_auth_and_flow(tmp_path: Path):
    helpers.run_isolated(tmp_path, helpers.COMMON + SELF_STUDY_FLOW, {})
