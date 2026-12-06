from __future__ import annotations

import importlib.util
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
    assert len(session["stages"]) == 6
    rehearsal.advance_stage(sid, 4, 10, 20)
    session = rehearsal.get_rehearsal(sid, 10, 20)
    assert session["current_stage"] == 4
    assert "分子和分母分别相加" in session["mock_submissions"][0]["answers"][0]["likelyError"]
    result = rehearsal.teacher_reply(sid, "先找出分母相同，再比较分子。", 10, 20)
    assert len(result["studentText"]) <= 80 and result["coachHint"]
    finished = rehearsal.finish_and_report(sid, 10, 20)
    assert finished["status"] == "finished"
    assert {"overallScore", "clarityScore", "pacingScore", "accuracyScore", "strengths", "improvements", "sampleScripts"} <= finished["report"].keys()


def test_stage_messages_are_clean_and_real_question_submission_uses_llm():
    calls = []

    def mock_llm(prompt, timeout):
        calls.append(prompt)
        if "返回 JSON，字段 answer 和 likelyError" in prompt:
            return '{"answer":"我把3和5相加，又把8和8相加，写成8/16。","likelyError":"把分子分母分别相加了"}'
        return "老师，为什么分母一样时只比较上面的数就能知道哪个分数更大呢？"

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
    assert first_text == "老师，为什么分母一样时只比较上面的数就能知道哪个分数更大呢？"
    assert 25 <= len(first_text) <= 55
    assert all(token not in first_text for token in ("#", "分钟", "在自己的设备上独立完成"))

    session = rehearsal.advance_stage(session["session_id"], 4, 10, 20, mock_llm)
    message = session["messages"][-1]
    submission = message["mockSubmission"]["answers"][0]
    assert 25 <= len(message["text"]) <= 55
    assert all(token not in message["text"] for token in ("#", "分钟", "在自己的设备上独立完成"))
    assert submission["question"] == stem
    assert submission["question"] != "随堂练习：在自己的设备上独立完成"
    assert submission["answer"] == "我把3和5相加，又把8和8相加，写成8/16。"
    assert submission["likelyError"] == "把分子分母分别相加了"
    assert len(calls) == 3


def test_api_routes_teacher_scope_tts_stt_fallback_and_flow(tmp_path):
    helpers.run_isolated(
        tmp_path,
        helpers.COMMON
        + r'''
from unittest.mock import patch
with TestClient(app) as client:
    th, sh, sid, school_id = setup(client, weekend=True)
    with legacy.SessionLocal() as db:
        program = db.scalar(select(legacy.TeachingProgram).where(legacy.TeachingProgram.school_id == school_id))
        lesson = legacy.TeachingLesson(school_id=school_id, program_id=program.id, subject="数学",
            lesson_no=301, title="分数比较", core_target="同分母分数比较",
            examples_json=json.dumps(["比较 3/8 和 5/8"], ensure_ascii=False))
        db.add(lesson); db.commit(); lesson_id = lesson.id
    page = client.get("/weekend/rehearsal/" + str(lesson_id), headers=th)
    assert page.status_code == 200
    assert "备选辅助演练" in page.text and "结束演练并生成报告" in page.text
    assert "SpeechRecognition" in page.text and "教练微提示" in page.text
    base = "/api/weekend/rehearsal"
    assert client.post(base + "/start", headers=sh, json={"lessonId": lesson_id}).status_code == 403
    started = client.post(base + "/start", headers=th, json={"lessonId": lesson_id, "persona": "careless"})
    assert started.status_code == 200, started.text
    session = started.json(); sid = session["session_id"]; path = base + "/" + sid
    assert len(session["stages"]) == 6 and session["messages"]
    assert client.get(path, headers=th).status_code == 200
    assert client.post(path + "/stage", headers=th, json={"stage": 4}).json()["mock_submissions"]
    assert client.post(path + "/reply", headers=th, json={"text":"先看分母，再比较分子"}).status_code == 200
    assert client.post(path + "/finish", headers=th).json()["report"]["overallScore"] > 0
    assert client.get(path, headers=sh).status_code == 403
    assert client.post(base + "/tts", headers=th, json={"text":"你好"}).json()["fallback"] == "browser_speech"
    result = client.post(base + "/stt", headers=th, files={"audio": ("voice.webm", b"audio", "audio/webm")})
    assert result.status_code == 200 and result.json()["fallback"] == "browser_speech"
print("OK")
''',
    )
