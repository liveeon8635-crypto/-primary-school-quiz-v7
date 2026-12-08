"""In-memory teacher rehearsal sessions for weekend lessons."""

from __future__ import annotations

import json
import logging
import re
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
logger = logging.getLogger(__name__)


_FLOW_TERMS = (
    "课程定位与节奏分配", "在自己的设备上独立完成", "请有代表性的同学讲解思路",
    "集中讨论第5环节", "集中讨论第 5 环节", "练习复盘", "随堂练习",
    "课堂互动", "课后反馈", "独立完成", "教师核对", "教师审核",
)


def _clean_lesson_content(raw: Any) -> list[str]:
    if isinstance(raw, (dict, list)):
        values = [raw] if isinstance(raw, dict) else raw
        lines = []
        for value in values:
            if isinstance(value, dict):
                lines.extend(str(value.get(key) or "") for key in ("title", "stem", "question", "text"))
            else:
                lines.append(str(value or ""))
    else:
        text = str(raw or "")
        try:
            decoded = json.loads(text)
            return _clean_lesson_content(decoded) if isinstance(decoded, (dict, list)) else _clean_lesson_content(str(decoded))
        except (TypeError, ValueError):
            lines = text.splitlines()
    cleaned = []
    for line in lines:
        line = re.sub(r"^\s*#{1,6}\s*", "", line).strip()
        line = re.sub(r"\(?\b\d+\s*[-–至到]\s*\d+\s*分钟\)?", "", line)
        line = re.sub(r"\(?\b\d+\s*分钟\)?", "", line)
        if not line or line.startswith("#") or any(term in line for term in _FLOW_TERMS):
            continue
        if len(line) > 180:
            line = line[:180]
        if line not in cleaned:
            cleaned.append(line)
    return cleaned


def _stage_material(session: dict[str, Any], stage: dict[str, Any]) -> str:
    key = stage.get("key")
    if key in {"practice", "review", "integrated_practice", "writing_practice"}:
        question = next(iter(session.get("questions") or []), {})
        stem = str(question.get("stem") or "").strip()
        return stem[:180] if stem else ""
    stage_material = _clean_lesson_content(stage.get("material"))
    if stage_material:
        return "；".join(stage_material[:2])[:180]
    candidates = _clean_lesson_content(session.get("lesson_context", {}).get("core_target"))
    for question in session.get("questions") or []:
        candidates.extend(_clean_lesson_content(question.get("knowledge")))
    if not candidates:
        candidates = _clean_lesson_content(session.get("lesson_title"))
    return "；".join(candidates[:2])[:180]


def _log_llm_failure(operation: str, llm_call: Callable[..., str] | None, exc: Exception | None = None) -> None:
    if exc is None:
        reason = "no LLM caller configured" if llm_call is None else "LLM returned an unusable response"
    else:
        reason = str(getattr(exc, "detail", None) or exc) or type(exc).__name__
        reason = re.sub(r"(?i)bearer\s+\S+", "Bearer [redacted]", reason)
        reason = re.sub(r"\b(?:sk|ds|key)-[A-Za-z0-9_-]{12,}\b", "[redacted]", reason)
        reason = reason[:240]
    logger.warning("Weekend rehearsal %s using local fallback: %s", operation, reason)


def _fallback_student_line(session: dict[str, Any], stage: dict[str, Any]) -> str:
    material = _stage_material(session, stage) or "本课的内容"
    material = material[:24].rstrip("，。！？；")
    teacher_lines = [item["text"] for item in session["messages"] if item["role"] == "teacher"]
    last_answer = teacher_lines[-1].strip()[:18].rstrip("，。！？；") if teacher_lines else ""
    if last_answer:
        candidates = [
            f"你刚说“{last_answer}”，我明白一点了。那这个想法怎么用在“{material}”里呀？",
            f"你说“{last_answer}”让我想到“{material}”，我现在该先看哪里呢？",
            f"我记住你说的“{last_answer}”了，可换到“{material}”时还要怎么做呢？",
        ]
    else:
        candidates = [
            f"我看到这题是“{material}”，这里的条件要怎么帮我想到第一步呀？",
            f"关于“{material}”，我有点好奇，为什么这里要先看这个条件呢？",
            f"这题说“{material}”，如果换个数字，刚才的方法还适用吗？",
        ]
    previous_line = next(
        (item["text"] for item in reversed(session["messages"]) if item["role"] == "student"),
        "",
    )
    offset = sum(item["role"] == "student" for item in session["messages"]) % len(candidates)
    for index in range(len(candidates)):
        candidate = candidates[(offset + index) % len(candidates)]
        if candidate != previous_line:
            return candidate
    return candidates[(offset + 1) % len(candidates)]


