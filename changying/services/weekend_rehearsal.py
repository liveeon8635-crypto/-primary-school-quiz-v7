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

_SESSIONS: dict[str, dict[str, Any]] = {}
_LOCK = threading.RLock()
logger = logging.getLogger(__name__)


class RehearsalAIUnavailable(RuntimeError):
    pass

_STAGE_MATERIAL_FIELDS = {
    "math": {
        "warmup": ("teacher_plan", "core_target"),
        "intro": ("core_target", "teacher_plan", "ppt_json"),
        "examples": ("examples_json", "teacher_plan"),
        "practice": ("core_target", "teacher_plan"),
        "review": ("core_target", "teacher_plan"),
        "interact": ("teacher_plan", "core_target"),
        "homework": ("core_target", "closure_training"),
    },
    "reading": {
        "recall": ("teacher_plan", "core_target"),
        "short_reading": ("reading_plan", "core_target"),
        "long_reading": ("reading_plan", "ppt_json", "core_target"),
        "key_points": ("core_target", "reading_plan"),
        "integrated_practice": ("reading_plan", "core_target"),
        "feedback": ("core_target", "closure_training"),
    },
    "writing": {
        "recall": ("teacher_plan", "core_target"),
        "model": ("examples_json", "reading_plan"),
        "picture_writing": ("ppt_json", "writing_plan"),
        "techniques": ("reading_plan", "teacher_plan", "core_target"),
        "writing_practice": ("writing_plan", "core_target"),
        "feedback": ("core_target", "closure_training"),
    },
    "english": {
        "warmup": ("core_target", "teacher_plan"),
        "vocab_dialogue": ("reading_plan", "examples_json"),
        "reading_story": ("reading_plan", "ppt_json"),
        "grammar_patterns": ("core_target", "teacher_plan"),
        "integrated_practice": ("reading_plan", "core_target"),
        "wrapup_feedback": ("core_target", "closure_training"),
    },
    "general": {
        "warmup": ("core_target", "teacher_plan"),
        "intro": ("core_target", "teacher_plan"),
        "examples": ("examples_json", "ppt_json"),
        "practice": ("closure_training", "core_target", "teacher_plan"),
        "review": ("teacher_plan", "ppt_json", "core_target"),
        "wrapup": ("core_target", "closure_training"),
    },
}

_FLOW_TERMS = (
    "课程定位与节奏分配", "在自己的设备上独立完成", "请有代表性的同学讲解思路",
    "集中讨论第5环节", "集中讨论第 5 环节", "练习复盘", "随堂练习",
    "课堂互动", "课后反馈", "独立完成", "教师核对", "教师审核",
    "先展示媒体", "先展示已审核", "逐步开放", "短文阅读：最多三篇",
    "范文及配图待教师配置", "图片和图景引导待教师配置", "写作方法待教师配置",
    "图文听读与角色扮演", "先展示绘本插图与音频", "学生独立完成已审核任务",
    "回顾本课收获并发布课后反馈", "教案里还没有例题", "卡住时可以按",
    "未能订正的错题将生成",
)


def _question_for_stage(session: dict[str, Any]) -> dict[str, Any]:
    questions = session.get("questions") or []
    return questions[0] if questions else {}


def _clean_lesson_content(raw: Any) -> list[str]:
    if isinstance(raw, dict):
        lines = []
        for key in (
            "title", "heading", "stem", "question", "problem", "text", "body",
            "passage", "material", "steps", "slides", "content", "prompt",
            "caption", "description", "summary", "audioText", "cards", "rows",
            "labels", "boxes", "branches", "marks", "terms", "words", "phrase",
            "translation", "example", "alt", "figure", "stepFigures", "sourceFigure",
            "type", "shape", "center", "points", "width", "height", "base", "totalArea",
            "targetSum", "sampleCounts", "whiteCounts", "blueCounts", "equation",
            "angle", "direction", "start", "end",
        ):
            value = raw.get(key)
            if value:
                lines.extend(_clean_lesson_content(value))
    elif isinstance(raw, list):
        lines = []
        for value in raw:
            lines.extend(_clean_lesson_content(value))
    else:
        text = str(raw or "")
        try:
            decoded = json.loads(text)
            if isinstance(decoded, (dict, list)) or (isinstance(decoded, str) and decoded != text):
                return _clean_lesson_content(decoded)
            lines = [text]
        except (TypeError, ValueError):
            lines = re.split(r"[\r\n；]+", text)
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


