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


def test_service_stage_reply_submission_and_report_fallback():
    session = rehearsal.start_rehearsal(
        school_id=10, teacher_id=20, grade=5,
        lesson={"id": 4, "subject": "数学", "title": "分数比较", "core_target": "同分母分数比较"},
        questions=[{"stem": "比较 3/8 和 5/8"}],
        persona="careless",
    )
    sid = session["session_id"]
    assert session["current_stage"] == 1
    assert len(session["stages"]) == 7
    for wrong_school, wrong_teacher in ((11, 20), (10, 21)):
        with pytest.raises(KeyError):
            rehearsal.get_rehearsal(sid, wrong_school, wrong_teacher)
    rehearsal.advance_stage(sid, 4, 10, 20)
    session = rehearsal.get_rehearsal(sid, 10, 20)
    assert session["current_stage"] == 4
    practice_answer = session["mock_submissions"][0]["answers"][0]
    assert "比较 3/8 和 5/8" in practice_answer["answer"]
    assert "本地模式未核验计算结果" in practice_answer["likelyError"]
    result = rehearsal.teacher_reply(sid, "先找出分母相同，再比较分子。", 10, 20)
    assert len(result["studentText"]) <= 80 and result["coachHint"]
    assert result["source"] == "local"
    assert "先找出分母相同" in result["studentText"]
    next_result = rehearsal.teacher_reply(sid, "再结合题目里的数字说明一下。", 10, 20)
    assert next_result["source"] == "local"
    assert next_result["studentText"] != result["studentText"]
    assert "再结合题目里的数字" in next_result["studentText"]
    finished = rehearsal.finish_and_report(sid, 10, 20)
    assert finished["status"] == "finished"
    assert {"overallScore", "clarityScore", "pacingScore", "accuracyScore", "strengths", "improvements", "sampleScripts"} <= finished["report"].keys()
    assert finished["report"]["accuracyScore"] is None


def test_stage_messages_are_clean_and_real_question_submission_uses_llm():
    calls = []

    def mock_llm(prompt, timeout):
        calls.append(prompt)
        if "返回 JSON，字段只有 answer" in prompt:
            return '{"answer":"我把3和5相加，又把8和8相加，写成8/16。"}'
        student_turns = sum("返回 JSON，字段只有 answer" not in item for item in calls)
        if student_turns == 1:
            return "老师，为什么分母一样时只比较上面的数就能知道哪个分数更大呢？"
        return "我把3/8和5/8放在一起看，分母相同时分子大小会怎样影响分数呢？"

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
        persona="curious",
        llm_call=mock_llm,
    )
    first_text = session["messages"][0]["text"]
    assert session["messages"][0]["source"] == "ai"
    assert first_text == "老师，为什么分母一样时只比较上面的数就能知道哪个分数更大呢？"
    assert 25 <= len(first_text) <= 55
    assert all(token not in first_text for token in ("#", "分钟", "在自己的设备上独立完成"))

    session = rehearsal.advance_stage(session["session_id"], 4, 10, 20, mock_llm)
    message = session["messages"][-1]
    assert message["source"] == "ai"
    submission = message["mockSubmission"]["answers"][0]
    assert 25 <= len(message["text"]) <= 55
    assert message["text"] != first_text
    assert all(token not in message["text"] for token in ("#", "分钟", "在自己的设备上独立完成"))
    assert submission["question"] == stem
    assert submission["question"] != "随堂练习：在自己的设备上独立完成"
    assert submission["answer"] == "我把3和5相加，又把8和8相加，写成8/16。"
    assert "未经过系统判分" in submission["likelyError"]
    assert len(calls) == 3


def test_every_course_stage_prompt_includes_subject_goal_and_lesson_material():
    courses = (
        ("math", "数学", "分数等分比较"),
        ("reading", "语文", "春游短文人物心情"),
        ("writing", "语文", "秋天校园观察片段"),
        ("english", "英语", "At the zoo 核心词汇"),
    )
    for course_type, subject, material in courses:
        prompts = []

        def mock_llm(prompt, timeout):
            if "返回 JSON，字段只有 answer" in prompt:
                return json.dumps({"answer": "我先随便选一个。"}, ensure_ascii=False)
            prompts.append(prompt)
            return "老师，我知道这一步要先看条件，可为什么换成这个数以后，结果就会不一样呢？"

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
        student_texts = [message["text"] for message in session["messages"] if message["role"] == "student"]
        assert all(message["source"] == "local" for message in session["messages"] if message["role"] == "student")
        assert len(set(student_texts)) == len(stages)
        assert len(prompts) == len(stages)
        for stage, prompt in zip(stages, prompts):
            assert f"学科：{subject}" in prompt
            assert f"当前教学环节：{stage['name']}" in prompt
            assert f"环节目标：{stage['goal']}" in prompt
            assert material in prompt


