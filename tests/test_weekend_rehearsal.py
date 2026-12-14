from __future__ import annotations

import importlib.util
import json
import pytest
import sys
import threading
from pathlib import Path

from changying.services import weekend_rehearsal as rehearsal

ROOT = Path(__file__).resolve().parents[1]
REHEARSAL_COURSEWARE_HELPERS = r'''
def seed_rehearsal_courseware(lesson_id, school_id, teacher_id, stage_numbers):
    from datetime import datetime
    from sqlalchemy import insert, select, update
    from changying.services.weekend_course_types import course_type_for, practice_stage
    from changying.web.weekend_courseware import (
        items_of,
        practice_courseware_sources,
        register_courseware_table,
        stage_pages,
    )

    table = register_courseware_table(legacy)
    with legacy.SessionLocal() as db:
        lesson = db.scalar(select(legacy.TeachingLesson).where(
            legacy.TeachingLesson.id == lesson_id,
            legacy.TeachingLesson.school_id == school_id,
        ))
        courseware_row = db.execute(select(table).where(
            table.c.lesson_id == lesson_id,
            table.c.school_id == school_id,
        )).first()
        items = items_of(courseware_row) if courseware_row is not None else []
        present_stages = {
            int(item.get("stage") or 0)
            for item in items
            if isinstance(item, dict)
        }
        course_type = course_type_for(db, legacy, lesson) or "general"
        practice_no = practice_stage(course_type)
        for stage_no in stage_numbers:
            if int(stage_no) in present_stages:
                continue
            practice_sources = (
                practice_courseware_sources(legacy, db, lesson, teacher_id)
                if int(stage_no) == practice_no
                else []
            )
            source_pages = (
                [text for text, _binding in practice_sources]
                if int(stage_no) == practice_no
                else stage_pages(lesson, int(stage_no), course_type)
            )
            page_specs = (
                list(enumerate(source_pages))
                if source_pages
                else (
                    []
                    if int(stage_no) == practice_no
                    else [(None, f"第{stage_no}环节课件：观察当前页面内容，并说出判断依据。")]
                )
            )
            for page_index, page_text in page_specs:
                text = str(page_text or f"第{stage_no}环节课件：观察当前页面内容，并说出判断依据。")
                item = {
                    "stage": int(stage_no),
                    "page": page_index,
                    "kind": "slide",
                    "status": "approved",
                    "pageText": text,
                    "approvedPageText": text,
                    "approved": {
                        "title": f"第{stage_no}环节课件",
                        "slides": [{"heading": f"第{stage_no}环节", "body": [text]}],
                    },
                }
                if page_index is not None and int(stage_no) == practice_no:
                    item["approvedAnswerBinding"] = practice_sources[page_index][1]
                items.append(item)
        values = {
            "kind": "multi",
            "stage_no": min(stage_numbers),
            "status": "approved",
            "params_json": json.dumps({"version": 2, "items": items}, ensure_ascii=False),
            "approved_json": None,
            "approved_stage": None,
            "template_id": None,
            "live_json": "{}",
            "updated_at": datetime.utcnow(),
        }
        if courseware_row is None:
            db.execute(insert(table).values(
                school_id=school_id,
                lesson_id=lesson_id,
                teacher_id=teacher_id,
                **values,
            ))
        else:
            db.execute(update(table).where(
                table.c.id == courseware_row.id,
            ).values(**values))
        db.commit()


def finish_rehearsal_stage(client, headers, session_path, session):
    while True:
        stage_no = int(session["current_stage"])
        remaining = [
            item for item in session["courseware_progress"]["remaining"]
            if int(item["stage"]) == stage_no
        ]
        if not remaining:
            return session
        pending_page = remaining[0]
        current = session.get("current_courseware") or {}
        if (
            int(current.get("page_index", -1)) != int(pending_page["page_index"])
            or int(current.get("slide_index") or 0) != int(pending_page.get("slide_index") or 0)
        ):
            changed = client.post(
                session_path + "/courseware-page",
                headers=headers,
                json={
                    "pageIndex": pending_page["page_index"],
                    "slideIndex": pending_page.get("slide_index") or 0,
                },
            )
            assert changed.status_code == 200, changed.text
            session = changed.json()
        reply = client.post(
            session_path + "/reply",
            headers=headers,
            json={"text": "请结合当前显示的课件页说明你的依据。"},
        )
        assert reply.status_code == 200, reply.text
        session = reply.json()["session"]


def advance_rehearsal_to(client, headers, session_path, session, target_stage):
    while int(session["current_stage"]) < int(target_stage):
        session = finish_rehearsal_stage(client, headers, session_path, session)
        next_stage = int(session["current_stage"]) + 1
        changed = client.post(
            session_path + "/stage",
            headers=headers,
            json={"stage": next_stage},
        )
        assert changed.status_code == 200, changed.text
        session = changed.json()
    return session


def finish_rehearsal_courseware(client, headers, session_path, session):
    for stage_no in range(1, len(session["stages"]) + 1):
        if int(session["current_stage"]) != stage_no:
            changed = client.post(
                session_path + "/stage",
                headers=headers,
                json={"stage": stage_no},
            )
            assert changed.status_code == 200, changed.text
            session = changed.json()
        session = finish_rehearsal_stage(client, headers, session_path, session)
    return session
'''
spec = importlib.util.spec_from_file_location("weekend_rehearsal_helpers", ROOT / "tests" / "test_homework_solve.py")
helpers = importlib.util.module_from_spec(spec)
sys.modules["weekend_rehearsal_helpers"] = helpers
spec.loader.exec_module(helpers)


def test_service_requires_configured_ai_for_every_classroom_turn():
    before = len(rehearsal._SESSIONS)
    with pytest.raises(rehearsal.RehearsalAIUnavailable, match="未配置或未获授权"):
        rehearsal.start_rehearsal(
            school_id=10,
            teacher_id=20,
            grade=5,
            lesson={
                "id": 4,
                "subject": "数学",
                "title": "分数比较",
                "core_target": "同分母分数比较",
                "teacher_plan": "先比较3/8和5/8的分母，再讨论分子。",
            },
        )
    assert len(rehearsal._SESSIONS) == before


def test_approved_image_only_courseware_remains_reviewable():
    review_status, review_items = rehearsal._courseware_review(
        [{
            "stage": 1,
            "page": 0,
            "status": "approved",
            "approved_is_current": True,
            "page_text": "",
            "content": {},
            "display_courseware": {
                "kind": "slide",
                "params": {
                    "slides": [{
                        "figure": {
                            "type": "uploaded_image",
                            "data_url": "data:image/png;base64,YWJj",
                        },
                    }],
                },
            },
        }],
        1,
    )

    assert review_status == "已审核通过"
    assert review_items[0]["label"] == "已审核通过"
    assert review_items[0]["has_displayable_courseware"] is True


def test_rehearsal_discards_reply_when_student_role_changes_mid_request():
    ai_started = threading.Event()
    release_ai = threading.Event()
    errors = []

    def ai_call(prompt, timeout=90):
        if "只返回 JSON" in prompt:
            ai_started.set()
            release_ai.wait(timeout=3)
            return json.dumps({"studentText": "我试着按原来的学生角色回答。"}, ensure_ascii=False)
        return "我看到本课材料，想先试着回答。"

    session = rehearsal.start_rehearsal(
        school_id=91001,
        teacher_id=91002,
        grade=5,
        lesson={
            "id": 91003,
            "subject": "数学",
            "title": "角色切换竞态",
            "teacher_plan": "先比较两个同分母分数，再说明依据。",
        },
        llm_call=ai_call,
    )
    session_id = session["session_id"]

    def send_teacher_turn():
        try:
            rehearsal.teacher_reply(
                session_id,
                "请结合题目说明比较依据。",
                91001,
                91002,
                ai_call,
            )
        except Exception as exc:
            errors.append(exc)

    worker = threading.Thread(target=send_teacher_turn)
    worker.start()
    assert ai_started.wait(timeout=3)
    changed = rehearsal.change_student_role(
        session_id,
        "misconception",
        91001,
        91002,
        lambda prompt, timeout=90: "为什么要先看分母是否相同？",
    )
    release_ai.set()
    worker.join(timeout=3)
    assert not worker.is_alive()
    assert len(errors) == 1 and isinstance(errors[0], ValueError)
    assert changed["student_role"] == "misconception"
    current = rehearsal.get_rehearsal(session_id, 91001, 91002)
    assert all(message["role"] != "teacher" for message in current["messages"])
    assert current["messages"][-1]["profile"] == "misconception"
    rehearsal._SESSIONS.pop(session_id, None)


def test_slow_rehearsal_ai_does_not_block_other_sessions():
    ai_started = threading.Event()
    release_ai = threading.Event()
    errors = []
    call_count = 0
    call_count_lock = threading.Lock()

    def slow_ai_call(prompt, timeout=90):
        nonlocal call_count
        with call_count_lock:
            call_count += 1
            current_call = call_count
        if current_call == 2:
            ai_started.set()
            release_ai.wait(timeout=3)
        return "我看到本课材料，想先试着回答。"

    first = rehearsal.start_rehearsal(
        school_id=91011,
        teacher_id=91012,
        grade=5,
        lesson={
            "id": 91013,
            "subject": "数学",
            "title": "慢速 AI 隔离",
            "teacher_plan": "先比较两个同分母分数，再说明依据。",
        },
        llm_call=slow_ai_call,
    )
    second = rehearsal.start_rehearsal(
        school_id=91021,
        teacher_id=91022,
        grade=5,
        lesson={
            "id": 91023,
            "subject": "数学",
            "title": "独立会话",
            "teacher_plan": "观察长方形的长和宽，再计算周长。",
        },
        llm_call=lambda prompt, timeout=90: "我看到这道长方形题，想先找出长和宽。",
    )
    first_id = first["session_id"]
    second_id = second["session_id"]

    def advance_first_session():
        try:
            rehearsal.advance_stage(first_id, 2, 91011, 91012, slow_ai_call)
        except Exception as exc:
            errors.append(exc)

    worker = threading.Thread(target=advance_first_session)
    worker.start()
    assert ai_started.wait(timeout=3)
    other_session = rehearsal.get_rehearsal(second_id, 91021, 91022)
    release_ai.set()
    worker.join(timeout=3)

    assert not worker.is_alive()
    assert not errors
    assert other_session["lesson_title"] == "独立会话"
    rehearsal._SESSIONS.pop(first_id, None)
    rehearsal._SESSIONS.pop(second_id, None)


