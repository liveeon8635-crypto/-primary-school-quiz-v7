"""In-memory teacher rehearsal sessions for weekend lessons."""

from __future__ import annotations

import json
import logging
import re
import threading
import time
import uuid
from difflib import SequenceMatcher
from typing import Any, Callable

from changying.services.weekend_stages import stage_content, stages_for

PERSONAS = {
    "curious": "认真、愿意探索，能说出已有理解，也会针对关键处追问的学生",
    "careless": "通常能独立完成、偶尔快读漏掉条件，发现后愿意修正的学生",
    "quiet": "先安静思考，得到鼓励后能简洁说出判断和依据的学生",
}
_SESSIONS: dict[str, dict[str, Any]] = {}
_LOCK = threading.RLock()
logger = logging.getLogger(__name__)

_KNOWN_REPEATED_STUDENT_LINES = (
    "老师，我知道这一步要先看条件，可为什么换成这个数以后，结果就会不一样呢？",
)

_STUDENT_RESPONSE_FOCUS = {
    "math": {
        "warmup": "回想相关知识并说出今天要用到的部分",
        "intro": "用自己的话复述刚学到的重点",
        "examples": "跟着例题说清第一步的依据",
        "practice": "结合题目条件尝试作答并说明做法",
        "review": "对照练习步骤核对结果和理由",
        "interact": "补充一种解法或说出两种想法的差别",
        "homework": "说出今天记住的做法和还要巩固的地方",
    },
    "reading": {
        "recall": "回想上次用过的阅读方法",
        "short_reading": "从短文里找线索并联系上下文说明判断",
        "long_reading": "沿着人物和事件线索说出自己的发现",
        "key_points": "说出一种阅读方法并讲清适用的地方",
        "integrated_practice": "结合文本线索尝试作答并说明依据",
        "feedback": "总结读懂文章的方法和还想练习的地方",
    },
    "writing": {
        "recall": "回想上次写作时用过的表达方法",
        "model": "从范文里找一个想学习的表达细节",
        "picture_writing": "观察画面里的细节并说出准备写什么",
        "techniques": "选一种写法并试着用在具体句子里",
        "writing_practice": "围绕写作主题组织一段自己的表达",
        "feedback": "说出这次表达中满意的地方和想再修改的地方",
    },
    "english": {
        "warmup": "回想上节课学过的表达并尝试说出来",
        "vocab_dialogue": "把本课词汇放进情景对话里试着表达",
        "reading_story": "从故事线索里说出人物或事件的发现",
        "grammar_patterns": "用本课句型组织一句自己的表达",
        "integrated_practice": "结合练习材料尝试作答并核对表达",
        "wrapup_feedback": "说出记住的词句和还想练习的地方",
    },
    "general": {
        "warmup": "回想相关经验并说出它和本课的联系",
        "intro": "用自己的话复述本课重点",
        "examples": "结合示例说清自己的观察和依据",
        "practice": "按当前任务先做一次自己的尝试",
        "review": "对照材料核对想法并补充理由",
        "wrapup": "总结记住的内容和还要巩固的地方",
    },
}

_DEFAULT_STUDENT_RESPONSE_FOCUS = {
    "warmup": "回想相关经验并说出和本课的联系",
    "recall": "回想已经学过的相关内容",
    "intro": "用自己的话复述刚学到的重点",
    "examples": "结合示例说清第一步的依据",
    "practice": "结合当前题目或任务尝试作答",
    "review": "对照材料核对想法并说明理由",
    "integrated_practice": "结合材料尝试作答并说出依据",
    "feedback": "总结学到的内容和还想练习的地方",
    "wrapup": "总结记住的内容和还要巩固的地方",
}

