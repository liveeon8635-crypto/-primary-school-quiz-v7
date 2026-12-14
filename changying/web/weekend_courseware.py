"""周末课 课前互动课件：每一页讲解／例题可配一个经审核的互动课件.

teacher  GET  /teacher/weekend/lessons/{lid}/courseware            pages of the lesson and their courseware (draft/approved)
         POST /teacher/weekend/lessons/{lid}/courseware/generate   {stageNo, page} AI picks a reviewed template for this page (draft)
         PUT  /teacher/weekend/lessons/{lid}/courseware            {stageNo, page, kind, params, writtenTask} teacher edits (draft)
         POST /teacher/weekend/lessons/{lid}/courseware/approve    {stageNo, page} classrooms show it on that page
         POST /teacher/weekend/lessons/{lid}/courseware/remove     {stageNo, page} remove a page's courseware
         POST /teacher/weekend/sessions/{sid}/courseware/view      {view} live screen state while teaching (no AI)

A lesson keeps one row; its items are keyed by (stage, page), so every slide or worked example can have its own
courseware without a schema change. Rows written by the first pilot (one courseware, kind column) are read as one
item. The approved parameters reach the big screen with the existing session state (weekend_views.state) only
when the screen is on that page. When the teacher ticks it, an approved item also gives pupils a written task
through the existing written questions (text/photo, teacher review, question-by-question release).
"""
from __future__ import annotations

import json
import hashlib
import re
import threading
from collections import OrderedDict
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import Boolean, Column, DateTime, Integer, String, Table, Text, delete, insert, select, update

from changying.services import weekend_courseware as cw
from changying.services.weekend_courseware_quality import audit_example_pages
from changying.services.weekend_stages import STAGE_COUNT
from changying.services.weekend_stages import stages_for
from changying.services.weekend_course_types import course_type_for, practice_stage

AI_FEATURE = "weekend_courseware"


class PageBody(BaseModel):
    stageNo: int = Field(default=3, ge=1, le=STAGE_COUNT)
    page: int | None = Field(default=None, ge=0)


class ApproveAllBody(BaseModel):
    stageNo: int | None = Field(default=None, ge=1, le=STAGE_COUNT)


class SaveBody(PageBody):
    kind: str = Field(max_length=20)
    params: dict[str, Any]
    writtenTask: bool = False


class PreparedPage(BaseModel):
    stageNo: int = Field(ge=1, le=7)
    page: int | None = Field(default=None, ge=0)
    expectedPageText: str = Field(min_length=1, max_length=4000)
    kind: str = Field(default="steps", max_length=20)
    params: dict[str, Any]
    writtenTask: bool = False


class PreparedPagesBody(BaseModel):
    dryRun: bool = True
    replaceExisting: bool = False
    expectedRevision: str = Field(default="", max_length=64)
    pages: list[PreparedPage] = Field(min_length=1, max_length=40)


class TemplateBody(PageBody):
    name: str = Field(default="", max_length=80)


class ApplyTemplateBody(PageBody):
    templateId: int


class ViewBody(BaseModel):
    view: dict[str, Any]
    stageNo: int | None = Field(default=None, ge=1, le=STAGE_COUNT)
    page: int | None = Field(default=None, ge=0)


def register_courseware_table(implementation: Any) -> Table:
    md = implementation.Base.metadata
    if "weekend_courseware" not in md.tables:
        Table("weekend_courseware", md,
              Column("id", Integer, primary_key=True),
              Column("school_id", Integer, nullable=False, index=True),
              Column("lesson_id", Integer, nullable=False, unique=True),
              Column("teacher_id", Integer, nullable=False),
              Column("kind", String(20), nullable=False),
              Column("stage_no", Integer, nullable=False),
              Column("status", String(12), nullable=False),            # draft | approved (any item approved)
              Column("params_json", Text, nullable=False),             # {"version": 2, "items": [...]}; pilot rows: one params
              Column("approved_json", Text, nullable=True),            # non-null when some item is approved
              Column("approved_stage", Integer, nullable=True),
              Column("template_id", Integer, nullable=True),
              Column("live_json", Text, nullable=False),               # {"session:stage:page": screen state}
              Column("updated_at", DateTime, nullable=False))
    return md.tables["weekend_courseware"]


def register_courseware_template_table(implementation: Any) -> Table:
    """Courseware templates a school can reuse across lessons; created by the startup create_all.

    Kept apart from ``weekend_courseware`` because that table's ``lesson_id`` is unique and
    non-null (one row per lesson), so a template cannot live there without breaking its shape.
    """
    md = implementation.Base.metadata
    if "weekend_courseware_template" not in md.tables:
        Table("weekend_courseware_template", md,
              Column("id", Integer, primary_key=True),
              Column("school_id", Integer, nullable=False, index=True),
              Column("grade", Integer, nullable=False, default=0, index=True),
              Column("subject", String(30), nullable=False, index=True),
              Column("name", String(80), nullable=False),
              Column("kind", String(20), nullable=False),
              Column("stage_no", Integer, nullable=False),
              Column("page", Integer, nullable=True),
              Column("params_json", Text, nullable=False),
              Column("written_task", Boolean, nullable=False, default=False),
              Column("source_lesson_id", Integer, nullable=True),
              Column("created_by", Integer, nullable=True),
              Column("created_at", DateTime, nullable=False, default=datetime.utcnow))
    return md.tables["weekend_courseware_template"]


def _presentation_pages(raw: Any) -> list[str]:
    """The same page split the big screen uses, so a courseware page index names one screen."""
    from changying.services.weekend_presentation import presentation_pages
    if isinstance(raw, str) and raw.strip() and not raw.lstrip().startswith(("[", "{")):
        # A Chinese reading plan is plain text; the deck reads it as one stored page.
        raw = json.dumps([raw], ensure_ascii=False)
    return presentation_pages(raw, preserve_pages=False, source="")


def _whole_stage_pages(raw: Any) -> list[str]:
    """Keep a Chinese stage's text as one whole page instead of splitting into dozens of tiny chunks."""
    text = str(raw or "").strip()
    if not text:
        return []
    if text.lstrip().startswith("["):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                items = [str(x).strip() for x in parsed if str(x).strip()]
                if items:
                    return items
        except Exception:
            pass
    return [text]


def stage_pages(lesson: Any, stage_no: int, course_type: str | None = "math") -> list[str]:
    """The pages the big screen pages through in this stage (slides or worked examples); empty when it has none."""
    if course_type in ("reading", "english"):
        # Keep each Chinese/English stage as one cohesive block rather than splitting a reading passage into 20+ fragments.
        raw = {2: lesson.reading_plan, 5: lesson.closure_training}.get(stage_no, "")
        return _whole_stage_pages(raw)
    if course_type == "writing":
        raw = {2: lesson.reading_plan, 5: lesson.writing_plan or lesson.closure_training}.get(stage_no, "")
        return _whole_stage_pages(raw)
    from changying.services.weekend_presentation import lesson_deck
    return lesson_deck({"ppt_json": lesson.ppt_json, "examples_json": lesson.examples_json, "reading_plan": lesson.reading_plan}, stage_no)


def practice_courseware_sources(implementation: Any, db: Any, lesson: Any, teacher_id: int) -> list[tuple[str, str]]:
    """Approved practice stems plus source-answer fingerprints, in classroom order."""
    from changying.services.lesson_written import template_meta, written_templates
    from changying.web.weekend_plan_views import lesson_worked_examples
    from changying.services.weekend_answers import (
        _duplicates_example, choice_courseware_binding, courseware_answer_binding,
    )
    from changying.web.weekend_written import register_written_tables
    examples = [item['stem'] for item in lesson_worked_examples(lesson) if item['stem']]
    TQ = implementation.TeachingQuestion
    choices = db.scalars(select(TQ).where(TQ.school_id == lesson.school_id, TQ.lesson_id == lesson.id,
                                          TQ.active.is_(True)).order_by(TQ.id).limit(30)).all()
    sources = [
        (choice_courseware_binding(q.stem, json.loads(q.options_json or '[]')),
         courseware_answer_binding('choice', int(q.correct_index), q.explanation))
        for q in choices if not _duplicates_example(q.stem, examples)
    ]
    table = register_written_tables(implementation)['questions']
    for q in written_templates(db, table, lesson.school_id, teacher_id, lesson.id):
        text = str(q.stem).split('\n\n')[-1].strip()
        if template_meta(q).get('approved') and not _duplicates_example(text, examples):
            sources.append((text, courseware_answer_binding('written', q.reference)))
    return sources


def practice_courseware_pages(implementation: Any, db: Any, lesson: Any, teacher_id: int) -> list[str]:
    return [stem for stem, _ in practice_courseware_sources(implementation, db, lesson, teacher_id)]


def draft_practice_courseware_pages(implementation: Any, db: Any, lesson: Any, teacher_id: int) -> list[str]:
    """Practice in review order, including questions that are still waiting for approval.

    A one-file import creates questions and their prepared courseware in the same
    transaction. The teacher must still approve both separately, but the courseware
    can be attached while the questions are still drafts instead of forcing a second
    upload after approval.
    """
    from changying.services.lesson_written import written_templates
    from changying.web.weekend_plan_views import lesson_worked_examples
    from changying.services.weekend_answers import _duplicates_example, choice_courseware_binding
    from changying.web.weekend_written import register_written_tables
    examples = [item['stem'] for item in lesson_worked_examples(lesson) if item['stem']]
    TQ = implementation.TeachingQuestion
    choices = db.scalars(select(TQ).where(
        TQ.school_id == lesson.school_id,
        TQ.lesson_id == lesson.id,
        TQ.stage != "weekend_removed",
    ).order_by(TQ.id).limit(30)).all()
    pages = [choice_courseware_binding(q.stem, json.loads(q.options_json or '[]'))
             for q in choices if not _duplicates_example(q.stem, examples)]
    table = register_written_tables(implementation)['questions']
    for q in written_templates(db, table, lesson.school_id, teacher_id, lesson.id):
        text = str(q.stem).split('\n\n')[-1].strip()
        if not _duplicates_example(text, examples):
            pages.append(text)
    return pages


def _prepared_page_dict(page: Any) -> dict[str, Any]:
    return page.model_dump() if hasattr(page, "model_dump") else dict(page)


def _same_page_text(left: Any, right: Any) -> bool:
    """Compare page identity without treating imported whitespace as a content change."""
    return re.sub(r"\s+", "", str(left or "")) == re.sub(r"\s+", "", str(right or ""))


def _build_prepared_courseware(
    implementation: Any,
    db: Any,
    u: Any,
    lesson: Any,
    incoming_pages: list[Any],
    *,
    existing: list[dict[str, Any]],
    replace_existing: bool,
    allow_pending_practice: bool,
    keep_previous_draft: bool = True,
    revoke_existing_approvals: bool = False,
) -> tuple[list[dict[str, Any]], set[tuple[int, int | None]]]:
    """Validate a prepared bundle against the lesson currently locked by the caller."""
    payload_size = len(json.dumps([_prepared_page_dict(x) for x in incoming_pages], ensure_ascii=False))
    if payload_size > 18_000_000:
        raise HTTPException(413, "课件包过大，请压缩图片或分批导入")
    occupied = {(int(item['stage']), item.get('page')) for item in existing}
    selected: set[tuple[int, int | None]] = set()
    ready: list[dict[str, Any]] = []
    page_cache: dict[int, list[str]] = {}
    for incoming_value in incoming_pages:
        incoming = _prepared_page_dict(incoming_value)
        stage = int(incoming["stageNo"])
        practice_no = practice_stage(course_type_for(db, implementation, lesson))
        if stage == practice_no and incoming.get("writtenTask"):
            raise HTTPException(400, "随堂练习已有原题，不需要重复生成学生作答题")
        if stage not in page_cache:
            page_cache[stage] = (
                draft_practice_courseware_pages(implementation, db, lesson, u.id)
                if stage == practice_no and allow_pending_practice
                else practice_courseware_pages(implementation, db, lesson, u.id)
                if stage == practice_no
                else stage_pages(lesson, stage, course_type_for(db, implementation, lesson))
            )
        pages = page_cache[stage]
        is_chinese = lesson.subject in {"语文", "英语"} or course_type_for(db, implementation, lesson) in ("reading", "writing")
        raw_page = incoming.get("page")
        page: int | None = None if raw_page is None else int(raw_page)
        expected_text = str(incoming["expectedPageText"])
        if stage == practice_no and not replace_existing and not (is_chinese and incoming["kind"] == "slide" and page is None):
            matched = [index for index, text in enumerate(pages) if _same_page_text(text, expected_text)]
            if len(matched) != 1:
                raise HTTPException(409, "练习题干不存在或存在重复，请先核对习题审核中的题目")
            page = matched[0]
        elif is_chinese and not pages:
            page = None
        key = (stage, page)
        if key in selected:
            raise HTTPException(400, "课件包含重复环节和页码")
        selected.add(key)
        old = next((item for item in existing
                    if int(item["stage"]) == stage and item.get("page") == page), None)
        if old and stage == practice_no and old.get("templateId") is not None:
            raise HTTPException(409, "旧课件关联了学生书面题，禁止自动替换；请先人工核对历史练习")
        if old and not replace_existing and stage == practice_no and not (is_chinese and incoming["kind"] == "slide" and page is None) and old.get("pageText") != expected_text:
            raise HTTPException(409, "练习顺序已变化，此位置存在旧课件；请先人工核对，不能覆盖")
        if key in occupied and not replace_existing:
            raise HTTPException(409, "对应页已有课件，请先人工核对；导入不会覆盖")
        if old and not replace_existing and old.get("approved") is not None and old.get("kind") != incoming["kind"]:
            raise HTTPException(409, "已审核课件不能直接更换模板类型")
        if incoming["kind"] not in cw.TEMPLATES[lesson.subject]:
            raise HTTPException(400, "这门课不能使用此模板")
        if pages and page is not None:
            if page >= len(pages) or not _same_page_text(pages[page], expected_text):
                raise HTTPException(409, "教案页码或内容已变化，请重新匹配后再导入")
        elif lesson.subject not in {"语文", "英语"}:
            raise HTTPException(409, "教案页码或内容已变化，请重新匹配后再导入")
        try:
            params = cw.clean(incoming["kind"], incoming["params"], lesson.reading_plan or "")
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        prompt_text = str(params.get('problem') or '') + '\n' + str(params.get('sourceProblem') or '')
        if re.search(r"【\s*(?:答案|参考答案|解析|解答)\s*】", prompt_text):
            raise HTTPException(400, "初始题干含答案或解析标记，请将答案移入单独答案字段")
        current_text = pages[page] if (pages and page is not None and 0 <= page < len(pages)) else expected_text
        visual = primary_visual(params)
        issue = figure_semantic_issue(visual, current_text)
        missing = missing_visual_reason(current_text, visual)
        if issue or missing:
            params['figureUnverified'] = True
            params['figureNotice'] = "图示待确认：" + (issue or missing)
        ready_item = {
            "stage": stage,
            "page": page,
            "kind": incoming["kind"],
            "status": "draft",
            "params": params,
            "approved": None,
            "writtenTask": bool(incoming.get("writtenTask")),
            "templateId": None,
            "pageText": current_text,
            "updatedAt": datetime.now(implementation.SCHOOL_TZ).strftime("%Y-%m-%d %H:%M"),
        }
        if old:
            replacement = dict(old)
            if keep_previous_draft:
                replacement['previousDraft'] = {
                    key: old.get(key) for key in ('kind', 'params', 'writtenTask', 'pageText')
                }
            else:
                replacement.pop('previousDraft', None)
            replacement.update(ready_item)
            replacement['approved'] = None if revoke_existing_approvals else old.get('approved')
            replacement.pop('reimportReviewRequired', None)
            if revoke_existing_approvals:
                replacement.pop('approvedPageText', None)
            ready_item = replacement
        ready.append(ready_item)
    return ready, selected