def test_rehearsal_report_keeps_latest_teacher_turn_when_transcript_is_long():
    captured_prompts = []

    def ai_call(prompt, timeout=90):
        if "clarityScore" in prompt:
            captured_prompts.append(prompt)
            return json.dumps({
                "overallScore": 80,
                "clarityScore": 80,
                "pacingScore": 80,
                "accuracyScore": None,
                "strengths": [],
                "improvements": [],
                "sampleScripts": [],
            }, ensure_ascii=False)
        return "我看到本课材料，想先试着回答。"

    session = rehearsal.start_rehearsal(
        school_id=91011,
        teacher_id=91012,
        grade=5,
        lesson={
            "id": 91013,
            "subject": "数学",
            "title": "长对话报告",
            "teacher_plan": "先比较两个同分母分数，再说明依据。",
        },
        llm_call=ai_call,
    )
    session_id = session["session_id"]
    state = rehearsal._SESSIONS[session_id]
    state["messages"] = [
        {"role": "teacher", "stage": 1, "text": f"较早对话第{index}轮。" + "较早材料。" * 80}
        for index in range(60)
    ]
    state["messages"].append({
        "role": "teacher",
        "stage": 1,
        "text": "报告必须保留的最后一条教师发言：请学生解释比较依据。",
    })
    report = rehearsal.finish_and_report(session_id, 91011, 91012, ai_call)
    assert report["report"]["overallScore"] == 80
    assert "报告必须保留的最后一条教师发言" in captured_prompts[0]
    assert "older_messages_omitted" in captured_prompts[0]
    rehearsal._SESSIONS.pop(session_id, None)


def test_rehearsal_lifecycle_uses_student_simulation_and_report():
    assistant_turn = 0
    prompts = []

    def mock_llm(prompt, timeout):
        nonlocal assistant_turn
        prompts.append(prompt)
        if "studentText" in prompt:
            return json.dumps({
                "studentText": "我觉得两个分母都是8，比较3和5就能知道哪个分数大。",
            }, ensure_ascii=False)
        if "clarityScore" in prompt:
            return json.dumps({
                "overallScore": 82,
                "clarityScore": 84,
                "pacingScore": 80,
                "accuracyScore": None,
                "strengths": ["结合分母相同这一条件进行了讲解"],
                "improvements": ["继续结合题目条件讲解"],
                "sampleScripts": [{"situation": "引导比较分数", "script": "分母相同的情况下，可以先观察哪个数？"}],
            }, ensure_ascii=False)
        assistant_turn += 1
        return f"我看到这节课要比较3/8和5/8，我想先看看它们的分母是不是一样。{assistant_turn}"

    session = rehearsal.start_rehearsal(
        school_id=10,
        teacher_id=20,
        grade=5,
        lesson={
            "id": 4,
            "subject": "数学",
            "title": "分数比较",
            "core_target": "同分母分数比较",
            "teacher_plan": "先复习分母相同的分数，再比较3/8和5/8。",
        },
        questions=[{"stage": "4", "stem": "比较 3/8 和 5/8"}],
        llm_call=mock_llm,
    )
    sid = session["session_id"]
    assert session["current_stage"] == 1
    assert len(session["stages"]) == 7
    assert session["messages"][0]["role"] == "student"
    assert session["messages"][0]["source"] == "ai"
    for wrong_school, wrong_teacher in ((11, 20), (10, 21)):
        with pytest.raises(KeyError):
            rehearsal.get_rehearsal(sid, wrong_school, wrong_teacher)
    rehearsal.advance_stage(sid, 4, 10, 20, mock_llm)
    session = rehearsal.get_rehearsal(sid, 10, 20)
    assert session["current_stage"] == 4
    result = rehearsal.teacher_reply(sid, "先找出分母相同，再比较分子。", 10, 20, mock_llm)
    assert len(result["studentText"]) <= 160
    assert result["source"] == "ai"
    assert result["session"]["messages"][-1]["role"] == "student"
    assert "mock_submissions" not in result["session"]
    finished = rehearsal.finish_and_report(sid, 10, 20, mock_llm)
    assert finished["status"] == "finished"
    assert {"overallScore", "clarityScore", "pacingScore", "accuracyScore", "strengths", "improvements", "sampleScripts"} <= finished["report"].keys()
    assert finished["report"]["accuracyScore"] is None
    report_prompt = prompts[-1]
    assert "material_used_for_simulation" in report_prompt
    assert "courseware_review_status" in report_prompt
    assert "同分母分数比较" in report_prompt
    rehearsal._SESSIONS.pop(sid, None)


def test_stage_opening_uses_course_material_without_inventing_student_answers():
    calls = []

    def mock_llm(prompt, timeout):
        calls.append(prompt)
        return f"我注意到题目里是3/8和5/8，分母好像相同。{len(calls)}"

    lesson = {
        "id": 45,
        "subject": "数学",
        "title": "分数比较",
        "core_target": "## 同分母分数比较\n课程定位与节奏分配（120分钟）",
        "teacher_plan": "比较3/8和5/8，先检查两个分数的分母",
    }
    stem = "比较 3/8 和 5/8，哪个分数大？请说明理由。"
    session = rehearsal.start_rehearsal(
        school_id=10,
        teacher_id=20,
        grade=5,
        lesson=lesson,
        questions=[{"stem": stem}],
        llm_call=mock_llm,
    )
    first_text = session["messages"][0]["text"]
    assert session["messages"][0]["role"] == "student"
    assert session["messages"][0]["source"] == "ai"
    assert "3/8和5/8" in first_text
    assert len(first_text) <= 120
    assert all(token not in first_text for token in ("#", "分钟", "在自己的设备上独立完成"))
    assert "扮演一名模拟学生" in calls[0]

    session = rehearsal.advance_stage(session["session_id"], 4, 10, 20, mock_llm)
    message = session["messages"][-1]
    assert message["role"] == "student"
    assert message["source"] == "ai"
    assert len(message["text"]) <= 120
    assert message["text"] != first_text
    assert all(token not in message["text"] for token in ("#", "分钟", "在自己的设备上独立完成"))
    assert "mock_submissions" not in session
    assert len(calls) == 2


def test_every_course_stage_prompt_includes_subject_goal_and_lesson_material():
    courses = (
        ("math", "数学", "分数等分比较"),
        ("reading", "语文", "春游短文人物心情"),
        ("writing", "语文", "秋天校园观察片段"),
        ("english", "英语", "At the zoo 核心词汇"),
    )
    for course_type, subject, material in courses:
        prompts = []
        assistant_turn = 0

        def mock_llm(prompt, timeout):
            nonlocal assistant_turn
            prompts.append(prompt)
            assistant_turn += 1
            return f"我在材料里看到{material[:8]}，想知道这部分怎么和今天的内容联系起来。{assistant_turn}"

        lesson = {
            "id": 80,
            "course_type": course_type,
            "subject": subject,
            "title": f"{material}主题课",
            "core_target": material,
            "teacher_plan": f"围绕{material}逐步讲解",
            "reading_plan": json.dumps([{"title": material, "text": f"请结合{material}完成阅读"}], ensure_ascii=False),
            "writing_plan": f"围绕{material}进行表达练习",
            "examples_json": json.dumps([{"stem": f"结合{material}说一说"}], ensure_ascii=False),
            "closure_training": f"回顾{material}并完成巩固",
        }
        stages = rehearsal.stages_for(course_type)
        session = rehearsal.start_rehearsal(
            school_id=10,
            teacher_id=20,
            grade=5,
            lesson=lesson,
            stages=stages,
            questions=[{"stem": f"请说明{material}", "knowledge": material}],
            llm_call=mock_llm,
        )
        assert len(session["stages"]) == len(stages)
        for stage in stages[1:]:
            session = rehearsal.advance_stage(session["session_id"], stage["no"], 10, 20, mock_llm)
        if course_type == "math":
            assert len(session["stages"]) == 7
            assert session["current_stage"] == 7
        assistant_messages = [message for message in session["messages"] if message["role"] == "student"]
        assert all(message["source"] == "ai" for message in assistant_messages)
        assert len(assistant_messages) == len(stages)
        assert len({message["text"] for message in assistant_messages}) == len(stages)
        assert all(message["profile"] == "engaged" for message in assistant_messages)
        assert len(prompts) >= len(stages)
        for stage in stages:
            stage_prompt = next(prompt for prompt in prompts if f"当前教学环节：{stage['name']}" in prompt)
            assert f"学科：{subject}" in stage_prompt
            assert f"环节目标：{stage['goal']}" in stage_prompt
            assert material in stage_prompt
            assert "扮演一名模拟学生" in stage_prompt


def test_ai_failure_does_not_advance_stage_or_leave_partial_teacher_turn():
    lesson = {
        "id": 91,
        "course_type": "math",
        "subject": "数学",
        "title": "同分母分数比较",
        "core_target": "同分母分数比较",
        "teacher_plan": "观察两个分数的分母，并说明比较依据。",
    }
    def mock_llm(prompt, timeout):
        return "本节目标是同分母分数比较，可以从课件中的比较条件开始。"

    session = rehearsal.start_rehearsal(
        school_id=10,
        teacher_id=20,
        grade=5,
        lesson=lesson,
        stages=rehearsal.stages_for("math"),
        llm_call=mock_llm,
    )
    sid = session["session_id"]
    before = rehearsal.get_rehearsal(sid, 10, 20)
    with pytest.raises(rehearsal.RehearsalAIUnavailable):
        rehearsal.advance_stage(sid, 2, 10, 20, lambda prompt, timeout: (_ for _ in ()).throw(RuntimeError("offline")))
    after = rehearsal.get_rehearsal(sid, 10, 20)
    assert after["current_stage"] == before["current_stage"]
    assert after["messages"] == before["messages"]
    assert after["stage_timings"] == before["stage_timings"]

    def malformed_reply(prompt, timeout):
        return '{"studentText":""}'

    with pytest.raises(rehearsal.RehearsalAIUnavailable):
        rehearsal.teacher_reply(
            sid,
            "请继续结合材料说明。",
            10,
            20,
            malformed_reply,
        )
    after_reply = rehearsal.get_rehearsal(sid, 10, 20)
    assert not any(message["role"] == "teacher" for message in after_reply["messages"])


def test_missing_stage_material_pauses_student_simulation_and_rejects_teacher_turn():
    prompts = []
    session = rehearsal.start_rehearsal(
        school_id=10,
        teacher_id=20,
        grade=5,
        lesson={
            "id": 92,
            "course_type": "math",
            "subject": "数学",
            "title": "标题不能代替本环节课件",
            "examples_json": json.dumps(["用分数比较例题回顾"], ensure_ascii=False),
        },
        stages=rehearsal.stages_for("math"),
        llm_call=lambda prompt, timeout: "我先回想一下前面学过的内容。",
    )
    assert session["messages"] == []
    assert session["stages"][0]["material_status"] == "本环节缺少可用内容"

    session = rehearsal.advance_stage(
        session["session_id"], 3, 10, 20,
        lambda prompt, timeout: prompts.append(prompt) or "我看到这道例题里有两个分数。",
    )
    assert "用分数比较例题回顾" in session["stages"][2]["material"]
    assert session["messages"][-1]["role"] == "student"

    session = rehearsal.advance_stage(session["session_id"], 4, 10, 20, lambda prompt, timeout: prompts.append(prompt) or "不应生成")
    assert session["stages"][3]["material"] == ""
    assert session["messages"][-1]["stage"] == 3

    session = rehearsal.advance_stage(
        session["session_id"], 2, 10, 20,
        lambda prompt, timeout: prompts.append(prompt) or "我开始理解了，还想继续看看例题。",
    )
    assert session["messages"][-1]["stage"] == 3
    assert session["stages"][1]["material_status"] == "本环节缺少可用内容"

    with pytest.raises(ValueError, match="本环节没有可供预演"):
        rehearsal.teacher_reply(
            session["session_id"],
            "请先观察课件上的关键词。",
            10,
            20,
            lambda prompt, timeout: prompts.append(prompt) or "模拟学生回答",
        )
    assert rehearsal.get_rehearsal(session["session_id"], 10, 20)["messages"][-1]["stage"] == 3


