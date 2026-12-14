"""In-memory teacher rehearsal sessions for weekend lessons."""

from __future__ import annotations

import base64
import binascii
import json
import logging
import re
import threading
import time
import uuid
from contextlib import contextmanager
from copy import deepcopy
from functools import wraps
from inspect import signature
from typing import Any, Callable

from changying.services.weekend_stages import stages_for

_SESSIONS: dict[str, dict[str, Any]] = {}
_LOCK = threading.RLock()
logger = logging.getLogger(__name__)
_MAX_REHEARSAL_IMAGES = 2
_MAX_REHEARSAL_IMAGE_BYTES = 900 * 1024
_MAX_REHEARSAL_IMAGE_CHARS = 1_250_000
_IMAGE_DATA_URL_RE = re.compile(
    r"data:image/(?:jpeg|png);base64,[A-Za-z0-9+/]+={0,2}"
)
_TEACHER_ADVICE_RE = re.compile(
    r"作为(?:老师|教师)|教学建议|课堂建议|教师建议|建议老师|建议教师|"
    r"老师可以|教师可以|建议您|请老师|你可以让学生|引导学生"
)

STUDENT_PROFILES = {
    "engaged": {
        "label": "能跟上课程",
        "guidance": "围绕当前课件页的一个具体词句、图形、步骤或题目提出真实好奇的问题；不泛泛提问，不故意答错。",
    },
    "misconception": {
        "label": "有常见疑问",
        "guidance": "围绕当前课件页的具体内容提出合理疑问；只有课件确实支持时才呈现常见误解，不能凭空编造错误。",
    },
    "hesitant": {
        "label": "表达比较犹豫",
        "guidance": "先略犹豫地说出对当前课件页某个具体细节的部分理解，再提出清楚的确认问题；不反复只说不知道。",
    },
    "basic": {
        "label": "基础薄弱",
        "guidance": "围绕当前课件页或随堂题先暴露基础概念上的卡壳（例如不知道先看哪个条件、第一步不会），再请求教师分步讲解；不装懂，不复读题目。",
    },
    "standard": {
        "label": "中等水平",
        "guidance": "围绕当前课件页或随堂题能上手，但容易漏看条件、单位或细节；做完后请教师核对依据；不凭空编造错误。",
    },
    "advanced": {
        "label": "拔高进阶",
        "guidance": "围绕当前课件页或随堂题在基本会做的基础上提出变式或追问（换一个条件会怎样、方法能否推广）；不脱离本页内容空问。",
    },
    "quiet": {
        "label": "基础薄弱",
        "guidance": "作为安静、基础薄弱的学生，先小声说出对本页内容的不确定，再请教师分步讲解；不反复只说不知道。",
    },
    "careless": {
        "label": "中等水平",
        "guidance": "作为容易粗心的中等学生，围绕当前课件页或随堂题漏看一个具体条件并请教师核对；不凭空编造错误。",
    },
    "curious": {
        "label": "拔高进阶",
        "guidance": "作为好奇追问的进阶学生，围绕当前课件页或随堂题提出变式与追问；不脱离本页内容空问。",
    },
}


class RehearsalAIUnavailable(RuntimeError):
    pass


class RehearsalCoursewareIncomplete(ValueError):
    pass