def import_prepared_courseware(
    implementation: Any,
    db: Any,
    u: Any,
    lesson: Any,
    incoming_pages: list[Any],
    *,
    dry_run: bool,
    replace_existing: bool,
    expected_revision: str = "",
    allow_pending_practice: bool = False,
    commit: bool = True,
    audit_detail: str = "",
    keep_previous_draft: bool = True,
    revoke_existing_approvals: bool = False,
    prune_unselected: bool = False,
) -> dict[str, Any]:
    """Validate and atomically write prepared pages for one lesson.

    Shared by the standalone preparation screen and the one-file lesson bundle.
    The caller may keep the transaction open so the lesson, questions and
    courseware all succeed or all roll back together.
    """
    table = register_courseware_table(implementation)
    query = select(table).where(table.c.school_id == lesson.school_id, table.c.lesson_id == lesson.id)
    row = db.execute(query.with_for_update() if not dry_run else query).first()
    if row is not None and int(row.teacher_id) != int(u.id):
        raise HTTPException(403, "只能导入自己备课的课件")
    existing = items_of(row)
    revision = hashlib.sha256(
        json.dumps(existing, ensure_ascii=False, sort_keys=True).encode('utf-8')
    ).hexdigest()
    if not dry_run and replace_existing and expected_revision and expected_revision != revision:
        raise HTTPException(409, "已有课件在预检后发生变化，请重新预检")
    ready, selected = _build_prepared_courseware(
        implementation, db, u, lesson, incoming_pages,
        existing=existing,
        replace_existing=replace_existing,
        allow_pending_practice=allow_pending_practice,
        keep_previous_draft=keep_previous_draft,
        revoke_existing_approvals=revoke_existing_approvals,
    )
    if dry_run:
        return {
            "dryRun": True,
            "ready": len(ready),
            "revision": revision,
            "replacing": len(selected & {(int(i['stage']), i.get('page')) for i in existing}),
            "pages": [
                {
                    "stageNo": item['stage'],
                    "page": item['page'],
                    "notice": item['params'].get('figureNotice', ''),
                }
                for item in ready
            ],
        }
    retained = [
        item for item in existing
        if (int(item['stage']), item.get('page')) not in selected
        and (not prune_unselected or item.get('templateId') is not None)
    ]
    if revoke_existing_approvals:
        for item in retained:
            item["status"] = "draft"
            item["approved"] = None
            item["reimportReviewRequired"] = True
            item.pop("approvedPageText", None)
    items = sorted(retained + ready, key=lambda item: (
        int(item["stage"]),
        -1 if item.get("page") is None else int(item["page"]),
    ))
    approved = [[int(item["stage"]), item.get("page")] for item in items if item.get("approved") is not None]
    values = dict(
        teacher_id=u.id,
        kind="multi",
        stage_no=int(items[0]["stage"]) if items else 3,
        status="approved" if approved else "draft",
        params_json=_serialize_courseware_items(items),
        approved_json=json.dumps(approved) if approved else None,
        approved_stage=None,
        template_id=None,
        updated_at=datetime.utcnow(),
    )
    if row is None:
        db.execute(insert(table).values(
            school_id=u.school_id,
            lesson_id=lesson.id,
            live_json="{}",
            **values,
        ))
    else:
        db.execute(update(table).where(table.c.id == row.id).values(**values))
    if audit_detail:
        implementation.audit(db, u, "weekend.courseware.prepared_import", audit_detail)
    if commit:
        db.commit()
    return {
        "dryRun": False,
        "imported": len(ready),
        "revision": revision,
        "replacing": len(selected & {(int(i['stage']), i.get('page')) for i in existing}),
    }


def _extract_steps_from_text(text: str, fallback_title: str, fallback_goal: str) -> tuple[list[str], str]:
    """Extract 2-5 concise teaching steps and a summary answer from stage text."""
    raw_lines = [ln.strip(" \t\r\n•·-*") for ln in re.split(r"[\n。！？]+", str(text or ""))]
    lines = []
    for ln in raw_lines:
        ln = re.sub(r"\s+", " ", ln).strip()
        if len(ln) >= 4 and not re.fullmatch(r"第\s*\d+\s*步", ln):
            lines.append(ln[:110])
    # Deduplicate while preserving order.
    seen: set[str] = set()
    unique: list[str] = []
    for ln in lines:
        if ln not in seen:
            seen.add(ln)
            unique.append(ln)
    if len(unique) < 2:
        unique = [
            f"{fallback_title}：{unique[0] if unique else (fallback_goal or '梳理本环节核心内容')}"[:110],
            (fallback_goal or "结合课文与板书完成本环节互动讲解")[:110],
        ]
    steps = unique[:5]
    answer = (unique[-1] if unique else fallback_goal or "完成本环节学习")[:190]
    return steps, answer


def auto_populate_courseware(
    implementation: Any,
    db: Any,
    u: Any,
    lesson: Any,
    *,
    replace_existing: bool = False,
    approve: bool = False,
    commit: bool = False,
) -> int:
    """Build drafts only; generation is never a teacher review."""
    approve = False
    table = register_courseware_table(implementation)
    course_type = course_type_for(db, implementation, lesson)
    stage_specs = stages_for(course_type)
    row = db.execute(
        select(table).where(table.c.school_id == u.school_id, table.c.lesson_id == lesson.id).with_for_update()
    ).first()
    existing = items_of(row)
    by_key = {(int(item["stage"]), item.get("page")): item for item in existing}
    now_str = datetime.now(implementation.SCHOOL_TZ).strftime("%Y-%m-%d %H:%M")
    lesson_title = str(lesson.title or "").strip()
    core_target = str(lesson.core_target or "").strip()
    teacher_plan = str(lesson.teacher_plan or "").strip()
    reading_plan = str(lesson.reading_plan or "").strip()
    writing_plan = str(getattr(lesson, "writing_plan", "") or "").strip()
    closure = str(lesson.closure_training or "").strip()

    def _stage_fallback_text(stage_no: int) -> str:
        if course_type in ("reading", "writing"):
            # Missing stage material must stay missing, never borrow another stage.
            return ""
        return {
            2: teacher_plan or core_target,
            3: teacher_plan or core_target,
        }.get(stage_no, "")

    generated: list[dict[str, Any]] = []
    for spec in stage_specs:
        stage_no = int(spec["no"])
        stage_name = str(spec["name"])
        stage_goal = str(spec.get("goal") or "")
        pages = stage_pages(lesson, stage_no, course_type)
        targets: list[tuple[int | None, str]] = []
        if pages:
            targets = [(idx, txt) for idx, txt in enumerate(pages)]
        elif course_type in ("reading", "writing") or lesson.subject == "语文":
            fb = _stage_fallback_text(stage_no)
            if fb.strip():
                targets = [(None, fb)]
        for page_idx, page_text in targets:
            key = (stage_no, page_idx)
            if not replace_existing and key in by_key:
                continue
            steps, answer = _extract_steps_from_text(page_text, stage_name, stage_goal)
            title = f"{stage_name} · {lesson_title}" if lesson_title else stage_name
            kind = "steps"
            params = None
            if course_type in ("reading", "writing") or lesson.subject == "语文":
                # Preserve every paragraph; never turn the last sentence into an answer.
                chunks = [p[i:i + 400] for p in str(page_text or "").splitlines()
                          if p.strip() for i in range(0, len(p), 400)]
                slides_payload = [{"heading": stage_name, "body": chunks[i:i + 8]}
                                  for i in range(0, len(chunks), 8)]
                if not slides_payload or len(slides_payload) > 12:
                    raise HTTPException(422, "材料超出单组课件容量，请拆分并核对原文；未保存截断课件。")
                params = cw.clean("slide", {"title": title[:60], "slides": slides_payload,
                    "teacherNotes": "未配对的原文草稿；须核对教师答案、文章边界及素材关系。"}, reading_plan)
                kind = "slide"
            if params is None:
                params = cw.clean(
                    "steps",
                    {"title": title[:40], "steps": steps, "answer": answer},
                    reading_plan,
                )
            item: dict[str, Any] = {
                "stage": stage_no,
                "page": page_idx,
                "kind": kind,
                "params": params,
                "writtenTask": False,
                "status": "approved" if approve else "draft",
                "approved": params if approve else None,
                "approvedPageText": page_text if approve else "",
                "templateId": None,
                "pageText": page_text,
                "updatedAt": now_str,
            }
            by_key[key] = item
            generated.append(item)

    if not generated:
        return 0
    items = sorted(by_key.values(), key=lambda item: (int(item["stage"]), -1 if item.get("page") is None else int(item["page"])))
    approved = [[int(item["stage"]), item.get("page")] for item in items if item.get("approved") is not None]
    values = dict(
        teacher_id=u.id,
        kind="multi",
        stage_no=int(items[0]["stage"]),
        status="approved" if approved else "draft",
        params_json=_serialize_courseware_items(items),
        approved_json=json.dumps(approved) if approved else None,
        approved_stage=None,
        template_id=None,
        updated_at=datetime.utcnow(),
    )
    if row is None:
        db.execute(insert(table).values(school_id=u.school_id, lesson_id=lesson.id, live_json="{}", **values))
    else:
        db.execute(update(table).where(table.c.id == row.id).values(**values))
    if commit:
        db.commit()
    return len(generated)


_MATH_WARMUP_SOURCE_TERMS = ("部分积", "虚线框", "第一次摸", "摸出白球")
_MATH_QUESTION_NUMBER_EXPRESSION = re.compile(
    r"第\s*(\d{1,3}(?:(?:\s*[、，,和及]\s*\d{1,3})|(?:\s*(?:至|到|[-‐‑‒–—~～])\s*\d{1,3}))*)\s*题"
)
_MATH_QUESTION_REFERENCE = re.compile(r"第\s*([^。\n；;第]{0,50}?)\s*题")
_MATH_QUESTION_NUMBER = re.compile(r"第\s*(\d{1,3})\s*题")
_MATH_ARITHMETIC_TERMS = (
    "运算", "计算", "算式", "竖式", "口算", "加法", "减法", "乘法", "除法",
    "四则", "小数", "分数", "部分积", "因数", "倍数",
)
_MATH_PROBABILITY_TERMS = (
    "可能性", "概率", "摸球", "抽球", "抽签", "转盘", "白球", "黑球", "公平",
    "一定能", "一定会", "不可能", "可能发生",
)
_MATH_QUESTION_SEPARATORS = re.compile(r"\s*(至|到|[、，,和及]|[-‐‑‒–—~～])\s*")


def _parse_math_question_numbers(expression: str) -> list[int] | None:
    parts = _MATH_QUESTION_SEPARATORS.split(expression)
    if not parts or len(parts) % 2 == 0 or not parts[0].isdigit():
        return None
    numbers = [int(parts[0])]
    if numbers[0] < 1 or numbers[0] > 200:
        return None
    for index in range(1, len(parts), 2):
        separator, raw_number = parts[index], parts[index + 1]
        if not raw_number.isdigit():
            return None
        number = int(raw_number)
        previous = numbers[-1]
        if number < 1 or number > 200:
            return None
        if separator in ("至", "到", "-", "‐", "‑", "‒", "–", "—", "~", "～"):
            if number <= previous or number - previous > 200:
                return None
            numbers.extend(range(previous + 1, number + 1))
        else:
            numbers.append(number)
    return numbers


def _math_question_categories(page_text: str) -> set[str]:
    text = str(page_text or "")
    categories = set()
    if any(term in text for term in _MATH_ARITHMETIC_TERMS) or re.search(
        r"\d\s*[+＋\-－×xX÷*/]\s*\d", text
    ):
        categories.add("运算")
    if any(term in text for term in _MATH_PROBABILITY_TERMS):
        categories.add("可能性")
    return categories


def math_stage_generation_material(
    lesson: Any,
    stage_no: int,
    practice_no: int,
    courseware_items: list[dict[str, Any]],
) -> tuple[str, list[str]]:
    plan_lines = [line.strip() for line in str(lesson.teacher_plan or "").splitlines() if line.strip()]
    stage_markers = {
        1: ("诊断", "热身"),
        2: ("方法梳理", "知识点"),
        3: ("例题",),
        5: ("分层", "练习复盘", "订正", "讲题"),
        6: ("离堂", "课堂互动", "共性错题", "互动", "订正"),
    }
    selected_plan = [
        line for line in plan_lines
        if any(marker in line for marker in stage_markers.get(stage_no, ()))
    ]
    source_parts = []
    blockers = []
    if selected_plan:
        source_parts.append("本环节教案：" + "\n".join(selected_plan))
    if stage_no in (1, 5, 6):
        relevant_items = []
        approved_items = []
        for item in courseware_items:
            try:
                item_stage = int(item.get("stage") or 0)
            except (TypeError, ValueError):
                continue
            if (
                item_stage == practice_no
                and item.get("status") == "approved"
                and item.get("approved") is not None
            ):
                page_text = str(item.get("pageText") or "").strip()
                if page_text:
                    approved_items.append(page_text)

        if stage_no == 5:
            requested_numbers: set[int] = set()
            invalid_reference = False
            duplicate_reference = False
            for line in selected_plan:
                references = list(_MATH_QUESTION_REFERENCE.finditer(line))
                parsed_references = list(_MATH_QUESTION_NUMBER_EXPRESSION.finditer(line))
                if not references:
                    continue
                if len(references) != len(parsed_references):
                    invalid_reference = True
                    continue
                for match in parsed_references:
                    numbers = _parse_math_question_numbers(match.group(1))
                    if numbers is None:
                        invalid_reference = True
                    else:
                        if requested_numbers.intersection(numbers):
                            duplicate_reference = True
                        requested_numbers.update(numbers)
            if not selected_plan or not requested_numbers or invalid_reference:
                blockers.append(
                    "第5环节教案未明确写出可识别的练习题号，请核对教案后再生成。"
                )
            if duplicate_reference:
                blockers.append("第5环节教案重复指定了练习题号，请核对题号后再生成。")
            number_to_pages: dict[int, list[str]] = {}
            for page_text in approved_items:
                matches = list(_MATH_QUESTION_NUMBER.finditer(page_text))
                if len(matches) == 1:
                    number_to_pages.setdefault(int(matches[0].group(1)), []).append(page_text)
            for number in sorted(requested_numbers):
                matching_pages = number_to_pages.get(number, [])
                if len(matching_pages) != 1:
                    count_text = "没有" if not matching_pages else "有多道"
                    blockers.append(
                        f"第5环节指定的第{number}题{count_text}唯一的已审核原题，请先核对题目审核和题号。"
                    )
                else:
                    relevant_items.extend(matching_pages)
            if relevant_items:
                source_parts.append(
                    "教案指定题号对应的已审核原题（仅题干，不含标准答案）：\n"
                    + "\n".join(relevant_items)
                )
        elif stage_no == 6:
            topic_text = "\n".join(
                [str(lesson.title or ""), str(lesson.core_target or ""), *selected_plan]
            )
            required_categories = set()
            if any(term in topic_text for term in _MATH_ARITHMETIC_TERMS):
                required_categories.add("运算")
            if any(term in topic_text for term in _MATH_PROBABILITY_TERMS):
                required_categories.add("可能性")
            categorized_items = {"运算": [], "可能性": []}
            for page_text in approved_items:
                for category in _math_question_categories(page_text):
                    categorized_items[category].append(page_text)
            for category in sorted(required_categories):
                category_items = categorized_items[category]
                if not category_items:
                    blockers.append(
                        f"第6环节缺少已审核的{category}题，请先核对并审核对应原题。"
                    )
                else:
                    relevant_items.extend(category_items)
            if not required_categories:
                relevant_items.extend(approved_items)
            if relevant_items:
                source_parts.append(
                    "已审核随堂练习原文（按教案要求分类，仅题干）：\n"
                    + "\n".join(dict.fromkeys(relevant_items))
                )
        else:
            relevant_items = [
                page_text for page_text in approved_items
                if any(term in page_text for term in _MATH_WARMUP_SOURCE_TERMS)
            ]
            if relevant_items:
                source_parts.append("本环节可用的已审核原题：\n" + "\n".join(relevant_items))
    if stage_no in (6, 7):
        closure = str(lesson.closure_training or "").strip()
        if closure:
            source_parts.append("离堂／巩固要求：" + closure)
    if stage_no in (2, 7):
        target = str(lesson.core_target or "").strip()
        if target:
            source_parts.append("本节目标：" + target)
    return "\n\n".join(source_parts)[:7000], blockers


def math_stage_warmup_images(
    courseware_items: list[dict[str, Any]],
    practice_no: int,
) -> list[dict[str, str]]:
    images = []
    seen = set()
    for item in courseware_items:
        try:
            item_stage = int(item.get("stage") or 0)
        except (TypeError, ValueError):
            continue
        if (
            item_stage != practice_no
            or item.get("status") != "approved"
            or item.get("approved") is None
        ):
            continue
        page_text = str(item.get("pageText") or "").strip()
        if not page_text or not any(term in page_text for term in _MATH_WARMUP_SOURCE_TERMS):
            continue
        approved = item.get("approved")
        if not isinstance(approved, dict):
            continue
        for key in ("sourceFigure", "figure"):
            figure = approved.get(key)
            data_url = str((figure or {}).get("data_url") or "") if isinstance(figure, dict) else ""
            if (
                isinstance(figure, dict)
                and figure.get("type") == "uploaded_image"
                and data_url.startswith(("data:image/png;base64,", "data:image/jpeg;base64,"))
                and data_url not in seen
            ):
                images.append({
                    "data_url": data_url,
                    "alt": str(figure.get("alt") or page_text[:80])[:80],
                    "caption": page_text[:80],
                    "source_text": page_text,
                })
                seen.add(data_url)
                break
    return images


def math_stage_warmup_source_count(
    courseware_items: list[dict[str, Any]],
    practice_no: int,
) -> int:
    count = 0
    for item in courseware_items:
        try:
            item_stage = int(item.get("stage") or 0)
        except (TypeError, ValueError):
            continue
        page_text = str(item.get("pageText") or "").strip()
        if (
            item_stage == practice_no
            and item.get("status") == "approved"
            and item.get("approved") is not None
            and any(term in page_text for term in _MATH_WARMUP_SOURCE_TERMS)
        ):
            count += 1
    return count


_MEDIA_REF_PREFIX = "@media:"
_MEDIA_DEDUP_MIN_LEN = 512


def _extract_media(value: Any, media: dict[str, str]) -> Any:
    """Replace repeated large data: URLs with compact content-addressed references."""
    if isinstance(value, str):
        if value.startswith("data:") and len(value) >= _MEDIA_DEDUP_MIN_LEN:
            digest = hashlib.sha256(value.encode("ascii", errors="ignore")).hexdigest()[:24]
            if digest not in media:
                media[digest] = value
            return _MEDIA_REF_PREFIX + digest
        return value
    if isinstance(value, list):
        return [_extract_media(item, media) for item in value]
    if isinstance(value, dict):
        return {k: _extract_media(v, media) for k, v in value.items()}
    return value