def test_offline_fallbacks_are_contextual_across_course_types():
    courses = (
        ("math", "数学", "同分母分数比较"),
        ("reading", "语文", "春游短文人物心情"),
        ("writing", "语文", "秋天校园观察片段"),
        ("english", "英语", "At the zoo 核心词汇"),
    )
    all_student_lines = []
    all_submission_answers = []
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
        session = rehearsal.start_rehearsal(
            school_id=10,
            teacher_id=20,
            grade=5,
            lesson=lesson,
            stages=stages,
            questions=[{"stem": f"请结合{topic}完成任务", "knowledge": topic}],
        )
        for stage in stages[1:]:
            session = rehearsal.advance_stage(session["session_id"], stage["no"], 10, 20)

        student_lines = [
            message["text"] for message in session["messages"]
            if message["role"] == "student"
        ]
        student_messages = [
            message for message in session["messages"]
            if message["role"] == "student"
        ]
        answers = [
            answer
            for submission in session["mock_submissions"]
            for answer in submission["answers"]
        ]
        assert len(student_lines) == len(stages)
        assert all(message["source"] == "local" for message in student_messages)
        assert len(set(student_lines)) == len(student_lines)
        assert len({line[:4] for line in student_lines}) >= 4
        assert all("我先围绕" not in line for line in student_lines)
        missing_topic_lines = [
            (index, line.encode("unicode_escape").decode("ascii"))
            for index, line in enumerate(student_lines)
            if topic[:8] not in line
        ]
        assert not missing_topic_lines, (course_type, topic[:8], missing_topic_lines)
        assert answers and all(topic in answer["answer"] for answer in answers)
        assert all("我只看了开头那一句" not in answer["answer"] for answer in answers)
        assert all("本地模式未" in answer["likelyError"] for answer in answers)
        all_student_lines.extend(student_lines)
        all_submission_answers.extend(answer["answer"] for answer in answers)

    assert len(set(all_student_lines)) == len(all_student_lines)
    assert len(set(all_submission_answers)) == len(all_submission_answers)


def test_report_ignores_unverified_accuracy_and_rejects_malformed_llm_shape():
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
    )
    finished = rehearsal.finish_and_report(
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
    assert finished["report"]["accuracyScore"] is None
    assert isinstance(finished["report"]["strengths"], list)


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
    assert "备选辅助演练" in page.text and "结束演练并生成报告" in page.text
    assert "外部 AI 未获授权" in page.text and "本地规则示例" in page.text
    assert "模拟学生作业 · 练习反馈" in page.text and "模拟作答反馈（未判分）：" in page.text
    assert "SpeechRecognition" in page.text and "教练微提示" in page.text
    base = "/api/weekend/rehearsal"
    assert client.post(base + "/start", headers=sh, json={"lessonId": lesson_id}).status_code == 403
    started = client.post(base + "/start", headers=th, json={"lessonId": lesson_id, "persona": "careless"})
    assert started.status_code == 200, started.text
    session = started.json(); sid = session["session_id"]; path = base + "/" + sid
    assert len(session["stages"]) == 7 and session["messages"]
    assert session["messages"][0]["source"] == "local"
    assert client.get(path, headers=th).status_code == 200
    assert client.post(path + "/stage", headers=th, json={"stage": 4}).json()["mock_submissions"]
    reply = client.post(path + "/reply", headers=th, json={"text":"先看分母，再比较分子"})
    assert reply.status_code == 200 and reply.json()["source"] == "local"
    seventh = client.post(path + "/stage", headers=th, json={"stage": 7})
    assert seventh.status_code == 200 and seventh.json()["current_stage"] == 7
    assert client.post(path + "/stage", headers=th, json={"stage": 8}).status_code == 422
    assert client.post(path + "/finish", headers=th).json()["report"]["overallScore"] > 0
    assert client.get(path, headers=sh).status_code == 403
    assert client.post(base + "/tts", headers=th, json={"text":"你好"}).json()["fallback"] == "browser_speech"
    assert not tts_calls
    os.environ["TEACHING_DOCUMENT_AI_EGRESS_APPROVED"] = "1"
    approved_page = client.get("/weekend/rehearsal/" + str(lesson_id), headers=th)
    assert "外部 AI 授权已开启" in approved_page.text
    assert "朗读文本可能发送到外部服务" in approved_page.text
    tts_allowed = client.post(base + "/tts", headers=th, json={"text":"课程示例"})
    assert tts_allowed.status_code == 200 and tts_allowed.headers["content-type"].startswith("audio/mpeg")
    assert tts_calls == ["课程示例"]
    os.environ.pop("TEACHING_DOCUMENT_AI_EGRESS_APPROVED", None)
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
    assert "植物生长观察" in generic_started.json()["messages"][0]["text"]
assert [scope for _, scope in rate_check_calls] == ["rehearsal_text"] * 6
print("OK")
''',
    )
