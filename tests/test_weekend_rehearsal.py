from __future__ import annotations

import importlib.util
import json
import pytest
import sys
from pathlib import Path

from changying.services import weekend_rehearsal as rehearsal

ROOT = Path(__file__).resolve().parents[1]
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
            lesson={"id": 4, "subject": "数学", "title": "分数比较"},
        )
    assert len(rehearsal._SESSIONS) == before

    assistant_turn = 0

    def mock_llm(prompt, timeout):
        nonlocal assistant_turn
        if "assistantText" in prompt:
            return json.dumps({
                "assistantText": "这道题的分母相同，可以引导关注分子3和5的大小关系。",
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
        return f"这节课可以结合3/8和5/8，引导关注比较依据{assistant_turn}。"

    session = rehearsal.start_rehearsal(
        school_id=10,
        teacher_id=20,
        grade=5,
        lesson={"id": 4, "subject": "数学", "title": "分数比较", "core_target": "同分母分数比较"},
        questions=[{"stem": "比较 3/8 和 5/8"}],
        llm_call=mock_llm,
    )
    sid = session["session_id"]
    assert session["current_stage"] == 1
    assert len(session["stages"]) == 7
    assert session["messages"][0]["role"] == "assistant"
    assert session["messages"][0]["source"] == "ai"
    for wrong_school, wrong_teacher in ((11, 20), (10, 21)):
        with pytest.raises(KeyError):
            rehearsal.get_rehearsal(sid, wrong_school, wrong_teacher)
    rehearsal.advance_stage(sid, 4, 10, 20, mock_llm)
    session = rehearsal.get_rehearsal(sid, 10, 20)
    assert session["current_stage"] == 4
    result = rehearsal.teacher_reply(sid, "先找出分母相同，再比较分子。", 10, 20, mock_llm)
    assert len(result["assistantText"]) <= 160
    assert result["source"] == "ai"
    assert result["session"]["messages"][-1]["role"] == "assistant"
    assert "mock_submissions" not in result["session"]
    finished = rehearsal.finish_and_report(sid, 10, 20, mock_llm)
    assert finished["status"] == "finished"
    assert {"overallScore", "clarityScore", "pacingScore", "accuracyScore", "strengths", "improvements", "sampleScripts"} <= finished["report"].keys()
    assert finished["report"]["accuracyScore"] is None


def test_stage_opening_uses_course_material_without_inventing_student_answers():
    calls = []

    def mock_llm(prompt, timeout):
        calls.append(prompt)
        return f"本环节可以围绕3/8和5/8展开，请从材料中的比较条件开始讲解{len(calls)}。"

    lesson = {
        "id": 45,
        "subject": "数学",
        "title": "分数比较",
        "core_target": "## 同分母分数比较\n课程定位与节奏分配（120分钟）",
        "teacher_plan": "在自己的设备上独立完成\n请有代表性的同学讲解思路",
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
    assert session["messages"][0]["role"] == "assistant"
    assert session["messages"][0]["source"] == "ai"
    assert "3/8和5/8" in first_text
    assert len(first_text) <= 120
    assert all(token not in first_text for token in ("#", "分钟", "在自己的设备上独立完成"))
    assert "不是学生角色" in calls[0]

    session = rehearsal.advance_stage(session["session_id"], 4, 10, 20, mock_llm)
    message = session["messages"][-1]
    assert message["role"] == "assistant"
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
            return f"本环节可以围绕{material[:8]}展开，老师可结合材料引导说明{assistant_turn}。"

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
        assistant_messages = [message for message in session["messages"] if message["role"] == "assistant"]
        assert all(message["source"] == "ai" for message in assistant_messages)
        assert len(assistant_messages) == len(stages)
        assert len({message["text"] for message in assistant_messages}) == len(stages)
        assert not any(message["role"] == "student" for message in session["messages"])
        assert len(prompts) >= len(stages)
        for stage in stages:
            stage_prompt = next(prompt for prompt in prompts if f"当前教学环节：{stage['name']}" in prompt)
            assert f"学科：{subject}" in stage_prompt
            assert f"环节目标：{stage['goal']}" in stage_prompt
            assert material in stage_prompt
            assert "不是学生角色" in stage_prompt


def test_ai_failure_does_not_advance_stage_or_leave_partial_teacher_turn():
    lesson = {
        "id": 91,
        "course_type": "math",
        "subject": "数学",
        "title": "同分母分数比较",
        "core_target": "同分母分数比较",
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
        return '{"assistantText":""}'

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


def test_teacher_reply_without_stage_material_requests_courseware_instead_of_inventing():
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
        },
        stages=rehearsal.stages_for("math"),
        llm_call=lambda prompt, timeout: "我先回想一下前面学过的内容。",
    )
    session = rehearsal.advance_stage(session["session_id"], 2, 10, 20, lambda prompt, timeout: "我开始理解了，还想继续看看例题。")

    def unusable_reply(prompt, timeout):
        prompts.append(prompt)
        return json.dumps({
            "assistantText": "我现在没有看到知识点介绍这一环节的课件内容，可以先补充要讨论的材料。",
        }, ensure_ascii=False)

    reply = rehearsal.teacher_reply(
        session["session_id"],
        "请先观察课件上的关键词。",
        10,
        20,
        unusable_reply,
    )

    assert reply["source"] == "ai"
    assert "assistantText" in reply
    assert "暂无本环节已审核课件或备课材料" in prompts[0]
    assert "标题不能代替本环节课件" not in prompts[0].split("阶段材料：", 1)[1]


def test_ai_interaction_is_bound_to_each_subject_and_stage_without_student_roleplay():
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
            if "assistantText" in prompt:
                return json.dumps({
                    "assistantText": f"结合{topic[:8]}，可以按本环节目标推进第{turn}步。",
                }, ensure_ascii=False)
            return f"本环节可以围绕{topic[:8]}展开，老师可从材料里的具体内容开始讲解{turn}。"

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
            if message["role"] == "assistant"
        ]
        assistant_messages = [
            message for message in session["messages"]
            if message["role"] == "assistant"
        ]
        assert len(assistant_lines) == len(stages)
        assert all(message["source"] == "ai" for message in assistant_messages)
        assert len(set(assistant_lines)) == len(assistant_lines)
        assert all(topic[:8] in line for line in assistant_lines)
        assert not any(message["role"] == "student" for message in session["messages"])
        assert all(topic in prompt for prompt in prompts)
        assert "mock_submissions" not in session


def test_report_uses_ai_and_rejects_malformed_response_without_fallback():
    lesson = {
        "id": 82,
        "course_type": "math",
        "subject": "数学",
        "title": "同分母分数比较",
        "core_target": "同分母分数比较",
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
        + r'''
from datetime import datetime
from sqlalchemy import insert, select

from changying.web.weekend_courseware import register_courseware_table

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
            examples_json=json.dumps(["比较3/8和5/8"], ensure_ascii=False),
        )
        db.add(lesson)
        db.commit()
        lesson_id = lesson.id
        table = register_courseware_table(legacy)
        items = [
            {
                "stage": 2, "page": 0, "kind": "steps", "status": "approved",
                "pageText": "例题：比较3/8和5/8，先确认分母都是8。",
                "approvedPageText": "例题：比较3/8和5/8，先确认分母都是8。",
                "approved": {
                    "title": "同分母分数比较",
                    "problem": "比较3/8和5/8，先确认分母都是8。",
                    "steps": ["先看两个分数的分母都是8", "再比较分子3和5"],
                    "answer": "老师专用答案：5/8更大。",
                },
            },
            {
                "stage": 2, "page": 1, "kind": "steps", "status": "draft",
                "pageText": "未审核草稿不可进入模拟",
                "approved": None,
            },
            {
                "stage": 3, "page": 0, "kind": "slide", "status": "approved",
                "pageText": "第三环节：用数轴观察0到1之间的分数位置。",
                "approvedPageText": "第三环节：用数轴观察0到1之间的分数位置。",
                "approved": {
                    "title": "数轴观察",
                    "slides": [{"heading": "数轴", "body": ["0到1之间的等分位置"]}],
                },
            },
            {
                "stage": 4, "page": 0, "kind": "steps", "status": "draft",
                "pageText": "待审核课件不能作为练习材料",
                "approved": {"problem": "待审核课件内容"},
            },
            {
                "stage": 5, "page": 0, "kind": "steps",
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
            approved_json=json.dumps([[2, 0], [3, 0]], ensure_ascii=False),
            approved_stage=None,
            template_id=None,
            live_json="{}",
            updated_at=datetime.utcnow(),
        ))
        db.commit()

    def rehearsal_ai(db, user, feature, prompt, timeout=90, **kwargs):
        prompts.append(prompt)
        if "assistantText" in prompt:
            return json.dumps({
                "assistantText": "这页课件先确认分母都是8，下一步可以用数轴说明3份和5份的位置。",
            }, ensure_ascii=False)
        if "分母都是8" in prompt:
            return "本环节课件写明分母都是8，可以围绕3和5的关系继续讲解。"
        if "数轴观察" in prompt or "数轴" in prompt:
            return "本环节课件安排用数轴观察分数位置，可以先定位0和1之间的等分点。"
        return "本课是分数比较，开始前可以先明确今天要用的比较方法。"

    legacy._ai_call = rehearsal_ai
    page = client.get("/weekend/rehearsal/" + str(lesson_id), headers=th)
    assert page.status_code == 200 and "stageMaterial()" in page.text
    assert "本环节已审核课件" in page.text and "本环节备课材料" in page.text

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
    assert "未审核草稿" not in stage_two["material"]
    assert stage_three["has_approved_courseware"] is True
    assert "数轴观察" in stage_three["material"]
    assert "分母都是8" not in stage_three["material"]
    assert stage_four["has_approved_courseware"] is False
    assert "待审核课件内容" not in stage_four["material"]
    assert stage_five["has_approved_courseware"] is False
    assert "无审核状态的课件内容" not in stage_five["material"]

    session_path = "/api/weekend/rehearsal/" + session["session_id"]
    changed = client.post(session_path + "/stage", headers=th, json={"stage": 2})
    assert changed.status_code == 200
    stage_prompt = prompts[-1]
    assert "当前教学环节：知识点介绍" in stage_prompt
    assert "不是学生角色" in stage_prompt
    assert "先确认分母都是8" in stage_prompt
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
    assert "assistantText" in reply.json()
    assert "3份和5份" in reply.json()["assistantText"]

    changed = client.post(session_path + "/stage", headers=th, json={"stage": 3})
    assert changed.status_code == 200
    next_stage_prompt = prompts[-1]
    assert "当前教学环节：例题讲解" in next_stage_prompt
    assert "数轴观察" in next_stage_prompt
    assert "分母都是8" not in next_stage_prompt
print("OK")
''',
    )


def test_api_routes_teacher_scope_tts_stt_fallback_and_flow(tmp_path):
    helpers.run_isolated(
        tmp_path,
        helpers.COMMON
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
            examples_json=json.dumps(["比较 3/8 和 5/8"], ensure_ascii=False))
        db.add(lesson); db.commit(); lesson_id = lesson.id
    page = client.get("/weekend/rehearsal/" + str(lesson_id), headers=th)
    assert page.status_code == 200
    assert "网站内置课堂 AI" in page.text and "结束演练并生成报告" in page.text
    assert "网站课堂 AI 当前未获外部调用授权" in page.text
    assert "本地规则示例" not in page.text and "学生人设" not in page.text
    assert "与老师语音互动" in page.text and "模拟学生" not in page.text
    assert "练习作答" not in page.text and "studentText" not in page.text
    assert "SpeechRecognition" in page.text and "识别完成" not in page.text
    assert "说话并自动发送" in page.text and "课堂 AI 互动搭档" not in page.text
    assert "语音识别由当前浏览器提供" in page.text
    base = "/api/weekend/rehearsal"
    assert client.post(base + "/start", headers=sh, json={"lessonId": lesson_id}).status_code == 403

    replies_by_prompt = []
    def rehearsal_ai(db, user, feature, prompt, timeout=90, **kwargs):
        replies_by_prompt.append(prompt)
        if "assistantText" in prompt:
            return json.dumps({
                "assistantText": "这道题的分母相同，接下来可以结合3和5说明比较依据。",
            }, ensure_ascii=False)
        if "clarityScore" in prompt:
            return json.dumps({
                "overallScore": 80, "clarityScore": 82, "pacingScore": 78, "accuracyScore": None,
                "strengths": ["结合题目进行了讲解"], "improvements": ["继续关注学生回答"],
                "sampleScripts": [{"situation": "学生比较分数", "script": "说说你比较的依据。"}],
            }, ensure_ascii=False)
        if "当前教学环节：布置课后" in prompt:
            return "本课的收尾可以回顾同分母分数的比较方法，并布置一道巩固题。"
        if "当前教学环节：随堂练习" in prompt:
            return "随堂练习是比较3/8和5/8，可以请老师讲解如何使用分母相同这一条件。"
        if "课程：植物生长观察" in prompt:
            return "植物生长观察这门科学课关注生长变化，可以围绕观察记录和变化依据展开。"
        return "本环节聚焦分数比较，可以结合材料中的具体条件继续讲解。"

    legacy._ai_call = rehearsal_ai
    os.environ["TEACHING_DOCUMENT_AI_EGRESS_APPROVED"] = "1"
    with patch.object(legacy, "_ai_call", side_effect=RuntimeError("offline")):
        failed_start = client.post(base + "/start", headers=th, json={"lessonId": lesson_id})
    assert failed_start.status_code == 503
    started = client.post(base + "/start", headers=th, json={"lessonId": lesson_id})
    assert started.status_code == 200, started.text
    session = started.json(); sid = session["session_id"]; path = base + "/" + sid
    assert len(session["stages"]) == 7 and session["messages"]
    assert session["messages"][0]["source"] == "ai"
    assert client.get(path, headers=th).status_code == 200
    stage_four = client.post(path + "/stage", headers=th, json={"stage": 4})
    assert stage_four.status_code == 200 and stage_four.json()["messages"][-1]["role"] == "assistant"
    assert "mock_submissions" not in stage_four.json()
    reply = client.post(path + "/reply", headers=th, json={"text":"先看分母，再比较分子"})
    assert reply.status_code == 200 and reply.json()["source"] == "ai"
    assert "assistantText" in reply.json() and "studentText" not in reply.json()
    seventh = client.post(path + "/stage", headers=th, json={"stage": 7})
    assert seventh.status_code == 200 and seventh.json()["current_stage"] == 7
    assert client.post(path + "/stage", headers=th, json={"stage": 8}).status_code == 422
    assert client.post(path + "/finish", headers=th).json()["report"]["overallScore"] > 0
    assert client.get(path, headers=sh).status_code == 403
    os.environ.pop("TEACHING_DOCUMENT_AI_EGRESS_APPROVED", None)
    assert client.post(path + "/reply", headers=th, json={"text":"继续解释"}).status_code == 403
    assert "网站课堂 AI 当前未获外部调用授权" in client.get("/weekend/rehearsal/" + str(lesson_id), headers=th).text
    assert client.post(base + "/tts", headers=th, json={"text":"你好"}).json()["fallback"] == "browser_speech"
    assert not tts_calls
    os.environ["TEACHING_DOCUMENT_AI_EGRESS_APPROVED"] = "1"
    approved_page = client.get("/weekend/rehearsal/" + str(lesson_id), headers=th)
    assert "网站课堂 AI 已获外部调用授权" in approved_page.text
    tts_allowed = client.post(base + "/tts", headers=th, json={"text":"课程示例"})
    assert tts_allowed.status_code == 200 and tts_allowed.headers["content-type"].startswith("audio/mpeg")
    assert tts_calls == ["课程示例"]
    result = client.post(base + "/stt", headers=th, files={"audio": ("voice.webm", b"audio", "audio/webm")})
    assert result.status_code == 200 and result.json()["fallback"] == "browser_speech"

    with legacy.SessionLocal() as db:
        science = legacy.TeachingLesson(school_id=school_id, program_id=program_id, subject="科学",
            lesson_no=302, title="植物生长观察", core_target="观察植物生长变化并记录依据")
        db.add(science); db.commit(); science_id = science.id
    generic_started = client.post(base + "/start", headers=th, json={"lessonId": science_id})
    assert generic_started.status_code == 200, generic_started.text
    assert len(generic_started.json()["stages"]) == 6
    assert generic_started.json()["stages"][0]["name"] == "回顾与导入"
    assert generic_started.json()["messages"][0]["role"] == "assistant"
    assert "植物生长观察" in generic_started.json()["messages"][0]["text"]
assert [scope for _, scope in rate_check_calls] == ["rehearsal_text"] * 7
print("OK")
''',
    )
