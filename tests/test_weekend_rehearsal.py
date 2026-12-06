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
    assert session["mock_submissions"][0]["answers"][0]["likelyError"] == "漏看题目条件"
    result = rehearsal.teacher_reply(sid, "先找出分母相同，再比较分子。", 10, 20)
    assert len(result["studentText"]) <= 80 and result["coachHint"]
    finished = rehearsal.finish_and_report(sid, 10, 20)
    assert finished["status"] == "finished"
    assert {"overallScore", "clarityScore", "pacingScore", "accuracyScore", "strengths", "improvements", "sampleScripts"} <= finished["report"].keys()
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
