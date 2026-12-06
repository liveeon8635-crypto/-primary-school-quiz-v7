"""In-memory teacher rehearsal sessions for weekend lessons."""

from __future__ import annotations

import json
import threading
import time
import uuid
from typing import Any, Callable

from changying.services.weekend_stages import stage_content, stages_for

PERSONAS = {
    "curious": "基础薄弱、认真但爱追问的学生",
    "careless": "思维跳跃、容易漏看条件的学生",
    "quiet": "表达较少、需要鼓励才会说出想法的学生",
}
_SESSIONS: dict[str, dict[str, Any]] = {}
_LOCK = threading.RLock()


def _stage_prompt(session: dict[str, Any], stage: dict[str, Any]) -> str:
    material = stage.get("material") or session.get("lesson_title") or "本节课内容"
    if stage.get("key") in {"practice", "review", "integrated_practice", "writing_practice"}:
        return f"老师，我做了这道题：{material}。我把条件看漏了，能帮我看看从哪一步开始不对吗？"
    return f"老师，关于“{material}”，我有点没弄明白。你能用一个简单例子再讲讲吗？"


def _submission(session: dict[str, Any], stage: dict[str, Any]) -> dict[str, Any]:
    question = next(iter(session.get("questions") or []), {})
    stem = str(question.get("stem") or stage.get("material") or session["lesson_title"])
    mistake = "漏看题目条件" if session["persona"] == "careless" else "把部分量当成整体"
    return {
        "studentName": "模拟学生",
        "stage": stage["no"],
        "answers": [{"question": stem, "answer": "我按题目中的第一个数字直接计算了", "likelyError": mistake}],
    }


def _student_message(session: dict[str, Any], stage: dict[str, Any]) -> dict[str, Any]:
    message = {"role": "student", "stage": stage["no"], "text": _stage_prompt(session, stage)}
    session["messages"].append(message)
    if stage["key"] in {"practice", "review", "integrated_practice", "writing_practice"}:
        submission = _submission(session, stage)
        session["mock_submissions"].append(submission)
        message["mockSubmission"] = submission
    return message


def start_rehearsal(
    *,
    school_id: int,
    teacher_id: int,
    lesson: dict[str, Any],
    grade: Any,
    stages: list[dict[str, Any]] | None = None,
    questions: list[dict[str, Any]] | None = None,
    persona: str = "curious",
) -> dict[str, Any]:
    if persona not in PERSONAS:
        raise ValueError("persona 不受支持")
    course_stages = stages or stages_for(lesson.get("course_type") or "math")
    course_stages = [dict(stage) for stage in course_stages[:6]]
    if not course_stages:
        raise ValueError("该课次没有可用的六阶教案")
    now = time.monotonic()
    session_id = uuid.uuid4().hex
    for stage in course_stages:
        lines = stage_content(stage["no"], lesson, lesson.get("course_type") or "math")
        stage["material"] = "；".join(lines[:3])[:400]
    session = {
        "session_id": session_id, "school_id": int(school_id), "teacher_id": int(teacher_id),
        "lesson_id": int(lesson["id"]), "subject": str(lesson.get("subject") or ""),
        "grade": grade, "lesson_title": str(lesson.get("title") or "未命名课次"),
        "stages": course_stages, "current_stage": 1, "persona": persona, "persona_description": PERSONAS[persona],
        "messages": [], "mock_submissions": [], "stage_timings": [], "status": "active",
        "report": None, "started_at": now, "_stage_started_at": now,
        "lesson_context": {key: str(lesson.get(key) or "")[:1600] for key in ("core_target", "teacher_plan", "ppt_json", "examples_json")},
        "questions": list(questions or []),
    }
    with _LOCK:
        _SESSIONS[session_id] = session
        _student_message(session, course_stages[0])
        return _public_session(session)


def _owned_session(session_id: str, school_id: int, teacher_id: int) -> dict[str, Any]:
    session = _SESSIONS.get(session_id)
    if session is None or session["school_id"] != int(school_id) or session["teacher_id"] != int(teacher_id):
        raise KeyError("没有找到这次演练")
    return session


def _public_session(session: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in session.items() if not key.startswith("_") and key not in {"lesson_context", "questions"}}


def get_rehearsal(session_id: str, school_id: int, teacher_id: int) -> dict[str, Any]:
    with _LOCK:
        return _public_session(_owned_session(session_id, school_id, teacher_id))


def advance_stage(session_id: str, target_stage: int, school_id: int, teacher_id: int) -> dict[str, Any]:
    with _LOCK:
        session = _owned_session(session_id, school_id, teacher_id)
        if session["status"] != "active":
            raise ValueError("演练已结束")
        if not 1 <= int(target_stage) <= len(session["stages"]):
            raise ValueError("阶段需在 1 至 6 之间")
        now = time.monotonic()
        session["stage_timings"].append({
            "stage": session["current_stage"],
            "seconds": max(0, round(now - session["_stage_started_at"])),
        })
        session["current_stage"] = int(target_stage)
        session["_stage_started_at"] = now
        _student_message(session, session["stages"][int(target_stage) - 1])
        return _public_session(session)


def _fallback_reply(text: str, session: dict[str, Any]) -> tuple[str, str]:
    if any(token in text for token in ("因为", "所以", "先", "再", "举例", "条件", "方法")):
        return "哦，我听懂一些了！那题目里这个条件要怎么用呢？", "思路有步骤，可以再确认学生是否能用自己的话复述关键条件。"
    return "我好像懂了一点点，可是为什么要这样做呀？", "可以补充一个具体例子，并请学生说说第一步怎么想。"