_FALLBACK_STAGE_TEMPLATES = {
    "math": {
        "warmup": "以前学过的内容我想起来了；看到“{topic}”，我觉得它和今天这节课有联系。",
        "intro": "“{topic}”是今天要弄明白的，我现在理解成要先看清条件再动手。",
        "examples": "例题里“{topic}”这部分我看懂了一点，还想知道第一步为什么这样安排。",
        "practice": "题目里的“{topic}”我准备自己做一遍，做完再把结果放回题目里核对。",
        "review": "回头检查“{topic}”这题时，我还要确认答案有没有回应题目真正问的事。",
        "interact": "换个角度看“{topic}”，我想比较两种做法哪里相同、哪里不同。",
        "homework": "今天“{topic}”这个方法我记下来了，回去想再找一道相似题练练。",
    },
    "reading": {
        "recall": "以前学过的阅读方法我想起来了；读到“{topic}”，我会回原文找依据。",
        "short_reading": "短文里“{topic}”这处线索我注意到了，想联系前后句说说它说明什么。",
        "long_reading": "读到“{topic}”时，我把前后的事情连起来看，才好判断人物有什么变化。",
        "key_points": "“{topic}”看起来是个关键线索，我想用原文里的句子说明自己的判断。",
        "integrated_practice": "这道阅读题提到“{topic}”，我打算先找对应句子，再把理由说完整。",
        "feedback": "今天我用“{topic}”练了找线索，回去还想试试能不能自己概括全文。",
    },
    "writing": {
        "recall": "上次写作时我学过找细节；围绕“{topic}”，我想先定一个具体场景。",
        "model": "范文里的“{topic}”让我看到细节怎么带出感受，我想学这个写法。",
        "picture_writing": "看到“{topic}”的画面，我想到先写看见的东西，再补上动作和声音。",
        "techniques": "我准备把“{topic}”写得更具体，用一个动作或对话让读者看见。",
        "writing_practice": "围绕“{topic}”写一段时，我想先交代事情，再挑最有意思的细节展开。",
        "feedback": "这次“{topic}”里我写出了一处细节，还想读读看它有没有表达出主题。",
    },
    "english": {
        "warmup": "我还记得“{topic}”里的几个词，想试试用它们说一个完整句子。",
        "vocab_dialogue": "“{topic}”里的词我想放进对话里用一用，再看看句子表达的意思。",
        "reading_story": "读到“{topic}”时，我会找找前后句有什么线索，再说说发生了什么。",
        "grammar_patterns": "这个句型我想拿“{topic}”里的词替换练习，再核对词序和意思。",
        "integrated_practice": "这道练习里有“{topic}”，我先读懂内容，再按本课句型试着回答。",
        "wrapup_feedback": "今天“{topic}”里的词句我记住了一些，回去还想再读一遍。",
    },
    "general": {
        "warmup": "看到“{topic}”，我想起以前遇到过类似的情况，想把两次发现对照一下。",
        "intro": "今天要了解的“{topic}”我有点印象，我先说说自己观察到的特点。",
        "examples": "例子里的“{topic}”给了我线索，我想按顺序讲讲自己发现了什么。",
        "practice": "我想按要求记录“{topic}”里的变化，再用材料中的现象说明理由。",
        "review": "回看“{topic}”时，我想把刚才的判断和材料再对照一遍。",
        "wrapup": "今天关于“{topic}”我记住了一个发现，还想找生活里的例子验证一下。",
    },
}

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

_GENERIC_CONTEXT_ANCHORS = {
    "本课", "本节", "老师", "学生", "材料", "内容", "任务", "环节",
    "知识", "重点", "相关", "自己", "想法", "方法", "依据", "问题",
    "因为", "所以", "先", "再", "可以", "觉得", "知道", "理解", "完成",
    "回答", "作答", "观察", "说明", "回顾", "结合", "告诉", "试试",
    "一个", "今天", "这一步", "怎么", "什么", "感觉", "结果", "原因",
}