def _approved_courseware_lines(items: Any, stage_no: int) -> list[str]:
    lines = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        try:
            if int(item.get("stage") or 0) != int(stage_no):
                continue
        except (TypeError, ValueError):
            continue
        if item.get("status") != "approved" or not isinstance(
            item.get("content", item.get("approved")), dict
        ):
            continue
        lines.extend(_clean_lesson_content(item.get("page_text")))
        lines.extend(_clean_lesson_content(item.get("content", item.get("approved"))))
    return list(dict.fromkeys(lines))


def _has_approved_courseware(items: Any, stage_no: int) -> bool:
    for item in items if isinstance(items, list) else []:
        if (
            not isinstance(item, dict)
            or item.get("status") != "approved"
            or not isinstance(item.get("content", item.get("approved")), dict)
        ):
            continue
        try:
            if int(item.get("stage") or 0) == int(stage_no):
                return True
        except (TypeError, ValueError):
            continue
    return False


def _stage_material(session: dict[str, Any], stage: dict[str, Any]) -> str:
    key = stage.get("key")
    prepared = _clean_lesson_content(stage.get("material"))
    context = session.get("lesson_context") or {}
    candidates = []
    course_type = str(context.get("course_type") or "")
    if course_type == "legacy":
        course_type = "math"
    preferred_fields = _STAGE_MATERIAL_FIELDS.get(course_type, {}).get(str(key), ())
    approved_courseware = context.get("approved_courseware")
    stage_no = stage.get("no") or 0
    courseware = _approved_courseware_lines(approved_courseware, stage_no)
    has_courseware = _has_approved_courseware(approved_courseware, stage_no)
    if has_courseware:
        candidates.extend(courseware)
    else:
        if key in {"warmup", "recall"}:
            candidates.extend(_clean_lesson_content(session.get("lesson_title")))
        for field in preferred_fields:
            candidates.extend(
                item[:180]
                for item in _clean_lesson_content(context.get(field))[:3]
                if not any(term in item for term in _FLOW_TERMS)
            )
        candidates.extend(prepared)
    if key in {"practice", "review", "integrated_practice", "writing_practice"}:
        question = _question_for_stage(session)
        stem = str(question.get("stem") or "").strip()
        if stem and (not has_courseware or any(stem in line or line in stem for line in courseware)):
            candidates.extend(_clean_lesson_content(question.get("knowledge")))
            candidates.append(stem[:180])
    unique = list(dict.fromkeys(item for item in candidates if item))
    return "；".join(unique)[:720]


def _log_llm_failure(operation: str, llm_call: Callable[..., str] | None, exc: Exception | None = None) -> None:
    if llm_call is None:
        reason = "caller_not_configured"
    elif exc is not None:
        reason = f"exception:{type(exc).__name__}"
    else:
        reason = "unusable_response"
    logger.warning("Weekend rehearsal %s failed; no classroom AI reply was generated (%s)", operation, reason)


def _invoke_ai(
    llm_call: Callable[..., str] | None,
    prompt: str,
    timeout: int,
    operation: str,
) -> str:
    if llm_call is None:
        _log_llm_failure(operation, llm_call)
        raise RehearsalAIUnavailable("网站课堂 AI 未配置或未获授权，当前无法进行模拟互动。")
    try:
        return str(llm_call(prompt, timeout=timeout) or "").strip()
    except Exception as exc:
        _log_llm_failure(operation, llm_call, exc)
        raise RehearsalAIUnavailable("网站课堂 AI 调用失败，请重试。") from None


def _assistant_line_repeats(candidate: str, previous_lines: list[str]) -> bool:
    normalized = re.sub(r"[\W_]+", "", candidate).casefold()
    if not normalized:
        return True
    for previous in previous_lines:
        prior = re.sub(r"[\W_]+", "", str(previous or "")).casefold()
        if normalized == prior:
            return True
    return False