def _stage_prompt(session: dict[str, Any], stage: dict[str, Any], llm_call: Callable[..., str] | None = None) -> str:
    material = _stage_material(session, stage) or "本课的关键知识"
    recent = session["messages"][-6:]
    prompt = (
        f"请扮演小学{session.get('grade') or '五'}年级真人学生，学生人设是“{session['persona_description']}”。"
        f"当前阶段知识点或真题：{material}\n最近师生对话：{json.dumps(recent, ensure_ascii=False)}\n"
        "结合人设，用自然鲜活的儿童口语，直接向老师提出一个课件工具本身没有讲透的具体疑问。"
        "只输出学生说的话，25至55个汉字；严禁复读整道题干，严禁出现#、分钟、括号时间或流程说明。"
    )
    if llm_call:
        try:
            candidate = str(llm_call(prompt, timeout=12)).strip().strip('"“”')
            if 25 <= len(candidate) <= 55 and not any(token in candidate for token in ("#", "分钟", *_FLOW_TERMS)):
                return candidate
            _log_llm_failure("student question", llm_call)
        except Exception as exc:
            _log_llm_failure("student question", llm_call, exc)
    else:
        _log_llm_failure("student question", llm_call)
    return _fallback_student_line(session, stage)


def _submission(
    session: dict[str, Any],
    stage: dict[str, Any],
    llm_call: Callable[..., str] | None = None,
) -> dict[str, Any]:
    question = next(iter(session.get("questions") or []), {})
    stem = str(question.get("stem") or "本课关键知识练习").strip()[:180]
    if session.get("subject") in ("数学", "math", "") and re.search(r"\d+\s*/\s*\d+", stem):
        answer = "我把两个分子和分母都加了，结果算成 8/16。"
        mistake = "把分子和分母分别相加，忽略了分数大小的比较方法"
    elif session.get("subject") in ("数学", "math", ""):
        answer = "我把题里的两个数直接相加，算成8，没有先想清要用哪种方法。"
        mistake = "看到数字就直接相加，没有根据题意选择合适的运算方法"
    else:
        answer = "我只看了开头那一句，就选了看起来最熟悉的答案。"
        mistake = "只抓住局部信息，没有回到题目里找完整依据"
    if llm_call and question.get("stem"):
        prompt = (
            f"你是小学{session.get('grade') or '五'}年级{session.get('subject')}学生，按“{session['persona_description']}”的人设作答。"
            f"针对真题“{stem}”，返回 JSON，字段 answer 和 likelyError。"
            "answer 必须是一条具体、符合小学生常见误区的错误作答（数学给错列式或结果）；"
            "likelyError 简洁具体说明错因。不要复述题干，不要输出正确答案。"
        )
        try:
            result = json.loads(llm_call(prompt, timeout=12))
            if isinstance(result, dict) and result.get("answer") and result.get("likelyError"):
                answer = str(result["answer"])[:120]
                mistake = str(result["likelyError"])[:120]
            else:
                _log_llm_failure("mock answer", llm_call)
        except Exception as exc:
            _log_llm_failure("mock answer", llm_call, exc)
    elif llm_call is None:
        _log_llm_failure("mock answer", llm_call)
    return {
        "studentName": "模拟学生",
        "stage": stage["no"],
        "answers": [{"question": stem, "answer": answer, "likelyError": mistake}],
    }


def _student_message(session: dict[str, Any], stage: dict[str, Any], llm_call: Callable[..., str] | None = None) -> dict[str, Any]:
    message = {"role": "student", "stage": stage["no"], "text": _stage_prompt(session, stage, llm_call)}
    session["messages"].append(message)
    if stage["key"] in {"practice", "review", "integrated_practice", "writing_practice"}:
        submission = _submission(session, stage, llm_call)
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
    llm_call: Callable[..., str] | None = None,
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
        lines = _clean_lesson_content(stage_content(stage["no"], lesson, lesson.get("course_type") or "math"))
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
        _student_message(session, course_stages[0], llm_call)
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


def advance_stage(
    session_id: str,
    target_stage: int,
    school_id: int,
    teacher_id: int,
    llm_call: Callable[..., str] | None = None,
) -> dict[str, Any]:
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
        _student_message(session, session["stages"][int(target_stage) - 1], llm_call)
        return _public_session(session)


def _fallback_reply(text: str, session: dict[str, Any]) -> tuple[str, str]:
    stage = session["stages"][session["current_stage"] - 1]
    material = _stage_material(session, stage) or "本课内容"
    if any(token in text for token in ("因为", "所以", "先", "再", "举例", "条件", "方法")):
        hint = f"请继续用“{material[:32]}”举例，再请学生说出第一步。"
    else:
        hint = f"可以围绕“{material[:32]}”补充一个具体例子，再请学生复述。"
    return _fallback_student_line(session, stage), hint[:240]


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
            else:
                _log_llm_failure("teacher reply", llm_call)
        except Exception as exc:
            _log_llm_failure("teacher reply", llm_call, exc)
            result = None
    else:
        _log_llm_failure("teacher reply", llm_call)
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
            else:
                _log_llm_failure("report", llm_call)
        except Exception as exc:
            _log_llm_failure("report", llm_call, exc)
            report = None
    elif llm_call is None:
        _log_llm_failure("report", llm_call)
    with _LOCK:
        session = _owned_session(session_id, school_id, teacher_id)
        session["report"] = report or _fallback_report(session)
        session["status"] = "finished"
        return _public_session(session)


__all__ = [
    "PERSONAS", "start_rehearsal", "get_rehearsal", "advance_stage",
    "teacher_reply", "finish_and_report",
]