def _hydrate_media(value: Any, media: dict[str, str]) -> Any:
    """Restore content-addressed @media: references back to shared string objects."""
    if isinstance(value, str):
        if value.startswith(_MEDIA_REF_PREFIX):
            return media.get(value[len(_MEDIA_REF_PREFIX):], value)
        return value
    if isinstance(value, list):
        return [_hydrate_media(item, media) for item in value]
    if isinstance(value, dict):
        return {k: _hydrate_media(v, media) for k, v in value.items()}
    return value


def _serialize_courseware_items(items: list[dict[str, Any]]) -> str:
    """Serialize v2 courseware items with deduplicated base64 media to keep DB rows compact."""
    media: dict[str, str] = {}
    compact_items = _extract_media(items, media)
    envelope: dict[str, Any] = {"version": 2, "items": compact_items}
    if media:
        envelope["media"] = media
    return json.dumps(envelope, ensure_ascii=False, separators=(",", ":"))


def _without_courseware_media(value: Any) -> Any:
    if isinstance(value, dict):
        result = {key: _without_courseware_media(child) for key, child in value.items()
                  if key not in ("audioUrl", "gallery", "dataUrl", "data_url", "media")}
        if value.get("audioUrl"):
            result["hasAudio"] = True
        return result
    if isinstance(value, list):
        return [_without_courseware_media(child) for child in value]
    if isinstance(value, str) and value.startswith(("data:", _MEDIA_REF_PREFIX)):
        return ""
    return value


def _slim_response_item(item: dict[str, Any]) -> dict[str, Any]:
    """Omit duplicate base64 media from previousDraft and identical approved snapshots in API responses."""
    out = dict(item)
    prev = out.get("previousDraft")
    if isinstance(prev, dict):
        out["previousDraft"] = {
            "kind": prev.get("kind"),
            "pageText": prev.get("pageText", ""),
            "writtenTask": bool(prev.get("writtenTask")),
            "hasPrevious": True,
        }
    approved = out.get("approved")
    params = out.get("params")
    if out.get("status") == "approved" and isinstance(approved, dict) and isinstance(params, dict):
        slim_approved = dict(approved)
        if slim_approved.get("stepFigures") and slim_approved.get("stepFigures") == params.get("stepFigures"):
            slim_approved.pop("stepFigures", None)
        if slim_approved.get("slides") and slim_approved.get("slides") == params.get("slides"):
            slim_approved.pop("slides", None)
        out["approved"] = slim_approved
    return out


def _short(text: str, limit: int = 40) -> str:
    line = " ".join(str(text or "").split())
    return line if len(line) <= limit else line[:limit] + "…"


_CW_CACHE_LOCK = threading.Lock()
_CW_ITEMS_CACHE: OrderedDict[tuple[int, int, str, int, int], list[dict[str, Any]]] = OrderedDict()
_CW_CACHE_MAX = 6


def cached_courseware_items(
    db: Any,
    cw_table: Any,
    school_id: int,
    lesson_id: int,
    *,
    approved_only: bool = False,
) -> tuple[Any, list[dict[str, Any]]]:
    """Load parsed courseware items using a tiny bounded LRU cache keyed by row version.

    Avoids transferring and JSON-parsing multi-MB base64 media payloads on every 4-15s
    classroom poll while strictly capping in-process RAM on 512MB instances.
    """
    from sqlalchemy import func

    conds = [cw_table.c.school_id == school_id, cw_table.c.lesson_id == lesson_id]
    if approved_only:
        conds.append(cw_table.c.approved_json.isnot(None))
    meta = db.execute(
        select(
            cw_table.c.id,
            cw_table.c.school_id,
            cw_table.c.lesson_id,
            cw_table.c.stage_no,
            cw_table.c.kind,
            cw_table.c.status,
            cw_table.c.template_id,
            cw_table.c.approved_stage,
            cw_table.c.live_json,
            cw_table.c.updated_at,
            func.length(cw_table.c.params_json).label("params_len"),
            func.length(cw_table.c.approved_json).label("approved_len"),
        ).where(*conds)
    ).first()
    if meta is None:
        return None, []
    key = (
        id(db.get_bind()),
        int(meta.id),
        str(meta.updated_at or ""),
        int(meta.params_len or 0),
        int(meta.approved_len or 0),
    )
    with _CW_CACHE_LOCK:
        hit = _CW_ITEMS_CACHE.get(key)
        if hit is not None:
            _CW_ITEMS_CACHE.move_to_end(key)
            return meta, hit
    full_row = db.execute(select(cw_table).where(cw_table.c.id == meta.id)).first()
    items = items_of(full_row) if full_row is not None else []
    with _CW_CACHE_LOCK:
        _CW_ITEMS_CACHE[key] = items
        _CW_ITEMS_CACHE.move_to_end(key)
        while len(_CW_ITEMS_CACHE) > _CW_CACHE_MAX:
            _CW_ITEMS_CACHE.popitem(last=False)
    return meta, items


def items_of(row: Any, *, hydrate: bool = True) -> list[dict[str, Any]]:
    """Every page item of a lesson's courseware row; a pilot row (single courseware) becomes one or two items."""
    if row is None:
        return []
    data = json.loads(row.params_json or "{}")
    if isinstance(data, dict) and data.get("version") == 2:
        items = list(data.get("items") or [])
        media = data.get("media")
        if hydrate and isinstance(media, dict) and media:
            items = _hydrate_media(items, media)
        return items
    draft = data if isinstance(data, dict) else {}
    approved = json.loads(row.approved_json) if row.approved_json else None
    items = [{"stage": int(row.stage_no), "page": draft.get("page"), "kind": row.kind, "status": row.status, "params": draft,
              "approved": None, "writtenTask": True, "templateId": row.template_id, "pageText": "", "updatedAt": ""}]
    if approved is not None:
        key = (int(row.approved_stage or row.stage_no), approved.get("page"))
        if key == (items[0]["stage"], items[0]["page"]):
            items[0]["approved"] = approved
        else:
            items[0]["templateId"] = None
            items.append({"stage": key[0], "page": key[1], "kind": row.kind, "status": "approved", "params": approved, "approved": approved,
                          "writtenTask": True, "templateId": row.template_id, "pageText": "", "updatedAt": ""})
    return items


def invalidate_courseware_on_reimport(db: Any, table: Table, lesson_id: int) -> int:
    """Keep prepared visuals as drafts but revoke approval after reimport.

    An embedded image can change without changing the extracted problem text.
    The enclosing import transaction owns the commit/rollback.
    """
    row = db.execute(select(table).where(table.c.lesson_id == lesson_id).with_for_update()).first()
    if row is None:
        return 0
    items = items_of(row)
    for item in items:
        item["status"] = "draft"
        item["approved"] = None
        item["reimportReviewRequired"] = True
        item.pop("approvedPageText", None)
    db.execute(update(table).where(table.c.id == row.id).values(
        kind="multi", stage_no=int(items[0]["stage"]) if items else 3,
        status="draft", approved_json=None, approved_stage=None, template_id=None,
        params_json=_serialize_courseware_items(items),
        live_json="{}", updated_at=datetime.utcnow(),
    ))
    return len(items)


def source_page_mismatch(lesson: Any) -> tuple[int, bool]:
    """Independent heading count catches the dangerous 23-to-1 fallback."""
    numbers = {int(n) for n in re.findall(
        r'(?m)^[^\S\n]*第[^\S\n]*(\d{1,2})[^\S\n]*题',
        lesson.reading_plan or "",
    )}
    count = len(numbers) if lesson.subject == "数学" and len(numbers) >= 5 else 0
    return count, bool(count and len(stage_pages(lesson, 3)) < count)


def required_visual_type(page_text: Any) -> str:
    """Known lesson types whose saved courseware must include a matching visual."""
    text = str(page_text or "")
    compact = _normalize_text(text)
    for quote in ("'", '"', "“", "”", "‘", "’", "「", "」", "『", "』"):
        compact = compact.replace(quote, "")

    # The original grade-five exercise has four DIFFERENT pictured cut/move/
    # rotate options. Without those four panels the question cannot be solved.
    if ("平行四边形" in text and
            ("四种转化方法" in text or
             (all(symbol in text for symbol in "①②③④") and "面积公式" in text))):
        return "parallelogram_methods"

    # Deterministic visuals for the three grade-five questions that were rendering
    # without their required diagrams or with an incomplete unit table.
    if ("平行四边形" in text and "三个图形" in text and "底均为" in text
            and "平行线间距" in text):
        return "equal_base_height"
    if ("平行四边形" in text and "底被平均分成" in text
            and "中间涂色" in text and "高不变" in text):
        return "parallelogram_thirds"
    if "正方形边长" in text and "平方千米" in text and "公顷" in text:
        return "table"

    # 钝角三角形画高：高落在底边的延长线上，必须画延长线和垂足，普通的三角形图讲不清。
    if "钝角三角形" in text and any(word in text for word in
                                  ("画高", "作高", "高线", "底边上的高", "延长线")):
        return "obtuse_triangle_height"

    # More specific patterns must be checked before the general calendar cases.
    if "月历" in text and ("框形辨析" in text or "哪一种错误" in text or "哪种错误" in text):
        return "calendar_compare"
    if ("3×3" in text or "3x3" in text or "3＊3" in text) and ("九数和" in text or "中心数" in text):
        return "table"
    if "a＋b²" in compact or "a+b²" in compact or ("小明算成" in text and "平方" in text):
        return "flow"
    if ("计算小程序" in text or "程序输入" in text) and all(token in text for token in ("4", "9", "15", "11", "26", "44")):
        return "flow"
    if "大正方形" in text and "小正方形" in text and "长方形" in text and "周长" in text:
        return "table"
    if "正方形边长" in text and "长方形长" in text and ("周长" in text or "面积" in text):
        return "table"
    if "月历" in text and "十" in text and "框" in text:
        return "calendar_cross"
    if "方桌" in text and ("可坐" in text or "座位" in text):
        return "seating_pattern"
    if "黑白棋子" in text and "三角形" in text:
        return "alternating_triangle"
    if ("地砖" in text or ("白砖" in text and "蓝砖" in text)) and (
            "排列" in text or "白地砖" in text or ("白砖" in text and "蓝砖" in text)):
        return "tile_pattern"
    if ("正方形" in text and "小棒" in text and ("摆" in text or "根" in text)
            and re.search(r"4\s*根", text) and re.search(r"7\s*根", text) and re.search(r"10\s*根", text)):
        return "square_sticks_pattern"
    if "田字形" in compact and "百数表" in compact and ("四数和" in compact or "四数之和" in compact or "四个数" in compact):
        return "hundred_chart_square"
    if "跑道" in text and any(word in text for word in
                            ("追上", "超过", "多跑一圈", "再次相遇", "领先一整圈", "多跑")):
        return "running_track"
    if "三角形数" in compact or re.search(r"1[,，、]3[,，、]6[,，、]10[,，、]15", text):
        return "triangular_numbers"
    return ""