_STAGE_RESPONSE_CUES = {
    "warmup": ("上次", "上节", "以前", "想起", "记得", "回想", "复习"),
    "recall": ("上次", "上节", "以前", "想起", "记得", "回想", "复习"),
    "intro": ("明白", "理解", "意思", "重点", "表示", "学到", "就是说"),
    "examples": ("例题", "示例", "第一步", "步骤", "依据", "我看到", "发现", "观察"),
    "practice": ("题目", "条件", "尝试", "我试", "我先", "答案", "算出", "作答"),
    "review": ("核对", "检查", "订正", "结果", "理由", "对照", "改正", "发现"),
    "interact": ("比较", "相同", "不同", "另一种", "两种", "讨论", "同学", "大家"),
    "homework": ("记住", "今天", "回去", "巩固", "练习", "作业", "还要"),
    "short_reading": ("短文", "线索", "原文", "上下文", "句子", "人物", "段落"),
    "long_reading": ("故事", "人物", "事件", "变化", "绘本", "情节", "前后"),
    "key_points": ("阅读方法", "文本证据", "原文", "线索", "依据", "方法"),
    "integrated_practice": ("练习", "题目", "作答", "回答", "文本", "依据", "完成"),
    "feedback": ("收获", "满意", "练习", "还想", "修改", "复习", "学到"),
    "model": ("范文", "表达", "细节", "写法", "句子", "作者"),
    "picture_writing": ("画面", "图片", "场景", "动作", "看到", "细节"),
    "techniques": ("写法", "方法", "句子", "动作", "对话", "细节"),
    "writing_practice": ("主题", "写", "段落", "场景", "细节", "表达"),
    "vocab_dialogue": ("词汇", "单词", "对话", "句子", "情景", "表达", "say ", "ask ", "answer "),
    "reading_story": ("故事", "人物", "事件", "绘本", "发生", "前后"),
    "grammar_patterns": ("句型", "语法", "词序", "问句", "回答", "句子", "what ", "where ", "can "),
    "wrapup_feedback": ("收获", "记住", "词句", "练习", "总结", "反馈"),
    "wrapup": ("总结", "收获", "巩固", "练习", "记住"),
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
    if not questions:
        return {}
    submission_index = len(session.get("mock_submissions", []))
    return questions[submission_index % len(questions)]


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


def _student_response_focus(session: dict[str, Any], stage: dict[str, Any]) -> str:
    course_type = str((session.get("lesson_context") or {}).get("course_type") or "")
    if course_type == "legacy":
        course_type = "math"
    key = str(stage.get("key") or "")
    return (
        _STUDENT_RESPONSE_FOCUS.get(course_type, {}).get(key)
        or _DEFAULT_STUDENT_RESPONSE_FOCUS.get(key)
        or f"按“{stage.get('goal') or stage.get('name') or '本环节任务'}”说出自己的尝试和依据"
    )


def _has_context_anchor(candidate: str, sources: list[str]) -> bool:
    normalized_candidate = re.sub(r"[\W_]+", "", candidate).casefold()
    if not normalized_candidate:
        return False
    for source in sources:
        for token in re.findall(r"[A-Za-z0-9]+|[\u4e00-\u9fff]{2,}", str(source or "")):
            normalized_token = re.sub(r"[\W_]+", "", token).casefold()
            if len(normalized_token) >= 3 and normalized_token in normalized_candidate:
                return True
            for width in (4, 3, 2):
                for index in range(len(normalized_token) - width + 1):
                    anchor = normalized_token[index:index + width]
                    if anchor not in _GENERIC_CONTEXT_ANCHORS and anchor in normalized_candidate:
                        return True
    return False


def _has_stage_response_cue(candidate: str, stage: dict[str, Any]) -> bool:
    cues = _STAGE_RESPONSE_CUES.get(str(stage.get("key") or ""), ())
    if not cues:
        return True
    normalized_candidate = candidate.casefold()
    return any(cue.casefold() in normalized_candidate for cue in cues)


def _fallback_stage_line(
    session: dict[str, Any],
    stage: dict[str, Any],
    student_history: list[str],
) -> str:
    material = _stage_material(session, stage)
    if not material:
        return f"老师，我还没看到“{str(stage.get('name') or '本环节')[:8]}”的具体课件内容，可以给我看一下再回答吗？"
    material_hint = (material.split("；", 1)[0] or session.get("lesson_title") or "本课材料")[:10]
    context = session.get("lesson_context") or {}
    course_type = str(context.get("course_type") or "general")
    if course_type == "legacy":
        course_type = "math"
    stage_key = str(stage.get("key") or "")
    template = (
        _FALLBACK_STAGE_TEMPLATES.get(course_type, {}).get(stage_key)
        or _FALLBACK_STAGE_TEMPLATES["general"].get(stage_key)
        or "“{topic}”这一步我会按“{goal}”完成，再结合材料说清自己的依据。"
    )
    candidates = (template.format(topic=material_hint, goal=stage.get("goal") or "本环节任务"),)
    start_index = (len(student_history) + int(stage.get("no") or 1)) % len(candidates)
    for offset in range(len(candidates)):
        candidate = candidates[(start_index + offset) % len(candidates)]
        if not _student_line_repeats(candidate, student_history):
            return candidate
    return template.format(
        topic=material_hint,
        goal=stage.get("goal") or "本环节任务",
    )


def _log_llm_failure(operation: str, llm_call: Callable[..., str] | None, exc: Exception | None = None) -> None:
    if llm_call is None:
        reason = "caller_not_configured"
    elif exc is not None:
        reason = f"exception:{type(exc).__name__}"
    else:
        reason = "unusable_response"
    logger.warning("Weekend rehearsal %s using local fallback (%s)", operation, reason)


def _student_line_repeats(candidate: str, previous_lines: list[str]) -> bool:
    normalized = re.sub(r"[\W_]+", "", candidate).casefold()
    if not normalized:
        return True
    for previous in (*previous_lines, *_KNOWN_REPEATED_STUDENT_LINES):
        prior = re.sub(r"[\W_]+", "", str(previous or "")).casefold()
        if normalized == prior:
            return True
        if min(len(normalized), len(prior)) >= 12 and SequenceMatcher(
            None, normalized, prior, autojunk=False
        ).ratio() >= 0.82:
            return True
    return False


def _stage_prompt(
    session: dict[str, Any],
    stage: dict[str, Any],
    llm_call: Callable[..., str] | None = None,
) -> tuple[str, str]:
    material = _stage_material(session, stage)
    material_for_prompt = material or "教师尚未提供可用于本环节的具体材料"
    student_history = [
        item["text"] for item in session.get("messages", [])
        if item.get("role") == "student"
    ]
    recent_students = [
        item["text"] for item in session.get("messages", [])
        if item.get("role") == "student" and item.get("stage") == stage.get("no")
    ][-5:]
    stage_goal = stage.get("goal") or stage.get("name") or "理解本课内容"
    response_focus = _student_response_focus(session, stage)
    prompt = (
        f"请扮演小学{session.get('grade') or '五'}年级真人学生，学生人设是“{session['persona_description']}”。"
        f"课程：{session.get('lesson_title') or '未命名课次'}；学科：{session.get('subject') or '本课学科'}；"
        f"当前教学环节：{stage.get('name')}；环节目标：{stage_goal}；"
        f"本环节学生回应任务：{response_focus}；本环节教案材料或真题：{material_for_prompt}\n"
        f"此前学生说过的话：{json.dumps(recent_students, ensure_ascii=False)}\n"
        "像真实小学生一样完成本环节回应任务，结合学科和材料自然表达理解、尝试、观察、依据或具体困惑。"
        "结合本环节已审核课件或备课材料中的具体词语、数据、例句或细节作答，不借用其他环节的内容。"
        "每次选合适的表达方式，不要每轮都提问，不要为了制造错题而故意装作不懂。"
        "材料充足时至少提到其中一个具体细节；材料不足时说明还没看到具体材料并请老师出示，不要编造。"
        "不得复用学生历史原句或固定的通用疑问模板，也不要说与当前环节无关的话。"
        "只输出学生说的话，25至55个汉字；严禁复读整道题干，严禁出现#、分钟、括号时间或流程说明。"
    )
    if llm_call:
        try:
            candidate = str(llm_call(prompt, timeout=12)).strip().strip('"“”')
            context_sources = [material]
            if (
                25 <= len(candidate) <= 55
                and not _student_line_repeats(candidate, student_history)
                and _has_context_anchor(candidate, context_sources)
                and _has_stage_response_cue(candidate, stage)
                and not any(token in candidate for token in ("#", "分钟", *_FLOW_TERMS))
            ):
                return candidate, "ai"
            _log_llm_failure("student turn", llm_call)
        except Exception as exc:
            _log_llm_failure("student turn", llm_call, exc)
    else:
        _log_llm_failure("student turn", llm_call)
    return _fallback_stage_line(session, stage, student_history), "local"


def _submission(
    session: dict[str, Any],
    stage: dict[str, Any],
    llm_call: Callable[..., str] | None = None,
) -> dict[str, Any]:
    question = _question_for_stage(session)
    stem = str(question.get("stem") or "本课关键知识练习").strip()[:180]
    topic_lines = _clean_lesson_content(question.get("knowledge"))
    if not topic_lines:
        topic_lines = _clean_lesson_content(stage.get("material"))
    topic = (topic_lines[0] if topic_lines else stem).strip(" ，。！？；:：")[:18] or stem[:18]
    subject = str(session.get("subject") or "").strip()
    course_type = str(session.get("lesson_context", {}).get("course_type") or "")
    variant = (int(stage.get("no") or 1) + len(session.get("mock_submissions", []))) % 3
    if course_type == "writing" or (
        not course_type and stage.get("key") in {"model", "picture_writing", "techniques", "writing_practice"}
    ):
        answers = (
            f"围绕“{topic}”，我先确定想写的场景，再补上具体细节和感受。",
            f"写“{topic}”时，我先按事情发生的顺序组织内容，再挑一处细节展开。",
            f"我先用“{topic}”写出一个完整片段，再检查它是否表达了主题。",
        )
        answer = answers[variant]
        feedback = "本地模式未评价文章质量和表达效果。"
    elif course_type == "reading" or (
        not course_type and stage.get("key") in {"short_reading", "long_reading", "key_points"}
    ):
        answers = (
            f"我先从“{topic}”找到相关线索，再用完整的话说明判断依据。",
            f"围绕“{topic}”，我回到文本找句子，再结合上下文组织答案。",
            f"我根据“{topic}”里的信息作出判断，并补上对应的原文依据。",
        )
        answer = answers[variant]
        feedback = "本地模式未核验文本依据和答案完整性。"
    elif course_type == "english" or subject in {"英语", "English", "english"}:
        answers = (
            f"我先读懂“{topic}”里的关键词，再用本课句型把意思说完整。",
            f"看到“{topic}”，我先找关键词，再把它放进完整句子里表达。",
            f"我用“{topic}”试着说一句自己的话，再核对词序和句意。",
        )
        answer = answers[variant]
        feedback = "本地模式未核对语法、词序和句意。"
    elif course_type in {"math", "legacy"} or subject in {"数学", "math"} or (
        not course_type and not subject
    ):
        answers = (
            f"做“{topic}”时，我先把已知条件列出来，再按题目要求选择方法。",
            f"我先理清“{topic}”里的数量关系，再写出计算步骤并检查结果。",
            f"围绕“{topic}”，我把题目条件和要解决的问题对应起来后再作答。",
        )
        answer = answers[variant]
        feedback = "本地模式未核验计算结果。"
    elif stage.get("key") in {"short_reading", "long_reading", "key_points"}:
        answers = (
            f"我先从“{topic}”找到相关线索，再用完整的话说明判断依据。",
            f"围绕“{topic}”，我回到文本找句子，再结合上下文组织答案。",
            f"我根据“{topic}”里的信息作出判断，并补上对应的原文依据。",
        )
        answer = answers[variant]
        feedback = "本地模式未核验文本依据和答案完整性。"
    else:
        answers = (
            f"我先根据“{topic}”整理已知信息，再按题目要求给出答案和依据。",
            f"围绕“{topic}”，我把相关线索理清后写下自己的判断。",
            f"我先用“{topic}”里的信息组织答案，再对照要求检查有没有漏项。",
        )
        answer = answers[variant]
        feedback = "本地模式未核验答案正误和依据。"
    answer_feedback = f"围绕“{topic}”的初步作答已生成；{feedback}"
    if llm_call and question.get("stem"):
        prompt = (
            f"你是小学{session.get('grade') or '五'}年级{session.get('subject')}学生，按“{session['persona_description']}”的人设真实作答。"
            f"当前环节是“{stage.get('name')}”，环节目标是“{stage.get('goal')}”，本课相关材料是“{topic}”。"
            f"针对真题“{stem}”，返回 JSON，字段只有 answer。"
            "answer 要结合题目和学科给出自然、具体的尝试，可以正确、部分正确或出现一种合理的小失误；不要为了制造错题而故意装不懂。"
            "不要复述题干、不要评价正误、不要编造错因，也不要输出正确答案。"
        )
        try:
            result = json.loads(llm_call(prompt, timeout=12))
            if isinstance(result, dict) and result.get("answer"):
                candidate_answer = str(result["answer"]).strip()[:120]
                previous_answers = [
                    item["answer"]
                    for submission in session.get("mock_submissions", [])
                    for item in submission.get("answers", [])
                ]
                if not _student_line_repeats(candidate_answer, previous_answers):
                    answer = candidate_answer
                    answer_feedback = "AI 生成的练习性模拟作答未经过系统判分，不能据此认定学生答错。"
                else:
                    _log_llm_failure("mock answer", llm_call)
            else:
                _log_llm_failure("mock answer", llm_call)
        except Exception as exc:
            _log_llm_failure("mock answer", llm_call, exc)
    elif question.get("stem"):
        _log_llm_failure("mock answer", llm_call)
    return {
        "studentName": "模拟学生",
        "stage": stage["no"],
        "answers": [{"question": stem, "answer": answer, "likelyError": answer_feedback}],
    }


def _student_message(session: dict[str, Any], stage: dict[str, Any], llm_call: Callable[..., str] | None = None) -> dict[str, Any]:
    text, source = _stage_prompt(session, stage, llm_call)
    message = {"role": "student", "stage": stage["no"], "text": text, "source": source}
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
        "stages": course_stages, "current_stage": 1, "persona": persona, "persona_description": PERSONAS[persona],
        "messages": [], "mock_submissions": [], "stage_timings": [], "status": "active",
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
            raise ValueError(f"阶段需在 1 至 {len(session['stages'])} 之间")
        now = time.monotonic()
        session["stage_timings"].append({
            "stage": session["current_stage"],
            "seconds": max(0, round(now - session["_stage_started_at"])),
        })
        session["current_stage"] = int(target_stage)
        session["_stage_revision"] = int(session.get("_stage_revision") or 0) + 1
        session["_stage_started_at"] = now
        _student_message(session, session["stages"][int(target_stage) - 1], llm_call)
        return _public_session(session)


def _fallback_reply(text: str, session: dict[str, Any]) -> tuple[str, str]:
    stage = session["stages"][session["current_stage"] - 1]
    material = _stage_material(session, stage)
    goal = stage.get("goal") or stage.get("name") or "理解本课内容"
    focus = _student_response_focus(session, stage)
    recent_students = [
        item["text"] for item in session.get("messages", [])
        if item.get("role") == "student"
    ]
    teacher_point = re.sub(r"\s+", " ", text).strip(" ，。！？；")[:16] or "你刚才讲的方法"
    if not material:
        student_text = (
            f"我先按你说的“{teacher_point}”想一想；能给我看“{str(stage.get('name') or '本环节')[:8]}”"
            "这一步课件上的具体内容吗？"
        )
        hint = f"请展示“{stage.get('name') or '本环节'}”的具体课件或备课材料，再让学生结合内容回应。"
        return student_text[:80], hint[:240]
    material_hint = material.split("；", 1)[0][:10]
    stage_name = str(stage.get("name") or "本环节")[:8]
    student_candidates = (
        f"你刚说“{teacher_point}”，我把它用在“{material_hint}”上，接着{focus}。",
        f"围绕“{material_hint}”，我照你说的“{teacher_point}”再试试{focus}。",
        f"我记住“{teacher_point}”了，在“{stage_name}”这一步继续围绕“{material_hint}”{focus}。",
        f"听了“{teacher_point}”，我想回到“{material_hint}”再按本环节要求试一遍。",
    )
    student_count = sum(item.get("role") == "student" for item in session["messages"])
    student_turn = student_count + 1
    start_index = (student_count + int(stage.get("no") or 1)) % len(student_candidates)
    student_text = next(
        (
            student_candidates[(start_index + offset) % len(student_candidates)]
            for offset in range(len(student_candidates))
            if not _student_line_repeats(
                student_candidates[(start_index + offset) % len(student_candidates)],
                recent_students,
            )
            and _has_context_anchor(
                student_candidates[(start_index + offset) % len(student_candidates)],
                [material],
            )
        ),
        f"这次我第{student_turn}次拿“{material_hint}”对照“{teacher_point}”，按“{stage_name}”的任务把想法说具体。",
    )
    hint = f"结合学生提到的“{material_hint}”和本环节目标“{goal}”，请他说明刚才尝试的依据。"
    return student_text[:80], hint[:240]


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
        session["messages"].append({"role": "teacher", "stage": reply_stage, "text": text})
        stage = session["stages"][reply_stage - 1]
        recent = [
            item for item in session["messages"]
            if item.get("stage") == reply_stage
        ][-6:]
        prior_student_texts = [
            item["text"] for item in session["messages"]
            if item.get("role") == "student"
        ]
        material = _stage_material(session, stage)
        material_for_prompt = material or "暂无本环节已审核课件或备课材料"
        response_focus = _student_response_focus(session, stage)
        prompt = (
            f"你扮演{session['persona_description']}，并给教师演练教练提示。只根据当前环节材料回答，不编造知识。"
            "返回 JSON：studentText（口语短反馈，不超过80字）、coachHint（具体、友善的一句提示）。"
            f"这轮回应任务是“{response_focus}”。自然承接老师刚才的讲解，回应中要带上课程材料或老师话语里的具体词语。"
            "可以表达理解、应用、观察、依据或具体困难；不要每轮都以提问收尾，不要为了制造错题而故意装作不懂。"
            "不得复用历史学生原句，不能给脱离本课的通用追问；没有材料依据时说明还没看到具体内容。"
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
            student_text = str(candidate.get("studentText") or "").strip()[:80] if isinstance(candidate, dict) else ""
            if (
                isinstance(candidate, dict)
                and student_text
                and candidate.get("coachHint")
                and not _student_line_repeats(student_text, prior_student_texts)
                and _has_context_anchor(student_text, [material or text])
                and _has_context_anchor(student_text, [text])
                and _has_stage_response_cue(student_text, stage)
            ):
                result = {
                    "studentText": student_text,
                    "coachHint": str(candidate["coachHint"])[:240],
                    "source": "ai",
                }
        except Exception as exc:
            llm_failure = exc
            result = None
    if result is None:
        _log_llm_failure("teacher reply", llm_call, llm_failure)
    if result is None:
        student_text, hint = _fallback_reply(text, session)
        result = {"studentText": student_text[:80], "coachHint": hint, "source": "local"}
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
            "role": "student",
            "stage": reply_stage,
            "text": result["studentText"],
            "source": result["source"],
        })
        return {**result, "session": _public_session(session)}