def test_title_and_core_target_alone_do_not_count_as_real_rehearsal_material():
    before = len(rehearsal._SESSIONS)
    with pytest.raises(ValueError, match="本课没有可预演的教案、课件或已审核习题"):
        rehearsal.start_rehearsal(
            school_id=10,
            teacher_id=20,
            grade=5,
            lesson={
                "id": 94,
                "course_type": "math",
                "subject": "数学",
                "title": "分数比较",
                "core_target": "同分母分数比较",
            },
            stages=rehearsal.stages_for("math"),
            llm_call=lambda prompt, timeout: "不应被调用",
        )
    assert len(rehearsal._SESSIONS) == before


def test_practice_interaction_uses_all_approved_lesson_questions_without_answers():
    prompts = []

    def mock_llm(prompt, timeout):
        prompts.append(prompt)
        if "studentText" in prompt:
            return json.dumps({"studentText": "我先比较两个分数的分母。"}, ensure_ascii=False)
        return "我看到今天要比较同分母分数。"

    session = rehearsal.start_rehearsal(
        school_id=10,
        teacher_id=20,
        grade=5,
        lesson={
            "id": 93,
            "course_type": "math",
            "subject": "数学",
            "title": "同分母分数比较",
            "core_target": "比较同分母分数的大小",
        },
        stages=rehearsal.stages_for("math"),
        questions=[
            {
                "stem": "比较 3/8 和 5/8",
                "knowledge": "同分母比较",
                "options": ["3/8", "5/8"],
                "answer": "答案一不外发",
            },
            {"stem": "比较 2/7 和 6/7", "knowledge": "同分母比较", "answer": "答案二不外发"},
        ],
        llm_call=mock_llm,
    )
    stage_two = rehearsal.advance_stage(session["session_id"], 2, 10, 20, mock_llm)
    assert "比较 3/8 和 5/8" not in stage_two["stages"][1]["material"]
    assert "比较 2/7 和 6/7" not in stage_two["stages"][1]["material"]

    rehearsal.advance_stage(session["session_id"], 4, 10, 20, mock_llm)
    practice_stage = rehearsal.get_rehearsal(session["session_id"], 10, 20)["stages"][3]
    assert "3/8" in practice_stage["material"] and "5/8" in practice_stage["material"]
    assert practice_stage["material_status"] == "已审核练习；本环节课件未审核"
    result = rehearsal.teacher_reply(
        session["session_id"], "大家先看看两个分数的分母。", 10, 20, mock_llm,
    )
    interaction_prompt = prompts[-1]
    assert "比较 3/8 和 5/8" in interaction_prompt
    assert "比较 2/7 和 6/7" in interaction_prompt
    assert "答案一不外发" not in interaction_prompt
    assert "答案二不外发" not in interaction_prompt
    assert result["studentText"] == "我先比较两个分数的分母。"

    review = rehearsal.advance_stage(session["session_id"], 6, 10, 20, mock_llm)
    assert "比较 3/8 和 5/8" in prompts[-1]
    assert "比较 2/7 和 6/7" in review["stages"][5]["material"]


def test_ai_interaction_is_bound_to_each_subject_and_stage_as_student_roleplay():
    courses = (
        ("math", "数学", "同分母分数比较"),
        ("reading", "语文", "春游短文人物心情"),
        ("writing", "语文", "秋天校园观察片段"),
        ("english", "英语", "At the zoo 核心词汇"),
    )
    for course_type, subject, topic in courses:
        lesson = {
            "id": 81,
            "course_type": course_type,
            "subject": subject,
            "title": f"{topic}主题课",
            "core_target": topic,
            "teacher_plan": f"围绕{topic}逐步讲解",
            "reading_plan": json.dumps([{"title": topic, "text": f"阅读材料：{topic}"}], ensure_ascii=False),
            "writing_plan": f"围绕{topic}完成表达练习",
            "examples_json": json.dumps([{"stem": f"结合{topic}说一说"}], ensure_ascii=False),
            "ppt_json": f"{topic}图文材料",
            "closure_training": f"回顾并巩固{topic}",
        }
        stages = rehearsal.stages_for(course_type)
        prompts = []
        turn = 0

        def mock_llm(prompt, timeout):
            nonlocal turn
            prompts.append(prompt)
            turn += 1
            if "studentText" in prompt:
                return json.dumps({
                    "studentText": f"我想确认{topic[:8]}在这道题里要怎么看。第{turn}轮。",
                }, ensure_ascii=False)
            return f"我在材料里看到{topic[:8]}，这和今天要学的内容有关吗？第{turn}轮。"

        session = rehearsal.start_rehearsal(
            school_id=10,
            teacher_id=20,
            grade=5,
            lesson=lesson,
            stages=stages,
            questions=[{"stem": f"请结合{topic}完成任务", "knowledge": topic}],
            llm_call=mock_llm,
        )
        for stage in stages[1:]:
            session = rehearsal.advance_stage(session["session_id"], stage["no"], 10, 20, mock_llm)

        assistant_lines = [
            message["text"] for message in session["messages"]
            if message["role"] == "student"
        ]
        assistant_messages = [
            message for message in session["messages"]
            if message["role"] == "student"
        ]
        assert len(assistant_lines) == len(stages)
        assert all(message["source"] == "ai" for message in assistant_messages)
        assert len(set(assistant_lines)) == len(assistant_lines)
        assert all(topic[:8] in line for line in assistant_lines)
        assert all(message["profile"] == "engaged" for message in assistant_messages)
        assert all(topic in prompt for prompt in prompts)
        assert "mock_submissions" not in session


def test_report_uses_ai_and_rejects_malformed_response_without_fallback():
    lesson = {
        "id": 82,
        "course_type": "math",
        "subject": "数学",
        "title": "同分母分数比较",
        "core_target": "同分母分数比较",
        "teacher_plan": "观察两个分数的分母，并说明比较依据。",
    }
    session = rehearsal.start_rehearsal(
        school_id=10,
        teacher_id=20,
        grade=5,
        lesson=lesson,
        stages=rehearsal.stages_for("math"),
        llm_call=lambda prompt, timeout: "我先看看本课的材料，再说说自己的想法。",
    )
    report_json = json.dumps({
        "overallScore": 95,
        "clarityScore": 90,
        "pacingScore": 100,
        "accuracyScore": 100,
        "strengths": ["完成了互动"],
        "improvements": ["结合材料核对"],
        "sampleScripts": [{"situation": "学生尝试作答", "script": "请说明依据"}],
    }, ensure_ascii=False)
    finished = rehearsal.finish_and_report(
        session["session_id"], 10, 20, lambda prompt, timeout: report_json,
    )
    assert finished["report"]["accuracyScore"] is None

    malformed = rehearsal.start_rehearsal(
        school_id=10,
        teacher_id=20,
        grade=5,
        lesson=lesson,
        stages=rehearsal.stages_for("math"),
        llm_call=lambda prompt, timeout: "我先看看本课的材料，再说说自己的想法。",
    )
    with pytest.raises(rehearsal.RehearsalAIUnavailable):
        rehearsal.finish_and_report(
            malformed["session_id"], 10, 20,
            lambda prompt, timeout: json.dumps({
            "overallScore": 80,
            "clarityScore": 80,
            "pacingScore": 80,
            "accuracyScore": 100,
            "strengths": "not an array",
            "improvements": [],
            "sampleScripts": "not an array",
            }),
        )