def required_visual_figure(page_text: Any) -> dict[str, Any]:
    """Return stable, data-only visual parameters for known questions."""
    text = str(page_text or "")
    kind = required_visual_type(text)
    if kind == "equal_base_height":
        height = re.search(r"平行线间距(?:离)?(?:为|是)?\s*(\d+(?:\.\d+)?)\s*(?:cm|厘米)", text, re.I)
        base = re.search(r"底(?:均)?\s*(?:为|是)?\s*(\d+(?:\.\d+)?)\s*(?:cm|厘米)", text, re.I)
        return {"type": kind, "base": float(base.group(1)) if base else 3,
                "height": float(height.group(1)) if height else 7}
    if kind == "parallelogram_thirds":
        total = re.search(r"(?:原图面积|面积)\s*(?:为|是)?\s*(\d+(?:\.\d+)?)\s*(?:平方厘米|cm²|cm2)", text, re.I)
        return {"type": kind, "parts": 3, "totalArea": float(total.group(1)) if total else 36}
    if kind == "parallelogram_methods":
        return {"type": "parallelogram_methods"}
    if kind == "obtuse_triangle_height":
        def number_after(pattern: str) -> float | None:
            found = re.search(pattern, text, re.I)
            if not found:
                return None
            try:
                return float(found.group(1))
            except (TypeError, ValueError):
                return None
        base = number_after(r"底(?:边)?\s*(?:为|是|长)?\s*(\d+(?:\.\d+)?)\s*(?:cm|厘米)")
        side = number_after(r"(?:斜边|最长边)\s*(?:为|是|长)?\s*(\d+(?:\.\d+)?)\s*(?:cm|厘米)")
        height = number_after(r"高\s*(?:为|是)?\s*(\d+(?:\.\d+)?)\s*(?:cm|厘米)")
        if side is None:
            # 有的题目只写“底7cm，15cm”，把除底和高以外的第一个长度当斜边。
            for value in re.findall(r"(\d+(?:\.\d+)?)\s*(?:cm|厘米)", text, re.I):
                try:
                    candidate = float(value)
                except ValueError:
                    continue
                if candidate not in (base, height):
                    side = candidate
                    break
        return {"type": kind, "base": float(base if base is not None else 7),
                "side": float(side if side is not None else 15),
                "height": float(height if height is not None else 7.5), "unit": "cm"}
    if kind == "calendar_compare":
        return {"type": "calendar_compare"}
    if kind == "table":
        compact = _normalize_text(text)
        if "正方形边长" in text and "平方千米" in text and "公顷" in text:
            return {"type": "table", "rows": [
                ["正方形边长", "对应面积"],
                ["1厘米", "（　　　）"],
                ["（　　　）", "1平方分米"],
                ["1米", "（　　　）"],
                ["（　　　）米", "1公顷"],
                ["（　　　）米", "1平方千米"],
            ]}
        if ("3×3" in text or "3x3" in text or "3＊3" in text) and ("九数和" in text or "中心数" in text):
            # 九宫格本身是题目条件：九个数一次看全，并按讲解步骤高亮对称数对/中心数。
            total = re.search(r"九数和\s*(?:为|是)?\s*(\d+)(?!\s*[A-Za-z])", text)
            total = int(total.group(1)) if total else None
            return {"type": "table", "reveal": False, "nineGrid": True, "targetSum": total,
                    "center": total // 9 if total and total % 9 == 0 else None,
                    "rows": [["a−11", "a−10", "a−9"], ["a−1", "a", "a+1"], ["a+9", "a+10", "a+11"]]}
        if "大正方形" in text and "小正方形" in text and "长方形" in text:
            return {"type": "table", "rows": [["拼接排", "正方形数", "总宽"], ["上排", "2个大正方形", "2m"], ["下排", "3个小正方形", "3n"], ["同一长方形", "两排等宽", "2m=3n"]]}
        if "正方形边长" in text and "长方形长" in text:
            return {"type": "table", "rows": [["图形", "周长", "面积"], ["正方形a", "4a", "a²"], ["长方形a,b", "2(a+b)", "ab"]]}
    if kind == "flow" and ("a＋b²" in text or "a+b²" in text or "小明算成" in text):
        return {"type": "flow", "boxes": ["原式 a+b²", "代入 a=5、b=3", "先求平方", "再做加法"], "branches": []}
    if kind == "flow" and ("计算小程序" in text or "程序输入" in text):
        return {"type": "flow", "boxes": ["输入 a", "×3", "−1", "输出 b"], "branches": []}
    if kind == "calendar_cross":
        total_match = re.search(r"五数和\s*(?:是|为)\s*(\d+)", text)
        total = int(total_match.group(1)) if total_match else 90
        return {"type": kind, "center": total // 5, "daysInMonth": 31, "firstWeekday": 0, "total": total}
    if kind == "hundred_chart_square":
        return {"type": kind, "topLeftNumber": 45}
    if kind == "running_track":
        speeds = _track_speeds(text)
        distance = re.search(r"(?:跑道)?(?:周长|长)\s*(?:为|是)?\s*([A-Za-z])\s*米", text)
        if len(speeds) >= 2:
            symbol = distance.group(1) if distance else "s"
            return {"type": kind, "fastSpeed": max(speeds[:2]), "slowSpeed": min(speeds[:2]), "distanceSymbol": symbol}
    if kind == "triangular_numbers":
        target = re.search(r"第\s*(\d+)\s*个(?:三角形数)?", text)
        return {"type": kind, "terms": [1, 3, 6, 10, 15], "targetTerm": int(target.group(1)) if target else 10}
    if kind == "square_sticks_pattern":
        targets = [int(x) for x in re.findall(r"m\s*[=＝]\s*(\d+)", text)]
        target_sticks = re.search(r"n\s*[=＝]\s*(\d+)", text)
        return {"type": kind, "sampleCounts": [4, 7, 10], "targetSquares": targets[:2] if len(targets) >= 2 else [8, 60],
                "targetSticks": int(target_sticks.group(1)) if target_sticks else 100}
    if kind == "tile_pattern":
        white, blue = _tile_counts(text)
        if len(white) < 2 or len(blue) < 2:
            # 题目没写清每幅的数量，不能硬套一组数字当成“正确图”，交给上层标记待确认。
            return {}
        term = re.search(r"当\s*n\s*[=＝]\s*(\d+)", text)
        target = re.search(r"(?:用了|用)\s*(\d+)\s*块蓝(?:色)?砖", text)
        return {"type": kind, "whiteCounts": white[:2], "blueCounts": blue[:2],
                "targetTerm": int(term.group(1)) if term else 10,
                "targetBlue": int(target.group(1)) if target else 100}
    if kind == "alternating_triangle":
        symbol = re.search(r"黑(?:棋子)?比白(?:棋子)?多\s*([A-Za-z])", text)
        return {"type": kind, "rows": 6, "differenceSymbol": symbol.group(1) if symbol else "m"}
    if kind == "seating_pattern":
        # 从题目里读“1张…8人、2张…12人、3张…16人”，不再写死一组数字。
        counts = [int(people) for _tables, people in re.findall(
            r"(\d+)\s*张[^。；\n]{0,12}?(\d+)\s*人", text)]
        if len(counts) < 3:
            counts = [8, 12, 16]
        return {"type": kind, "sampleCounts": counts[:3]}
    return {}


_KNOWN_FIGURE_TYPES = frozenset({
    "uploaded_image", "segment", "flow", "shape", "rotation", "clock",
    "equal_base_height", "parallelogram_thirds", "parallelogram_methods",
    "calendar_compare", "table", "seating_pattern", "alternating_triangle",
    "running_track", "triangular_numbers", "hundred_chart_square",
    "square_sticks_pattern", "tile_pattern", "calendar_cross",
    "obtuse_triangle_height",
})

# 这些规律图必须配至少 4 步真实讲解，2 步讲不完规律。
_FOUR_STEP_FIGURE_TYPES = frozenset({
    "calendar_compare", "calendar_cross", "seating_pattern",
    "alternating_triangle", "running_track", "triangular_numbers",
    "tile_pattern", "square_sticks_pattern", "hundred_chart_square",
    "obtuse_triangle_height",
})

_NEED_FIGURE_WORDS = ("如图", "下图", "右图", "原题图", "方格纸", "百数表")

# 这些图完全由题干数据算出（张数、块数、速度、三角形边长），旧课件里存的模型图
# 既不随步骤变化，数值也常被画错；显示时以标准图为准，原图留作对照。
_AUTHORITATIVE_FIGURE_TYPES = frozenset({
    "seating_pattern", "square_sticks_pattern", "hundred_chart_square",
    "tile_pattern", "running_track", "alternating_triangle",
    "obtuse_triangle_height",
})
_REDRAWN_NOTICE = "系统按题干数据重画了这张图，请老师核对后确认。"


def _same_number(left: Any, right: Any) -> bool:
    try:
        return abs(float(left) - float(right)) < 1e-6
    except (TypeError, ValueError):
        return False


def _short_numbers(values: list[Any]) -> str:
    return "、".join(f"{float(value):g}" for value in values)


_TILE_WHITE = re.compile(r"白地砖|白砖|白色的?砖")
_TILE_BLUE = re.compile(r"蓝地砖|蓝砖|蓝色的?砖")
_TILE_STOP = re.compile(r"白地砖|白砖|白色的?砖|蓝地砖|蓝砖|蓝色的?砖|。|；|;|\n")


def _tile_counts(text: str) -> tuple[list[int], list[int]]:
    """读出白砖、蓝砖每幅各多少块；支持“白砖5块、8块”和“5块白砖”两种写法。"""

    def collect(color: re.Pattern[str]) -> list[int]:
        found: list[int] = []
        for match in color.finditer(text):
            # 写法一：数字在颜色词前面——“5块白砖”。
            back = re.search(r"(\d+)\s*块\s*$", text[max(0, match.start() - 6):match.start()])
            if back:
                number = int(back.group(1))
                if number not in found:
                    found.append(number)
                continue
            # 写法二：数字在颜色词后面——“白砖每边依次是5块、8块”，遇到另一种颜色就停。
            segment = _TILE_STOP.split(text[match.end():match.end() + 24])[0]
            for value in re.findall(r"(\d+)\s*块", segment):
                number = int(value)
                if number not in found:
                    found.append(number)
        return found

    return collect(_TILE_WHITE), collect(_TILE_BLUE)


# 追及题常写“每分钟跑180米”“每分行180米”“180米/分”，都要能读到速度。
_TRACK_SPEED_RE = re.compile(
    r"(?:每分钟|每分|分钟)\s*(?:跑|行|骑|走|行驶|走|行驶)?\s*(\d+(?:\.\d+)?)\s*米"
    r"|(\d+(?:\.\d+)?)\s*米\s*/\s*分"
)


def _track_speeds(text: str) -> list[int]:
    speeds: list[int] = []
    for first, second in _TRACK_SPEED_RE.findall(text):
        value = first or second
        try:
            number = int(float(value))
        except (TypeError, ValueError):
            continue
        if number not in speeds:
            speeds.append(number)
    return speeds


def figure_semantic_issue(figure: Any, page_text: Any) -> str:
    """图示和题干数据对不上时返回一句老师能看懂的原因，一致时返回空字符串。"""
    fig = figure if isinstance(figure, dict) else {}
    kind = str(fig.get("type") or "")
    text = str(page_text or "")
    if not kind:
        return ""

    if kind == "seating_pattern":
        if "圆桌" in text:
            return "题干说的是圆桌，方桌人数规律图不能用，请换成圆桌的图或改回方桌题。"
        counts = []
        for value in fig.get("sampleCounts") or []:
            try:
                counts.append(int(value))
            except (TypeError, ValueError):
                return "图示里的座位数不是整数，没法核对。"
        if counts:
            if counts[0] != 8:
                return f"图示第一档是{counts[0]}人，方桌人数规律图应该从8人开始。"
            for before, after in zip(counts, counts[1:]):
                if after - before != 4:
                    return f"图示人数每多1张方桌应增加4人，现在从{before}人变成{after}人，差不是4。"
            parsed = [int(people) for _tables, people in re.findall(
                r"(\d+)\s*张[^。；\n]{0,12}?(\d+)\s*人", text)]
            if len(parsed) >= 2 and counts:
                for want, got in zip(parsed[:3], counts[:3]):
                    if want != got:
                        return f"题干人数是{_short_numbers(parsed[:3])}人，图示人数是{_short_numbers(counts)}人，两边对不上。"
        return ""

    if kind == "tile_pattern":
        white, blue = _tile_counts(text)
        fig_white = [int(x) for x in (fig.get("whiteCounts") or [])]
        fig_blue = [int(x) for x in (fig.get("blueCounts") or [])]
        if len(fig_white) < 2 or len(fig_blue) < 2:
            return "图示没有写清白砖、蓝砖每幅各是多少块，画不出递增排列，请老师核对。"
        if len(white) >= 2:
            for want, got in zip(white[:2], fig_white[:2]):
                if want != got:
                    return f"题干白地砖是{_short_numbers(white[:2])}块，图示是{_short_numbers(fig_white[:2])}块，两边对不上。"
        if len(blue) >= 2:
            for want, got in zip(blue[:2], fig_blue[:2]):
                if want != got:
                    return f"题干蓝地砖是{_short_numbers(blue[:2])}块，图示是{_short_numbers(fig_blue[:2])}块，两边对不上。"
        if re.search(r"只画(?:出)?一排|排成一排|横向排列", text) and fig.get("singleRow") is not True:
            return "题干要求把地砖画成一排，但图示不是一排。"
        return ""

    if kind == "square_sticks_pattern":
        sticks = [int(x) for x in re.findall(r"(\d+)\s*根", text)]
        counts = []
        for value in fig.get("sampleCounts") or []:
            try:
                counts.append(int(value))
            except (TypeError, ValueError):
                return "图示里的小棒数不是整数，没法核对。"
        if len(sticks) >= 3 and counts and counts[:3] != sticks[:3]:
            return f"题干小棒数是{_short_numbers(sticks[:3])}根，图示是{_short_numbers(counts)}根，两边对不上。"
        return ""

    if kind == "hundred_chart_square":
        if "百数表" not in text:
            return "题干没有提到百数表，不能用百数表田字格图。"
        try:
            top = int(fig.get("topLeftNumber"))
        except (TypeError, ValueError):
            return "图示没写田字格左上角是哪个数，没法核对。"
        if not 1 <= top <= 89:
            return f"左上角{top}超出1—89的范围，2×2方格会画到百数表外面。"
        column = top % 10
        if column == 0 or column > 8:
            return f"左上角是{top}，它在第{column or 10}列，2×2方格会跨行，画不出田字格。"
        return ""

    if kind == "running_track":
        speeds = _track_speeds(text)
        try:
            fast, slow = int(fig.get("fastSpeed")), int(fig.get("slowSpeed"))
        except (TypeError, ValueError):
            return "图示没有写清快者、慢者每分钟各跑多少米。"
        if fast <= slow:
            return f"图示快者每分钟{fast}米，不比慢者{slow}米快，算不出追击时间。"
        if len(speeds) >= 2 and {speeds[0], speeds[1]} != {fast, slow}:
            return f"题干速度是每分钟{_short_numbers(speeds[:2])}米，图示是每分钟{fast}米和{slow}米，两边对不上。"
        return ""

    if kind == "obtuse_triangle_height":
        if "钝角三角形" not in text:
            return "题干不是钝角三角形画高题，不能用这张钝角三角形图。"
        expected = required_visual_figure(text)
        if expected.get("type") != kind:
            return "题干数据不足以画出钝角三角形的高，请老师核对。"
        for key, label in (("base", "底"), ("side", "斜边"), ("height", "高")):
            try:
                got = float(fig.get(key))
            except (TypeError, ValueError):
                return f"图示没有写{label}的长度。"
            want = float(expected.get(key))
            if not _same_number(got, want):
                return f"题干{label}是{want:g}厘米，图示是{got:g}厘米，两边对不上。"
        return ""

    return ""


def missing_visual_reason(page_text: Any, figure: Any) -> str:
    """题干明显要看图、但这一页没有可用图示时，返回一句给老师看的提醒。"""
    text = str(page_text or "")
    fig = figure if isinstance(figure, dict) else {}
    kind = str(fig.get("type") or "")
    needs_figure = bool(required_visual_type(text)) or any(word in text for word in _NEED_FIGURE_WORDS)
    if not needs_figure:
        return ""
    if kind in _KNOWN_FIGURE_TYPES:
        return ""
    if kind:
        return "缺少配图：题目需要图示，但现在的图示类型系统不认识，请老师补一张能看懂的图。"
    return "缺少配图：题目要求看图作答，但这一页还没有配图，请老师补上再审核。"


_PLACEHOLDER_STEP_RE = re.compile(r"^第\s*[0-9一二三四五六七八九十]+\s*步[：:、，,]?$")


def _is_placeholder_step(step: Any) -> bool:
    """“第1步”“第1步……”“点下一步显示”这类没有正文的步骤算占位。"""
    text = " ".join(str(step or "").split())
    if not text:
        return True
    if "点下一步显示" in text:
        return True
    core = text.strip("。，,、；;：:.… \t")
    if _PLACEHOLDER_STEP_RE.match(core):
        return True
    return bool(re.fullmatch(r"第\s*\d+\s*步\s*(?:……|…|\.{3,})", text))


def _steps_are_placeholder(steps: Any, figure: Any) -> bool:
    values = [str(step) for step in (steps or []) if str(step).strip()]
    if len(values) < 2:
        return True
    if all(_is_placeholder_step(step) for step in values):
        return True
    kind = str((figure or {}).get("type") or "")
    return kind in _FOUR_STEP_FIGURE_TYPES and len(values) < 4


def _apply_figure_notice(result: dict[str, Any], figure: Any, visual_text: str) -> dict[str, Any]:
    """把图示与题干的核对结果写进参数，供前端显示“图示待确认”。"""
    issue = figure_semantic_issue(figure, visual_text)
    if issue:
        result["figureUnverified"] = True
        result["figureNotice"] = "图示待确认：" + issue
        return result
    reason = missing_visual_reason(visual_text, figure)
    if reason:
        result["figureUnverified"] = True
        result["figureNotice"] = reason
        return result
    result.pop("figureUnverified", None)
    result.pop("figureNotice", None)
    return result


def _courseware_visual_text(item: dict[str, Any], params: dict[str, Any] | None = None, page_text: str = "") -> str:
    """Use both the source page and saved question fields when repairing legacy diagrams."""
    parts = [page_text, item.get("approvedPageText"), item.get("pageText")]
    for source in (params, item.get("params"), item.get("approved")):
        if isinstance(source, dict):
            parts.extend(source.get(key) for key in ("problem", "sourceProblem", "question", "title"))
    return " ".join(str(part or "") for part in parts)


def primary_visual(params: dict[str, Any] | None) -> dict[str, Any]:
    """Return the diagram that actually reaches the screen.

    Progressive bundles can carry the initial diagram only in ``stepFigures``.
    Treat that frame as the primary visual so validation and audit do not reject
    a page merely because the same image was not copied into ``figure`` twice.
    """
    values = params if isinstance(params, dict) else {}
    figure = values.get("figure")
    if isinstance(figure, dict) and figure.get("type"):
        return figure
    frames = values.get("stepFigures")
    if isinstance(frames, list):
        for frame in frames:
            if isinstance(frame, dict) and frame.get("type"):
                return frame
    return {}


def _repair_courseware_visual(params: dict[str, Any], visual_text: str) -> dict[str, Any]:
    """Repair known lesson diagrams at display time while preserving the scanned source separately."""
    result = dict(params or {})
    if primary_visual(result).get("type") == "uploaded_image" and result.get("stepFigures"):
        result.pop("figureUnverified", None)
        result.pop("figureNotice", None)
        return result
    figure = required_visual_figure(visual_text)
    if not figure:
        # 没有可用的标准图示时，仍要告诉老师“这页缺图/图不能用”。
        return _apply_figure_notice(result, result.get("figure"), visual_text)
    # Saved courseware is the authority: never silently replace a teacher's valid
    # diagram or their hand-tuned steps with a deterministic fallback.
    original_figure = result.get("figure") if isinstance(result.get("figure"), dict) else {}
    original_steps = result.get("steps") if isinstance(result.get("steps"), list) else []
    legacy_calendar_answer_table = (
        figure.get("type") == "calendar_compare"
        and original_figure.get("type") == "table"
        and any(
            isinstance(row, list) and any("月历关系" in str(cell) or "竖列差10" in str(cell) for cell in row)
            for row in (original_figure.get("rows") or [])
        )
    )
    # Targeted display-time repair of the already-reviewed example 15.
    # Older saved 3×3 tables can show a dot instead of a+1/a+11 and lack
    # the progressive-grid metadata. Do not touch other examples or DB rows.
    lesson15_grid = (
        figure.get("nineGrid") is True
        and figure.get("targetSum") == 2016
        and figure.get("center") == 224
        and ("第15题" in visual_text or "第 15 题" in visual_text)
        and original_figure.get("type") in ("table", None, "")
    )
    if lesson15_grid:
        rows15 = original_figure.get("rows") or []
        grid15 = (
            isinstance(rows15, list) and len(rows15) == 3
            and all(isinstance(row, list) and len(row) == 3 for row in rows15)
            and str(rows15[1][1]).strip() == "a"
        )
        outdated_six_steps = (
            len(original_steps) == 6
            and ("在3×3方框中定位中心数" in str(original_steps[0])
                 or "第1步：在3×3" in str(original_steps[0]))
        )
        missing_right_cells = grid15 and (
            str(rows15[1][2]).strip() in ("", ".", "·", "?", "？")
            or str(rows15[2][2]).strip() in ("", ".", "·", "?", "？")
        )
        # Fully completed teacher-authored grids and other custom explanations
        # remain unchanged; only the photographed legacy state is repaired.
        if missing_right_cells or (grid15 and outdated_six_steps) or not original_figure.get("type"):
            result["figure"] = figure
            if outdated_six_steps or not original_steps:
                result["steps"] = [
                    "第1步：观察每行10个数的数表，先把3×3方框中间的数设为a。",
                    "第2步：同一行左右相邻数差1，所以左右分别是a−1、a+1。",
                    "第3步：同一列上下相邻数差10，所以上下分别是a−10、a+10。",
                    "第4步：再结合横向差1、纵向差10，补齐四角a−11、a−9、a+9、a+11。",
                    "第5步：把九个数相加，对称的加减抵消，九数和为9a。",
                    "第6步：若九数和为2016，则9a=2016，求得中心数a=224。",
                ]
            return result
    targeted_equal_area_figure = figure.get("type") in ("equal_base_height", "parallelogram_thirds")
    targeted_unit_table = (
        figure.get("type") == "table" and "正方形边长" in visual_text
        and "平方千米" in visual_text and "公顷" in visual_text
    )
    if targeted_equal_area_figure:
        if original_figure.get("type") != figure.get("type"):
            result["figure"] = figure
        return _apply_figure_notice(result, result.get("figure"), visual_text)
    if targeted_unit_table:
        rows = original_figure.get("rows") if original_figure.get("type") == "table" else None
        if rows != figure.get("rows"):
            result["figure"] = figure
        return _apply_figure_notice(result, result.get("figure"), visual_text)
    # 存量课件：题目要的是数据图（方桌/小棒/百数表/砖块/跑道/钝角三角形画高），
    # 存的却是别的图或旧模型图时，旧的图不会随步骤变化、数值也常对不上。
    # 这类页面改成标准图，原图（含老师上传的扫描图）保留成对照，并提示老师核对。
    stale_authoritative = (
        figure.get("type") in _AUTHORITATIVE_FIGURE_TYPES
        and str(original_figure.get("type") or "") != figure.get("type")
    )
    if stale_authoritative:
        result["figure"] = figure
        if original_figure.get("type") == "uploaded_image" and original_figure.get("data_url"):
            if not (result.get("sourceFigure") or {}).get("data_url"):
                result["sourceFigure"] = dict(original_figure)
        result.pop("figureUnverified", None)
        if _steps_are_placeholder(original_steps, figure):
            # 图已经换成标准图，步骤还是占位：继续往下走，由后面的补步骤逻辑处理。
            original_figure = {}
        else:
            _apply_figure_notice(result, figure, visual_text)
            if not result.get("figureUnverified"):
                result["figureNotice"] = _REDRAWN_NOTICE
            return result
    # Even if an old slide lacks a figure, retain its existing explanation.
    # Only replace clearly empty or scaffold text.
    placeholder_steps = _steps_are_placeholder(original_steps, figure)
    keep_original_figure = bool(original_figure.get("type")) and not legacy_calendar_answer_table
    if keep_original_figure and not placeholder_steps:
        # 老师已有图示：只核对，不用标准图覆盖；占位步骤仍要补。
        return _apply_figure_notice(result, original_figure, visual_text)
    if not keep_original_figure and result.get("figure") != figure:
        result["figure"] = figure
    if not placeholder_steps and not (
        legacy_calendar_answer_table and
        any("选项C写成" in str(step) or "因此C错误" in str(step) for step in original_steps)
    ):
        return _apply_figure_notice(result, result.get("figure"), visual_text)
    text = str(visual_text or "")
    compact = _normalize_text(text)
    steps: list[str] | None = None
    if ("3×3" in text or "3x3" in text or "3＊3" in text) and ("九数和" in text or "中心数" in text):
        steps = [
            "先观察九宫格：同一行和同一列相邻数如何变化？试着找出中心格。",
            "设中心数为a，中心周围两两对称：a−11与a+11、a−10与a+10、a−9与a+9、a−1与a+1。",
            "四组对称数各相加都是2a，再加中心a，九数和为9a。",
            (f"九数和为{figure['targetSum']}时，中心数={figure['targetSum']}÷9={figure['center']}。"
             if figure.get("targetSum") is not None and figure.get("center") is not None
             else "如果题目给出九数和，请自己用总和÷9求中心数，并检验是否为整数。"),
        ]
    elif "月历" in text and ("框形辨析" in text or "哪一种错误" in text or "哪种错误" in text):
        steps = [
            "观察月历：同一行相邻两格的日期有什么变化？同一列呢？先说出你的发现。",
            "选择A和B，对照蓝色日期格：题目中的横向、纵向关系能成立吗？说说理由。",
            "重点检查C：从下往上数三格，若最下格是x，另外两格该怎样表示？先自己写。",
            "比较D的中心对称日期，再回看四个选项：你认为哪项有误？说明依据。",
        ]
    elif "正方形边长" in text and "长方形长" in text:
        steps = [
            "观察正方形和长方形：哪些边相等？周长与面积分别要求什么？",
            "长方形长a、宽b，对边相等，所以周长2(a+b)、面积ab。",
            "根据原题给出的边长或字母关系，代入相应的周长、面积公式。",
            "自己检查结果的单位，并说明周长与面积的区别。",
        ]
    elif "a＋b²" in text or "a+b²" in text or "小明算成" in text:
        steps = [
            "观察a+b²：平方究竟作用于哪个数？你准备先算哪一步？",
            "先算乘方：b²=3²=9，不是3×2。",
            "再加a：5+9=14；不能把a+b改成(a+b)²。",
            "所以正确结果是14。",
        ]
    elif "大正方形" in text and "小正方形" in text and "长方形" in text:
        steps = [
            "观察大小正方形拼成的长方形：上下两排的宽度有什么关系？",
            "上排2个大正方形的总宽为2m，下排3个小正方形的总宽为3n；所以2m=3n。",
            "长方形的长是2m，宽是m+n，周长C=2[2m+(m+n)]=6m+2n。",
            "由2m=3n得6m=9n，所以C=9n+2n=11n。",
            "如果题目提供m的数值，再代入2m=3n计算n，并检查拼接宽度相等。",
        ]
    elif figure["type"] == "hundred_chart_square":
        steps = [
            "观察百数表田字格：向右和向下移动一格，数字分别怎么变化？",
            "设田字格左上角为n，则右上是n+1，左下是n+10，右下是n+11。",
            "四数相加：n+(n+1)+(n+10)+(n+11)=4n+22。",
            "若右下角为m，则左上m−11，右上m−10，左下m−1。",
            "四数和：(m−11)+(m−10)+(m−1)+m=4m−22。",
        ]
    elif figure["type"] == "square_sticks_pattern":
        steps = [
            "观察连续正方形：从1个摆到2个、3个，共用边在哪里？小棒数如何变化？",
            "发现：每增加1个正方形，都会和前一个共用一条边，所以只增加3根小棒。",
            "列式：摆m个，先用4根，后面m−1个各增加3根，n=4+3(m−1)=3m+1。",
            "代入：m=8时n=25；m=60时n=181。",
            "反求：n=100时，3m+1=100，所以m=33。",
        ]
    if steps is not None:
        result["steps"] = steps
    elif figure["type"] == "calendar_cross":
        if re.search(r"五数和\s*(?:是|为)\s*\d+", text):
            total, center = int(figure["total"]), int(figure["center"])
            result["steps"] = ["观察月历十字框：左右、上下移动一格，日期怎样变化？",
                               "若中心数为a，四周依次是a−7、a−1、a+1、a+7。",
                               "五数相加：(a−7)+(a−1)+a+(a+1)+(a+7)=5a。",
                               f"五数和为{total}，所以a={total}÷5={center}，最小{center-7}，最大{center+7}。"]
        else:
            result["steps"] = ["先观察十字框：如果用a表示中心数，四周日期如何表示？", "最上面和最下面分别是a−7、a+7，两数相加等于2a。",
                               "最左面和最右面分别是a−1、a+1，两数相加也等于2a。",
                               "所以两组相对数的和相等，都是中心数的2倍。"]
    elif figure["type"] == "tile_pattern":
        white, blue = figure["whiteCounts"], figure["blueCounts"]
        white_step, blue_step = white[1] - white[0], blue[1] - blue[0]
        target_n, target_blue = figure["targetTerm"], figure["targetBlue"]
        white_n = white[0] + (target_n - 1) * white_step
        blue_n = blue[0] + (target_n - 1) * blue_step
        reverse_n = (target_blue - blue[0] + blue_step - 1) // blue_step + 1
        result["steps"] = ["先观察前两幅地砖：白砖与蓝砖的数量分别怎样变化？",
                           f"两种颜色每增加一幅分别增加{white_step}块和{blue_step}块。",
                           f"第n幅白砖为{white[0]}+{white_step}(n−1)，蓝砖为{blue[0]}+{blue_step}(n−1)。",
                           f"第{target_n}幅白砖{white_n}块；蓝砖为{target_blue}块时对应第{reverse_n}幅。"]
    elif figure["type"] == "running_track":
        fast, slow, symbol = figure["fastSpeed"], figure["slowSpeed"], figure["distanceSymbol"]
        result["steps"] = ["观察同向跑步：快者追上一整圈时，两人累计路程相差多少？",
                           f"快者每分钟跑{fast}米，慢者每分钟跑{slow}米。",
                           f"每分钟路程差为{fast}−{slow}={fast-slow}米。",
                           f"追上一整圈所需时间={symbol}÷{fast-slow}分钟。"]
    elif figure["type"] == "triangular_numbers":
        target = figure["targetTerm"]
        result["steps"] = ["观察三角形点阵：每增加一层，新增点数遵循什么规律？",
                           "第n个三角形数是1+2+…+n。",
                           "两份同样的点阵可拼成n行、每行n+1个点的长方形，共n(n+1)个点。",
                           f"原点阵为一半，所以第n个是n(n+1)÷2；第{target}个为{target*(target+1)//2}。"]
    elif figure["type"] == "alternating_triangle":
        result["steps"] = ["观察三角形棋子图：黑白棋子是怎样分层排列的？", "每两层一组，黑层比白层多1颗棋子。", "黑棋子比白棋子多m颗，说明有m组这样的两层。", "总层数为2m层。"]
    elif figure["type"] == "seating_pattern":
        result["steps"] = ["1张方桌外周有8个座位；方桌是正方形，座位沿外周排列。", "每增加1张方桌，与前一张共用一条边，内部共用边不坐人，所以外周座位增加4人。", "m张方桌可坐8+4(m−1)人。", "化简得到4m+4人。"]
    elif figure["type"] == "obtuse_triangle_height":
        base = float(figure["base"])
        side = float(figure["side"])
        height = float(figure["height"])
        area = base * height / 2
        result["steps"] = [
            f"先画一个钝角三角形：底边{base:g}厘米，最长边（斜边）{side:g}厘米。",
            "把底边向钝角的一侧延长，延长线用虚线画出来。",
            "从钝角的顶点向底边的延长线作垂线，垂足落在延长线上。",
            f"标出垂足和直角符号：这条垂线就是底边上的高，高{height:g}厘米。",
            f"求面积用底×高÷2：{base:g}×{height:g}÷2={area:g}平方厘米。",
        ]
    return _apply_figure_notice(result, result.get("figure"), visual_text)


_WRITING_SLIDES_CACHE: "OrderedDict[tuple[int, int], tuple[str, list[dict[str, Any]]]]" = OrderedDict()
_WRITING_SLIDE_VIEWS: "OrderedDict[tuple[int, int], dict[str, Any]]" = OrderedDict()
_WRITING_SLIDES_CACHE_MAX = 32


def _cached_writing_slides(session_id: int, stage: int, frozen_loader: Any) -> tuple[bool, str, list[dict[str, Any]], dict[str, Any] | None]:
    """Serve immutable frozen writing slides from RAM to avoid 3MB DB reads on every 3s poll."""
    key = (int(session_id), int(stage))
    cached = _WRITING_SLIDES_CACHE.get(key)
    if cached is not None:
        _WRITING_SLIDES_CACHE.move_to_end(key)
        title, slides = cached
        return True, title, slides, _WRITING_SLIDE_VIEWS.get(key)
    frozen = frozen_loader()
    if not (frozen and frozen["lesson"].get("writingPackage")):
        return False, "", [], None
    from changying.services.writing_lesson import writing_stage_slides
    wp = frozen["lesson"]["writingPackage"]
    title = str(wp.get("title") or "作文课")
    slides = writing_stage_slides(wp, stage)
    _WRITING_SLIDES_CACHE[key] = (title, slides)
    if len(_WRITING_SLIDES_CACHE) > _WRITING_SLIDES_CACHE_MAX:
        _WRITING_SLIDES_CACHE.popitem(last=False)
    persisted = (frozen["lesson"].get("writingSlideViews") or {}).get(str(stage))
    if key not in _WRITING_SLIDE_VIEWS and isinstance(persisted, dict):
        _WRITING_SLIDE_VIEWS[key] = persisted
        if len(_WRITING_SLIDE_VIEWS) > 64:
            _WRITING_SLIDE_VIEWS.popitem(last=False)
    return True, title, slides, _WRITING_SLIDE_VIEWS.get(key)


def courseware_for_session(implementation: Any, db: Any, row: Any, page_index: int | None) -> tuple[dict[str, Any] | None, str]:
    """The approved courseware of the page on screen, without answers; else a note for the teacher."""
    stage = int(row.current_stage or 0)
    from changying.services.weekend_course_types import frozen_session
    frozen_holder: list[Any] = []
    def _load_frozen():
        if not frozen_holder:
            frozen_holder.append(frozen_session(db, implementation, int(row.id), metadata=getattr(implementation, "Base", None) and implementation.Base.metadata))
        return frozen_holder[0]
    is_writing, w_title, w_slides, w_raw_view = _cached_writing_slides(int(row.id), stage, _load_frozen)
    if is_writing:
        if not w_slides:
            return None, "本环节暂无已确认的作文展示内容。"
        params = {"title": w_title, "slides": w_slides}
        view = cw.clean_view("slide", params, w_raw_view)
        return {"id": 0, "kind": "slide", "kindLabel": cw.KIND_LABEL["slide"], "stageNo": stage,
                "page": None, "params": cw.public_params("slide", params), "view": view}, ""
    t = register_courseware_table(implementation)
    c, all_items = cached_courseware_items(db, t, row.school_id, row.lesson_id, approved_only=True)
    frozen = _load_frozen()
    course_type = frozen["courseType"] if frozen else "legacy"
    practice_no = practice_stage(course_type)
    lesson = db.get(implementation.TeachingLesson, row.lesson_id)
    if course_type in ("math", "legacy") and stage == 3 and source_page_mismatch(lesson)[1]:
        return None, "原文题号与例题页数不符，互动课件已暂停显示，请返回备课页检查。"
    approved = [i for i in all_items if i.get("approved") is not None and int(i["stage"]) == stage]
    if not approved:
        return None, ""
    is_chinese_stage_slide = course_type in ("reading", "writing", "english") and all(
        item.get("page") is None and item.get("kind") == "slide" for item in approved
    )
    if stage == practice_no and not is_chinese_stage_slide:
        # Legacy whole-stage slides and new per-question slides share the release gate.
        from changying.services.weekend_answers import practice_deck
        deck, released, index, total = practice_deck(implementation, db, row)
        if not deck:
            return None, "本环节暂无可展示的练习。"
        if any(item.get('page') is not None for item in approved):
            if not deck[index].get('published'):
                return None, "公布本题答案后才能展示讲解课件。"
        elif released < total:
            # The legacy whole-stage bundle can contain solutions to *every* exercise.
            return None, "旧版整环节课件需公布全部练习答案后才能展示。"
    if stage == practice_no and any(item.get('page') is not None for item in approved):
        from changying.services.weekend_answers import practice_items
        current = deck[index]
        questions = practice_items(implementation, db, row)
        qindex = int(current['question']) - 1
        if qindex < 0 or qindex >= len(questions):
            return None, "练习与课件无法安全对应，请教师核对。"
        stem = str(questions[qindex].get('bindingStem') or '').strip()
        matches = [i for i in approved if str(i.get('approvedPageText', i.get('pageText')) or '').strip() == stem]
        if not stem or sum(str(q.get('bindingStem') or '').strip() == stem for q in questions) != 1 or len(matches) != 1:
            return None, "本题没有唯一匹配的课件，请教师核对。"
        item = matches[0]
        if item.get('approvedAnswerBinding') != questions[qindex].get('answerBinding'):
            return None, "本题参考答案或解析已变化，请教师重新审核对应课件。"
        params = _repair_courseware_visual(item['approved'], _courseware_visual_text(item, item['approved'], item.get('pageText') or ''))
        key = f"{row.id}:{stage}:{item.get('page')}"
        view = cw.clean_view(item['kind'], params, json.loads(c.live_json or '{}').get(key))
        return {"id": c.id, "kind": item['kind'], "kindLabel": cw.KIND_LABEL[item['kind']], "stageNo": stage,
                "page": item.get('page'), "params": cw.public_params(item['kind'], params), "view": view}, ""
    pages = stage_pages(lesson, stage, course_type)
    if pages and not is_chinese_stage_slide:
        # Each courseware belongs to one slide or worked example; other pages keep their own content.
        bound = [i for i in approved if i.get("page") is not None and 0 <= int(i["page"]) < len(pages)]
        # The board always walks page one first (page_index None or 0), so an approved courseware of
        # the page on screen must still be shown; only pages the classroom has not reached yet wait.
        item = bound[0] if page_index is None and len(bound) == 1 else next(
            (i for i in bound if int(i["page"]) == page_index), None)
        if item is None:
            if bound:
                return None, "本环节第 " + "、".join(str(int(i["page"]) + 1) for i in sorted(bound, key=lambda i: i["page"])) + " 页有互动课件。"
            return None, "本环节有互动课件，但没有对应到具体的页（例题）。请到备课页“互动课件”选择对应页并重新审核。"
        approved_text = item.get('approvedPageText', item.get('pageText', ''))
        if approved_text and approved_text != pages[int(item['page'])]:
            return None, '教案页面已变化，原课件暂不显示，请老师核对对应题目后重新审核。'
    else:
        item = approved[0]
    params = item["approved"]
    page_text = ""
    if pages and item.get("page") is not None and 0 <= int(item["page"]) < len(pages):
        page_text = pages[int(item["page"])]
    visual_text = _courseware_visual_text(item, params, page_text)
    params = _repair_courseware_visual(params, visual_text)
    key = f"{row.id}:{stage}:{item.get('page')}"
    view = cw.clean_view(item["kind"], params, json.loads(c.live_json or "{}").get(key))
    return {"id": c.id, "kind": item["kind"], "kindLabel": cw.KIND_LABEL[item["kind"]], "stageNo": stage, "page": item.get("page"),
            "params": cw.public_params(item["kind"], params), "view": view}, ""


def _normalize_text(text: Any) -> str:
    return "".join(str(text or "").split())


_FIGURE_URL = re.compile(r"data:image/(?:jpeg|png);base64,[A-Za-z0-9+/]+={0,2}")


_QUESTION_NO = re.compile(r"第\s*(\d{1,2})\s*题")


def lesson_figures(implementation: Any, db: Any, lesson: Any, written_table: Any = None) -> list[dict[str, Any]]:
    """The pictures imported with this lesson's questions, with their question number when known."""
    TQ = implementation.TeachingQuestion
    rows = db.scalars(select(TQ).where(TQ.lesson_id == lesson.id, TQ.stage != "weekend_removed").order_by(TQ.id)).all()
    out = []
    for q in rows:
        try:
            fig = json.loads(getattr(q, "figure_json", "") or "{}")
        except (TypeError, ValueError):
            continue
        if not isinstance(fig, dict) or fig.get("type") != "uploaded_image":
            continue
        url = str(fig.get("data_url") or "")
        if len(url) > 700000 or not _FIGURE_URL.fullmatch(url):
            continue
        stem = str(q.stem or "")
        number = _QUESTION_NO.search(stem)
        verified_no = fig.get("question_no")
        try:
            verified_no = int(verified_no) if verified_no is not None else None
        except (TypeError, ValueError):
            verified_no = None
        out.append({"number": verified_no or (int(number.group(1)) if number else None), "key": _normalize_text(stem)[:60],
                    "figure": {"type": "uploaded_image", "data_url": url, "alt": "原卷插图"}})
    if written_table is not None:
        # Imported written/fill-in questions keep their source picture in hints_json.figure.
        written_rows = db.execute(select(written_table).where(written_table.c.lesson_id == lesson.id,
            written_table.c.session_id == 0).order_by(written_table.c.id)).all()
        for q in written_rows:
            try:
                meta = json.loads(q.hints_json or "{}")
                fig = meta.get("figure") if isinstance(meta, dict) else None
            except (TypeError, ValueError):
                continue
            if not isinstance(fig, dict) or fig.get("type") != "uploaded_image":
                continue
            url = str(fig.get("data_url") or "")
            if len(url) > 700000 or not _FIGURE_URL.fullmatch(url):
                continue
            stem = str(q.stem or "")
            number = _QUESTION_NO.search(stem)
            verified_no = fig.get("question_no")
            try:
                verified_no = int(verified_no) if verified_no is not None else None
            except (TypeError, ValueError):
                verified_no = None
            out.append({"number": verified_no or (int(number.group(1)) if number else None), "key": _normalize_text(stem)[:60],
                        "figure": {"type": "uploaded_image", "data_url": url, "alt": "原卷插图"}})
    return out


def requires_original_geometry_image(page_text: Any) -> bool:
    """Measurement diagrams require a source scan; reviewed transformation-method diagrams use their own verified four-panel figure."""
    text = str(page_text or "")
    if required_visual_type(text) == "parallelogram_methods":
        return False  # teacher must still verify all four panels and supply a real answer
    # These lesson-11 constructions have complete deterministic diagrams drawn
    # from their printed data; requiring an attached scan incorrectly blocks approval.
    if (re.search(r"第\s*17\s*题", text) and "等面积三角形" in text and "底6格" in text):
        return False
    if (re.search(r"第\s*18\s*题", text) and "直角三角形" in text and
            ("每格0.5" in text or "12.5" in text)):
        return False
    if (re.search(r"第\s*19\s*题", text) and "钝角三角形" in text and "7.5" in text):
        return False
    return (
        any(term in text for term in ("平行四边形", "三角形", "梯形", "多边形"))
        and any(term in text for term in ("图上", "下图", "右图", "下面各个", "画高", "量出", "测量", "涂色", "①②③", "三个图形", "相邻点"))
    )


def attach_original_figure(params: dict[str, Any], figures: list[dict[str, Any]], page_text: Any) -> dict[str, Any]:
    """Recover a source scan on edit/review, without replacing any teacher-authored figure."""
    if (params.get("sourceFigure") or {}).get("type") == "uploaded_image":
        return params
    original = match_figure(figures, page_text)
    if not original:
        return params
    return {**params, "sourceFigure": original}


def match_figure(figures: list[dict[str, Any]], page_text: Any) -> dict[str, Any]:
    """Return an unambiguous original figure or leave the page without a picture."""
    text = _normalize_text(page_text)
    number = _QUESTION_NO.search(text)
    if number:
        wanted = int(number.group(1))
        numbered = [item for item in figures if item.get("number") == wanted]
        if len(numbered) == 1:
            # The original PDF layout established this association. AI may reword the slide.
            return numbered[0]["figure"]
        return {}
    matched = [item for item in figures if len(str(item.get('key') or '')) >= 12 and str(item['key']) in text]
    if len(matched) == 1:
        return matched[0]['figure']
    return {}


def install_weekend_courseware(implementation: Any) -> APIRouter:
    app = implementation.app
    if getattr(app.state, "weekend_courseware_installed", False):
        return app.state.weekend_courseware_router
    from changying.services.lesson_written import template_meta, written_templates
    from changying.web.weekend_views import register_weekend_tables
    from changying.web.weekend_written import register_written_tables

    t = register_courseware_table(implementation)
    register_courseware_template_table(implementation)   # must exist in metadata before the startup create_all
    tables = register_weekend_tables(implementation)
    sessions, slide = tables["sessions"], tables["slide"]
    written = register_written_tables(implementation)["questions"]
    Lesson = implementation.TeachingLesson
    current_user, get_db, need = implementation.current_user, implementation.get_db, implementation.need
    router = APIRouter()

    def my_lesson(db: Any, u: Any, lid: int) -> Any:
        need(u, "teacher")
        lesson = db.get(Lesson, lid)
        if lesson is None or int(lesson.school_id) != int(u.school_id) or lesson.subject not in cw.TEMPLATES:
            raise HTTPException(404, "没有找到这节课")
        return lesson

    def row_for(db: Any, lesson: Any, lock: bool = False) -> Any:
        q = select(t).where(t.c.school_id == lesson.school_id, t.c.lesson_id == lesson.id)
        return db.execute(q.with_for_update() if lock else q).first()

    def find(items: list[dict[str, Any]], stage: int, page: int | None) -> dict[str, Any] | None:
        return next((i for i in items if int(i["stage"]) == stage and i.get("page") == page), None)

    def pages_for(db: Any, lesson: Any, stage_no: int, teacher_id: int) -> list[str]:
        course_type = course_type_for(db, implementation, lesson) or "pending"
        return (practice_courseware_pages(implementation, db, lesson, teacher_id)
                if stage_no == practice_stage(course_type) else stage_pages(lesson, stage_no, course_type))

    def checked_page(db: Any, lesson: Any, stage_no: int, page: int | None, teacher_id: int) -> int | None:
        pages = pages_for(db, lesson, stage_no, teacher_id)
        practice_no = practice_stage(course_type_for(db, implementation, lesson))
        if stage_no == practice_no and page is None:
            existing = items_of(row_for(db, lesson))
            if any(int(item['stage']) == practice_no and item.get('page') is None for item in existing):
                return None
            raise HTTPException(409, '请先审核通过随堂练习并选择对应题目')
        if not pages:
            if stage_no == practice_no:
                raise HTTPException(409, '请先审核通过随堂练习')
            return None
        if page is None and lesson.subject in {"语文", "英语"}:
            return None
        if page is None or not 0 <= page < len(pages):
            raise HTTPException(400, "这个环节有分页，请选择课件对应的页（例题）")
        return page

    def required_visual_type(page_text: Any) -> str:
        return globals()["required_visual_type"](page_text)

    def lesson_grade(db: Any, lesson: Any) -> int:
        """The school's current grade, kept on the template so a listing can be filtered later."""
        Program = getattr(implementation, "TeachingProgram", None)
        if Program is None:
            return 0
        p = db.scalar(select(Program).where(Program.school_id == lesson.school_id)
                      .order_by(Program.active.desc(), Program.id.desc()).limit(1))
        return int(getattr(p, "grade", 0) or 0) if p is not None else 0

    def write(db: Any, u: Any, lesson: Any, items: list[dict[str, Any]],
              reset_pages: list[tuple[int, int | None]] | None = None, commit: bool = True,
              locked_row: Any = None) -> list[dict[str, Any]]:
        c = locked_row if locked_row is not None else row_for(db, lesson, lock=True)
        items = sorted(items, key=lambda i: (int(i["stage"]), -1 if i.get("page") is None else int(i["page"])))
        approved = [[int(i["stage"]), i.get("page")] for i in items if i.get("approved") is not None]
        values = dict(kind="multi", stage_no=int(items[0]["stage"]) if items else 3, status="approved" if approved else "draft",
                      params_json=_serialize_courseware_items(items),
                      approved_json=json.dumps(approved) if approved else None, approved_stage=None, template_id=None,
                      updated_at=datetime.utcnow())
        if c is not None and reset_pages:
            # 重新生成或重新审核同一页时，旧课件上的“第几步”不能套到新内容上。
            targets = {(int(stage), None if page is None else int(page)) for stage, page in reset_pages}
            live = json.loads(c.live_json or "{}")
            for key in list(live):
                parts = str(key).rsplit(":", 2)
                if len(parts) != 3:
                    continue
                try:
                    stamp = (int(parts[1]), int(parts[2]))
                except (TypeError, ValueError):
                    continue
                if stamp in targets:
                    live.pop(key, None)
            values["live_json"] = json.dumps(live, ensure_ascii=False)
        if c is None:
            db.execute(insert(t).values(school_id=u.school_id, lesson_id=lesson.id, teacher_id=u.id, live_json="{}", **values))
        else:
            db.execute(update(t).where(t.c.id == c.id).values(**values))
        if commit:
            db.commit()
        return items

    def task(item: dict[str, Any], params: dict[str, Any]) -> dict[str, str]:
        try:
            return dict(zip(("stem", "reference"), cw.written_question(item["kind"], params, item.get("pageText") or "")))
        except ValueError as e:
            return {"stem": str(e), "reference": ""}

    def payload(db: Any, lesson: Any, teacher_id: int, preloaded_items: list[dict[str, Any]] | None = None,
                *, summary: bool = False, changed: tuple[int, int | None] | None = None,
                single: bool = False) -> dict[str, Any]:
        items = []
        course_type = course_type_for(db, implementation, lesson) or "pending"
        stage_options = stages_for(course_type)
        practice_no = practice_stage(course_type)
        stage_numbers = [changed[0]] if changed else [int(stage["no"]) for stage in stage_options]
        page_cache = {number: pages_for(db, lesson, number, teacher_id) for number in stage_numbers}
        stage4_sources = practice_courseware_sources(implementation, db, lesson, teacher_id) if practice_no in page_cache else []
        source_items = preloaded_items if preloaded_items is not None else items_of(row_for(db, lesson), hydrate=not summary)
        for raw_item in source_items:
            if changed and (int(raw_item["stage"]), raw_item.get("page")) != changed:
                continue
            i = dict(raw_item)
            stage = int(i.get("stage") or 0)
            pages = page_cache.get(stage, [])
            page_index = i.get("page")
            page_text = pages[int(page_index)] if page_index is not None and 0 <= int(page_index) < len(pages) else ""
            visual_text = _courseware_visual_text(i, i.get("params"), page_text)
            for key in ("params", "approved"):
                current = i.get(key)
                if isinstance(current, dict):
                    i[key] = _repair_courseware_visual(current, visual_text)
            needs_sync = bool(i.get("reimportReviewRequired"))
            if page_index is not None:
                needs_sync = needs_sync or not 0 <= int(page_index) < len(pages) or i.get("pageText", "") != page_text
            if stage == practice_no and page_index is not None and i.get('approved') is not None:
                signatures = [signature for stem, signature in stage4_sources if stem == i.get('pageText')]
                needs_sync = needs_sync or len(signatures) != 1 or i.get('approvedAnswerBinding') != signatures[0]
            items.append({**i, "needsSync": needs_sync,
                          "kindLabel": cw.KIND_LABEL.get(i["kind"], i["kind"]),
                          "writtenTaskPreview": task(i, i["params"])})
        if single:
            if not items:
                raise HTTPException(404, "这一页没有课件")
            return {"item": _slim_response_item(items[0])}
        if changed:
            approved = any(entry.get("approved") is not None for entry in source_items)
            state = {"coursewareStatus": ("approved" if approved else "draft") if source_items else "",
                     "coursewareGenerated": bool(source_items), "coursewareApproved": approved,
                     "draftCount": sum(entry.get("status") == "draft" for entry in source_items)}
            if lesson.subject == "语文":
                from changying.services.chinese_lesson_readiness import chinese_lesson_readiness
                readiness = chinese_lesson_readiness(implementation, db, lesson, teacher_id)
                state.update({key: readiness[key] for key in ("stageReadiness", "startReasons", "canStart",
                              "coursewareApproved", "pendingMaterials") if key in readiness})
            if course_type == "math" and changed[0] == 3:
                state["qualityAudit"] = audit_example_pages(page_cache[3], source_items,
                                                           globals()["required_visual_type"], stage=3)
            return {"lessonId": lesson.id, "stageNo": changed[0], "page": changed[1],
                    "items": [_slim_response_item(item) for item in items],
                    "summary": _without_courseware_media(state)}
        quality_audit = (audit_example_pages(stage_pages(lesson, 3, course_type), items,
                                             globals()["required_visual_type"], stage=3)
                         if course_type == "math" else None)
        response_items = [_slim_response_item(item) for item in items]
        source_count, mismatch = source_page_mismatch(lesson)
        readiness = {}
        writing_images = []
        models = {}
        writing_revision = 0
        if lesson.subject == "语文":
            from changying.services.chinese_lesson_readiness import chinese_lesson_readiness
            readiness = chinese_lesson_readiness(implementation, db, lesson, teacher_id)
            if course_type == "writing":
                from changying.services.writing_lesson import writing_package
                writing_row, package = writing_package(implementation, db, lesson.id)
                writing_revision = writing_row.revision if writing_row else 0
                if package:
                    models = {n.get("id"): n.get("text", "") for n in package.get("nodes", []) if n.get("role") == "model" and n.get("status") != "ignored"}
                    writing_images = [dict(id=n.get("id"), targetIds=n.get("targets", []), stage=2 if n.get("role") == "model_image" else 3, dataUrl=n.get("dataUrl"), status=n.get("status"), source=n.get("declaredSource") or n.get("source"), targets=[models[t] for t in n.get("targets", []) if t in models]) for n in package.get("nodes", []) if n.get("role") in ("model_image", "picture") and n.get("kind") == "image" and n.get("dataUrl") and n.get("status") != "ignored"]
        result = {"lessonId": lesson.id, "subject": lesson.subject, "courseType": course_type,
                "stageOptions": stage_options, "practiceStage": practice_no,
                "templates": list(cw.TEMPLATES[lesson.subject]), "kindLabels": cw.KIND_LABEL,
                "sourceQuestionCount": source_count, "sourcePageMismatch": mismatch,
                "qualityAudit": quality_audit,
                "hasSource": bool((lesson.reading_plan or "").strip()), "items": response_items,
                "stageReadiness": readiness.get("stageReadiness", []),
                "startReasons": readiness.get("startReasons", []),
                "canStart": readiness.get("canStart", True),
                "writingImages": writing_images, "writingModels": models, "writingRevision": writing_revision,
                "pages": {str(n): [_short(x, 80) for x in values] for n, values in page_cache.items()}}
        return _without_courseware_media(result) if summary else result

    def upsert(db: Any, u: Any, lesson: Any, stage: int, page: int | None, kind: str, params: dict[str, Any],
               written_task: bool | None, page_text: str) -> list[dict[str, Any]]:
        practice_no = practice_stage(course_type_for(db, implementation, lesson))
        locked = row_for(db, lesson, lock=True)
        items = items_of(locked)
        old = find(items, stage, page)
        if stage == practice_no and written_task:
            raise HTTPException(400, '随堂练习已有原题，不需要重复生成学生作答题')
        if old is not None and stage == practice_no and old.get('templateId') is not None:
            raise HTTPException(409, '旧课件关联了学生书面题，禁止直接覆盖；请先人工核对历史练习')
        if old is not None and stage == practice_no and old.get('pageText') != page_text:
            raise HTTPException(409, '练习顺序或题干已变化，不能覆盖旧位置；请先人工核对')
        if old is None:
            items.append({"stage": stage, "page": page, "kind": kind, "status": "draft", "params": params, "approved": None,
                          "writtenTask": bool(written_task), "templateId": None, "pageText": page_text})
        else:
            # The approved version stays in classrooms until this draft is approved.
            if old.get('approved') is not None and old.get('kind') != kind:
                raise HTTPException(409, '已审核的课件不能直接更换模板类型，请先核对后处理原课件')
            old['previousDraft'] = {k: old.get(k) for k in ('kind', 'params', 'writtenTask', 'pageText')}
            old.update(kind=kind, status="draft", params=params, pageText=page_text or old.get("pageText", ""))
            old.pop("reimportReviewRequired", None)
            if written_task is not None:
                old["writtenTask"] = bool(written_task)
        target = find(items, stage, page)
        target["updatedAt"] = datetime.now(implementation.SCHOOL_TZ).strftime("%Y-%m-%d %H:%M")
        return write(db, u, lesson, items, reset_pages=[(stage, page)], locked_row=locked)

    def current_math_generation_items(
        db: Any,
        u: Any,
        lesson: Any,
        items: list[dict[str, Any]],
        practice_no: int,
    ) -> list[dict[str, Any]]:
        bindings: dict[str, list[str]] = {}
        for stem, signature in practice_courseware_sources(implementation, db, lesson, u.id):
            bindings.setdefault(str(stem or "").strip(), []).append(signature)
        current_items = []
        for item in items:
            try:
                item_stage = int(item.get("stage") or 0)
            except (TypeError, ValueError):
                continue
            if item_stage != practice_no:
                current_items.append(item)
                continue
            page_text = str(item.get("pageText") or "").strip()
            approved_page_text = str(item.get("approvedPageText") or page_text).strip()
            signatures = bindings.get(page_text, [])
            if (
                item.get("status") == "approved"
                and isinstance(item.get("approved"), dict)
                and approved_page_text == page_text
                and len(signatures) == 1
                and item.get("approvedAnswerBinding") == signatures[0]
            ):
                current_items.append(item)
        return current_items

    def next_math_courseware_target(db: Any, u: Any, lesson: Any) -> tuple[dict[str, Any] | None, list[str]]:
        course_type = course_type_for(db, implementation, lesson) or "pending"
        practice_no = practice_stage(course_type)
        items = current_math_generation_items(
            db, u, lesson, items_of(row_for(db, lesson)), practice_no
        )
        blockers = []
        for stage in stages_for(course_type):
            stage_no = int(stage["no"])
            if stage_no == practice_no:
                continue
            pages = pages_for(db, lesson, stage_no, u.id)
            if stage_no == 3 and not pages:
                blockers.append("第3环节缺少例题原文")
                continue
            targets = [(index, text) for index, text in enumerate(pages)] if pages else [(None, "")]
            for page, page_text in targets:
                if find(items, stage_no, page) is not None:
                    continue
                stage_source, stage_blockers = math_stage_generation_material(
                    lesson, stage_no, practice_no, items
                )
                if stage_blockers:
                    blockers.extend(stage_blockers)
                    continue
                if stage_no == 3 and not page_text:
                    continue
                if stage_no == 7 and not str(lesson.closure_training or "").strip():
                    blockers.append("第7环节缺少课后巩固要求")
                    continue
                if not page_text and not stage_source:
                    blockers.append(f"第{stage_no}环节缺少可核对的教案或已审核题目")
                    continue
                if stage_no == 3 and source_page_mismatch(lesson)[1]:
                    blockers.append("第3环节例题题号与分页数量不一致")
                    continue
                return {"stageNo": stage_no, "page": page}, blockers
        return None, blockers

    @router.get("/teacher/weekend/lessons/{lid}/courseware")
    def get_courseware(lid: int, summary: bool = False, u: Any = Depends(current_user), db: Any = Depends(get_db)):
        return payload(db, my_lesson(db, u, lid), u.id, summary=summary)

    @router.get("/teacher/weekend/lessons/{lid}/courseware/item")
    def get_courseware_item(lid: int, stageNo: int = Query(..., ge=1, le=STAGE_COUNT),
                            page: int | None = Query(None, ge=0), u: Any = Depends(current_user), db: Any = Depends(get_db)):
        return payload(db, my_lesson(db, u, lid), u.id, changed=(stageNo, page), single=True)

    @router.get("/teacher/weekend/lessons/{lid}/courseware/writing-image")
    def writing_image(lid: int, imageId: str, u: Any = Depends(current_user), db: Any = Depends(get_db)):
        from changying.services.writing_lesson import writing_package
        lesson = my_lesson(db, u, lid)
        if course_type_for(db, implementation, lesson) == "writing":
            _, package = writing_package(implementation, db, lesson.id)
            for node in (package or {}).get("nodes", []):
                if (str(node.get("id")) == imageId and node.get("kind") == "image"
                        and node.get("role") in ("model_image", "picture") and node.get("status") != "ignored"):
                    return {"dataUrl": node.get("dataUrl")}
        raise HTTPException(404, "找不到这张配图")

    @router.post("/teacher/weekend/lessons/{lid}/courseware/prepared-import")
    def import_prepared(lid: int, b: PreparedPagesBody, u: Any = Depends(current_user), db: Any = Depends(get_db)):
        """Preview or atomically add pre-authored drafts without altering the lesson or its questions."""
        lesson = my_lesson(db, u, lid)
        result = import_prepared_courseware(
            implementation, db, u, lesson, b.pages,
            dry_run=b.dryRun,
            replace_existing=b.replaceExisting,
            expected_revision=b.expectedRevision,
            commit=False,
            audit_detail="" if b.dryRun else f"lesson={lid}:pages={len(b.pages)}",
        )
        if b.dryRun:
            return result
        db.commit()
        return {**result, "courseware": payload(db, lesson, u.id)}

    @router.post("/teacher/weekend/lessons/{lid}/courseware/restore-previous")
    def restore_previous(lid: int, b: PageBody, u: Any = Depends(current_user), db: Any = Depends(get_db)):
        lesson = my_lesson(db, u, lid)
        page = checked_page(db, lesson, b.stageNo, b.page, u.id)
        locked = row_for(db, lesson, lock=True)
        items = items_of(locked)
        item = find(items, b.stageNo, page)
        previous = item.get('previousDraft') if item else None
        if not isinstance(previous, dict):
            raise HTTPException(404, '这页没有可恢复的上一版')
        if item.get('approved') is not None and previous.get('kind') != item.get('kind'):
            raise HTTPException(409, '上一版模板与已审核课件不同，不能自动恢复')
        pages = pages_for(db, lesson, b.stageNo, u.id)
        current_text = pages[page] if (pages and page is not None and 0 <= page < len(pages)) else ''
        if previous.get('pageText') != current_text:
            raise HTTPException(409, '教案分页已变化，不能自动恢复到这一页，请先核对原教案')
        item['previousDraft'] = {k: item.get(k) for k in ('kind', 'params', 'writtenTask', 'pageText')}
        item.update({k: previous.get(k) for k in ('kind', 'params', 'writtenTask', 'pageText')})
        item['status'] = 'draft'
        items = write(db, u, lesson, items, locked_row=locked)
        return payload(db, lesson, u.id, preloaded_items=items)

    @router.post("/teacher/weekend/lessons/{lid}/courseware/generate")
    def generate(lid: int, b: PageBody, u: Any = Depends(current_user), db: Any = Depends(get_db)):
        """Preparation only: for one page, AI picks a reviewed template and fills it; validated, saved as a draft."""
        lesson = my_lesson(db, u, lid)
        course_type = course_type_for(db, implementation, lesson) or "pending"
        stage = next((item for item in stages_for(course_type) if int(item["no"]) == b.stageNo), None)
        practice_no = practice_stage(course_type)
        if b.stageNo == practice_no:
            raise HTTPException(400, '随堂练习只使用预制包或手动填写，不调用外部 AI 生成')
        if course_type == "math" and b.stageNo == 3 and source_page_mismatch(lesson)[1]:
            raise HTTPException(409, "导入原题数量与例题课件页数不符，已暂停生成；请检查教案题号识别。")
        page = checked_page(db, lesson, b.stageNo, b.page, u.id)
        pages = pages_for(db, lesson, b.stageNo, u.id)
        page_text = pages[page] if page is not None else ""
        courseware_items = current_math_generation_items(
            db, u, lesson, items_of(row_for(db, lesson)), practice_no
        )
        stage_source, stage_blockers = (
            math_stage_generation_material(lesson, b.stageNo, practice_no, courseware_items)
            if course_type == "math"
            else ("", [])
        )
        if course_type == "math" and b.stageNo == 3 and not page_text:
            raise HTTPException(409, "本课没有可核对的例题原文，不能生成例题讲解课件。")
        if course_type == "math" and b.stageNo != 3 and not (page_text or stage_source):
            raise HTTPException(409, "本环节没有可核对的教案或已审核原题，不能生成课件草稿。")
        if course_type == "math" and stage_blockers:
            raise HTTPException(409, "；".join(stage_blockers))
        if course_type == "math" and b.stageNo == 7 and not str(lesson.closure_training or "").strip():
            raise HTTPException(409, "本课没有课后巩固要求，不能生成第7环节课件。")
        info = {
            "title": lesson.title,
            "coreTarget": lesson.core_target or "",
            "sourceText": lesson.reading_plan or "",
            "pageText": page_text,
            "stageNo": b.stageNo,
            "stageName": stage.get("name") if stage else "",
            "stageGoal": stage.get("goal") if stage else "",
            "stageSource": stage_source,
        }
        try:
            from changying.services.weekend_presentation import literal_numbered_questions
            literal_page = bool(
                page_text
                and (course_type != "math" or b.stageNo == 3)
                and any(page_text in q for q in literal_numbered_questions(lesson.reading_plan or ''))
            )
            prompt = cw.generation_prompt(lesson.subject, info)
            if lesson.subject == '数学' and b.stageNo == 3:
                prompt += '\n\u8bf7\u4f7f\u7528 steps \u6a21\u677f\u3002\u539f\u5377\u56fe\u7247\u53ea\u4f5c\u5bf9\u7167\uff1b\u5fc5\u987b\u6309\u9898\u610f\u63d0\u4f9b\u53d7\u652f\u6301\u7684\u6570\u636e\u56fe\u793a\uff0c\u4e0d\u80fd\u7528\u539f\u56fe\u4ee3\u66ff\u8bb2\u89e3\u56fe\u3002\u4e0d\u786e\u5b9a\u65f6\u7559\u7a7a。'
            if literal_page:
                prompt += '\n\u672c\u9875\u5fc5\u987b\u9009\u62e9 steps\uff0c\u9898\u76ee\u539f\u6587\u7531\u7cfb\u7edf\u63d0\u4f9b\uff0c\u4e0d\u8981\u53e6\u7f16\u9898\u76ee\uff1b\u6839\u636e\u9898\u610f\u751f\u6210\u53d7\u652f\u6301\u7684\u6570\u636e\u56fe\u793a\uff0c\u4e0d\u80fd\u6539\u53d8\u539f\u9898\u6761\u4ef6。'
            data = implementation._ai_json(implementation._ai_call(db, u, AI_FEATURE, prompt, timeout=60))
            kind = str(data.get("template") or "") if isinstance(data, dict) else ""
            if kind not in cw.TEMPLATES[lesson.subject] or (kind == "reading" and not (lesson.reading_plan or "").strip()):
                raise ValueError("没有选择可用的模板")
            required_figure = required_visual_type(page_text)
            if required_figure and isinstance(data, dict) and (data.get("figure") or {}).get("type") != required_figure:
                # Known classroom visuals are generated from the question's literal givens, also repairing older model outputs.
                data["figure"] = required_visual_figure(page_text)
            if lesson.subject == '数学' and (
                (b.stageNo == 3 and kind != 'steps')
                or (b.stageNo != 3 and kind != 'slide')
            ):
                raise ValueError('自动生成未能保留可核对的题图，请重试或手动填写')
            if literal_page:
                if kind != 'steps':
                    raise ValueError('该页需要保留原题，请重试或手动填写')
                data['sourceProblem'] = page_text
                data['problem'] = page_text
            figures = lesson_figures(implementation, db, lesson, written)
            original = match_figure(figures, page_text)
            notice = ""
            try:
                params = cw.clean(kind, data, lesson.reading_plan or "")
            except ValueError as e:
                if kind != "steps" or not data.get("figure"):
                    raise
                # The worked example is usable; only its figure is not: keep the page, say so, let the teacher draw it.
                params = cw.clean(kind, {**data, "figure": {}}, lesson.reading_plan or "")
                notice = f"AI 画的图示没有通过校验（{e}），已去掉，可在预览里手动补上"
            if lesson.subject == "数学" and b.stageNo == 1 and kind == "slide":
                source_images = math_stage_warmup_images(courseware_items, practice_no)
                attached_images = set()
                for slide_data in params.get("slides") or []:
                    slide_text = " ".join(
                        [str(slide_data.get("heading") or "")]
                        + [str(line) for line in slide_data.get("body") or []]
                    )
                    gallery = list(slide_data.get("gallery") or [])
                    for source_image in source_images:
                        source_text = source_image["source_text"]
                        keywords = (
                            ("部分积", "虚线框", "竖式")
                            if any(term in source_text for term in ("部分积", "虚线框"))
                            else ("摸球", "白球", "盒")
                        )
                        if (
                            source_image["data_url"] not in attached_images
                            and any(term in slide_text for term in keywords)
                        ):
                            gallery.append({
                                "data_url": source_image["data_url"],
                                "alt": source_image["alt"],
                                "caption": source_image["caption"],
                            })
                            attached_images.add(source_image["data_url"])
                    slide_data["gallery"] = gallery[:3]
                if len(attached_images) < math_stage_warmup_source_count(courseware_items, practice_no):
                    notice = "热身页原题图未全部匹配到草稿，请在审核前核对并补齐图示。"
            if original and kind == "steps":
                # The scan is always a comparison image, never a substitute for a teaching diagram.
                if params.get("figure") and params["figure"].get("type") != "uploaded_image":
                    params["sourceFigure"] = original
                    notice = "已生成课件图示；原题图片保留为对照，可在预览中展开"
                else:
                    params["figure"] = {}
                    params["sourceFigure"] = original
                    if notice:
                        notice += "；原题图片保留为对照，可在预览中展开"
                    else:
                        notice = "只匹配到原题图片，尚无课件演示图；请在预览/修改中补充图示"
            elif kind == "steps" and requires_original_geometry_image(page_text) and not original:
                notice = "本题需要原题图进行测量核对，但没有找到可唯一匹配的原图；已保留草稿，禁止直接审核"
            elif kind == "steps" and not params.get("figure") and not notice:
                notice = "未生成可视化图示；课件保留为草稿，请在预览/修改中补图后再审核"
        except ValueError as e:
            raise HTTPException(502, f"第 {(page or 0) + 1} 页：AI 生成的课件未通过校验（{e}），已有课件未改动，可重试或手动填写")
        except HTTPException as e:
            raise HTTPException(502, f"第 {(page or 0) + 1} 页：生成失败（{e.detail}），已有课件未改动，可重试或手动填写")
        # 保存前再核对一次图示与题干，避免把对不上的图当成正确图展示。
        generated_figure = params.get("figure") or {}
        generate_missing = missing_visual_reason(page_text, generated_figure)
        generate_issue = figure_semantic_issue(generated_figure, _courseware_visual_text({"pageText": page_text}, params, page_text))
        if generate_missing:
            params["figureUnverified"] = True
            params["figureNotice"] = generate_missing
            notice = notice or generate_missing
        elif generate_issue:
            params["figureUnverified"] = True
            params["figureNotice"] = "图示待确认：" + generate_issue
            notice = notice or params["figureNotice"]
        upsert(db, u, lesson, b.stageNo, page, kind, params, None, page_text)
        implementation.audit(db, u, "weekend.courseware.generate", f"lesson={lid}:stage={b.stageNo}:page={page}:kind={kind}")
        db.commit()
        return {**payload(db, lesson, u.id), "notice": notice}

    @router.post("/teacher/weekend/lessons/{lid}/courseware/generate-all")
    def generate_all(lid: int, u: Any = Depends(current_user), db: Any = Depends(get_db)):
        lesson = my_lesson(db, u, lid)
        if course_type_for(db, implementation, lesson) == "math":
            target, blockers = next_math_courseware_target(db, u, lesson)
            if target is None:
                implementation.audit(db, u, "weekend.courseware.generate_all", f"lesson={lid}:count=0")
                db.commit()
                notice = (
                    "缺少可生成内容：" + "；".join(dict.fromkeys(blockers))
                    if blockers
                    else "所有有来源的数学环节都已有课件；随堂练习沿用已审核题目。"
                )
                return {**payload(db, lesson, u.id), "generated": 0, "remaining": False, "notice": notice}
            result = generate(
                lid,
                PageBody(stageNo=target["stageNo"], page=target["page"]),
                u,
                db,
            )
            next_target, next_blockers = next_math_courseware_target(db, u, lesson)
            implementation.audit(db, u, "weekend.courseware.generate_all", f"lesson={lid}:count=1")
            db.commit()
            notice = f"已生成第{target['stageNo']}环节课件草稿，尚未审核。"
            if next_target:
                notice += "正在继续补充下一个有来源的环节。"
            elif next_blockers:
                notice += "仍有内容无法生成：" + "；".join(dict.fromkeys(next_blockers))
            else:
                notice += "所有有来源的环节已补齐；随堂练习沿用已审核题目。"
            return {**result, "generated": 1, "remaining": bool(next_target), "notice": notice}
        count = auto_populate_courseware(implementation, db, u, lesson, replace_existing=False, approve=False, commit=False)
        implementation.audit(db, u, "weekend.courseware.generate_all", f"lesson={lid}:count={count}")
        db.commit()
        return {**payload(db, lesson, u.id), "generated": count, "remaining": False, "notice": f"已补充 {count} 项课件草稿，未覆盖已有课件。请逐页核对和审核；缺少素材的环节仍需配置。"}

    @router.put("/teacher/weekend/lessons/{lid}/courseware")
    def save(lid: int, b: SaveBody, u: Any = Depends(current_user), db: Any = Depends(get_db)):
        lesson = my_lesson(db, u, lid)
        if b.stageNo == practice_stage(course_type_for(db, implementation, lesson)) and b.writtenTask:
            raise HTTPException(400, '随堂练习已有原题，不需要重复生成学生作答题')
        if b.kind not in cw.TEMPLATES[lesson.subject]:
            raise HTTPException(400, "这门课不能使用这种课件模板")
        try:
            params = cw.clean(b.kind, b.params, lesson.reading_plan or "")
        except ValueError as e:
            raise HTTPException(400, str(e))
        page = checked_page(db, lesson, b.stageNo, b.page, u.id)
        pages = pages_for(db, lesson, b.stageNo, u.id)
        page_text = pages[page] if page is not None else ""
        fallback_figure = required_visual_figure(page_text)
        saved_visual = primary_visual(params)
        if (not params.get("stepFigures")) and fallback_figure and not saved_visual.get("type"):
            params = cw.clean(b.kind, {**params, "figure": fallback_figure}, lesson.reading_plan or "")
        elif (not params.get("stepFigures")) and fallback_figure and saved_visual.get("type") != fallback_figure.get("type"):
            # These question types have fixed, source-derived diagrams; repair stale legacy figure kinds.
            if fallback_figure.get("type") in ("equal_base_height", "parallelogram_thirds", "table"):
                params = cw.clean(b.kind, {**params, "figure": fallback_figure}, lesson.reading_plan or "")
        if b.kind == "steps":
            params = attach_original_figure(params, lesson_figures(implementation, db, lesson, written), page_text)
        items = upsert(db, u, lesson, b.stageNo, page, b.kind, params, b.writtenTask, page_text)
        return payload(db, lesson, u.id, preloaded_items=items, changed=(b.stageNo, page))

    def drop_template(db: Any, u: Any, lesson: Any, template_id: int | None) -> None:
        # Only the lesson's preparation template (session_id 0); classroom snapshots are never touched.
        if template_id:
            db.execute(delete(written).where(written.c.id == template_id, written.c.session_id == 0,
                                             written.c.lesson_id == lesson.id, written.c.school_id == u.school_id))

    def _approve_single_item(
        db: Any,
        u: Any,
        lesson: Any,
        item: dict[str, Any],
        stage_no: int,
        page: int | None,
        *,
        course_type: str,
        practice_no: int,
        pages: list[str],
        stage3_mismatch: bool,
        figures: list[dict[str, Any]],
        practice_sources: list[tuple[str, str]] | None = None,
    ) -> int | None:
        if course_type == "math" and stage_no == 3 and stage3_mismatch:
            raise HTTPException(409, "原文题号与例题页数不符，已禁止审核或展示错误页。")
        if item.get("reimportReviewRequired"):
            raise HTTPException(409, "教案已重新导入，图片可能变化；请重新生成或保存课件草稿，再逐页审核。")
        current_text = pages[page] if (pages and page is not None and 0 <= page < len(pages)) else ""
        if page is not None and item.get("pageText", "") != current_text:
            raise HTTPException(409, "教案原题已变化，旧课件不可直接审核；请重新生成或保存与本页一致的讲解。")
        answer_binding = None
        if stage_no == practice_no:
            if item.get('templateId') is not None:
                raise HTTPException(409, '旧课件关联了学生书面题，禁止自动改写或删除；请先人工核对')
            if item.get('writtenTask'):
                if page is not None or item.get('templateId') is not None:
                    raise HTTPException(409, '旧课件关联了学生作答题，请先核对，不能重复生成或自动删除')
                item['writtenTask'] = False
            if page is not None:
                sources = practice_sources if practice_sources is not None else practice_courseware_sources(implementation, db, lesson, u.id)
                signatures = [signature for stem, signature in sources if stem == current_text]
                if len(signatures) != 1:
                    raise HTTPException(409, '练习题干已变化或不唯一，请教师核对后再审核')
                answer_binding = signatures[0]
        try:
            params = cw.clean(item["kind"], item["params"], lesson.reading_plan or "")
        except ValueError as e:
            raise HTTPException(400, str(e))
        if item["kind"] == "steps":
            params = attach_original_figure(params, figures, item.get("pageText") or "")
        required_figure = required_visual_type(item.get("pageText") or "")
        saved_figure = primary_visual(params)
        if (not params.get("stepFigures")) and required_figure in ("equal_base_height", "parallelogram_thirds", "table") and saved_figure.get("type") != required_figure:
            fallback_figure = required_visual_figure(item.get("pageText") or "")
            if fallback_figure:
                params = cw.clean(item["kind"], {**params, "figure": fallback_figure}, lesson.reading_plan or "")
                saved_figure = primary_visual(params)
        if required_figure == "calendar_compare" and saved_figure.get("type") == "table":
            if any(
                isinstance(row, list) and any(str(cell).strip() in ("正确", "错误") for cell in row)
                for row in saved_figure.get("rows", [])
            ):
                raise HTTPException(400, "月历判断表直接显示了正确/错误，请先改为不泄露答案的图示")
        visual_text = _courseware_visual_text(item, params, item.get("pageText") or "")
        missing_reason = missing_visual_reason(item.get("pageText") or "", saved_figure)
        if missing_reason:
            raise HTTPException(400, missing_reason)
        visual_issue = figure_semantic_issue(saved_figure, visual_text)
        if visual_issue:
            raise HTTPException(400, "图示与题目数据不一致，不能通过审核：" + visual_issue)
        if required_figure and not saved_figure.get("type"):
            raise HTTPException(400, "请先补充本题的教学图示，再审核")
        if required_figure == "parallelogram_methods" and re.search(
                r"待教师确认|原题未提供|图示缺失|看不到图|无法判断", str(params.get("answer") or "")):
            raise HTTPException(400, "原题四种转化图已补齐，请先对照①②③④核实并填写答案，再审核通过")
        template_id = item.get("templateId")
        if item.get("writtenTask"):
            try:
                stem, reference = cw.written_question(item["kind"], params, item.get("pageText") or "")
            except ValueError as e:
                raise HTTPException(400, str(e))
            meta = {"approved": True, "type": "short_answer", "hints": [], "courseware": f"{stage_no}:{page}"}
            template = next((q for q in written_templates(db, written, u.school_id, u.id, lesson.id) if q.id == template_id), None)
            if template is not None and template_meta(template).get("courseware"):
                db.execute(update(written).where(written.c.id == template.id).values(stem=stem, reference=reference,
                                                                                      hints_json=json.dumps(meta, ensure_ascii=False)))
            else:
                template_id = db.execute(insert(written).values(school_id=u.school_id, teacher_id=u.id, lesson_id=lesson.id, session_id=0, stem=stem,
                                                                reference=reference, hints_json=json.dumps(meta, ensure_ascii=False))).inserted_primary_key[0]
        else:
            drop_template(db, u, lesson, template_id)
            template_id = None
        item.update(status="approved", params=params, approved=params, approvedPageText=current_text, templateId=template_id)
        if stage_no == practice_no:
            item['approvedAnswerBinding'] = answer_binding
        item.pop("reimportReviewRequired", None)
        return template_id

    @router.post("/teacher/weekend/lessons/{lid}/courseware/approve")
    def approve(lid: int, b: PageBody, u: Any = Depends(current_user), db: Any = Depends(get_db)):
        """Teacher review done for one page: classrooms show it on that page; optional written task for pupils."""
        lesson = my_lesson(db, u, lid)
        course_type = course_type_for(db, implementation, lesson) or "pending"
        practice_no = practice_stage(course_type)
        stage3_mismatch = source_page_mismatch(lesson)[1]
        if course_type == "math" and b.stageNo == 3 and stage3_mismatch:
            raise HTTPException(409, "原文题号与例题页数不符，已禁止审核或展示错误页。")
        page = checked_page(db, lesson, b.stageNo, b.page, u.id)
        locked = row_for(db, lesson, lock=True)
        items = items_of(locked)
        item = find(items, b.stageNo, page)
        if item is None:
            raise HTTPException(404, "这一页还没有课件，请先生成或填写")
        pages = pages_for(db, lesson, b.stageNo, u.id)
        figures = lesson_figures(implementation, db, lesson, written) if item["kind"] == "steps" else []
        template_id = _approve_single_item(
            db, u, lesson, item, b.stageNo, page,
            course_type=course_type,
            practice_no=practice_no,
            pages=pages,
            stage3_mismatch=stage3_mismatch,
            figures=figures,
        )
        items = write(db, u, lesson, items, reset_pages=[(b.stageNo, page)], commit=False, locked_row=locked)
        implementation.audit(db, u, "weekend.courseware.approve", f"lesson={lid}:stage={b.stageNo}:page={page}:template={template_id}")
        db.commit()
        return payload(db, lesson, u.id, preloaded_items=items, changed=(b.stageNo, page))

    @router.post("/teacher/weekend/lessons/{lid}/courseware/approve-all")
    def approve_all(lid: int, b: ApproveAllBody, u: Any = Depends(current_user), db: Any = Depends(get_db)):
        """Approve all draft courseware pages (or one stage's drafts) in a single DB transaction."""
        lesson = my_lesson(db, u, lid)
        course_type = course_type_for(db, implementation, lesson) or "pending"
        practice_no = practice_stage(course_type)
        stage3_mismatch = source_page_mismatch(lesson)[1]
        locked = row_for(db, lesson, lock=True)
        items = items_of(locked)
        targets = [
            it for it in items
            if it.get("status") == "draft"
            and (b.stageNo is None or int(it.get("stage") or 0) == int(b.stageNo))
        ]
        if not targets:
            return {**payload(db, lesson, u.id, preloaded_items=items), "approvedCount": 0, "totalDrafts": 0, "failed": []}
        pages_cache: dict[int, list[str]] = {}
        practice_sources = practice_courseware_sources(implementation, db, lesson, u.id) if any(int(it.get("stage") or 0) == practice_no for it in targets) else None
        figures = lesson_figures(implementation, db, lesson, written) if any(it.get("kind") == "steps" for it in targets) else []
        approved_pages: list[tuple[int, int | None]] = []
        failed: list[str] = []
        for item in targets:
            st = int(item.get("stage") or 0)
            pg = item.get("page")
            if st not in pages_cache:
                pages_cache[st] = pages_for(db, lesson, st, u.id)
            try:
                checked = checked_page(db, lesson, st, pg, u.id)
                _approve_single_item(
                    db, u, lesson, item, st, checked,
                    course_type=course_type,
                    practice_no=practice_no,
                    pages=pages_cache[st],
                    stage3_mismatch=stage3_mismatch,
                    figures=figures,
                    practice_sources=practice_sources,
                )
                approved_pages.append((st, checked))
            except HTTPException as exc:
                label = f"第{st}环节" + (f"第{int(pg) + 1}页" if pg is not None else "")
                failed.append(f"{label}：{exc.detail}")
        if approved_pages:
            items = write(db, u, lesson, items, reset_pages=approved_pages, commit=False, locked_row=locked)
            implementation.audit(db, u, "weekend.courseware.approve_all", f"lesson={lid}:stage={b.stageNo}:count={len(approved_pages)}")
            db.commit()
        return {
            **payload(db, lesson, u.id, preloaded_items=items),
            "approvedCount": len(approved_pages),
            "totalDrafts": len(targets),
            "failed": failed,
        }

    @router.post("/teacher/weekend/lessons/{lid}/courseware/remove")
    def remove(lid: int, b: PageBody, u: Any = Depends(current_user), db: Any = Depends(get_db)):
        lesson = my_lesson(db, u, lid)
        locked = row_for(db, lesson, lock=True)
        items = items_of(locked)
        item = find(items, b.stageNo, b.page)
        if item is None:
            raise HTTPException(404, "这一页没有课件")
        if b.stageNo == practice_stage(course_type_for(db, implementation, lesson)) and item.get("templateId") is not None:
            raise HTTPException(409, "旧课件关联了学生书面题，不能直接删除课件；请先人工核对历史练习")
        drop_template(db, u, lesson, item.get("templateId"))
        items.remove(item)
        items = write(db, u, lesson, items, locked_row=locked)
        return payload(db, lesson, u.id, preloaded_items=items, changed=(b.stageNo, b.page))

    @router.get("/teacher/weekend/courseware/templates")
    def list_templates(subject: str = "", u: Any = Depends(current_user), db: Any = Depends(get_db)):
        """This school's saved courseware templates, newest first."""
        need(u, "teacher")
        qt = register_courseware_template_table(implementation)
        q = select(qt).where(qt.c.school_id == u.school_id)
        if subject in cw.TEMPLATES:
            q = q.where(qt.c.subject == subject)
        rows = db.execute(q.order_by(qt.c.id.desc()).limit(200)).all()
        return {"items": [{"id": r.id, "name": r.name, "kind": r.kind, "kindLabel": cw.KIND_LABEL.get(r.kind, r.kind),
                           "grade": r.grade, "subject": r.subject, "stageNo": r.stage_no, "page": r.page,
                           "writtenTask": bool(r.written_task)} for r in rows]}

    @router.post("/teacher/weekend/lessons/{lid}/courseware/save-as-template")
    def save_as_template(lid: int, b: TemplateBody, u: Any = Depends(current_user), db: Any = Depends(get_db)):
        """Save one page's current courseware as a template this school can reuse in other lessons."""
        lesson = my_lesson(db, u, lid)
        page = checked_page(db, lesson, b.stageNo, b.page, u.id)
        item = find(items_of(row_for(db, lesson)), b.stageNo, page)
        if item is None:
            raise HTTPException(404, "这一页还没有课件，请先生成或填写")
        try:
            params = cw.clean(item["kind"], item["params"], lesson.reading_plan or "")
        except ValueError as e:
            raise HTTPException(400, f"这一页的课件参数还不完整，不能存为模板（{e}）")
        name = (b.name or "").strip()[:80] or f"{lesson.subject}第{lesson.lesson_no}课 第{b.stageNo}环节"
        qt = register_courseware_template_table(implementation)
        tid = db.execute(insert(qt).values(school_id=u.school_id, grade=lesson_grade(db, lesson), subject=lesson.subject,
                                           name=name, kind=item["kind"], stage_no=b.stageNo, page=page,
                                           params_json=json.dumps(params, ensure_ascii=False),
                                            written_task=bool(item.get("writtenTask")) if b.stageNo != practice_stage(course_type_for(db, implementation, lesson)) else False, source_lesson_id=lesson.id,
                                           created_by=u.id, created_at=datetime.utcnow())).inserted_primary_key[0]
        implementation.audit(db, u, "weekend.courseware.save_template", f"lesson={lid}:stage={b.stageNo}:page={page}:template={tid}")
        db.commit()
        return {"templateId": tid, "name": name, "kind": item["kind"]}

    @router.post("/teacher/weekend/lessons/{lid}/courseware/from-template")
    def from_template(lid: int, b: ApplyTemplateBody, u: Any = Depends(current_user), db: Any = Depends(get_db)):
        """Copy a saved template onto one page of this lesson; re-validated and stored as a draft."""
        lesson = my_lesson(db, u, lid)
        page = checked_page(db, lesson, b.stageNo, b.page, u.id)
        qt = register_courseware_template_table(implementation)
        row = db.execute(select(qt).where(qt.c.id == b.templateId, qt.c.school_id == u.school_id)).first()
        if row is None:
            raise HTTPException(404, "没有找到这个模板")
        if row.subject != lesson.subject:
            raise HTTPException(400, "这个模板属于另一门学科，不能用在当前课程")
        try:
            params = cw.clean(row.kind, json.loads(row.params_json or "{}"), lesson.reading_plan or "")
        except ValueError as e:
            raise HTTPException(400, f"这个模板套用到本节课不合适（{e}），可以改用生成或手动填写")
        pages = pages_for(db, lesson, b.stageNo, u.id)
        page_text = pages[page] if page is not None else ""
        upsert(db, u, lesson, b.stageNo, page, row.kind, params,
               False if b.stageNo == practice_stage(course_type_for(db, implementation, lesson)) else bool(row.written_task), page_text)
        implementation.audit(db, u, "weekend.courseware.from_template", f"lesson={lid}:stage={b.stageNo}:page={page}:template={row.id}")
        db.commit()
        return payload(db, lesson, u.id)

    @router.post("/teacher/weekend/sessions/{sid}/courseware/view")
    def set_view(sid: int, b: ViewBody, u: Any = Depends(current_user), db: Any = Depends(get_db)):
        """Teacher drags, turns or reveals during class: stores the screen state only (no AI)."""
        need(u, "teacher")
        row = db.execute(select(sessions).where(sessions.c.id == sid, sessions.c.school_id == u.school_id,
                                                sessions.c.teacher_id == u.id).with_for_update()).first()
        if row is None:
            raise HTTPException(404, "没有找到这节课堂")
        if row.status != "running":
            raise HTTPException(409, "这节课还没开始或已结束")
        c = db.execute(select(t).where(t.c.school_id == row.school_id, t.c.lesson_id == row.lesson_id).with_for_update()).first()
        cursor = db.execute(select(slide).where(slide.c.session_id == row.id)).first()
        index = int(cursor.idx) if cursor is not None and int(cursor.stage_no) == int(row.current_stage) else 0
        pages = stage_pages(db.get(Lesson, row.lesson_id), int(row.current_stage))
        index = max(0, min(index, len(pages) - 1)) if pages else index      # same clamp as the screen state
        shown, note = courseware_for_session(implementation, db, row, index)
        if shown is None:
            raise HTTPException(409, note or "当前页没有互动课件")
        if b.stageNo is not None and (b.stageNo != int(row.current_stage) or b.page != shown["page"]):
            raise HTTPException(409, "课堂页面已切换，请在当前页重新操作")
        # Clamp against the exact repaired parameters shown on the current page.
        # Older approved slides may have fewer steps than the repaired visual.
        view = cw.clean_view(shown["kind"], shown["params"], b.view)
        if shown.get("id") == 0:
            vkey = (int(row.id), int(row.current_stage))
            _WRITING_SLIDE_VIEWS[vkey] = view
            _WRITING_SLIDE_VIEWS.move_to_end(vkey)
            if len(_WRITING_SLIDE_VIEWS) > 64:
                _WRITING_SLIDE_VIEWS.popitem(last=False)
            return {"view": view}
        if c is None:
            raise HTTPException(409, note or "当前页没有互动课件")
        live = json.loads(c.live_json or "{}")
        live[f"{sid}:{int(row.current_stage)}:{shown['page']}"] = view
        db.execute(update(t).where(t.c.id == c.id).values(live_json=json.dumps(live, ensure_ascii=False)))
        db.commit()
        return {"view": view}

    app.include_router(router)
    app.state.weekend_courseware_installed = True
    app.state.weekend_courseware_router = router
    return router


__all__ = ["auto_populate_courseware", "courseware_for_session", "install_weekend_courseware", "items_of", "register_courseware_table",
           "register_courseware_template_table", "stage_pages"]