def _fallback_report(session: dict[str, Any]) -> dict[str, Any]:
    teacher_answers = [item["text"] for item in session["messages"] if item["role"] == "teacher"]
    subject = str(session.get("subject") or "")
    course_type = str(session.get("lesson_context", {}).get("course_type") or "")
    timed = [item["seconds"] for item in session["stage_timings"]]
    pacing = max(55, 90 - max(0, (max(timed, default=0) - 900) // 60) * 2)
    clarity = min(95, 65 + 8 * sum(any(word in answer for word in ("因为", "所以", "先", "再", "例如", "举例")) for answer in teacher_answers))
    sample_scripts = []
    seen_questions = set()
    if course_type == "writing":
        sample_script = "请学生说出想表达的重点，再挑一处具体细节展开。"
    elif course_type == "reading":
        sample_script = "请学生回到原文找一句依据，再解释它怎样支持自己的判断。"
    elif subject in {"英语", "English", "english"}:
        sample_script = "请学生把关键词放进完整句子里读一遍，再说明句意。"
    elif subject in {"数学", "math"}:
        sample_script = "请学生说出题目条件，再解释为什么选择这个方法。"
    else:
        sample_script = "请学生指出采用的课程线索，再按题目要求说明判断。"
    for submission in session["mock_submissions"]:
        for answer in submission["answers"]:
            question = answer["question"]
            if question in seen_questions:
                continue
            seen_questions.add(question)
            feedback = answer["likelyError"]
            unverified = any(token in feedback for token in ("未核验", "未经过系统判分", "暂未发现明显错误"))
            sample_scripts.append({
                "situation": f"学生尝试回答“{question[:60]}”；{feedback}",
                "script": sample_script if unverified else "请学生说明作答依据，再结合题目条件核对；让学生自己修正并复述思路。",
            })
    if not sample_scripts:
        sample_scripts.append({
            "situation": "学生对本课内容提出疑问",
            "script": "我们先用一个熟悉的小例子试试看。你说说第一步会怎么想？",
        })
    return {
        "overallScore": round((clarity + pacing) / 2), "clarityScore": clarity,
        "pacingScore": pacing, "accuracyScore": None,
        "strengths": ["完成了模拟互动并回应学生疑问。"] if teacher_answers else ["按阶段完成备课演练。"],
        "improvements": ["结合课程材料核对学生的作答依据，并请学生解释思路。", "根据学生实际遇到的困难调整讲解，不预设错因。"],
        "sampleScripts": sample_scripts[:8],
        "note": "本地模式未核验答案正误；清晰度和节奏仅供备课自查，不代表正式教学评价。",
    }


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
        session["stage_timings"].append({"stage": session["current_stage"], "seconds": max(0, round(now - session["_stage_started_at"]))})
        transcript = json.dumps({"messages": session["messages"], "stage_timings": session["stage_timings"]}, ensure_ascii=False)
        prompt = (
            "请基于以下演练逐字稿和阶段用时，返回 JSON，字段 overallScore、clarityScore、"
            "pacingScore、accuracyScore（0-100整数或 null）、strengths、improvements、sampleScripts。"
            "答案正误缺少明确依据时 accuracyScore 必须为 null；示范话术须针对当前学科与环节。"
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
        _log_llm_failure("report", llm_call, llm_failure)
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