def test_approved_courseware_is_stage_scoped_and_teacher_reply_uses_it(tmp_path):
    helpers.run_isolated(
        tmp_path,
        helpers.COMMON
        + REHEARSAL_COURSEWARE_HELPERS
        + r'''
from datetime import datetime
from sqlalchemy import insert, select

from changying.web.weekend_courseware import register_courseware_table
from changying.services.weekend_answers import choice_courseware_binding, courseware_answer_binding

prompts.clear()
os.environ["TEACHING_DOCUMENT_AI_EGRESS_APPROVED"] = "1"
with TestClient(app) as client:
    th, sh, sid, school_id = setup(client, weekend=True)
    with legacy.SessionLocal() as db:
        program = db.scalar(select(legacy.TeachingProgram).where(
            legacy.TeachingProgram.school_id == school_id,
        ))
        lesson = legacy.TeachingLesson(
            school_id=school_id,
            program_id=program.id,
            subject="数学",
            lesson_no=301,
            title="分数比较",
            core_target="同分母分数比较",
            ppt_json=json.dumps([
                {
                    "text": "例题：比较3/8和5/8，先确认分母都是8。",
                    "answer": "老师专用答案：5/8更大。",
                },
                "未审核草稿可供教师核对",
                "当前环节原文已更新：第三张页内容。",
            ], ensure_ascii=False),
            examples_json=json.dumps([
                "旧审核版：比较分母相同的分数",
                "第三环节：用数轴观察0到1之间的分数位置。",
            ], ensure_ascii=False),
        )
        db.add(lesson)
        db.flush()
        db.add(legacy.TeachingQuestion(
            school_id=school_id,
            program_id=program.id,
            lesson_id=lesson.id,
            stage="4",
            subject="数学",
            level="A",
            knowledge="小数乘除法",
            stem="随堂练习：计算1.25×0.8，并说明小数位数。",
            options_json=json.dumps(["1", "10"], ensure_ascii=False),
            correct_index=0,
            explanation="",
            active=True,
        ))
        db.commit()
        lesson_id = lesson.id
        practice_stem = "随堂练习：比较7/8和4/8"
        practice_options = ["7/8", "4/8"]
        db.add(legacy.TeachingQuestion(
            school_id=school_id,
            program_id=program.id,
            lesson_id=lesson_id,
            stage="4",
            subject="数学",
            level="A",
            knowledge="同分母分数比较",
            stem=practice_stem,
            options_json=json.dumps(practice_options, ensure_ascii=False),
            correct_index=0,
            explanation="",
            active=True,
        ))
        db.commit()
        practice_page = choice_courseware_binding(practice_stem, practice_options)
        table = register_courseware_table(legacy)
        items = [
            {
                "stage": 2, "page": 0, "kind": "steps", "status": "approved",
                "pageText": "例题：比较3/8和5/8，先确认分母都是8。\n答案：老师专用答案：5/8更大。",
                "approvedPageText": "例题：比较3/8和5/8，先确认分母都是8。\n答案：老师专用答案：5/8更大。",
                "approved": {
                    "title": "同分母分数比较",
                    "problem": "比较3/8和5/8，先确认分母都是8。",
                    "steps": ["先看两个分数的分母都是8", "再比较分子3和5"],
                    "answer": "老师专用答案：5/8更大。",
                },
            },
            {
                "stage": 2, "page": 1, "kind": "steps", "status": "draft",
                "pageText": "未审核草稿可供教师核对",
                "params": {
                    "problem": "未审核草稿可供教师核对",
                    "steps": ["先读这一页的条件。", "再说明条件之间的关系。"],
                    "answer": "教师核对内容",
                },
                "approved": None,
            },
            {
                "stage": 8, "page": 2, "kind": "steps", "status": "approved",
                "pageText": "旧审核页：旧原文。",
                "approvedPageText": "旧审核页：旧原文。",
                "approved": {"problem": "过期课件内容不得继续用于模拟"},
            },
            {
                "stage": 3, "page": 1, "kind": "slide", "status": "approved",
                "pageText": "第三环节：用数轴观察0到1之间的分数位置。",
                "approvedPageText": "第三环节：用数轴观察0到1之间的分数位置。",
                "approved": {
                    "title": "数轴观察",
                    "slides": [{"heading": "数轴", "body": ["0到1之间的等分位置"]}],
                },
            },
            {
                "stage": 4, "page": 1, "kind": "steps", "status": "draft",
                "pageText": practice_page,
                "approvedPageText": practice_page,
                "approvedAnswerBinding": courseware_answer_binding("choice", 0, ""),
                "params": {
                    "problem": "新稿内容：分数比较的新图示",
                    "steps": ["先读清题目中的两个分数。", "再说明怎样比较它们。"],
                    "answer": "教师核对内容",
                },
                "approved": {
                    "title": "旧审核版",
                    "problem": practice_stem,
                    "steps": ["先确认两个分数的分母。", "再比较分子并说明理由。"],
                    "answer": "教师核对内容",
                },
            },
            {
                "stage": 8, "page": 0, "kind": "steps",
                "pageText": "没有明确审核状态的课件不能进入演练",
                "approved": {"problem": "无审核状态的课件内容"},
            },
        ]
        db.execute(insert(table).values(
            school_id=school_id,
            lesson_id=lesson_id,
            teacher_id=1,
            kind="multi",
            stage_no=2,
            status="approved",
            params_json=json.dumps({"version": 2, "items": items}, ensure_ascii=False),
            approved_json=json.dumps([[2, 0], [3, 0], [4, 1]], ensure_ascii=False),
            approved_stage=None,
            template_id=None,
            live_json="{}",
            updated_at=datetime.utcnow(),
        ))
        db.commit()

    teacher_id = client.get("/session", headers=th).json()["userID"]
    seed_rehearsal_courseware(lesson_id, school_id, teacher_id, range(1, 8))

    def rehearsal_ai(db, user, feature, prompt, timeout=90, **kwargs):
        prompts.append(prompt)
        if "studentText" in prompt:
            return json.dumps({
                "studentText": "我看到两个分母都是8，那是不是只要比较3和5就行？",
            }, ensure_ascii=False)
        if "分母都是8" in prompt:
            return "本环节课件写明分母都是8，为什么比较3和5就能判断大小？"
        if "数轴观察" in prompt or "数轴" in prompt:
            return "数轴上0到1之间的等分点，怎样表示这些分数的位置？"
        return "这页课件里的内容和今天要用的比较方法有什么关系？"

    legacy._ai_call = rehearsal_ai
    page = client.get("/weekend/rehearsal/" + str(lesson_id), headers=th)
    assert page.status_code == 200 and "stageMaterial()" in page.text
    assert "本环节课件审核" in page.text and "已审核通过" in page.text
    assert "选择模拟学生角色" in page.text
    from changying.web.safari12 import SCRIPTS, script_key
    another_page = client.get("/weekend/rehearsal/" + str(lesson_id + 1), headers=th)
    page_scripts = [script_key(match.group(2)) for match in SCRIPTS.finditer(page.text)]
    another_scripts = [script_key(match.group(2)) for match in SCRIPTS.finditer(another_page.text)]
    assert page_scripts == another_scripts
    old_ipad = client.get(
        "/weekend/rehearsal/" + str(lesson_id),
        headers={
            "User-Agent": (
                "Mozilla/5.0 (iPad; CPU OS 12_5_8 like Mac OS X) "
                "AppleWebKit/605.1.15 (KHTML, like Gecko) "
                "Version/12.1.2 Mobile/15E148 Safari/604.1"
            ),
        },
    )
    assert old_ipad.status_code == 200
    assert old_ipad.headers.get("x-changying-safari12") == "compiled-v1"

    started = client.post(
        "/api/weekend/rehearsal/start",
        headers=th,
        json={"lessonId": lesson_id},
    )
    assert started.status_code == 200, started.text
    session = started.json()
    stage_two = next(stage for stage in session["stages"] if stage["no"] == 2)
    stage_three = next(stage for stage in session["stages"] if stage["no"] == 3)
    stage_four = next(stage for stage in session["stages"] if stage["no"] == 4)
    stage_five = next(stage for stage in session["stages"] if stage["no"] == 5)
    assert stage_two["has_approved_courseware"] is True
    assert "先确认分母都是8" in stage_two["material"]
    assert "老师专用答案" not in stage_two["material"]
    assert "答案" not in stage_two["material"]
    assert "未审核草稿" not in stage_two["material"]
    assert stage_two["courseware_review_status"] == "含待审核课件", stage_two["courseware_review_items"]
    assert stage_two["courseware_review_items"][1]["label"] == "待审核草稿；仅用于教师预演"
    assert "先看两个分数的分母都是8" in stage_two["courseware_review_items"][0]["approved_text"], stage_two["courseware_review_items"]
    assert "未审核草稿可供教师核对" in stage_two["courseware_review_items"][1]["draft_text"]
    assert "过期课件内容" not in stage_two["material"]
    assert stage_three["has_approved_courseware"] is True
    assert "数轴观察" in stage_three["material"]
    assert "分母都是8" not in stage_three["material"]
    assert stage_four["has_approved_courseware"] is True
    assert "旧审核版" in stage_four["material"]
    assert "新稿内容" not in stage_four["material"]
    assert "新草稿待审核；课堂仍使用旧审核版" in stage_four["courseware_review_items"][0]["label"]
    assert stage_five["has_approved_courseware"] is True
    assert "无审核状态的课件内容" not in stage_five["material"]

    session_path = "/api/weekend/rehearsal/" + session["session_id"]
    changed = client.post(session_path + "/stage", headers=th, json={"stage": 2})
    assert changed.status_code == 200
    stage_prompt = prompts[-1]
    assert "当前教学环节：知识点介绍" in stage_prompt
    assert "扮演一名模拟学生" in stage_prompt
    assert "先确认分母都是8" in stage_prompt
    assert "老师专用答案" not in stage_prompt and "5/8更大" not in stage_prompt
    assert "过期课件内容" not in stage_prompt
    assert "数轴观察" not in stage_prompt
    assert "老师专用答案" not in stage_prompt

    teacher_text = "分母都是8，比较3和5能看出份数多少。"
    reply = client.post(session_path + "/reply", headers=th, json={"text": teacher_text})
    assert reply.status_code == 200, reply.text
    interaction_prompt = prompts[-1]
    assert teacher_text in interaction_prompt
    assert "先确认分母都是8" in interaction_prompt
    assert "数轴观察" not in interaction_prompt
    assert reply.json()["source"] == "ai"
    assert "studentText" in reply.json()
    assert "两个分母都是8" in reply.json()["studentText"]

    changed = client.post(session_path + "/stage", headers=th, json={"stage": 3})
    assert changed.status_code == 200
    next_stage_prompt = prompts[-1]
    assert "当前教学环节：例题讲解" in next_stage_prompt
    assert "数轴观察" in next_stage_prompt
    assert "分母都是8" not in next_stage_prompt
print("OK")
''',
    )