def _stage_prompt(
    session: dict[str, Any],
    stage: dict[str, Any],
    llm_call: Callable[..., str] | None = None,
) -> tuple[str, str]:
    material = _stage_material(session, stage)
    material_for_prompt = material or "教师尚未提供可用于本环节的具体材料"
    assistant_history = [
        item["text"] for item in session.get("messages", [])
        if item.get("role") == "assistant" and item.get("stage") == stage.get("no")
    ][-5:]
    stage_goal = stage.get("goal") or stage.get("name") or "理解本课内容"
    prompt = (
        "你是网站内置课堂 AI，是老师进行实时课堂演练的互动搭档；你不是学生角色、演员或虚构人物，也不替老师发言。"
        f"年级：{session.get('grade') or '未设置'}；"
        f"课程：{session.get('lesson_title') or '未命名课次'}；学科：{session.get('subject') or '本课学科'}；"
        f"当前教学环节：{stage.get('name')}；环节目标：{stage_goal}；"
        f"本环节已审核课件或对应备课材料：{material_for_prompt}\n"
        f"此前课堂 AI 在本环节说过的话：{json.dumps(assistant_history, ensure_ascii=False)}\n"
        "请给老师一个自然、具体的本环节开场回应：点出材料里的具体内容，并提供一个可继续展开的互动切入口，让老师开始讲解。"
        "不要虚构学生反应、编造课堂事实、替老师作答或给出脱离本课的通用台词。"
        "不要固定重复同一句，也不要每次都用提问收尾。材料不足时明确说明当前没看到什么。回复简洁自然，不超过120个字；"
        "严禁复读题干、输出流程说明或引用其他环节的内容。只输出要说的话。"
    )
    candidate = _invoke_ai(llm_call, prompt, 12, "stage opening").strip().strip('"“”')
    if (
        not candidate
        or len(candidate) > 120
        or _assistant_line_repeats(candidate, assistant_history)
    ):
        _log_llm_failure("stage opening", llm_call)
        raise RehearsalAIUnavailable("课堂 AI 回复不符合当前演练要求，请重试。")
    return candidate, "ai"


def _assistant_message(session: dict[str, Any], stage: dict[str, Any], llm_call: Callable[..., str] | None = None) -> dict[str, Any]:
    text, source = _stage_prompt(session, stage, llm_call)
    message = {"role": "assistant", "stage": stage["no"], "text": text, "source": source}
    session["messages"].append(message)
    return message