_STAGE_MATERIAL_FIELDS = {
    "math": {
        "warmup": ("teacher_plan", "core_target"),
        "intro": ("core_target", "teacher_plan", "ppt_json"),
        "examples": ("examples_json", "teacher_plan"),
        "practice": (),
        "review": (),
        "interact": (),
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


def _questions_for_stage(
    session: dict[str, Any],
    stage: dict[str, Any],
) -> list[dict[str, Any]]:
    course_type = str((session.get("lesson_context") or {}).get("course_type") or "math")
    return [
        item for item in session.get("questions", [])
        if (
            isinstance(item, dict)
            and str(item.get("stem") or "").strip()
            and question_matches_stage(item.get("stage"), stage, course_type)
        )
    ]


def question_matches_stage(question_stage: Any, stage: dict[str, Any], course_type: str) -> bool:
    from changying.services.weekend_course_types import practice_stage

    course_type = "math" if course_type == "legacy" else course_type
    try:
        stage_no = int(stage.get("no") or 0)
        practice_no = practice_stage(course_type)
    except (TypeError, ValueError):
        return False
    raw_question_stage = str(question_stage or "lesson").strip().lower()
    try:
        assigned_stage = int(raw_question_stage)
    except ValueError:
        if raw_question_stage not in {"", "lesson"}:
            return False
        assigned_stage = practice_no
    if stage_no == assigned_stage:
        return True
    return (
        assigned_stage == practice_no
        and course_type in {"math", "general"}
        and stage.get("key") in {"review", "interact"}
    )


def _clean_lesson_content(raw: Any) -> list[str]:
    if isinstance(raw, dict):
        lines = []
        for key in (
            "title", "heading", "stem", "question", "problem", "text", "body",
            "passage", "material", "slides", "steps", "content", "prompt", "subtitle",
            "caption", "description", "summary", "audioText", "cards", "qa", "rows", "options",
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
    in_answer_section = False
    for line in lines:
        is_heading = bool(re.match(r"^\s*#{1,6}\s+", line))
        if in_answer_section:
            if not is_heading:
                continue
            in_answer_section = False
        line = re.sub(r"^\s*#{1,6}\s*", "", line).strip()
        answer_marker = re.search(
            r"(?:教师专用答案|参考答案|标准答案|正确答案|参考解答|答案|解析|"
            r"评分要点|评分标准|教师备注|教师提示)\s*[:：]",
            line,
            flags=re.IGNORECASE,
        )
        if answer_marker:
            prefix = line[:answer_marker.start()].strip()
            if not prefix:
                in_answer_section = True
                continue
            line = prefix
        line = re.sub(r"\(?\b\d+\s*[-–至到]\s*\d+\s*分钟\)?", "", line)
        line = re.sub(r"\(?\b\d+\s*分钟\)?", "", line)
        if not line or line.startswith("#") or line in _FLOW_TERMS:
            continue
        if len(line) > 3000:
            line = line[:3000]
        if line not in cleaned:
            cleaned.append(line)
    return cleaned


def _writing_package_lines(items: Any, stage_no: int) -> list[str]:
    lines = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        if item.get("status") == "ignored":
            continue
        try:
            if int(item.get("stage") or 0) != int(stage_no):
                continue
        except (TypeError, ValueError):
            continue
        lines.extend(_clean_lesson_content(item.get("text")))
        if item.get("source"):
            lines.extend(_clean_lesson_content(item.get("source")))
        if _safe_image_data_url(item.get("data_url") or item.get("dataUrl")):
            role = str(item.get("role") or "图片")
            lines.append(f"本环节包含{role}图片素材，请结合图片内容模拟学生反应")
    return list(dict.fromkeys(lines))


def _safe_image_data_url(raw: Any) -> str:
    value = str(raw or "")
    if len(value) > _MAX_REHEARSAL_IMAGE_CHARS or not _IMAGE_DATA_URL_RE.fullmatch(value):
        return ""
    try:
        payload = base64.b64decode(value.partition(",")[2], validate=True)
    except (binascii.Error, ValueError):
        return ""
    if not payload or len(payload) > _MAX_REHEARSAL_IMAGE_BYTES:
        return ""
    return value


def _image_materials(candidates: list[tuple[str, Any]]) -> list[dict[str, str]]:
    images = []
    seen = set()
    pending = [(label, value, 0) for label, value in candidates]
    while pending and len(images) < _MAX_REHEARSAL_IMAGES:
        label, value, depth = pending.pop(0)
        if depth > 8:
            continue
        if isinstance(value, dict):
            data_url = _safe_image_data_url(value.get("data_url") or value.get("dataUrl"))
            if data_url and data_url not in seen:
                alt = str(value.get("alt") or value.get("caption") or label or "本环节图片")[:120]
                images.append({"data_url": data_url, "label": str(label or "本环节图片")[:120], "alt": alt})
                seen.add(data_url)
            for key, child in value.items():
                if isinstance(child, (dict, list)):
                    pending.append((str(value.get("role") or label or key), child, depth + 1))
        elif isinstance(value, list):
            pending.extend((label, child, depth + 1) for child in value if isinstance(child, (dict, list)))
    return images


def _stage_image_materials(
    courseware: Any,
    writing_materials: Any,
    questions: Any,
    stage: dict[str, Any],
    course_type: str,
) -> list[dict[str, str]]:
    stage_no = int(stage.get("no") or 0)
    candidates: list[tuple[str, Any]] = []
    stage_courseware = []
    for item in courseware if isinstance(courseware, list) else []:
        if not isinstance(item, dict):
            continue
        try:
            if int(item.get("stage") or 0) == stage_no:
                stage_courseware.append(item)
        except (TypeError, ValueError):
            continue
    has_current_approved = any(
        item.get("status") in {"approved", "draft"}
        and item.get("approved_is_current", True)
        and isinstance(item.get("content"), dict)
        for item in stage_courseware
    )
    for item in stage_courseware:
        if has_current_approved:
            if item.get("status") in {"approved", "draft"} and item.get("approved_is_current", True):
                candidates.append(("已审核课件图示", item.get("content")))
        elif item.get("status") == "draft" and item.get("draft_is_current", True):
            candidates.append(("待审核课件草稿图示", item.get("draft_content")))
    for item in writing_materials if isinstance(writing_materials, list) else []:
        if not isinstance(item, dict) or item.get("status") == "ignored":
            continue
        try:
            if int(item.get("stage") or 0) == stage_no:
                candidates.append((str(item.get("role") or "作文素材图片"), item))
        except (TypeError, ValueError):
            continue
    for item in questions if isinstance(questions, list) else []:
        if isinstance(item, dict) and question_matches_stage(item.get("stage"), stage, course_type):
            candidates.append(("已审核习题插图", item.get("figure")))
    return _image_materials(candidates)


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
        content = item.get("content")
        is_live_approved = (
            item.get("status") == "approved"
            and item.get("approved_is_current", True)
            and isinstance(content, dict)
        )
        is_previous_approved = (
            item.get("status") == "draft"
            and item.get("approved_is_current", True)
            and isinstance(content, dict)
        )
        if not (is_live_approved or is_previous_approved):
            continue
        lines.extend(_clean_lesson_content(item.get("page_text")))
        lines.extend(_clean_lesson_content(content))
    return list(dict.fromkeys(lines))


def _has_approved_courseware(items: Any, stage_no: int) -> bool:
    return bool(_approved_courseware_lines(items, stage_no))


def _draft_courseware_lines(items: Any, stage_no: int) -> list[str]:
    lines = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict) or item.get("status") != "draft":
            continue
        try:
            if int(item.get("stage") or 0) != int(stage_no):
                continue
        except (TypeError, ValueError):
            continue
        if not item.get("draft_is_current", True):
            continue
        draft_text = _clean_lesson_content(item.get("draft_page_text"))
        draft_content = _clean_lesson_content(item.get("draft_content"))
        if draft_text or draft_content:
            lines.extend(draft_text)
            lines.extend(draft_content)
    return list(dict.fromkeys(lines))


def _courseware_review(items: Any, stage_no: int) -> tuple[str, list[dict[str, Any]]]:
    review_items = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        try:
            if int(item.get("stage") or 0) != int(stage_no):
                continue
        except (TypeError, ValueError):
            continue
        status = item.get("status")
        approved_is_current = bool(item.get("approved_is_current", True))
        draft_is_current = bool(item.get("draft_is_current", True))
        display_courseware = item.get("display_courseware")
        has_displayable_courseware = (
            isinstance(display_courseware, dict)
            and bool(display_courseware.get("kind"))
            and isinstance(display_courseware.get("params"), dict)
        )
        approved_content = list(dict.fromkeys(
            _clean_lesson_content(item.get("page_text"))
            + _clean_lesson_content(item.get("content"))
        ))
        has_approved = (
            (bool(approved_content) or has_displayable_courseware)
            and status in {"approved", "draft"}
            and approved_is_current
        )
        draft_content = list(dict.fromkeys(
            _clean_lesson_content(item.get("draft_page_text"))
            + _clean_lesson_content(item.get("draft_content"))
        ))
        has_draft = (
            bool(draft_content)
            or (
                has_displayable_courseware
                and not approved_is_current
            )
        ) and status == "draft" and draft_is_current
        if status == "approved" and has_approved:
            label = (
                "已审核通过"
                if item.get("source_linked", True)
                else "已审核通过；未关联教案页"
            )
        elif status == "approved" and not approved_is_current:
            label = "教案已变化；原审核课件暂停使用，待复核"
        elif status == "draft" and has_approved and has_draft:
            label = "新草稿待审核；课堂仍使用旧审核版"
        elif status == "draft" and has_draft and approved_content and not approved_is_current:
            label = "待审核新稿；旧审核版因教案变化暂停使用"
        elif status == "draft" and has_draft:
            label = "待审核草稿；仅用于教师预演"
        elif status == "draft" and has_approved:
            label = "当前版本待审核；保留旧审核版"
        elif status == "draft" and not draft_is_current:
            label = "教案已变化；待更新草稿并重新审核"
        elif status == "draft":
            label = "待审核草稿；当前页内容为空"
        else:
            label = "审核状态待核对"
        review_items.append({
            "page_index": len(review_items),
            "page": item.get("page"),
            "status": status,
            "label": label,
            "current_text": str(item.get("current_page_text") or "")[:3000],
            "approved_text": "；".join(approved_content) if has_approved else "",
            "draft_text": "；".join(draft_content) if has_draft else "",
            "has_displayable_courseware": has_displayable_courseware,
        })
    if not review_items:
        return "未配置课件", []
    labels = {item["label"] for item in review_items}
    if labels == {"已审核通过"}:
        return "已审核通过", review_items
    if labels <= {"已审核通过", "已审核通过；未关联教案页"}:
        return "已审核课件；部分未关联教案页", review_items
    if "审核状态待核对" in labels:
        return "有课件审核状态待核对", review_items
    if any("待审核" in label for label in labels):
        return "含待审核课件", review_items
    return "已审核通过", review_items


def _stage_courseware_pages(items: Any, stage_no: int) -> list[dict[str, Any]]:
    stage_items = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        try:
            if int(item.get("stage") or 0) == int(stage_no):
                stage_items.append(item)
        except (TypeError, ValueError):
            continue
    _, review_items = _courseware_review(items, stage_no)
    pages = []
    for page_index, (item, review) in enumerate(zip(stage_items, review_items)):
        approved_content = item.get("content")
        draft_content = item.get("draft_content")
        display_courseware = item.get("display_courseware")
        text = ""
        if (
            item.get("status") in {"approved", "draft"}
            and item.get("approved_is_current", True)
        ):
            content = approved_content
            text = item.get("page_text")
        elif item.get("status") == "draft" and item.get("draft_is_current", True):
            content = draft_content
            text = item.get("draft_page_text")
        else:
            content = None
        slide_materials = []
        if isinstance(display_courseware, dict):
            courseware_kind = str(display_courseware.get("kind") or "")
            params = display_courseware.get("params")
            if courseware_kind == "slide" and isinstance(params, dict):
                for slide in params.get("slides") or []:
                    if not isinstance(slide, dict):
                        continue
                    slide_materials.append({
                        "material": "；".join(dict.fromkeys(_clean_lesson_content(slide)))[:3600],
                    })
                selected_material = slide_materials[0] if slide_materials else {}
                lines = str(selected_material.get("material") or "").split("；")
                images = []
            else:
                lines = (
                    _clean_lesson_content(text)
                    + _clean_lesson_content(params if isinstance(params, dict) else content)
                )
                images = _image_materials([
                    ("当前预演课件页", params if isinstance(params, dict) else content)
                ])
        elif item.get("status") in {"approved", "draft"} and item.get("approved_is_current", True):
            lines = _clean_lesson_content(text) + _clean_lesson_content(content)
            images = _image_materials([("当前审核课件页", content)])
        elif item.get("status") == "draft" and item.get("draft_is_current", True):
            lines = _clean_lesson_content(text) + _clean_lesson_content(content)
            images = _image_materials([("待审核课件页", content)])
        else:
            lines = _clean_lesson_content(item.get("current_page_text"))
            images = []
        lines = list(dict.fromkeys(line for line in lines if line))
        if not lines and display_courseware and display_courseware.get("kind") == "slide":
            selected_slide = (
                (display_courseware.get("params") or {}).get("slides") or [None]
            )[0]
            selected_images = _image_materials([("当前课件页图片", selected_slide)])
            lines = [
                str(image.get("alt") or image.get("label") or "本课件页图片")
                for image in selected_images
            ]
        elif images and not lines:
            lines = [
                str(image.get("alt") or image.get("label") or "本课件页图片")
                for image in images
            ]
        if isinstance(display_courseware, dict):
            images = []
        pages.append({
            "index": page_index,
            "page": item.get("page"),
            "review_label": review.get("label") or "审核状态待核对",
            "material": "；".join(lines)[:3600],
            "images": images,
            "display_courseware": display_courseware,
            "slide_materials": slide_materials,
            "page_text": str(text or ""),
        })
    return pages


def _selected_courseware_page(stage: dict[str, Any]) -> dict[str, Any] | None:
    pages = stage.get("_courseware_pages") or []
    try:
        selected_index = int(stage.get("selected_courseware_page"))
    except (TypeError, ValueError):
        return None
    if selected_index < 0:
        return _practice_page(stage, -selected_index - 1)
    return next(
        (page for page in pages if int(page.get("index", -1)) == selected_index),
        None,
    )


def _courseware_page_material(page: dict[str, Any], slide_index: int = 0) -> str:
    display = page.get("display_courseware")
    if isinstance(display, dict) and display.get("kind") == "slide":
        params = display.get("params") or {}
        slides = params.get("slides") or []
        try:
            slide = slides[int(slide_index)]
        except (IndexError, TypeError, ValueError):
            return ""
        lines = _clean_lesson_content(params.get("title")) + _clean_lesson_content(slide)
        lines = list(dict.fromkeys(line for line in lines if line))
        if not lines:
            images = _image_materials([("当前课件页图片", slide)])
            lines = [
                str(image.get("alt") or image.get("label") or "本课件页图片")
                for image in images
            ]
        return "；".join(dict.fromkeys(line for line in lines if line))[:3600]
    slides = page.get("slide_materials") or []
    if slides:
        try:
            selected = slides[int(slide_index)]
        except (IndexError, TypeError, ValueError):
            return ""
        return str(selected.get("material") or "")
    return str(page.get("material") or "")


def _practice_page(stage: dict[str, Any], index: int) -> dict[str, Any] | None:
    questions = stage.get("_practice") or []
    if not 0 <= index < len(questions):
        return None
    question = questions[index]
    slide = {"heading": question["stem"], "body": question.get("options") or []}
    if question.get("figure"):
        slide["figure"] = question["figure"]
    return {
        "index": -index - 1, "review_label": "已审核随堂题",
        "display_courseware": {
            "kind": "slide", "kindLabel": "随堂题",
            "params": {"title": f"随堂题 {index + 1}", "slides": [slide]},
        },
    }


def _tiered_guidance(stage: dict[str, Any], step: int = 0) -> dict[str, Any]:
    page = _selected_courseware_page(stage) or {}
    display = page.get("display_courseware") or {}
    params = display.get("params") or {}
    slides = params.get("slides") or []
    slide = slides[stage.get("selected_courseware_slide", 0)] if slides else {}
    lines = slide.get("body") or []
    prompts = [item.get("q", "") for item in slide.get("qa") or [] if isinstance(item, dict)]
    intro = 1 if lines and page.get("index", 0) >= 0 else 0
    steps = params.get("steps") or params.get("sentences") or list(lines[intro:]) + prompts
    if not 0 <= step <= len(steps):
        raise ValueError("没有这个讲解步骤")
    subject = (
        params.get("problem") or params.get("sourceProblem") or params.get("question")
        or (lines[0] if intro else "") or slide.get("heading") or params.get("title") or stage.get("material") or ""
    )
    focus_lines = _clean_lesson_content(steps[step - 1] if step else subject)
    raw_focus = "；".join(focus_lines)
    # 清洗原始教案拼接符号（如 "| ; 诊断："、"方法梳理："），提炼 16 字内自然短概念词
    cleaned_focus = re.sub(r"^[^：:|；;]{2,20}(周末[语数英][^|；;]*\|?\s*)", "", raw_focus)
    cleaned_focus = re.sub(r"(?:^|[|；;]\s*)(?:诊断|方法梳理|教学目标|课堂目标|设计意图|核心要点)\s*[：:]\s*", "", cleaned_focus)
    cleaned_focus = re.split(r"[；;。！？|\n]", cleaned_focus.strip())[0].strip(" ；;。，,：:|")
    focus = (cleaned_focus or str(slide.get("heading") or params.get("title") or stage.get("name") or "")).strip()
    if len(focus) > 18:
        focus = focus[:18].rstrip("，,、的与和") + "…"
    quote = "“" + focus + "”"
    point = f"第{step}步" if step else "这一步"
    reactions = {
        "basic": ("困惑", f"老师，{quote}我有点没听懂，能再拆慢一点吗？", [
            f"先用自己的话说说{quote}。", f"{point}你先圈出最关键的条件。", "我们从你确定的一小步开始，接着怎么做？"]),
        "standard": ("举手", f"老师，{quote}这里是不是容易漏掉隐藏条件？", [
            f"说说支持{quote}的关键依据。", f"{point}用到了哪几个条件？", "逐条核对一下，还有哪条没用上？"]),
        "advanced": ("追问", f"老师，如果改变{quote}里的条件，结论还成立吗？", [
            f"试着换一种思路解释{quote}。", f"只改{point}的一个条件，结果会怎么变？", "能举一个原方法不再适用的反例吗？"]),
    }
    result = {
        "step": step, "total": len(steps), "focus": focus, "intro": intro,
        "questions": [item["stem"] for item in stage.get("_practice", [])],
    }
    for tier, (status, reaction, scripts) in reactions.items():
        result[tier] = {
            "tier": tier, "label": STUDENT_PROFILES[tier]["label"],
            "status": status if focus else "等待", "stuck": reaction if focus else "",
            "steps": scripts if focus else [],
        }
    return result


def _courseware_page_images(page: dict[str, Any], slide_index: int = 0) -> list[dict[str, str]]:
    display = page.get("display_courseware")
    if isinstance(display, dict):
        params = display.get("params") or {}
        if display.get("kind") == "slide":
            slides = params.get("slides") or []
            try:
                selected = slides[int(slide_index)]
            except (IndexError, TypeError, ValueError):
                return []
            return _image_materials([("当前课件页图片", selected)])
        return _image_materials([("当前预演课件页", params)])
    slides = page.get("slide_materials") or []
    if slides:
        try:
            selected = slides[int(slide_index)]
        except (IndexError, TypeError, ValueError):
            return []
        return list(selected.get("images") or [])
    return list(page.get("images") or [])


def _courseware_slide_count(page: dict[str, Any]) -> int:
    display = page.get("display_courseware") or {}
    if display.get("kind") == "slide":
        params = display.get("params") or {}
        slides = params.get("slides") or []
        return len(slides) if isinstance(slides, list) else 0
    return 1


def _courseware_label(page: dict[str, Any], slide_index: int | None = None) -> str:
    label = _courseware_page_label(page)
    if (page.get("display_courseware") or {}).get("kind") == "slide":
        try:
            index = int(slide_index or 0)
        except (TypeError, ValueError):
            index = 0
        label += f" · 幻灯片第{index + 1}页"
    return label


def _current_courseware(stage: dict[str, Any]) -> dict[str, Any] | None:
    page = _selected_courseware_page(stage)
    display = page.get("display_courseware") if page else None
    if not isinstance(display, dict):
        return None
    params = display.get("params")
    if not isinstance(params, dict):
        return None
    output = {
        key: deepcopy(value)
        for key, value in display.items()
        if key not in {"params", "view"}
    }
    output["page_index"] = page.get("index")
    output["page"] = page.get("page")
    output["review_label"] = page.get("review_label") or ""
    try:
        slide_index = int(stage.get("selected_courseware_slide") or 0)
    except (TypeError, ValueError):
        slide_index = 0
    output["slide_index"] = slide_index
    output["slide_count"] = _courseware_slide_count(page)
    if output.get("kind") == "slide":
        slides = params.get("slides") or []
        if not 0 <= slide_index < len(slides):
            return None
        output["params"] = {
            key: deepcopy(value)
            for key, value in params.items()
            if key != "slides"
        }
        output["params"]["slides"] = [deepcopy(slides[slide_index])]
        output["view"] = deepcopy(display.get("view") or {})
        output["view"]["slideIndex"] = 0
        output["view"]["displaySlideIndex"] = slide_index
        output["view"]["displaySlideTotal"] = len(slides)
    else:
        output["params"] = deepcopy(params)
        output["view"] = deepcopy(display.get("view") or {})
    return output


def _courseware_exchange_completed(messages: list[dict[str, Any]]) -> bool:
    teacher_has_replied = False
    for message in messages:
        if message.get("role") == "teacher":
            teacher_has_replied = True
        elif message.get("role") == "student" and teacher_has_replied:
            return True
    return False


def _courseware_progress(session: dict[str, Any]) -> dict[str, Any]:
    completed = 0
    total = 0
    remaining = []
    messages = session.get("messages", [])
    for stage in session.get("stages", []):
        for page in stage.get("_courseware_pages") or []:
            slide_count = _courseware_slide_count(page)
            if slide_count < 1:
                continue
            is_slide_deck = (page.get("display_courseware") or {}).get("kind") == "slide"
            for slide_index in range(slide_count):
                message_slide = slide_index if is_slide_deck else None
                page_messages = [
                    message
                    for message in messages
                    if (
                        message.get("stage") == stage.get("no")
                        and message.get("courseware_page") == page.get("index")
                        and message.get("courseware_slide") == message_slide
                    )
                ]
                total += 1
                if _courseware_exchange_completed(page_messages):
                    completed += 1
                else:
                    remaining.append({
                        "stage": stage.get("no"),
                        "stage_name": stage.get("name") or "",
                        "page_index": page.get("index"),
                        "page_label": _courseware_label(
                            page,
                            slide_index if is_slide_deck else None,
                        ),
                        "slide_index": slide_index if is_slide_deck else None,
                    })
    return {"total": total, "completed": completed, "remaining": remaining}


def _courseware_stage_coverage(
    stage: dict[str, Any],
    messages: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    coverage = []
    for page in stage.get("_courseware_pages") or []:
        slide_count = _courseware_slide_count(page)
        is_slide_deck = (page.get("display_courseware") or {}).get("kind") == "slide"
        for slide_index in range(slide_count):
            message_slide = slide_index if is_slide_deck else None
            page_messages = [
                message for message in messages
                if (
                    message.get("stage") == stage.get("no")
                    and message.get("courseware_page") == page.get("index")
                    and message.get("courseware_slide") == message_slide
                )
            ]
            if not page_messages:
                continue
            roles = {message.get("role") for message in page_messages}
            coverage.append({
                "page": page.get("page"),
                "slide": slide_index if is_slide_deck else None,
                "label": _courseware_label(
                    page,
                    slide_index if is_slide_deck else None,
                ),
                "material": _courseware_page_material(page, slide_index)[:500],
                "review_label": page.get("review_label") or "",
                "teacher_replied": "teacher" in roles,
                "student_responded": _courseware_exchange_completed(page_messages),
            })
    return coverage


def _courseware_page_label(page: dict[str, Any]) -> str:
    if page.get("index", 0) < 0:
        return f"随堂题 {-page['index']}"
    try:
        page_number = int(page.get("page")) + 1
    except (TypeError, ValueError):
        page_number = int(page.get("index") or 0) + 1
    return f"第{page_number}页"


def _stage_images(stage: dict[str, Any]) -> list[dict[str, str]]:
    if stage.get("_courseware_pages") or _selected_courseware_page(stage):
        page = _selected_courseware_page(stage)
        if page:
            try:
                slide_index = int(stage.get("selected_courseware_slide") or 0)
            except (TypeError, ValueError):
                slide_index = 0
            params = (page.get("display_courseware") or {}).get("params") or {}
            frames = params.get("stepFigures") or []
            step = (stage.get("guidance") or {}).get("step", 0)
            if step < len(frames):
                return _image_materials([("当前步骤", frames[step])])
            return _courseware_page_images(page, slide_index)
        return []
    return list(stage.get("_images") or [])


def _stage_material(session: dict[str, Any], stage: dict[str, Any]) -> str:
    if stage.get("_courseware_pages") or _selected_courseware_page(stage):
        page = _selected_courseware_page(stage)
        if page:
            try:
                slide_index = int(stage.get("selected_courseware_slide") or 0)
            except (TypeError, ValueError):
                slide_index = 0
            guidance = stage.get("guidance") or {}
            step = guidance.get("step", 0)
            display = page.get("display_courseware") or {}
            params = display.get("params") or {}
            material = _courseware_page_material(page, slide_index)
            if display.get("kind") == "slide":
                slide = params["slides"][slide_index]
                shown = step + guidance.get("intro", 0)
                lines = slide.get("body") or []
                questions = [item.get("q") for item in (slide.get("qa") or []) if isinstance(item, dict)]
                visible = dict(slide, body=lines[:shown], qa=questions[:max(0, shown-len(lines))])
                material = "；".join(_clean_lesson_content([params.get("title"), visible]))[:3600]
            elif params.get("steps"):
                visible = dict(params, steps=params["steps"][:step], stepFigures=[])
                material = "；".join(_clean_lesson_content([params.get("sourceProblem"), visible]))[:3600]
            elif display.get("kind") == "reading":
                material = "；".join(_clean_lesson_content([params.get("sentences"), params.get("question")]))[:3600]
            if step:
                return f"当前展开第{step}步：{guidance['focus']}。请围绕这一步回应，不提前讲后续步骤。\n" + material
            if material:
                return material
            return _courseware_page_material(page, slide_index)
        return ""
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
        candidates.extend(_draft_courseware_lines(approved_courseware, stage_no))
        candidates.extend(_writing_package_lines(
            context.get("writing_package_materials"),
            stage_no,
        ))
        for field in preferred_fields:
            candidates.extend(
                item[:1200]
                for item in _clean_lesson_content(context.get(field))[:3]
                if not any(term in item for term in _FLOW_TERMS)
            )
        candidates.extend(prepared)
    for image in stage.get("_images", []):
        image_description = str(image.get("alt") or image.get("label") or "本环节图片").strip()
        if image_description:
            candidates.append(f"{image.get('label') or '本环节图片'}：{image_description}")
    for question in _questions_for_stage(session, stage):
        candidates.extend(_clean_lesson_content(question.get("knowledge")))
        candidates.extend(_clean_lesson_content(question.get("stem"))[:1])
        candidates.extend(_clean_lesson_content(question.get("options")))
    unique = list(dict.fromkeys(item for item in candidates if item))
    return "；".join(unique)[:3600]


def _material_status(session: dict[str, Any], stage: dict[str, Any]) -> str:
    if stage.get("_courseware_pages") or _selected_courseware_page(stage):
        page = _selected_courseware_page(stage)
        if page:
            return str(page.get("review_label") or "课件审核状态待核对")
        return "本环节课件页未选择"
    context = session.get("lesson_context") or {}
    courseware = context.get("approved_courseware")
    stage_no = stage.get("no") or 0
    if _has_approved_courseware(courseware, stage_no):
        return "已审核课件"
    has_draft = bool(_draft_courseware_lines(courseware, stage_no))
    has_questions = bool(_questions_for_stage(session, stage))
    has_writing_material = bool(_writing_package_lines(
        context.get("writing_package_materials"),
        stage_no,
    ))
    course_type = str(context.get("course_type") or "")
    if course_type == "legacy":
        course_type = "math"
    lesson_fields = _STAGE_MATERIAL_FIELDS.get(course_type, {}).get(str(stage.get("key")), ())
    has_lesson_material = any(_clean_lesson_content(context.get(field)) for field in lesson_fields)
    if has_draft and has_questions:
        return "待审核课件草稿（仅教师预演）和已审核练习"
    if has_draft:
        return "待审核课件草稿（仅教师预演）"
    if has_writing_material:
        return f"{context.get('writing_package_review_status') or '作文素材待审核'}；仅供教师预演"
    if has_questions and has_lesson_material:
        return "教案材料和已审核练习；本环节课件未审核"
    if has_questions:
        return "已审核练习；本环节课件未审核"
    if _stage_material(session, stage):
        return "教案材料；本环节课件未审核"
    return "本环节缺少可用内容"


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
    images: list[dict[str, str]] | None = None,
) -> str:
    if llm_call is None:
        _log_llm_failure(operation, llm_call)
        raise RehearsalAIUnavailable("网站课堂 AI 未配置或未获授权，当前无法进行模拟互动。")
    try:
        image_data = [item["data_url"] for item in images or [] if item.get("data_url")]
        if image_data:
            return str(llm_call(prompt, timeout=timeout, images=image_data) or "").strip()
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
    selected_page = _selected_courseware_page(stage)
    selected_page_index = selected_page.get("index") if selected_page else None
    selected_slide_index = stage.get("selected_courseware_slide") if selected_page else None
    student_history = [
        item["text"] for item in session.get("messages", [])
        if (
            item.get("role") == "student"
            and item.get("stage") == stage.get("no")
            and item.get("courseware_page") == selected_page_index
            and item.get("courseware_slide") == (
                selected_slide_index
                    if selected_page
                    and (selected_page.get("display_courseware") or {}).get("kind") == "slide"
                else None
            )
        )
    ][-5:]
    stage_goal = stage.get("goal") or stage.get("name") or "理解本课内容"
    profile = STUDENT_PROFILES[session["student_role"]]
    page_hint = (
        f"；当前课件页：{_courseware_label(selected_page, selected_slide_index)}"
        if selected_page else ""
    )
    material_interaction_instruction = (
        "请针对当前显示的课件页提出一个明确、具体的问题；问题必须点到本页可见的词句、图形、步骤或题目，不能只说观察、复述题目或给出答案。"
        if selected_page
        else "当前环节没有独立课件页。请只依据本环节展示的教案内容、已审核练习或图片提出一个明确、具体的问题；不要声称看到了课件，也不要借用其他环节的内容。"
    )
    prompt = (
        "你正在长缨网站的教师备课模拟课堂中扮演一名模拟学生。你不是老师、教学顾问或课堂助手。"
        f"年级：{session.get('grade') or '未设置'}；"
        f"课程：{session.get('lesson_title') or '未命名课次'}；学科：{session.get('subject') or '本课学科'}；"
        f"当前教学环节：{stage.get('name')}{page_hint}；环节目标：{stage_goal}；"
        f"模拟学生角色：{profile['label']}；行为：{profile['guidance']}\n"
        f"当前材料审核标记（状态：{_material_status(session, stage)}）："
        f"{material_for_prompt}\n"
        "有课件页时，只能依据当前选中的这一页及本页图片回应，不得引用同环节其他页或跨页题目；"
        "没有课件页时，只能依据当前环节材料。\n"
        f"此前模拟学生在本环节说过的话：{json.dumps(student_history, ensure_ascii=False)}\n"
        "请以学生第一人称自然开口。"
        f"{material_interaction_instruction}"
        "问题要符合所选学生角色，并以问号结束，给老师一个真实的讲解机会。"
        "只模拟合理的学生表达，不给教师建议、不讲授答案、不编造真实学生或课堂事实。"
        "不要复读题干或课件原句，不要固定说“我不懂”，不要连续重复同一意思。"
        "若材料不足以支持具体发问，要如实说当前课件页没有看清，不能凭课程标题猜内容。"
        "回复简洁口语化，不超过120个字；只输出学生说的话。"
    )
    candidate = _invoke_ai(
        llm_call,
        prompt,
        12,
        "stage opening",
        _stage_images(stage),
    ).strip().strip('"“”')
    if candidate and not _TEACHER_ADVICE_RE.search(candidate) and not _assistant_line_repeats(candidate, student_history):
        if len(candidate) > 120:
            candidate = candidate[:118].rstrip("，,、；;。！!") + "？"
        if session.get("require_complete_courseware") and not candidate.rstrip().endswith(("？", "?")):
            candidate = candidate.rstrip("。！!，,；; ") + "？"
    if (
        not candidate
        or len(candidate) > 120
        or _assistant_line_repeats(candidate, student_history)
        or _TEACHER_ADVICE_RE.search(candidate)
        or (
            session.get("require_complete_courseware")
            and not candidate.rstrip().endswith(("？", "?"))
        )
    ):
        _log_llm_failure("stage opening", llm_call)
        raise RehearsalAIUnavailable("课堂 AI 回复不符合当前演练要求，请重试。")
    return candidate, "ai"


def _assistant_message(
    session: dict[str, Any],
    stage: dict[str, Any],
    llm_call: Callable[..., str] | None = None,
) -> dict[str, Any] | None:
    if not _stage_material(session, stage):
        return None
    text, source = _stage_prompt(session, stage, llm_call)
    message = {
        "id": uuid.uuid4().hex,
        "role": "student",
        "profile": session["student_role"],
        "stage": stage["no"],
        "courseware_page": (
            stage.get("selected_courseware_page")
            if _selected_courseware_page(stage)
            else None
        ),
        "courseware_slide": (
            stage.get("selected_courseware_slide")
            if (
                _selected_courseware_page(stage)
                and (_selected_courseware_page(stage).get("display_courseware") or {}).get("kind") == "slide"
            )
            else None
        ),
        "text": text,
        "source": source,
    }
    return message


def start_rehearsal(
    *,
    school_id: int,
    teacher_id: int,
    lesson: dict[str, Any],
    grade: Any,
    stages: list[dict[str, Any]] | None = None,
    questions: list[dict[str, Any]] | None = None,
    question_review: dict[str, Any] | None = None,
    student_role: str = "engaged",
    llm_call: Callable[..., str] | None = None,
    require_complete_courseware: bool = False,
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
    if student_role not in STUDENT_PROFILES:
        raise ValueError("请选择有效的模拟学生角色")
    material_course_type = "math" if course_type == "legacy" else course_type
    course_stages = stages or stages_for(course_type)
    course_stages = [dict(stage) for stage in course_stages]
    if not course_stages:
        raise ValueError("该课次没有可用的教学环节")
    material_keys = (
        "teacher_plan", "ppt_json", "examples_json", "reading_plan", "writing_plan",
        "closure_training",
    )
    writing_materials = lesson.get("writing_package_materials") or []
    has_lesson_material = any(_clean_lesson_content(lesson.get(key)) for key in material_keys)
    has_lesson_material = has_lesson_material or any(
        isinstance(item, dict)
        and item.get("status") != "ignored"
        and (
            _clean_lesson_content(item.get("text"))
            or _safe_image_data_url(item.get("data_url") or item.get("dataUrl"))
        )
        for item in writing_materials
    )
    courseware_items = lesson.get("approved_courseware") or []
    has_courseware_material = any(
        _approved_courseware_lines(courseware_items, stage["no"])
        or _draft_courseware_lines(courseware_items, stage["no"])
        for stage in course_stages
    )
    has_question_material = any(
        isinstance(item, dict) and _clean_lesson_content(item.get("stem"))
        for item in (questions or [])
    )
    if not (has_lesson_material or has_courseware_material or has_question_material):
        raise ValueError("本课没有可预演的教案、课件或已审核习题，请先回周末课备课补充真实内容。")
    now = time.monotonic()
    session_id = uuid.uuid4().hex
    for stage in course_stages:
        approved_courseware = lesson.get("approved_courseware")
        has_courseware = _has_approved_courseware(approved_courseware, stage["no"])
        courseware_lines = _approved_courseware_lines(approved_courseware, stage["no"])
        draft_lines = _draft_courseware_lines(approved_courseware, stage["no"])
        lines = list(courseware_lines if has_courseware else draft_lines)
        lesson_lines = []
        if not lines:
            lesson_lines.extend(_writing_package_lines(
                writing_materials,
                stage["no"],
            ))
            for field in _STAGE_MATERIAL_FIELDS.get(material_course_type, {}).get(str(stage.get("key")), ()):
                lesson_lines.extend(_clean_lesson_content(lesson.get(field))[:3])
            lines.extend(lesson_lines)
        stage_questions = _questions_for_stage({
            "questions": questions or [],
            "lesson_context": {"course_type": material_course_type},
        }, stage)
        for question in stage_questions:
            question_parts = (
                _clean_lesson_content(question.get("knowledge"))
                + _clean_lesson_content(question.get("stem"))
            )
            options = _clean_lesson_content(question.get("options"))
            if options:
                question_parts.append("选项：" + "；".join(options))
            if question_parts:
                lines.append("；".join(question_parts))
        stage["material"] = "；".join(lines)[:3600]
        stage["_images"] = (
            []
            if require_complete_courseware
            else _stage_image_materials(
                approved_courseware,
                writing_materials,
                questions or [],
                stage,
                material_course_type,
            )
        )
        if stage["_images"] and not stage["material"]:
            stage["material"] = "；".join(
                str(item.get("alt") or item.get("label") or "本环节图片")
                for item in stage["_images"]
            )[:3600]
        stage["has_approved_courseware"] = has_courseware
        stage["lesson_material_review_items"] = [
            {
                "role": item.get("role") or "未分类",
                "label": (
                    "已忽略（不参与模拟）" if item.get("status") == "ignored"
                    else "已确认" if item.get("status") == "confirmed"
                    and lesson.get("writing_package_approved")
                    else "已逐项确认；整包待审核" if item.get("status") == "confirmed"
                    else "待确认草稿；仅供教师预演"
                ),
                "text": str(item.get("text") or "")[:3000],
            }
            for item in writing_materials
            if isinstance(item, dict) and int(item.get("stage") or 0) == int(stage["no"])
        ]
        stage["courseware_review_status"], stage["courseware_review_items"] = _courseware_review(
            approved_courseware, stage["no"],
        )
        stage["_courseware_pages"] = _stage_courseware_pages(
            approved_courseware, stage["no"],
        )
        if stage["_courseware_pages"]:
            selected_page = next(
                (
                    item for item in stage["_courseware_pages"]
                    if item.get("material") and item.get("display_courseware")
                ),
                stage["_courseware_pages"][0],
            )
            stage["selected_courseware_page"] = selected_page["index"]
            stage["selected_courseware_slide"] = 0
            stage["material"] = _courseware_page_material(selected_page, 0)
        stage["material_status"] = (
            (
                "已审核课件" if stage["courseware_review_status"] == "已审核通过"
                else "已审核课件；部分课件页未关联教案"
            ) if has_courseware
            else "待审核课件草稿（仅教师预演）和已审核练习" if draft_lines and stage_questions
            else "待审核课件草稿（仅教师预演）" if draft_lines
            else (
                str(lesson.get("writing_package_review_status") or "作文素材待审核")
                + ("和已审核练习" if stage_questions else "")
                + "；仅供教师预演"
            ) if _writing_package_lines(writing_materials, stage["no"])
            else "教案材料和已审核练习；本环节课件未审核" if lesson_lines and stage_questions
            else "已审核练习；本环节课件未审核" if stage_questions
            else "教案材料；本环节课件未审核" if lesson_lines
            else "本环节缺少可用内容"
        )
        stage["question_review"] = (
            (question_review or {}).get("by_stage", {}).get(str(stage["no"]), {
                "approved_count": 0,
                "pending_count": 0,
                "approved_questions": [],
            })
        )
        stage["_practice"] = stage_questions
        stage["guidance"] = _tiered_guidance(stage)
    if require_complete_courseware:
        available_courseware_pages = 0
        invalid_pages = []
        for stage in course_stages:
            pages = stage.get("_courseware_pages") or []
            for page in pages:
                display = page.get("display_courseware") or {}
                if not display.get("kind") or not isinstance(display.get("params"), dict):
                    invalid_pages.append(
                        f"{stage.get('no')}.{stage.get('name')} · "
                        f"{_courseware_page_label(page)}"
                    )
                    continue
                slide_count = _courseware_slide_count(page)
                if slide_count < 1:
                    invalid_pages.append(
                        f"{stage.get('no')}.{stage.get('name')} · "
                        f"{_courseware_page_label(page)}"
                    )
                    continue
                for slide_index in range(slide_count):
                    if not _courseware_page_material(page, slide_index).strip():
                        invalid_pages.append(
                            f"{stage.get('no')}.{stage.get('name')} · "
                            + _courseware_label(
                                page,
                                slide_index if display.get("kind") == "slide" else None,
                            )
                        )
                    else:
                        available_courseware_pages += 1
        if invalid_pages:
            raise RehearsalCoursewareIncomplete(
                "课件驱动模拟未启动，以下已有课件页无法展示："
                + "；".join(invalid_pages[:8])
                + ("等" if len(invalid_pages) > 8 else "")
                + "。请检查这些课件页的内容和审核状态。"
            )
        if available_courseware_pages < 1:
            raise RehearsalCoursewareIncomplete(
                "课件驱动模拟未启动：本课无课件页可展示，请先在当前课次导入或保存课件。"
            )
    session = {
        "session_id": session_id, "school_id": int(school_id), "teacher_id": int(teacher_id),
        "lesson_id": int(lesson["id"]), "program_id": int(lesson.get("program_id") or 0),
        "subject": str(lesson.get("subject") or ""),
        "course_type": course_type,
        "grade": grade, "lesson_title": str(lesson.get("title") or "未命名课次"),
        "student_role": student_role,
        "student_role_label": STUDENT_PROFILES[student_role]["label"],
        "require_complete_courseware": bool(require_complete_courseware),
        "stages": course_stages, "current_stage": 1,
        "messages": [], "stage_timings": [], "status": "active",
        "question_review": question_review or {},
        "report": None, "started_at": now, "_stage_started_at": now,
        "_stage_revision": 0,
        "_turn_revision": 0,
        "_lock": threading.RLock(),
        "lesson_context": {
            key: str(course_type if key == "course_type" else lesson.get(key) or "")[:1600]
            for key in (
                "course_type", "core_target", "teacher_plan", "ppt_json", "examples_json",
                "reading_plan", "writing_plan", "closure_training",
            )
        },
        "questions": [] if require_complete_courseware else list(questions or []),
    }
    session["lesson_context"]["writing_package_materials"] = (
        [
            item for item in writing_materials if isinstance(item, dict)
        ][:48]
        if not require_complete_courseware else []
    )
    session["lesson_context"]["writing_package_review_status"] = str(
        lesson.get("writing_package_review_status") or ""
    )[:120]
    session["lesson_context"]["approved_courseware"] = (
        [
            item for item in lesson.get("approved_courseware", [])
            if isinstance(item, dict)
        ][:48]
        if not require_complete_courseware else []
    )
    with _LOCK:
        _SESSIONS[session_id] = session
    try:
        with session["_lock"]:
            first_message = _assistant_message(session, course_stages[0], llm_call)
            if first_message:
                session["messages"].append(first_message)
    except Exception:
        with _LOCK:
            _SESSIONS.pop(session_id, None)
        raise
    with session["_lock"]:
        return _public_session(session)


def _owned_session(session_id: str, school_id: int, teacher_id: int) -> dict[str, Any]:
    session = _SESSIONS.get(session_id)
    if session is None or session["school_id"] != int(school_id) or session["teacher_id"] != int(teacher_id):
        raise KeyError("没有找到这次演练")
    return session


@contextmanager
def _locked_session(session_id: str, school_id: int, teacher_id: int):
    with _LOCK:
        session = _owned_session(session_id, school_id, teacher_id)
        session_lock = session["_lock"]
    with session_lock:
        yield session


def _serialize_session_operation(function: Callable[..., Any]) -> Callable[..., Any]:
    operation_signature = signature(function)

    @wraps(function)
    def serialized(session_id: str, *args: Any, **kwargs: Any) -> Any:
        bound = operation_signature.bind(session_id, *args, **kwargs)
        with _locked_session(
            session_id,
            int(bound.arguments["school_id"]),
            int(bound.arguments["teacher_id"]),
        ):
            return function(session_id, *args, **kwargs)

    return serialized


def _public_session(session: dict[str, Any]) -> dict[str, Any]:
    public = {
        key: deepcopy(value)
        for key, value in session.items()
        if not key.startswith("_") and key not in {"lesson_context", "questions", "stages"}
    }
    current_stage = int(session.get("current_stage") or 0)
    if 1 <= current_stage <= len(session.get("stages", [])):
        stage = session["stages"][current_stage - 1]
        public["current_stage_images"] = deepcopy(_stage_images(stage))
        public["current_courseware"] = _current_courseware(stage)
    else:
        public["current_stage_images"] = []
        public["current_courseware"] = None
    public["stages"] = [
        {key: deepcopy(value) for key, value in stage.items() if not key.startswith("_")}
        for stage in session.get("stages", [])
    ]
    public["courseware_progress"] = _courseware_progress(session)
    return public


@_serialize_session_operation
def get_rehearsal(session_id: str, school_id: int, teacher_id: int) -> dict[str, Any]:
    with _locked_session(session_id, school_id, teacher_id) as session:
        return _public_session(session)


@_serialize_session_operation
def advance_stage(
    session_id: str,
    target_stage: int,
    school_id: int,
    teacher_id: int,
    llm_call: Callable[..., str] | None = None,
) -> dict[str, Any]:
    with _locked_session(session_id, school_id, teacher_id) as session:
        if session["status"] != "active":
            raise ValueError("演练已结束")
        if not 1 <= int(target_stage) <= len(session["stages"]):
            raise ValueError(f"阶段需在 1 至 {len(session['stages'])} 之间")
        previous_stage = int(session["current_stage"])
        target_stage = int(target_stage)
        if target_stage == previous_stage:
            return _public_session(session)
        now = time.monotonic()
        previous_revision = int(session.get("_stage_revision") or 0)
        previous_turn_revision = int(session.get("_turn_revision") or 0)
        previous_started = session["_stage_started_at"]
        previous_timing_count = len(session["stage_timings"])
        previous_message_count = len(session["messages"])
        session["stage_timings"].append({
            "stage": previous_stage,
            "seconds": max(0, round(now - session["_stage_started_at"])),
        })
        session["current_stage"] = target_stage
        session["_stage_revision"] = previous_revision + 1
        session["_turn_revision"] = previous_turn_revision + 1
        session["_stage_started_at"] = now
        try:
            message = _assistant_message(session, session["stages"][target_stage - 1], llm_call)
            if message:
                session["messages"].append(message)
        except Exception:
            session["current_stage"] = previous_stage
            session["_stage_revision"] = previous_revision
            session["_turn_revision"] = previous_turn_revision
            session["_stage_started_at"] = previous_started
            del session["stage_timings"][previous_timing_count:]
            del session["messages"][previous_message_count:]
            raise
        return _public_session(session)


@_serialize_session_operation
def podium_step(session_id: str, school_id: int, teacher_id: int, stage_no: int,
                page_index: int | None, slide_index: int, step: int) -> dict[str, Any]:
    session = _owned_session(session_id, school_id, teacher_id)
    if session["status"] != "active" or session["current_stage"] != stage_no:
        raise ValueError("演练已结束或环节已切换")
    stage = session["stages"][stage_no - 1]
    if (stage.get("selected_courseware_page") != page_index
            or stage.get("selected_courseware_slide", 0) != slide_index):
        raise ValueError("课件已切换，请在当前页操作")
    stage["guidance"] = _tiered_guidance(stage, step)
    session["_turn_revision"] += 1
    return deepcopy(stage["guidance"])


@_serialize_session_operation
def change_courseware_page(
    session_id: str,
    page_index: int,
    school_id: int,
    teacher_id: int,
    llm_call: Callable[..., str] | None = None,
    slide_index: int = 0,
) -> dict[str, Any]:
    with _locked_session(session_id, school_id, teacher_id) as session:
        if session["status"] != "active":
            raise ValueError("演练已结束")
        stage = session["stages"][int(session["current_stage"]) - 1]
        pages = stage.get("_courseware_pages") or []
        page = _practice_page(stage, -page_index - 1) if page_index < 0 else next(
            (item for item in pages if int(item.get("index", -1)) == int(page_index)),
            None,
        )
        if page is None:
            raise ValueError("请选择本环节已有的课件页")
        display = page.get("display_courseware") or {}
        slide_count = _courseware_slide_count(page)
        if display.get("kind") == "slide":
            if not 0 <= int(slide_index) < slide_count:
                raise ValueError("请选择本课件中的有效幻灯片")
            selected_slide = int(slide_index)
        else:
            if int(slide_index) != 0:
                raise ValueError("当前课件页没有可切换的幻灯片")
            selected_slide = 0
        material = _courseware_page_material(page, selected_slide)
        if not material:
            raise ValueError("该课件页没有可供模拟的当前内容，请先核对本页教案与审核状态。")
        previous_page = stage.get("selected_courseware_page")
        previous_slide = stage.get("selected_courseware_slide", 0)
        if previous_page == int(page_index) and previous_slide == selected_slide:
            return _public_session(session)
        previous_turn_revision = int(session.get("_turn_revision") or 0)
        previous_message_count = len(session["messages"])
        previous_material = stage.get("material") or ""
        previous_guidance = stage.get("guidance")
        stage["selected_courseware_page"] = int(page_index)
        stage["selected_courseware_slide"] = selected_slide
        stage["material"] = material
        stage["guidance"] = _tiered_guidance(stage)
        session["_turn_revision"] = previous_turn_revision + 1
        try:
            message = _assistant_message(session, stage, llm_call)
            if message:
                session["messages"].append(message)
        except Exception:
            stage["selected_courseware_page"] = previous_page
            stage["selected_courseware_slide"] = previous_slide
            stage["material"] = previous_material
            stage["guidance"] = previous_guidance
            session["_turn_revision"] = previous_turn_revision
            del session["messages"][previous_message_count:]
            raise
        return _public_session(session)


@_serialize_session_operation
def change_student_role(
    session_id: str,
    student_role: str,
    school_id: int,
    teacher_id: int,
    llm_call: Callable[..., str] | None = None,
) -> dict[str, Any]:
    if student_role not in STUDENT_PROFILES:
        raise ValueError("请选择有效的模拟学生角色")
    with _locked_session(session_id, school_id, teacher_id) as session:
        if session["status"] != "active":
            raise ValueError("演练已结束")
        previous_role = session["student_role"]
        previous_label = session["student_role_label"]
        previous_turn_revision = int(session.get("_turn_revision") or 0)
        previous_count = len(session["messages"])
        session["student_role"] = student_role
        session["student_role_label"] = STUDENT_PROFILES[student_role]["label"]
        session["_turn_revision"] = previous_turn_revision + 1
        try:
            message = _assistant_message(session, session["stages"][session["current_stage"] - 1], llm_call)
            if message:
                session["messages"].append(message)
        except Exception:
            session["student_role"] = previous_role
            session["student_role_label"] = previous_label
            session["_turn_revision"] = previous_turn_revision
            del session["messages"][previous_count:]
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
    with _locked_session(session_id, school_id, teacher_id) as session:
        if session["status"] != "active":
            raise ValueError("演练已结束")
        reply_stage = int(session["current_stage"])
        reply_role = session["student_role"]
        stage = session["stages"][reply_stage - 1]
        reply_page = (
            stage.get("selected_courseware_page")
            if _selected_courseware_page(stage)
            else None
        )
        selected_page = _selected_courseware_page(stage)
        reply_slide = (
            int(stage.get("selected_courseware_slide") or 0)
            if (
                selected_page
                and (selected_page.get("display_courseware") or {}).get("kind") == "slide"
            )
            else None
        )
        if not _stage_material(session, stage):
            raise ValueError("本环节没有可供预演的教案、课件或已审核习题，请补充本环节材料或切换到有内容的环节。")
        stage_revision = int(session.get("_stage_revision") or 0)
        session["_turn_revision"] = int(session.get("_turn_revision") or 0) + 1
        turn_revision = session["_turn_revision"]
        teacher_message = {
            "id": uuid.uuid4().hex,
            "role": "teacher",
            "stage": reply_stage,
            "courseware_page": reply_page,
            "courseware_slide": reply_slide,
            "text": text,
        }
        session["messages"].append(teacher_message)
        recent = [
            item for item in session["messages"]
            if (
                item.get("stage") == reply_stage
                and item.get("courseware_page") == reply_page
                and item.get("courseware_slide") == reply_slide
            )
        ][-6:]
        prior_student_texts = [
            item["text"] for item in session["messages"]
            if (
                item.get("role") == "student"
                and item.get("stage") == reply_stage
                and item.get("courseware_page") == reply_page
                and item.get("courseware_slide") == reply_slide
            )
        ]
        material = _stage_material(session, stage)
        material_for_prompt = material or "本环节没有可供学生预演的具体内容"
        profile = STUDENT_PROFILES[reply_role]
        page_hint = (
            f"当前课件页：{_courseware_label(selected_page, reply_slide)}；"
            if selected_page
            else ""
        )
        material_scope_instruction = (
            "当前环节没有独立课件页，只能依据本环节展示的教案内容和已审核练习回应；"
            "不要声称看到了课件，也不要借用其他环节的内容。"
            if not selected_page
            else ""
        )
        prompt = (
            "你正在长缨网站的教师备课模拟课堂中扮演一名模拟学生。"
            "只返回 JSON：{\"studentText\":\"模拟学生说的口语回复\"}。"
            "直接回应老师刚才的话，以学生第一人称表达对当前环节内容的理解、具体疑问或尝试。"
            "依据当前材料的原文、概念或题目作答，不替老师讲课、不评价老师、不提出教学建议。"
            "已讲清时自然展示理解；确有歧义时才追问；有常见疑问角色只呈现与材料相符的疑惑，不凭空答错。"
            "表达犹豫角色逐步说出部分理解，不连续说“我不知道”。不要复读老师原话或固定重复同一句。"
            "当前若为无独立课件的口头热身/讨论环节，请顺着老师的口头引导和当前阶段材料中的情境/概念，以真实学生口吻说出直观想法、尝试或追问，严禁以“没看到课件/题目”为由拒答或要求发题；仅当阶段材料完全为空时才简短请老师举一个例子。"
            f"模拟学生角色：{profile['label']}；行为：{profile['guidance']}。"
            "回复口语自然，长度不超过160字。"
            f"\n课程：{session['lesson_title']}；学科：{session['subject']}；年级：{session['grade']}；"
            f"阶段：{stage['name']}；{page_hint}"
            f"阶段目标：{stage.get('goal') or ''}；材料审核状态：{_material_status(session, stage)}；"
            f"阶段材料：{material_for_prompt}；"
            f"{material_scope_instruction}"
            "草稿只供教师预演，不代表学生当前已看到；只能按草稿内容模拟学习反应。只围绕当前环节材料回应，不提前借用其他环节内容。"
            "当前环节有课件页时，只能依据选中页和本页图片，不得引用同环节其他页或跨页题目。"
            f"\n最近对话：{json.dumps(recent, ensure_ascii=False)}"
        )
    result = None
    llm_failure = None
    if llm_call:
        try:
            raw = _invoke_ai(
                llm_call,
                prompt,
                12,
                "teacher reply",
                _stage_images(stage),
            )
            candidate = json.loads(raw)
            student_text = str(candidate.get("studentText") or "").strip() if isinstance(candidate, dict) else ""
            if (
                isinstance(candidate, dict)
                and student_text
                and len(student_text) <= 160
                and not _assistant_line_repeats(student_text, prior_student_texts)
                and not _TEACHER_ADVICE_RE.search(student_text)
            ):
                result = {
                    "studentText": student_text,
                    "source": "ai",
                }
            else:
                llm_failure = ValueError("课堂 AI 回复未通过格式与上下文校验")
        except Exception as exc:
            llm_failure = exc
            result = None
    if result is None:
        _log_llm_failure("teacher reply", llm_call, llm_failure)
        with _locked_session(session_id, school_id, teacher_id) as session:
            session["messages"] = [
                item for item in session["messages"] if item is not teacher_message
            ]
        raise RehearsalAIUnavailable("网站课堂 AI 未返回符合当前课程内容的回复，请重试。")
    with _locked_session(session_id, school_id, teacher_id) as session:
        if session["status"] != "active":
            session["messages"] = [
                item for item in session["messages"] if item is not teacher_message
            ]
            raise ValueError("演练已结束")
        if (
            int(session["current_stage"]) != reply_stage
            or int(session.get("_stage_revision") or 0) != stage_revision
            or session["student_role"] != reply_role
            or int(session.get("_turn_revision") or 0) != turn_revision
        ):
            session["messages"] = [
                item for item in session["messages"] if item is not teacher_message
            ]
            raise ValueError("环节、课件页或模拟学生角色已变化，请重新发送本轮回答")
        session["messages"].append({
            "role": "student",
            "id": uuid.uuid4().hex,
            "profile": reply_role,
            "stage": reply_stage,
            "courseware_page": reply_page,
            "courseware_slide": reply_slide,
            "text": result["studentText"],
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


@_serialize_session_operation
def finish_and_report(
    session_id: str,
    school_id: int,
    teacher_id: int,
    llm_call: Callable[..., str] | None = None,
    require_complete_courseware: bool = False,
) -> dict[str, Any]:
    with _locked_session(session_id, school_id, teacher_id) as session:
        if session["status"] == "finished":
            return _public_session(session)
        if session["status"] != "active":
            raise ValueError("演练正在生成报告，请稍后重试")
        progress = _courseware_progress(session)
        if require_complete_courseware and progress["remaining"]:
            missing = [
                f"{item['stage']}.{item['stage_name']} · {item['page_label']}"
                for item in progress["remaining"][:8]
            ]
            raise RehearsalCoursewareIncomplete(
                "还没有走完全部课件互动，以下页面尚未完成一轮师生对话："
                + "；".join(missing)
                + ("等" if len(progress["remaining"]) > 8 else "")
                + "。请逐页查看课件并回应模拟学生后再生成报告。"
            )
        now = time.monotonic()
        final_timing = {
            "stage": session["current_stage"],
            "seconds": max(0, round(now - session["_stage_started_at"])),
        }
        timings = [*session["stage_timings"], final_timing]
        review_context = {
            "lesson_title": session["lesson_title"],
            "subject": session["subject"],
            "grade": session["grade"],
            "student_role": session["student_role_label"],
            "courseware_coverage": {
                "completed": progress["completed"],
                "total": progress["total"],
            },
            "stages": [
                {
                    "stage": stage["no"],
                    "name": stage["name"],
                    "goal": stage.get("goal") or "",
                    "material_status": stage.get("material_status") or "",
                    "material_used_for_simulation": (stage.get("material") or "")[:500],
                    "courseware_review_status": stage.get("courseware_review_status") or "",
                    "courseware_pages": [
                        {
                            "page": item.get("page"),
                            "review_label": item.get("label") or "",
                        }
                        for item in stage.get("courseware_review_items", [])
                    ],
                    "courseware_pages_used_for_simulation": _courseware_stage_coverage(
                        stage,
                        session["messages"],
                    ),
                }
                for stage in session["stages"]
            ],
            "question_review": {
                "approved_count": session.get("question_review", {}).get("approved_count", 0),
                "pending_count": session.get("question_review", {}).get("pending_count", 0),
            },
            "messages": session["messages"],
            "stage_timings": timings,
        }
        messages = review_context["messages"]
        retained_messages = []
        retained_size = 0
        for message in reversed(messages):
            encoded = json.dumps(message, ensure_ascii=False)
            if retained_messages and retained_size + len(encoded) > 8000:
                break
            retained_messages.append(message)
            retained_size += len(encoded)
        review_context["messages"] = list(reversed(retained_messages))
        if len(retained_messages) < len(messages):
            review_context["older_messages_omitted"] = len(messages) - len(retained_messages)
        report_turn_revision = int(session.get("_turn_revision") or 0)
        session["status"] = "finishing"
        transcript = json.dumps(review_context, ensure_ascii=False)
        prompt = (
            "请基于以下真实课次环节材料、课件审核标记、教师与模拟学生对话和阶段用时，返回 JSON，字段 overallScore、clarityScore、"
            "pacingScore、accuracyScore（0-100整数或 null）、strengths、improvements、sampleScripts。"
            "accuracyScore 必须为 null；演练是 AI 模拟，不是真实学生证据。示范话术是给教师使用的课堂引导语。"
            "评价需温和、具体，检查教师是否结合当前环节实际材料、是否按教学流程推进以及对模拟学生疑问的回应。"
            "每条内容指出对应环节；不得把待审核课件说成已审核，不得用其他环节内容补当前环节，也不得推断学生真实掌握度。\n"
            + transcript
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
        with _LOCK:
            session = _owned_session(session_id, school_id, teacher_id)
            if session["status"] == "finishing":
                session["status"] = "active"
        raise RehearsalAIUnavailable("网站课堂 AI 未能生成有效的演练报告，请重试。")
    if llm_call is None:
        _log_llm_failure("report", llm_call)
        with _LOCK:
            session = _owned_session(session_id, school_id, teacher_id)
            if session["status"] == "finishing":
                session["status"] = "active"
        raise RehearsalAIUnavailable("网站课堂 AI 未配置或未获授权，无法生成演练报告。")
    with _locked_session(session_id, school_id, teacher_id) as session:
        if (
            session["status"] != "finishing"
            or int(session.get("_turn_revision") or 0) != report_turn_revision
        ):
            session["status"] = "active"
            raise ValueError("对话内容已变化，请重新生成报告")
        session["report"] = report
        session["stage_timings"] = timings
        session["status"] = "finished"
        return _public_session(session)


__all__ = [
    "RehearsalAIUnavailable", "RehearsalCoursewareIncomplete",
    "start_rehearsal", "get_rehearsal", "advance_stage",
    "change_courseware_page", "teacher_reply", "finish_and_report",
]