def test_rehearsal_page_selection_keeps_student_interaction_on_one_slide(tmp_path):
    helpers.run_isolated(
        tmp_path,
        helpers.COMMON
        + REHEARSAL_COURSEWARE_HELPERS
        + r'''
from datetime import datetime
from sqlalchemy import insert, select
from changying.web.weekend_courseware import register_courseware_table

prompts = []
image_payloads = []
os.environ["TEACHING_DOCUMENT_AI_EGRESS_APPROVED"] = "1"
with TestClient(app) as client:
    th, sh, sid, school_id = setup(client, weekend=True)
    with legacy.SessionLocal() as db:
        program = db.scalar(select(legacy.TeachingProgram).where(
            legacy.TeachingProgram.school_id == school_id,
        ))
        page_texts = [
            "课件第一页：4.88÷0.12，哪个余数重复？把商写成循环小数。",
            "课件第二页：1.4×0.033，先算整数乘法，再确定积的小数位数。",
        ]
        lesson = legacy.TeachingLesson(
            school_id=school_id,
            program_id=program.id,
            subject="数学",
            lesson_no=401,
            title="小数除法与乘法",
            core_target="分别练习循环小数除法和小数乘法",
            teacher_plan="按当前课件页的练习顺序进行讲解。",
            ppt_json=json.dumps(page_texts, ensure_ascii=False),
        )
        db.add(lesson)
        db.commit()
        db.add(legacy.TeachingQuestion(
            school_id=school_id,
            program_id=program.id,
            lesson_id=lesson.id,
            stage="4",
            subject="数学",
            level="A",
            knowledge="小数乘除法",
            stem="随堂练习：计算2.4×0.5，并说明积的小数位数。",
            options_json=json.dumps(["1.2", "12"], ensure_ascii=False),
            correct_index=0,
            explanation="",
            active=True,
        ))
        db.commit()
        table = register_courseware_table(legacy)
        items = [
            {
                "stage": 2,
                "page": 0,
                "kind": "steps",
                "status": "approved",
                "pageText": page_texts[0],
                "approvedPageText": page_texts[0],
                "approved": {
                    "title": "循环小数除法",
                    "problem": "4.88÷0.12，判断循环节并写出循环小数。",
                    "steps": ["先把除数变成整数，再同时调整被除数。", "根据余数重复判断循环节。"],
                    "answer": "教师核对内容",
                    "figure": {
                        "type": "uploaded_image",
                        "data_url": "data:image/png;base64,YWJj",
                        "alt": "4.88除以0.12题图",
                    },
                },
            },
            {
                "stage": 2,
                "page": 1,
                "kind": "steps",
                "status": "approved",
                "pageText": page_texts[1],
                "approvedPageText": page_texts[1],
                "approved": {
                    "title": "小数乘法",
                    "problem": "1.4×0.033，先计算整数乘法并确定小数位数。",
                    "steps": ["先按整数乘法计算14×33。", "再按因数小数位数确定积的小数位数。"],
                    "answer": "教师核对内容",
                    "figure": {
                        "type": "uploaded_image",
                        "data_url": "data:image/png;base64,ZGVm",
                        "alt": "1.4乘0.033题图",
                    },
                },
            },
        ]
        db.execute(insert(table).values(
            school_id=school_id,
            lesson_id=lesson.id,
            teacher_id=1,
            kind="multi",
            stage_no=2,
            status="approved",
            params_json=json.dumps({"version": 2, "items": items}, ensure_ascii=False),
            approved_json=json.dumps([[2, 0], [2, 1]], ensure_ascii=False),
            approved_stage=None,
            template_id=None,
            live_json="{}",
            updated_at=datetime.utcnow(),
        ))
        db.commit()
        lesson_id = lesson.id

    teacher_id = client.get("/session", headers=th).json()["userID"]
    seed_rehearsal_courseware(lesson_id, school_id, teacher_id, range(1, 8))

    def rehearsal_ai(db, user, feature, prompt, timeout=90, **kwargs):
        prompts.append(prompt)
        image_payloads.append(kwargs.get("images") or [])
        if "studentText" in prompt:
            if "4.88÷0.12" in prompt:
                text = "我想先把除数变成整数，再看看4.88除以0.12的循环节。"
            elif "1.4×0.033" in prompt:
                text = "我先算14乘33，再根据因数的小数位确定积。"
            else:
                text = "我先看看当前课件页，再说说自己的想法。"
            return json.dumps({"studentText": text}, ensure_ascii=False)
        return "当前课件页的这个步骤为什么要这样处理？"

    legacy._ai_call = rehearsal_ai
    rehearsal_page = client.get(
        "/weekend/rehearsal/401",
        headers=th,
    )
    assert rehearsal_page.status_code == 200
    assert "当前预演课件页" in rehearsal_page.text
    assert "只依据该页内容和图片重新回应" in rehearsal_page.text
    assert "height:100dvh;overflow:hidden;display:flex;flex-direction:column" in rehearsal_page.text
    assert "min-height:54px" in rehearsal_page.text and "@media(max-width:900px)" in rehearsal_page.text
    assert "flex:0 0 60%" in rehearsal_page.text and "flex:0 0 40%" in rehearsal_page.text
    assert "cwRender(screen" in rehearsal_page.text and "▶ 展开下一步" in rehearsal_page.text
    assert "changying_v1_product_assistant" not in rehearsal_page.text
    assert "cy-rehearsal-embedded" not in rehearsal_page.text
    legacy_link = client.get("/weekend/rehearsal/401?embed=1", headers=th)
    assert legacy_link.headers["x-frame-options"] == "SAMEORIGIN"
    assert 'target="_top" href="/weekend/rehearsal/401"' in legacy_link.text
    assert 'id="workspace"' not in legacy_link.text
    plan = client.get("/v1/weekend-plan", headers=th)
    assert plan.status_code == 200
    assert plan.text.count("location.assign('/weekend/rehearsal/'") == 2
    assert "rehearsalFrame" not in plan.text and "rehearsalPanel" not in plan.text

    started = client.post(
        "/api/weekend/rehearsal/start",
        headers=th,
        json={"lessonId": lesson_id},
    )
    assert started.status_code == 200, started.text
    session = started.json()
    session_id = session["session_id"]
    path = "/api/weekend/rehearsal/" + session_id
    stage_two = client.post(path + "/stage", headers=th, json={"stage": 2})
    assert stage_two.status_code == 200, stage_two.text
    stage = stage_two.json()["stages"][1]
    assert stage["selected_courseware_page"] == 0
    assert stage["courseware_review_items"][0]["page_index"] == 0
    assert "4.88÷0.12" in stage["material"]
    assert "1.4×0.033" not in stage["material"]
    first_prompt = prompts[-1]
    assert "当前课件页：第1页" in first_prompt
    assert "4.88÷0.12" in first_prompt
    assert "1.4×0.033" not in first_prompt
    assert image_payloads[-1] == ["data:image/png;base64,YWJj"]
    first_opening = stage_two.json()["messages"][-1]
    assert first_opening["courseware_page"] == 0
    assert "根据余数重复判断循环节" not in first_prompt
    start_guide = stage["guidance"]
    assert start_guide["step"] == 0 and start_guide["total"] == 2
    move = {"stage": 2, "pageIndex": 0, "slideIndex": 0, "step": 1}
    assert client.post(path + "/step", headers=sh, json=move).status_code == 403
    assert client.post(path + "/step", headers=th, json=dict(move, step=3)).status_code == 400
    assert client.post(path + "/step", headers=th, json=dict(move, stage=1)).status_code == 400
    expanded = client.post(path + "/step", headers=th, json=move)
    assert expanded.status_code == 200, expanded.text
    guide = expanded.json()
    assert "除数变成整数" in guide["focus"] and "1.4×0.033" not in expanded.text
    for tier, badge in (("basic", "困惑"), ("standard", "举手"), ("advanced", "追问")):
        assert guide[tier]["status"] == badge
        assert guide["focus"] in guide[tier]["stuck"]
        assert 2 <= len(guide[tier]["steps"]) <= 3
        assert guide[tier]["steps"] != start_guide[tier]["steps"]
    assert client.post(path + "/step", headers=th, json=dict(move, step=0)).json() == start_guide
    assert client.post(path + "/step", headers=th, json=move).json() == guide
    assert prompts[-1] == first_prompt

    first_reply = client.post(
        path + "/reply",
        headers=th,
        json={"text": "我先把4.88和0.12同时扩大100倍。"},
    )
    assert first_reply.status_code == 200, first_reply.text
    first_reply_prompt = prompts[-1]
    assert "当前展开第1步" in first_reply_prompt and "根据余数重复判断循环节" not in first_reply_prompt
    assert "4.88÷0.12" in first_reply_prompt
    assert "1.4×0.033" not in first_reply_prompt
    assert "我先把4.88和0.12同时扩大100倍。" in first_reply_prompt

    second_page = client.post(
        path + "/courseware-page",
        headers=th,
        json={"pageIndex": 1},
    )
    assert second_page.status_code == 200, second_page.text
    selected_stage = second_page.json()["stages"][1]
    assert selected_stage["guidance"]["step"] == 0
    assert client.post(path + "/step", headers=th, json=move).status_code == 400
    assert selected_stage["selected_courseware_page"] == 1
    assert "1.4×0.033" in selected_stage["material"]
    assert "4.88÷0.12" not in selected_stage["material"]
    second_prompt = prompts[-1]
    assert "当前课件页：第2页" in second_prompt
    assert "1.4×0.033" in second_prompt
    assert "4.88÷0.12" not in second_prompt
    assert "我先把4.88和0.12同时扩大100倍。" not in second_prompt
    assert image_payloads[-1] == ["data:image/png;base64,ZGVm"]
    second_opening = second_page.json()["messages"][-1]
    assert second_opening["courseware_page"] == 1

    second_reply = client.post(
        path + "/reply",
        headers=th,
        json={"text": "这一页请你先估计小数位数。"},
    )
    assert second_reply.status_code == 200, second_reply.text
    second_reply_prompt = prompts[-1]
    assert "1.4×0.033" in second_reply_prompt
    assert "4.88÷0.12" not in second_reply_prompt
    assert "我先把4.88和0.12同时扩大100倍。" not in second_reply_prompt
    assert "这一页请你先估计小数位数。" in second_reply_prompt
    assert second_reply.json()["session"]["messages"][-1]["courseware_page"] == 1

    invalid_page = client.post(
        path + "/courseware-page",
        headers=th,
        json={"pageIndex": 50},
    )
    assert invalid_page.status_code == 400
    assert prompts[-1] == second_reply_prompt
print("OK")
''',
    )