def start_rehearsal(
    *,
    school_id: int,
    teacher_id: int,
    lesson: dict[str, Any],
    grade: Any,
    stages: list[dict[str, Any]] | None = None,
    questions: list[dict[str, Any]] | None = None,
    llm_call: Callable[..., str] | None = None,
) -> dict[str, Any]:
    subject = str(lesson.get("subject") or "").strip()
    course_type = str(lesson.get("course_type") or "").strip()
    if not course_type:
        if subject in {"", "数学", "math"}:
            course_type = "math"
        elif subject in {"英语", "English", "english"}:
            course_type = "english"
        else:
            course_type = "general"
    elif course_type not in {"math", "legacy", "reading", "writing", "english", "general"}:
        course_type = "general"
    course_stages = stages or stages_for(course_type)
    course_stages = [dict(stage) for stage in course_stages]
    if not course_stages:
        raise ValueError("该课次没有可用的教学环节")
    now = time.monotonic()
    session_id = uuid.uuid4().hex
    for stage in course_stages:
        approved_courseware = lesson.get("approved_courseware")
        has_courseware = _has_approved_courseware(approved_courseware, stage["no"])
        courseware_lines = _approved_courseware_lines(approved_courseware, stage["no"])
        lines = (
            courseware_lines
            if has_courseware
            else _clean_lesson_content(stage_content(stage["no"], lesson, course_type))
        )
        stage["material"] = "；".join(lines[:8])[:600]
        stage["has_approved_courseware"] = has_courseware
    session = {
        "session_id": session_id, "school_id": int(school_id), "teacher_id": int(teacher_id),
        "lesson_id": int(lesson["id"]), "subject": str(lesson.get("subject") or ""),
        "grade": grade, "lesson_title": str(lesson.get("title") or "未命名课次"),
        "stages": course_stages, "current_stage": 1,
        "messages": [], "stage_timings": [], "status": "active",
        "report": None, "started_at": now, "_stage_started_at": now,
        "_stage_revision": 0,
        "lesson_context": {
            key: str(course_type if key == "course_type" else lesson.get(key) or "")[:1600]
            for key in (
                "course_type", "core_target", "teacher_plan", "ppt_json", "examples_json",
                "reading_plan", "writing_plan", "closure_training",
            )
        },
        "questions": list(questions or []),
    }
    session["lesson_context"]["approved_courseware"] = [
        item for item in lesson.get("approved_courseware", [])
        if isinstance(item, dict)
    ][:48]
    with _LOCK:
        _SESSIONS[session_id] = session
        try:
            _assistant_message(session, course_stages[0], llm_call)
        except Exception:
            _SESSIONS.pop(session_id, None)
            raise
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
            raise ValueError(f"阶段需在 1 至 {len(session['stages'])} 之间")
        now = time.monotonic()
        previous_stage = session["current_stage"]
        previous_revision = int(session.get("_stage_revision") or 0)
        previous_started = session["_stage_started_at"]
        previous_timing_count = len(session["stage_timings"])
        previous_message_count = len(session["messages"])
        session["stage_timings"].append({
            "stage": previous_stage,
            "seconds": max(0, round(now - session["_stage_started_at"])),
        })
        session["current_stage"] = int(target_stage)
        session["_stage_revision"] = previous_revision + 1
        session["_stage_started_at"] = now
        try:
            _assistant_message(session, session["stages"][int(target_stage) - 1], llm_call)
        except Exception:
            session["current_stage"] = previous_stage
            session["_stage_revision"] = previous_revision
            session["_stage_started_at"] = previous_started
            del session["stage_timings"][previous_timing_count:]
            del session["messages"][previous_message_count:]
            raise
        return _public_session(session)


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
        reply_stage = int(session["current_stage"])
        stage_revision = int(session.get("_stage_revision") or 0)
        teacher_message = {"role": "teacher", "stage": reply_stage, "text": text}
        session["messages"].append(teacher_message)
        stage = session["stages"][reply_stage - 1]
        recent = [
            item for item in session["messages"]
            if item.get("stage") == reply_stage
        ][-6:]
        prior_assistant_texts = [
            item["text"] for item in session["messages"]
            if item.get("role") == "assistant" and item.get("stage") == reply_stage
        ]
        material = _stage_material(session, stage)
        material_for_prompt = material or "暂无本环节已审核课件或备课材料"
        prompt = (
            "你是网站内置课堂 AI，是老师的课堂互动搭档，不扮演学生或其他人物。"
            "只返回 JSON：{\"assistantText\":\"对老师说的口语回复\"}。"
            "直接回应老师刚才说的话，结合当前课程材料与教学环节，给出有内容的回答、补充或下一步教学建议。"
            "尽量点明材料中的具体概念、文本、例题或练习；不要只说“好的”“我明白了”，不要复述老师原话。"
            "不虚构学生回答或课堂事实；材料不足时明确指出缺少什么。不要故意装傻或答错，不要固定每轮都提问。"
            "回复自然、适合播报，长度不超过160字。"
            f"\n课程：{session['lesson_title']}；学科：{session['subject']}；年级：{session['grade']}；阶段：{stage['name']}；"
            f"阶段目标：{stage.get('goal') or ''}；阶段材料：{material_for_prompt}；"
            "只围绕当前环节材料回应，不提前借用其他环节的内容。"
            f"\n最近对话：{json.dumps(recent, ensure_ascii=False)}"
        )
    result = None
    llm_failure = None
    if llm_call:
        try:
            raw = llm_call(prompt, timeout=12)
            candidate = json.loads(raw)
            assistant_text = str(candidate.get("assistantText") or "").strip() if isinstance(candidate, dict) else ""
            if (
                isinstance(candidate, dict)
                and assistant_text
                and len(assistant_text) <= 160
                and not _assistant_line_repeats(assistant_text, prior_assistant_texts)
            ):
                result = {
                    "assistantText": assistant_text,
                    "source": "ai",
                }
            else:
                llm_failure = ValueError("课堂 AI 回复未通过格式与上下文校验")
        except Exception as exc:
            llm_failure = exc
            result = None
    if result is None:
        _log_llm_failure("teacher reply", llm_call, llm_failure)
        with _LOCK:
            session = _owned_session(session_id, school_id, teacher_id)
            if session["messages"] and session["messages"][-1] is teacher_message:
                session["messages"].pop()
        raise RehearsalAIUnavailable("网站课堂 AI 未返回符合当前课程内容的回复，请重试。")
    with _LOCK:
        session = _owned_session(session_id, school_id, teacher_id)
        if session["status"] != "active":
            raise ValueError("演练已结束")
        if (
            int(session["current_stage"]) != reply_stage
            or int(session.get("_stage_revision") or 0) != stage_revision
        ):
            raise ValueError("环节已变化，请重新发送本轮回答")
        session["messages"].append({
            "role": "assistant",
            "stage": reply_stage,
            "text": result["assistantText"],
            "source": result["source"],
        })
        return {**result, "session": _public_session(session)}