def teacher_reply(
    session_id: str,
    teacher_text: str,
    school_id: int,
    teacher_id: int,
    llm_call: Callable[..., str] | None = None,
) -> dict[str, Any]:
    text = (teacher_text or "").strip()
    if not text or len(text) > 2000:
        raise ValueError("回答需为 1 至 2000 字")
    with _LOCK:
        session = _owned_session(session_id, school_id, teacher_id)
        if session["status"] != "active":
            raise ValueError("演练已结束")
        session["messages"].append({"role": "teacher", "stage": session["current_stage"], "text": text})
        stage = session["stages"][session["current_stage"] - 1]
        recent = session["messages"][-6:]
        prompt = (
            f"你扮演{session['persona_description']}，并给教师演练教练提示。只根据给定课次知识边界回答，不编造知识。"
            "返回 JSON：studentText（口语短反馈，不超过80字）、coachHint（具体、友善的一句提示）。"
            f"\n学科：{session['subject']}；年级：{session['grade']}；阶段：{stage['name']}；"
            f"知识边界：{session['lesson_context']}\n最近对话：{json.dumps(recent, ensure_ascii=False)}"
        )
    result = None
    if llm_call:
        try:
            raw = llm_call(prompt, timeout=12)
            candidate = json.loads(raw)
            if isinstance(candidate, dict) and candidate.get("studentText") and candidate.get("coachHint"):
                result = {
                    "studentText": str(candidate["studentText"])[:80],
                    "coachHint": str(candidate["coachHint"])[:240],
                }
        except Exception:
            result = None
    if result is None:
        student_text, hint = _fallback_reply(text, session)
        result = {"studentText": student_text[:80], "coachHint": hint}
    with _LOCK:
        session = _owned_session(session_id, school_id, teacher_id)
        session["messages"].append({"role": "student", "stage": session["current_stage"], "text": result["studentText"]})
        return {**result, "session": _public_session(session)}


def _fallback_report(session: dict[str, Any]) -> dict[str, Any]:
    teacher_answers = [item["text"] for item in session["messages"] if item["role"] == "teacher"]
    timed = [item["seconds"] for item in session["stage_timings"]]
    pacing = max(55, 90 - max(0, (max(timed, default=0) - 900) // 60) * 2)
    clarity = min(95, 65 + 8 * sum(any(word in answer for word in ("因为", "所以", "先", "再", "例如", "举例")) for answer in teacher_answers))
    sample_scripts = []
    seen_questions = set()
    for submission in session["mock_submissions"]:
        for answer in submission["answers"]:
            question = answer["question"]
            if question in seen_questions:
                continue
            seen_questions.add(question)
            sample_scripts.append({
                "situation": f"学生在“{question[:60]}”中{answer['likelyError']}",
                "script": "先别急着算，我们一起把题目条件圈出来。你说说每个条件告诉了我们什么，再选合适的方法试一试。",
            })
    if not sample_scripts:
        sample_scripts.append({
            "situation": "学生对本课内容提出疑问",
            "script": "我们先用一个熟悉的小例子试试看。你说说第一步会怎么想？",
        })
    return {
        "overallScore": round((clarity + pacing + 72) / 3), "clarityScore": clarity,
        "pacingScore": pacing, "accuracyScore": 72,
        "strengths": ["完成了模拟互动并回应学生疑问。"] if teacher_answers else ["按阶段完成备课演练。"],
        "improvements": ["多用生活例子解释关键概念，再请学生复述。", "讲评时先定位错因，再引导学生自己订正。"],
        "sampleScripts": sample_scripts[:8],
        "note": "本地规则生成的练习性建议，分数不代表正式教学评价。",
    }


def finish_and_report(
    session_id: str,
    school_id: int,
    teacher_id: int,
    llm_call: Callable[..., str] | None = None,
) -> dict[str, Any]:
    with _LOCK:
        session = _owned_session(session_id, school_id, teacher_id)
        if session["status"] == "finished":
            return _public_session(session)
        now = time.monotonic()
        session["stage_timings"].append({"stage": session["current_stage"], "seconds": max(0, round(now - session["_stage_started_at"]))})
        transcript = json.dumps({"messages": session["messages"], "stage_timings": session["stage_timings"]}, ensure_ascii=False)
        prompt = (
            "请基于以下演练逐字稿和阶段用时，返回 JSON，字段 overallScore、clarityScore、"
            "pacingScore、accuracyScore（0-100整数）、strengths、improvements、sampleScripts。"
            "sampleScripts 为逐题示范话术数组。评价需温和、具体，不臆测未出现的信息。\n" + transcript[:14000]
        )
    report = None
    if llm_call:
        try:
            candidate = json.loads(llm_call(prompt, timeout=18))
            required = {"overallScore", "clarityScore", "pacingScore", "accuracyScore", "strengths", "improvements", "sampleScripts"}
            if isinstance(candidate, dict) and required <= candidate.keys():
                report = candidate
        except Exception:
            report = None
    with _LOCK:
        session = _owned_session(session_id, school_id, teacher_id)
        session["report"] = report or _fallback_report(session)
        session["status"] = "finished"
        return _public_session(session)


__all__ = [
    "PERSONAS", "start_rehearsal", "get_rehearsal", "advance_stage",
    "teacher_reply", "finish_and_report",
]