def test_api_routes_teacher_scope_tts_stt_fallback_and_flow(tmp_path):
    helpers.run_isolated(
        tmp_path,
        helpers.COMMON
        + REHEARSAL_COURSEWARE_HELPERS
        + r'''
from unittest.mock import patch
from changying.web import weekend_rehearsal_views as rehearsal_views
rate_check_calls = []
rehearsal_views.AI_TEXT_LIMITER.check = lambda user, scope: rate_check_calls.append((int(user.id), scope))
tts_calls = []
rehearsal_views.synthesize_domestic_tts = lambda text, **kwargs: (tts_calls.append(text), b"audio")[1]
os.environ.pop("TEACHING_DOCUMENT_AI_EGRESS_APPROVED", None)
with TestClient(app) as client:
    th, sh, sid, school_id = setup(client, weekend=True)
    with legacy.SessionLocal() as db:
        program = db.scalar(select(legacy.TeachingProgram).where(legacy.TeachingProgram.school_id == school_id))
        program_id = program.id
        lesson = legacy.TeachingLesson(school_id=school_id, program_id=program.id, subject="数学",
            lesson_no=301, title="分数比较", core_target="同分母分数比较",
            teacher_plan="热身：先说说同分母分数怎样比较，再进入本课例题。",
            examples_json=json.dumps(["例题：判断同分母分数的大小"], ensure_ascii=False))
        db.add(lesson); db.commit(); lesson_id = lesson.id
        db.add(legacy.TeachingQuestion(
            school_id=school_id,
            program_id=program_id,
            lesson_id=lesson_id,
            stage="lesson",
            subject="数学",
            level="A",
            knowledge="同分母分数比较",
            stem="已审核练习：比较3/8和5/8",
            options_json=json.dumps(["3/8", "5/8"], ensure_ascii=False),
            correct_index=1,
            active=True,
        ))
        db.commit()
    teacher_id = client.get("/session", headers=th).json()["userID"]
    page = client.get("/weekend/rehearsal/" + str(lesson_id), headers=th)
    assert page.status_code == 200
    assert "开始周末课模拟备课" in page.text and "结束演练并生成报告" in page.text
    assert "尚未授权外发，模拟互动会被拦截" in page.text
    assert "本地规则示例" not in page.text and "学生人设" not in page.text
    assert "模拟学生" in page.text and "能跟上课程" in page.text and "有常见疑问" in page.text
    assert "练习作答" not in page.text and "studentText" not in page.text
    assert "SpeechRecognition" in page.text and "识别完成" not in page.text
    assert "说话并自动发送" in page.text and "课堂 AI 互动搭档" not in page.text
    assert "识别文本会发给网站 AI" in page.text
    assert "window.confirm(" in page.text and "撤回本次演练录音授权" in page.text
    assert "⚙ 语音设置" in page.text and "🎤 说话" in page.text
    assert 'type="checkbox"' not in page.text and "browserVoiceConsent" not in page.text
    assert "browserSpeechConsent" not in page.text and "voiceNote" not in page.text
    base = "/api/weekend/rehearsal"
    assert client.post(base + "/start", headers=sh, json={"lessonId": lesson_id}).status_code == 403

    replies_by_prompt = []
    def rehearsal_ai(db, user, feature, prompt, timeout=90, **kwargs):
        replies_by_prompt.append(prompt)
        turn_number = len(replies_by_prompt)
        if "模拟学生角色：有常见疑问" in prompt and "studentText" not in prompt:
            return f"第{turn_number}次提问：为什么分母相同的时候可以直接比较分子？"
        if "studentText" in prompt:
            return json.dumps({
                "studentText": f"第{turn_number}次回应：两个分母都是8，我可以比较3和5来判断大小，对吗？",
            }, ensure_ascii=False)
        if "clarityScore" in prompt:
            return json.dumps({
                "overallScore": 80, "clarityScore": 82, "pacingScore": 78, "accuracyScore": None,
                "strengths": ["结合题目进行了讲解"], "improvements": ["继续关注学生回答"],
                "sampleScripts": [{"situation": "学生比较分数", "script": "说说你比较的依据。"}],
            }, ensure_ascii=False)
        if "当前教学环节：到课与热身" in prompt:
            return f"第{turn_number}次提问：老师，热身时我们先回顾什么，再看今天的例题？"
        if "当前教学环节：布置课后" in prompt:
            return f"第{turn_number}次提问：本课的收尾如何回顾同分母分数的比较方法？"
        if "当前教学环节：随堂练习" in prompt:
            return f"第{turn_number}次提问：我想比较3/8和5/8，两个分母相同，是先看3和5吗？"
        if "课程：植物生长观察" in prompt:
            return f"第{turn_number}次提问：植物高度和叶片变化记录，能说明生长发生了什么变化？"
        return f"第{turn_number}次提问：这页课件中的条件如何帮助判断分数大小？"

    legacy._ai_call = rehearsal_ai
    os.environ["TEACHING_DOCUMENT_AI_EGRESS_APPROVED"] = "1"
    blocked = client.post(base + "/start", headers=th, json={"lessonId": lesson_id})
    assert blocked.status_code == 409 and "无课件页可展示" in blocked.text
    seed_rehearsal_courseware(lesson_id, school_id, teacher_id, [2, 3, 4])
    with patch.object(legacy, "_ai_call", side_effect=RuntimeError("offline")):
        failed_start = client.post(base + "/start", headers=th, json={"lessonId": lesson_id})
    assert failed_start.status_code == 503
    started = client.post(base + "/start", headers=th, json={"lessonId": lesson_id})
    assert started.status_code == 200, started.text
    session = started.json(); sid = session["session_id"]; path = base + "/" + sid
    assert len(session["stages"]) == 7 and session["messages"]
    assert session["current_courseware"] is None
    assert "热身" in session["stages"][0]["material"]
    assert "没有独立课件页" in replies_by_prompt[-1]
    assert session["messages"][0]["source"] == "ai"
    warmup_reply = client.post(path + "/reply", headers=th, json={"text": "我们先回顾同分母分数的比较方法。"})
    assert warmup_reply.status_code == 200
    assert "没有独立课件页" in replies_by_prompt[-1]
    assert session["question_review"]["approved_count"] == 1
    assert session["question_review"]["approved_questions"][0]["options"] == ["3/8", "5/8"]
    assert "correct_index" not in json.dumps(session, ensure_ascii=False)
    assert client.get(path, headers=th).status_code == 200
    stage_four = client.post(path + "/stage", headers=th, json={"stage": 4})
    assert stage_four.status_code == 200 and stage_four.json()["messages"][-1]["role"] == "student"
    assert "已审核练习：比较3/8和5/8" in stage_four.json()["stages"][3]["material"]
    assert stage_four.json()["stages"][3]["material_status"] == "已审核课件"
    assert "mock_submissions" not in stage_four.json()
    role_changed = client.post(path + "/role", headers=th, json={"role": "misconception"})
    assert role_changed.status_code == 200
    assert role_changed.json()["student_role"] == "misconception"
    assert role_changed.json()["messages"][-1]["role"] == "student"
    assert role_changed.json()["messages"][-1]["profile"] == "misconception"
    assert "有常见疑问" in replies_by_prompt[-1]
    reply = client.post(path + "/reply", headers=th, json={"text":"先看分母，再比较分子"})
    assert reply.status_code == 200 and reply.json()["source"] == "ai"
    assert "studentText" in reply.json() and "assistantText" not in reply.json()
    ai_message = reply.json()["session"]["messages"][-1]
    teacher_message = reply.json()["session"]["messages"][-2]
    assert ai_message["role"] == "student" and ai_message["id"]
    denied_teacher_tts = client.post(base + "/tts", headers=th, json={
        "sessionId": sid,
        "messageId": teacher_message["id"],
        "text": teacher_message["text"],
    })
    assert denied_teacher_tts.status_code == 403
    seventh = client.post(path + "/stage", headers=th, json={"stage": 7})
    assert seventh.status_code == 200 and seventh.json()["current_stage"] == 7
    assert client.post(path + "/stage", headers=th, json={"stage": 8}).status_code == 422
    incomplete = client.post(path + "/finish", headers=th)
    assert incomplete.status_code == 409 and "未完成" in incomplete.text
    finish_rehearsal_courseware(client, th, path, seventh.json())
    finished = client.post(path + "/finish", headers=th)
    assert finished.status_code == 200 and finished.json()["report"]["overallScore"] > 0
    assert "courseware_review_status" in replies_by_prompt[-1]
    assert "已审核练习：比较3/8和5/8" in replies_by_prompt[-1]
    assert client.get(path, headers=sh).status_code == 403
    os.environ.pop("TEACHING_DOCUMENT_AI_EGRESS_APPROVED", None)
    assert client.post(path + "/reply", headers=th, json={"text":"继续解释"}).status_code == 403
    assert "尚未授权外发，模拟互动会被拦截" in client.get("/weekend/rehearsal/" + str(lesson_id), headers=th).text
    fallback_tts = client.post(base + "/tts", headers=th, json={
        "sessionId": sid,
        "messageId": ai_message["id"],
        "text": ai_message["text"],
    })
    assert fallback_tts.json()["fallback"] == "browser_speech"
    assert not tts_calls
    os.environ["TEACHING_DOCUMENT_AI_EGRESS_APPROVED"] = "1"
    approved_page = client.get("/weekend/rehearsal/" + str(lesson_id), headers=th)
    assert "已授权将课件、教师输入和对话发给当前配置的 AI" in approved_page.text
    tts_allowed = client.post(base + "/tts", headers=th, json={
        "sessionId": sid,
        "messageId": ai_message["id"],
        "text": ai_message["text"],
    })
    assert tts_allowed.status_code == 200 and tts_allowed.headers["content-type"].startswith("audio/mpeg")
    assert tts_calls == [ai_message["text"]]
    result = client.post(base + "/stt", headers=th, files={"audio": ("voice.webm", b"audio", "audio/webm")})
    assert result.status_code == 200 and result.json()["fallback"] == "browser_speech"

    with legacy.SessionLocal() as db:
        science = legacy.TeachingLesson(school_id=school_id, program_id=program_id, subject="科学",
            lesson_no=302, title="植物生长观察", core_target="观察植物生长变化并记录依据",
            teacher_plan="对照植物高度和叶片变化记录观察结果。")
        db.add(science); db.commit(); science_id = science.id
    generic_started = client.post(base + "/start", headers=th, json={"lessonId": science_id})
    assert generic_started.status_code == 409 and "无课件" in generic_started.text
    assert len(rate_check_calls) >= 8
    assert all(scope == "rehearsal_text" for _, scope in rate_check_calls)
print("OK")
''',
    )


def test_rehearsal_uses_only_approved_written_questions(tmp_path):
    helpers.run_isolated(
        tmp_path,
        helpers.COMMON
        + REHEARSAL_COURSEWARE_HELPERS
        + r'''
from sqlalchemy import insert, select
from changying.web.weekend_written import register_written_tables

prompts.clear()
os.environ["TEACHING_DOCUMENT_AI_EGRESS_APPROVED"] = "1"
with TestClient(app) as client:
    th, sh, sid, school_id = setup(client, weekend=True)
    teacher_id = client.get("/session", headers=th).json()["userID"]
    with legacy.SessionLocal() as db:
        program = db.scalar(select(legacy.TeachingProgram).where(
            legacy.TeachingProgram.school_id == school_id,
        ))
        lesson = legacy.TeachingLesson(
            school_id=school_id,
            program_id=program.id,
            subject="数学",
            lesson_no=302,
            title="周长练习",
            core_target="长方形周长",
            teacher_plan="先观察长方形的长和宽，再用相同的长度单位列式。",
        )
        db.add(lesson)
        db.commit()
        table = register_written_tables(legacy)["questions"]
        db.execute(insert(table), [
            {
                "school_id": school_id,
                "lesson_id": lesson.id,
                "session_id": 0,
                "teacher_id": teacher_id,
                "stem": "已审核题：长5厘米、宽3厘米的长方形周长是多少？",
                "reference": "老师专用答案：16厘米",
                "hints_json": json.dumps({"approved": True, "knowledge": "长方形周长"}, ensure_ascii=False),
            },
            {
                "school_id": school_id,
                "lesson_id": lesson.id,
                "session_id": 0,
                "teacher_id": teacher_id,
                "stem": "待审核题：不应提供给模拟学生",
                "reference": "待审核答案：不应外发",
                "hints_json": json.dumps({"approved": False}, ensure_ascii=False),
            },
            {
                "school_id": school_id,
                "lesson_id": lesson.id,
                "session_id": 0,
                "teacher_id": 999,
                "stem": "其他教师的题：不得混入本次演练",
                "reference": "其他教师专用答案",
                "hints_json": json.dumps({"approved": True}, ensure_ascii=False),
            },
        ])
        db.commit()
        lesson_id = lesson.id

    teacher_id = client.get("/session", headers=th).json()["userID"]
    seed_rehearsal_courseware(lesson_id, school_id, teacher_id, range(1, 8))

    def rehearsal_ai(db, user, feature, prompt, timeout=90, **kwargs):
        prompts.append(prompt)
        if "studentText" in prompt:
            return json.dumps({
                "studentText": "我想先用已审核题里的长和宽试着算一算。",
            }, ensure_ascii=False)
        return "本课这道长方形周长练习，为什么要把长和宽都计算两次？"

    legacy._ai_call = rehearsal_ai
    started = client.post(
        "/api/weekend/rehearsal/start",
        headers=th,
        json={"lessonId": lesson_id},
    )
    assert started.status_code == 200, started.text
    session = started.json()
    review = session["question_review"]
    assert review["approved_count"] == 1
    assert review["pending_count"] == 1
    assert "其他教师的题" not in json.dumps(review, ensure_ascii=False)
    assert [item["stem"] for item in review["approved_questions"]] == [
        "已审核题：长5厘米、宽3厘米的长方形周长是多少？",
    ]
    assert "老师专用答案" not in json.dumps(review, ensure_ascii=False)

    path = "/api/weekend/rehearsal/" + session["session_id"]
    changed = client.post(path + "/stage", headers=th, json={"stage": 4})
    assert changed.status_code == 200
    practice_prompt = prompts[-1]
    assert "已审核题：长5厘米、宽3厘米的长方形周长是多少？" in practice_prompt
    assert "待审核题" not in practice_prompt
    assert "老师专用答案" not in practice_prompt
    assert "待审核答案" not in practice_prompt
print("OK")
''',
    )