def _validated_report(candidate: Any) -> dict[str, Any] | None:
    required = {
        "overallScore", "clarityScore", "pacingScore", "accuracyScore",
        "strengths", "improvements", "sampleScripts",
    }
    if not isinstance(candidate, dict) or not required <= candidate.keys():
        return None
    score_fields = ("overallScore", "clarityScore", "pacingScore")
    if any(
        isinstance(candidate[field], bool)
        or not isinstance(candidate[field], int)
        or not 0 <= candidate[field] <= 100
        for field in score_fields
    ):
        return None
    text_fields = ("strengths", "improvements")
    if any(
        not isinstance(candidate[field], list)
        or any(not isinstance(item, str) for item in candidate[field])
        for field in text_fields
    ):
        return None
    scripts = candidate["sampleScripts"]
    if not isinstance(scripts, list) or any(
        not isinstance(item, dict)
        or not isinstance(item.get("situation"), str)
        or not isinstance(item.get("script"), str)
        for item in scripts
    ):
        return None
    return {
        **{field: candidate[field] for field in score_fields},
        "accuracyScore": None,
        "strengths": [item[:240] for item in candidate["strengths"][:8]],
        "improvements": [item[:240] for item in candidate["improvements"][:8]],
        "sampleScripts": [
            {"situation": item["situation"][:500], "script": item["script"][:500]}
            for item in scripts[:8]
        ],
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
        final_timing = {
            "stage": session["current_stage"],
            "seconds": max(0, round(now - session["_stage_started_at"])),
        }
        timings = [*session["stage_timings"], final_timing]
        transcript = json.dumps({"messages": session["messages"], "stage_timings": timings}, ensure_ascii=False)
        prompt = (
            "请基于以下教师与课堂 AI 的演练逐字稿和阶段用时，返回 JSON，字段 overallScore、clarityScore、"
            "pacingScore、accuracyScore（0-100整数或 null）、strengths、improvements、sampleScripts。"
            "没有明确教学材料依据时 accuracyScore 必须为 null；示范话术是给教师使用的课堂引导语，不要虚构学生发言。"
            "评价需温和、具体，不臆测未出现的信息。\n" + transcript[:14000]
        )
    report = None
    llm_failure = None
    if llm_call:
        try:
            report = _validated_report(json.loads(llm_call(prompt, timeout=18)))
        except Exception as exc:
            llm_failure = exc
            report = None
    if llm_call and report is None:
        _log_llm_failure("report", llm_call, llm_failure or ValueError("报告结构无效"))
        raise RehearsalAIUnavailable("网站课堂 AI 未能生成有效的演练报告，请重试。")
    if llm_call is None:
        _log_llm_failure("report", llm_call)
        raise RehearsalAIUnavailable("网站课堂 AI 未配置或未获授权，无法生成演练报告。")
    with _LOCK:
        session = _owned_session(session_id, school_id, teacher_id)
        session["report"] = report
        session["stage_timings"] = timings
        session["status"] = "finished"
        return _public_session(session)


__all__ = [
    "RehearsalAIUnavailable", "start_rehearsal", "get_rehearsal", "advance_stage",
    "teacher_reply", "finish_and_report",
]