def test_rehearsal_questions_and_review_counts_follow_lesson_stages(tmp_path):
    helpers.run_isolated(
        tmp_path,
        helpers.COMMON
        + REHEARSAL_COURSEWARE_HELPERS
        + r'''
os.environ["TEACHING_DOCUMENT_AI_EGRESS_APPROVED"] = "1"
with TestClient(app) as client:
    th, sh, sid, school_id = setup(client, weekend=True)
    with legacy.SessionLocal() as db:
        program = db.scalar(select(legacy.TeachingProgram).where(
            legacy.TeachingProgram.school_id == school_id,
        ))

        def add_lesson(subject, number, title):
            lesson = legacy.TeachingLesson(
                school_id=school_id,
                program_id=program.id,
                subject=subject,
                lesson_no=number,
                title=title,
                core_target="本课知识目标",
                teacher_plan="教师按本课教案讲解。",
            )
            db.add(lesson)
            db.flush()
            return lesson

        def add_question(lesson, stage, stem, active=True):
            db.add(legacy.TeachingQuestion(
                school_id=school_id,
                program_id=program.id,
                lesson_id=lesson.id,
                stage=stage,
                subject=lesson.subject,
                level="A",
                knowledge="本题知识点",
                stem=stem,
                options_json=json.dumps(["选项甲", "选项乙"], ensure_ascii=False),
                correct_index=1,
                active=active,
            ))

        math = add_lesson("数学", 401, "数学阶段对应")
        add_question(math, "lesson", "数学本课练习题")
        add_question(math, "2", "数学第二环节题")
        add_question(math, "4", "数学随堂练习题")
        add_question(math, "5", "数学复盘专属题")
        add_question(math, "6", "数学待审互动题", active=False)
        for index in range(15):
            add_question(math, "1", f"数学热身题{index + 1}")
        add_question(math, "4", "数学后段练习题不得被前段题挤掉")
        english = add_lesson("英语", 402, "英语阶段对应")
        add_question(english, "lesson", "英语本课综合练习")
        add_question(english, "4", "英语第四环节题")
        add_question(english, "5", "英语综合练习环节题")
        db.commit()
        math_id, english_id = math.id, english.id

    teacher_id = client.get("/session", headers=th).json()["userID"]
    seed_rehearsal_courseware( math_id, school_id, teacher_id, range(1, 8))
    seed_rehearsal_courseware(english_id, school_id, teacher_id, range(1, 7))

    def rehearsal_ai(db, user, feature, prompt, timeout=90, **kwargs):
        if "studentText" in prompt:
            return json.dumps({"studentText": "我根据本环节题目试着回答。"}, ensure_ascii=False)
        return "本环节课件里的这条信息，怎样帮助我理解教案内容？"

    legacy._ai_call = rehearsal_ai
    base = "/api/weekend/rehearsal"
    math_response = client.post(base + "/start", headers=th, json={"lessonId": math_id})
    assert math_response.status_code == 200, math_response.text
    math_stages = {stage["no"]: stage for stage in math_response.json()["stages"]}
    path = base + "/" + math_response.json()["session_id"]
    question = client.post(path + "/courseware-page", headers=th, json={"questionIndex": 1})
    assert question.status_code == 200, question.text
    assert question.json()["current_courseware"]["params"]["slides"][0]["heading"] == "数学热身题2"
    assert question.json()["stages"][0]["guidance"]["focus"] == "数学热身题2"
    assert question.json()["courseware_progress"] == math_response.json()["courseware_progress"]
    assert client.post(path + "/courseware-page", headers=th, json={"questionIndex": 15}).status_code == 400
    assert "数学本课练习题" not in math_stages[1]["material"]
    assert "数学第二环节题" not in math_stages[2]["material"]
    math_practice_stems = [
        item["stem"] for item in math_stages[4]["question_review"]["approved_questions"]
    ]
    assert math_practice_stems == [
        "数学本课练习题",
        "数学随堂练习题",
        "数学后段练习题不得被前段题挤掉",
    ]
    assert "数学本课练习题" in math_stages[4]["material"]
    assert "数学随堂练习题" not in math_stages[4]["material"]
    assert "数学复盘专属题" not in math_stages[4]["material"]
    math_review_stems = [
        item["stem"] for item in math_stages[5]["question_review"]["approved_questions"]
    ]
    assert "数学复盘专属题" in math_review_stems
    assert "数学待审互动题" not in math_review_stems
    assert not any(
        question_stem in math_stages[5]["material"]
        for question_stem in (
            "数学本课练习题",
            "数学随堂练习题",
            "数学复盘专属题",
        )
    )
    assert math_stages[6]["question_review"]["approved_count"] == 3
    assert math_stages[6]["question_review"]["pending_count"] == 1
    assert all(
        "correct_index" not in json.dumps(stage, ensure_ascii=False)
        for stage in math_stages.values()
    )

    english_response = client.post(base + "/start", headers=th, json={"lessonId": english_id})
    assert english_response.status_code == 200, english_response.text
    english_stages = {stage["no"]: stage for stage in english_response.json()["stages"]}
    assert "英语本课综合练习" not in english_stages[4]["material"]
    assert "英语第四环节题" not in english_stages[4]["material"]
    assert "英语本课综合练习" in english_stages[5]["material"]
    assert "英语综合练习环节题" not in english_stages[5]["material"]
    assert english_stages[4]["question_review"]["approved_count"] == 1
    assert english_stages[5]["question_review"]["approved_count"] == 2
print("OK")
''',
    )


def test_browser_voice_input_sends_teacher_turn_and_plays_student_tts():
    playwright = pytest.importorskip("playwright.sync_api")
    from changying.web.weekend_rehearsal_pages import rehearsal_page_html

    courseware_one = {
        "kind": "slide",
        "kindLabel": "课件",
        "params": {
            "title": "同分母分数比较",
            "slides": [{"heading": "课前复习", "body": ["比较3/8和5/8"]}],
        },
        "view": {"slideIndex": 0, "displaySlideIndex": 0, "displaySlideTotal": 1},
        "page_index": 0,
        "page": 0,
        "review_label": "已审核通过",
        "slide_index": 0,
        "slide_count": 1,
    }
    courseware_two = {
        **courseware_one,
        "params": {
            "title": "同分母分数比较",
            "slides": [{"heading": "知识点介绍", "body": ["分母相同的分数比较分子"]}],
        },
    }
    incomplete_courseware_progress = {
        "completed": 0,
        "total": 2,
        "remaining": [
            {
                "stage": 1,
                "stage_name": "到课与热身",
                "page_index": 0,
                "page_label": "第1页",
                "slide_index": 0,
            },
            {
                "stage": 2,
                "stage_name": "知识点介绍",
                "page_index": 0,
                "page_label": "第1页",
                "slide_index": 0,
            },
        ],
    }
    initial_session = {
        "session_id": "voice-session",
        "lesson_id": 901,
        "lesson_title": "同分母分数比较",
        "grade": 5,
        "subject": "数学",
        "course_type": "math",
        "student_role": "engaged",
        "student_role_label": "能跟上课程",
        "current_stage": 1,
        "status": "active",
        "stages": [
            {
                "no": 1,
                "key": "warmup",
                "name": "到课与热身",
                "material": "复习题：比较3/8和5/8",
                "material_status": "已审核课件",
                "courseware_review_status": "已审核通过",
                "selected_courseware_page": 0,
                "selected_courseware_slide": 0,
                "courseware_review_items": [{
                    "page_index": 0,
                    "page": 0,
                    "label": "已审核通过",
                    "approved_text": "复习题：比较3/8和5/8",
                    "draft_text": "",
                }],
            },
            {
                "no": 2,
                "key": "intro",
                "name": "知识点介绍",
                "material": "同分母分数比较",
                "material_status": "已审核课件",
                "courseware_review_status": "已审核通过",
                "selected_courseware_page": 0,
                "selected_courseware_slide": 0,
                "courseware_review_items": [{
                    "page_index": 0,
                    "page": 0,
                    "label": "已审核通过",
                    "approved_text": "分母相同的分数比较分子",
                    "draft_text": "",
                    "has_displayable_courseware": True,
                }],
            },
        ],
        "current_stage_images": [],
        "current_courseware": courseware_one,
        "courseware_progress": incomplete_courseware_progress,
        "messages": [{
            "role": "student",
            "id": "student-opening-message",
            "profile": "engaged",
            "stage": 1,
            "text": "我看到题目里要比较两个分数的大小。",
            "source": "ai",
        }],
        "question_review": {"approved_count": 0, "pending_count": 0, "approved_questions": []},
        "stage_timings": [],
        "report": None,
    }
    for stage in initial_session["stages"]:
        stage["guidance"] = rehearsal._tiered_guidance(stage)
    initial_session["messages"][0].update(courseware_page=0, courseware_slide=0)
    reply_session = {
        **initial_session,
        "courseware_progress": {
            **incomplete_courseware_progress,
            "completed": 1,
            "remaining": incomplete_courseware_progress["remaining"][1:],
        },
        "messages": [
            *initial_session["messages"],
            {"role": "teacher", "id": "teacher-message", "stage": 1, "text": "先看两个分数的分母。"},
            {
                "role": "student",
                "id": "student-reply-message",
                "profile": "engaged",
                "stage": 1,
                "text": "两个分母都是8，所以可以接着比较3和5。",
                "source": "ai",
            },
        ],
    }
    for message in reply_session["messages"]:
        message.update(courseware_page=0, courseware_slide=0)
    changed_stage_session = {
        **reply_session,
        "current_stage": 2,
        "current_courseware": courseware_two,
    }
    reply_requests = []
    tts_requests = []
    start_requests = []

    def route(request_route):
        request = request_route.request
        if request.url.endswith("/weekend/rehearsal/901"):
            request_route.fulfill(
                status=200,
                content_type="text/html; charset=utf-8",
                body=rehearsal_page_html(901, ai_egress_approved=True),
            )
        elif request.url.endswith("/api/weekend/rehearsal/start"):
            start_requests.append(request.post_data_json)
            request_route.fulfill(json=initial_session)
        elif request.url.endswith("/voice-session/reply"):
            reply_requests.append(request.post_data_json)
            request_route.fulfill(json={
                "studentText": "两个分母都是8，所以可以接着比较3和5。",
                "source": "ai",
                "session": reply_session,
            })
        elif request.url.endswith("/voice-session/stage"):
            request_route.fulfill(json=changed_stage_session)
        elif request.url.endswith("/api/weekend/rehearsal/tts"):
            tts_requests.append(request.post_data_json)
            request_route.fulfill(status=200, content_type="audio/mpeg", body=b"test-audio")
        else:
            request_route.fulfill(status=200, body="")

    with playwright.sync_playwright() as pw:
        edge_path = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
        chromium_path = Path(pw.chromium.executable_path)
        if edge_path.exists():
            browser = pw.chromium.launch(executable_path=str(edge_path))
        elif chromium_path.exists():
            browser = pw.chromium.launch()
        else:
            pytest.skip("Playwright Chromium and Microsoft Edge are not installed")
        page = browser.new_page()
        page.add_init_script("""
            localStorage.setItem('v717Token','synthetic-teacher-token');
            window.audioPlays=[];
            window.browserSpeech=[];
            window.browserSpeechCancels=0;
            window.recognitions=[];
            window.Audio=function(source){
              this.source=source;
              this.pause=function(){};
              this.play=function(){
                audioPlays.push(this.source);
                return audioPlays.length>=2
                  ? Promise.reject(new Error('audio playback blocked'))
                  : Promise.resolve();
              };
            };
            window.SpeechSynthesisUtterance=function(text){this.text=text};
            Object.defineProperty(window,'speechSynthesis',{configurable:true,value:{
              cancel:function(){browserSpeechCancels++},
              speak:function(utterance){browserSpeech.push(utterance.text)}
            }});
            window.webkitSpeechRecognition=function(){
              window.activeRecognition=this;
              window.recognitions.push(this);
              this.start=function(){};
              this.abort=function(){};
            };
            window.SpeechRecognition=window.webkitSpeechRecognition;
        """)
        page.route("**/*", route)
        page.goto("http://weekend-rehearsal.test/weekend/rehearsal/901")
        page.get_by_role("button", name="开始本课演练").click()
        page.locator("#workspace").wait_for()
        assert len(start_requests) == 1
        assert page.get_by_text("复习题：比较3/8和5/8").count() >= 1
        assert len(tts_requests) == 1
        assert tts_requests[0]["text"] == "我看到题目里要比较两个分数的大小。"
        assert tts_requests[0]["sessionId"] == "voice-session"
        assert tts_requests[0]["messageId"] == "student-opening-message"
        page.wait_for_function("audioPlays.length===1")

        page.locator("#settings").click()
        page.get_by_text("允许浏览器朗读模拟学生回复", exact=True).click()
        page.once("dialog", lambda dialog: dialog.dismiss())
        page.locator("#voice").click()
        assert page.evaluate("recognitions.length") == 0
        page.once("dialog", lambda dialog: dialog.accept())
        page.locator("#voice").click()
        page.wait_for_function("window.activeRecognition&&recognitions.length===1")
        page.locator("#voice").click()
        assert page.evaluate("window.activeRecognition===recognitions[0]") is True
        page.get_by_text("不要重复点击语音按钮").wait_for()
        page.evaluate("""function(){
            var results=[];
            results[0]=[{transcript:'先看两个分数的分母。'}];
            results[0].isFinal=true;
            window.activeRecognition.onresult({resultIndex:0,results:results});
            window.activeRecognition.onend();
        }""")
        page.get_by_text("两个分母都是8，所以可以接着比较3和5。").wait_for()
        assert reply_requests == [{"text": "先看两个分数的分母。"}]
        assert len(tts_requests) == 2
        assert tts_requests[1]["text"] == "两个分母都是8，所以可以接着比较3和5。"
        assert tts_requests[1]["messageId"] == "student-reply-message"
        page.wait_for_function("browserSpeech.length===1")
        assert page.evaluate("audioPlays.length") == 2
        assert page.evaluate("browserSpeech") == [
            "两个分母都是8，所以可以接着比较3和5。",
        ]
        cancellations_before_stage_change = page.evaluate("browserSpeechCancels")

        page.locator("#voice").click()
        page.wait_for_function("recognitions.length===2")
        with page.expect_request("**/voice-session/reply") as second_reply:
            page.evaluate("""function(){
                var results=[];
                results[0]=[{transcript:'再核对一次分母是否相同。'}];
                results[0].isFinal=true;
                window.activeRecognition.onresult({resultIndex:0,results:results});
                window.activeRecognition.onerror({error:'network'});
                window.activeRecognition.onend();
            }""")
        assert second_reply.value.post_data_json == {"text": "再核对一次分母是否相同。"}
        page.wait_for_function("document.getElementById('answer').value===''")
        assert len(reply_requests) == 2

        page.locator("#voice").click()
        page.wait_for_function("recognitions.length===3")
        page.evaluate("""function(){
            window.activeRecognition.onerror({error:'network'});
            window.activeRecognition.onend();
        }""")
        page.get_by_text("语音服务连接失败", exact=False).wait_for()
        assert len(reply_requests) == 2

        page.locator("#voice").click()
        page.wait_for_function("recognitions.length===4")
        page.locator("#settings").click()
        page.get_by_text("撤回浏览器朗读授权", exact=True).click()
        page.locator("#chat button").last.click()
        page.get_by_text("语音播放失败", exact=False).wait_for()
        page.locator("#voice").click()
        page.wait_for_function("recognitions.length===5")
        page.evaluate("""function(){
            window.lateRecognitionResult=window.activeRecognition.onresult;
            window.lateRecognitionEnd=window.activeRecognition.onend;
        }""")
        page.get_by_role("button", name="2. 知识点介绍").click()
        page.wait_for_function("document.getElementById('lesson').textContent.includes('知识点介绍')")
        assert page.locator("#coursewarePage option").first.is_enabled()
        assert page.evaluate("browserSpeechCancels") > cancellations_before_stage_change
        assert page.evaluate("browserSpeech.length") == 1
        assert len(tts_requests) == 3
        page.evaluate("""function(){
            var results=[];
            results[0]=[{transcript:'切环节前开始的迟到语音不应发送。'}];
            results[0].isFinal=true;
            window.lateRecognitionResult({resultIndex:0,results:results});
            window.lateRecognitionEnd();
        }""")
        assert len(reply_requests) == 2
        browser.close()


def test_tiered_guidance_notes_and_console_read_keep_sessions_clean(tmp_path):
    helpers.run_isolated(
        tmp_path,
        helpers.COMMON
        + REHEARSAL_COURSEWARE_HELPERS
        + r'''
from sqlalchemy import func
os.environ["TEACHING_DOCUMENT_AI_EGRESS_APPROVED"] = "1"
with TestClient(app) as client:
    th, sh, sid, school_id = setup(client, weekend=True)
    with legacy.SessionLocal() as db:
        program = db.scalar(select(legacy.TeachingProgram).where(legacy.TeachingProgram.school_id == school_id))
        lesson = legacy.TeachingLesson(
            school_id=school_id, program_id=program.id, subject="数学",
            lesson_no=305, title="同分母分数比较", core_target="同分母分数比较",
            teacher_plan="热身：先说说同分母分数怎样比较，再进入本课例题。",
            examples_json=json.dumps(["例题：判断同分母分数的大小"], ensure_ascii=False))
        db.add(lesson); db.commit(); lesson_id = lesson.id
        db.add(legacy.TeachingQuestion(
            school_id=school_id, program_id=program.id, lesson_id=lesson_id,
            stage="lesson", subject="数学", level="A", knowledge="同分母分数比较",
            stem="已审核练习：比较3/8和5/8",
            options_json=json.dumps(["3/8", "5/8"], ensure_ascii=False),
            correct_index=1, active=True))
        db.commit()
    teacher_id = client.get("/session", headers=th).json()["userID"]
    seed_rehearsal_courseware(lesson_id, school_id, teacher_id, [1, 2, 3])

    sessions_table = legacy.Base.metadata.tables["weekend_sessions"]
    notes_table = legacy.Base.metadata.tables["weekend_rehearsal_notes"]
    with legacy.SessionLocal() as db:
        original = db.execute(select(sessions_table)).all()
    turn = [0]
    def rehearsal_ai(db, user, feature, prompt, timeout=90, **kwargs):
        turn[0] += 1
        if "studentText" in prompt:
            return json.dumps({"studentText": "我根据本环节题目试着回答。"}, ensure_ascii=False)
        return "第" + str(turn[0]) + "次提问：这条课件内容怎样帮助我理解教案？"
    legacy._ai_call = rehearsal_ai

    base = "/api/weekend/rehearsal"
    started = client.post(base + "/start", headers=th, json={"lessonId": lesson_id})
    assert started.status_code == 200, started.text
    started_body = started.json()
    stages = {stage["no"]: stage for stage in started_body["stages"]}
    guidance = stages[1]["guidance"]
    assert set(("basic", "standard", "advanced")) <= set(guidance), guidance
    for tier in ("basic", "standard", "advanced"):
        assert guidance[tier]["stuck"] and len(guidance[tier]["steps"]) >= 3

    for role in ("basic", "standard", "advanced"):
        changed = client.post(base + "/" + started_body["session_id"] + "/role", headers=th, json={"role": role})
        assert changed.status_code == 200, changed.text
        assert changed.json()["student_role"] == role
    legacy_changed = client.post(base + "/" + started_body["session_id"] + "/role", headers=th, json={"role": "misconception"})
    assert legacy_changed.status_code == 200 and legacy_changed.json()["student_role"] == "misconception"

    notes_url = base + "/lesson/" + str(lesson_id) + "/notes"
    with legacy.SessionLocal() as db:
        assert not db.execute(select(notes_table)).first()
    saved = client.put(notes_url, headers=th, json={
        "stageNo": 1,
        "basic": "先让学生读条件",
        "standard": "列条件防漏看",
        "advanced": "换分母变式追问",
    })
    assert saved.status_code == 200, saved.text
    assert saved.json()["basic"] == "先让学生读条件"
    got = client.get(notes_url + "?stageNo=1", headers=th)
    assert got.status_code == 200 and got.json()["advanced"] == "换分母变式追问"

    with legacy.SessionLocal() as db:
        assert db.execute(select(sessions_table)).all() == original
        before_count = db.execute(select(func.count()).select_from(sessions_table)).scalar()
    created = client.post("/teacher/weekend/sessions", headers=th, json={"lessonId": lesson_id})
    assert created.status_code == 200, created.text
    weekend_sid = created.json()["id"]
    console = client.get(base + "/session/" + str(weekend_sid) + "/notes?stageNo=1", headers=th)
    assert console.status_code == 200, console.text
    assert console.json()["basic"] == "先让学生读条件"
    with legacy.SessionLocal() as db:
        after_count = db.execute(select(func.count()).select_from(sessions_table)).scalar()
        rows = db.execute(select(sessions_table.c.id).order_by(sessions_table.c.id)).scalars().all()
    assert after_count == before_count + 1
    assert rows[-1] == weekend_sid

    assert "课前分层引导锦囊" in client.get("/v1/weekend", headers=th).text
    with legacy.SessionLocal() as db:
        note_rows = db.execute(select(notes_table.c.stage_no, notes_table.c.basic_text).where(
            notes_table.c.lesson_id == lesson_id,
        )).all()
    assert len(note_rows) == 1 and note_rows[0].stage_no == 1 and note_rows[0].basic_text == "先让学生读条件"
print("OK")
''',
    )
