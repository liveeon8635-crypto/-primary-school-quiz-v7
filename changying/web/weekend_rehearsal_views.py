"""Teacher-only API for optional weekend lesson rehearsal."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import Column, DateTime, Integer, String, Table, Text, func, insert, or_, select, update

from changying.security.api_rate import AI_SPEECH_LIMITER, AI_TEXT_LIMITER
from changying.services.guardian_consent import (
    TEACHING_DOCUMENT_EGRESS_DENIED_DETAIL,
    teaching_document_ai_egress_approved,
)
from changying.services import weekend_rehearsal as rehearsal
from changying.services import weekend_courseware as courseware_service
from changying.services.domestic_tts import synthesize_domestic_tts
from changying.services.weekend_course_types import course_type_for, practice_stage
from changying.services.weekend_stages import stages_for
from changying.web.weekend_courseware import (
    draft_practice_courseware_pages,
    items_of,
    practice_courseware_pages,
    practice_courseware_sources,
    register_courseware_table,
    stage_pages,
)
from changying.web.weekend_rehearsal_pages import rehearsal_page_html


class StartBody(BaseModel):
    lessonId: int
    studentRole: str = "engaged"


class StageBody(BaseModel):
    stage: int = Field(ge=1, le=7)


class CoursewarePageBody(BaseModel):
    pageIndex: int | None = Field(default=None, ge=0, le=500)
    questionIndex: int | None = Field(default=None, ge=0)
    slideIndex: int = Field(default=0, ge=0, le=11)


class PodiumBody(StageBody):
    pageIndex: int | None = None
    slideIndex: int = Field(default=0, ge=0)
    step: int = Field(ge=0)


class ReplyBody(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class StudentRoleBody(BaseModel):
    role: str


class TTSBody(BaseModel):
    sessionId: str = Field(min_length=16, max_length=64)
    messageId: str = Field(min_length=16, max_length=64)
    text: str = Field(min_length=1, max_length=1200)


class NotesBody(BaseModel):
    stageNo: int = Field(ge=1, le=7)
    basic: str = Field(default="", max_length=4000)
    standard: str = Field(default="", max_length=4000)
    advanced: str = Field(default="", max_length=4000)


def register_rehearsal_notes_table(implementation: Any) -> Table:
    md = implementation.Base.metadata
    if "weekend_rehearsal_notes" not in md.tables:
        Table(
            "weekend_rehearsal_notes",
            md,
            Column("id", Integer, primary_key=True),
            Column("school_id", Integer, nullable=False, index=True),
            Column("teacher_id", Integer, nullable=False, index=True),
            Column("lesson_id", Integer, nullable=False, index=True),
            Column("stage_no", Integer, nullable=False),
            Column("basic_text", Text, nullable=False, default=""),
            Column("standard_text", Text, nullable=False, default=""),
            Column("advanced_text", Text, nullable=False, default=""),
            Column("updated_at", DateTime, nullable=False, default=datetime.utcnow),
        )
    return md.tables["weekend_rehearsal_notes"]


def _notes_payload(row: Any, stage_no: int) -> dict[str, Any]:
    if row is None:
        return {
            "stageNo": stage_no,
            "basic": "",
            "standard": "",
            "advanced": "",
            "updatedAt": None,
        }
    return {
        "stageNo": int(row.stage_no),
        "basic": str(row.basic_text or ""),
        "standard": str(row.standard_text or ""),
        "advanced": str(row.advanced_text or ""),
        "updatedAt": row.updated_at.isoformat() if row.updated_at else None,
    }


def _read_notes(
    db: Any,
    table: Table,
    school_id: int,
    teacher_id: int,
    lesson_id: int,
    stage_no: int,
) -> dict[str, Any]:
    row = db.execute(select(table).where(
        table.c.school_id == school_id,
        table.c.teacher_id == teacher_id,
        table.c.lesson_id == lesson_id,
        table.c.stage_no == stage_no,
    ).order_by(table.c.id.desc())).first()
    return _notes_payload(row, stage_no)


def _write_notes(
    db: Any,
    table: Table,
    school_id: int,
    teacher_id: int,
    lesson_id: int,
    stage_no: int,
    basic: str,
    standard: str,
    advanced: str,
) -> dict[str, Any]:
    now = datetime.utcnow()
    row = db.execute(select(table).where(
        table.c.school_id == school_id,
        table.c.teacher_id == teacher_id,
        table.c.lesson_id == lesson_id,
        table.c.stage_no == stage_no,
    ).order_by(table.c.id.desc())).first()
    if row is None:
        db.execute(insert(table).values(
            school_id=school_id,
            teacher_id=teacher_id,
            lesson_id=lesson_id,
            stage_no=stage_no,
            basic_text=basic,
            standard_text=standard,
            advanced_text=advanced,
            updated_at=now,
        ))
    else:
        db.execute(update(table).where(table.c.id == row.id).values(
            basic_text=basic,
            standard_text=standard,
            advanced_text=advanced,
            updated_at=now,
        ))
    db.commit()
    return _read_notes(db, table, school_id, teacher_id, lesson_id, stage_no)


def install_weekend_rehearsal_views(implementation: Any) -> APIRouter:
    app = implementation.app
    if getattr(app.state, "weekend_rehearsal_installed", False):
        return app.state.weekend_rehearsal_router

    router = APIRouter(prefix="/api/weekend/rehearsal")
    current_user, get_db, need = implementation.current_user, implementation.get_db, implementation.need
    Lesson, Program, Question = implementation.TeachingLesson, implementation.TeachingProgram, implementation.TeachingQuestion
    courseware_table = register_courseware_table(implementation)
    notes_table = register_rehearsal_notes_table(implementation)

    @app.get("/weekend/rehearsal/{lesson_id}", response_class=HTMLResponse, include_in_schema=False)
    def rehearsal_page(lesson_id: int, embed: str = ""):
        if embed == "1":
            return HTMLResponse(
                f'<meta charset="utf-8"><a target="_top" href="/weekend/rehearsal/{lesson_id}">进入全屏模拟课堂 →</a>',
                headers={"Cache-Control": "no-store"},
            )
        return HTMLResponse(
            rehearsal_page_html(lesson_id, teaching_document_ai_egress_approved()),
            headers={"Cache-Control": "no-store"},
        )

    @app.middleware("http")
    async def rehearsal_embed_headers(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/weekend/rehearsal/") and request.query_params.get("embed") == "1":
            response.headers["X-Frame-Options"] = "SAMEORIGIN"
            csp = response.headers.get("Content-Security-Policy", "")
            if "frame-ancestors 'none'" in csp:
                response.headers["Content-Security-Policy"] = csp.replace(
                    "frame-ancestors 'none'", "frame-ancestors 'self'"
                )
        return response

    def owner(user: Any, session_id: str) -> dict[str, Any]:
        try:
            return rehearsal.get_rehearsal(session_id, int(user.school_id), int(user.id))
        except (KeyError, TypeError, ValueError):
            raise HTTPException(404, "没有找到这次演练") from None

    def llm(db: Any, user: Any):
        def call(prompt: str, timeout: int, images: list[str] | None = None) -> str:
            return implementation._ai_call(
                db,
                user,
                "weekend_rehearsal",
                prompt,
                images=images,
                timeout=timeout,
            )
        return call

    def require_rehearsal_ai_egress() -> None:
        if not teaching_document_ai_egress_approved():
            raise HTTPException(403, TEACHING_DOCUMENT_EGRESS_DENIED_DETAIL)

    def safe_options(raw: Any) -> list[str]:
        try:
            values = json.loads(raw or "[]")
        except (TypeError, ValueError):
            return []
        if not isinstance(values, list):
            return []
        return [str(value).strip()[:180] for value in values[:8] if str(value or "").strip()]

    def safe_figure(raw: Any) -> dict[str, str] | None:
        value = raw
        if isinstance(raw, str):
            try:
                value = json.loads(raw or "{}")
            except (TypeError, ValueError):
                return None
        if not isinstance(value, dict) or value.get("type") != "uploaded_image":
            return None
        data_url = rehearsal._safe_image_data_url(value.get("data_url") or value.get("dataUrl"))
        if not data_url:
            return None
        return {
            "type": "uploaded_image",
            "data_url": data_url,
            "alt": str(value.get("alt") or "本课题目插图")[:120],
        }

    @router.post("/start")
    def start(body: StartBody, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        need(user, "teacher")
        require_rehearsal_ai_egress()
        AI_TEXT_LIMITER.check(user, "rehearsal_text")
        lesson = db.scalar(select(Lesson).where(Lesson.id == body.lessonId, Lesson.school_id == user.school_id))
        if lesson is None:
            raise HTTPException(404, "没有找到这节课")
        program = db.get(Program, lesson.program_id)
        course_type = course_type_for(db, implementation, lesson) or "general"
        question_filters = (
            Question.school_id == user.school_id,
            Question.lesson_id == lesson.id,
        )
        count_filters = (
            *question_filters,
            or_(Question.stage != "removed", Question.stage.is_(None)),
        )
        question_status_rows = db.execute(select(
            Question.stage,
            Question.active,
            func.count(Question.id),
        ).where(
            *count_filters,
        ).group_by(Question.stage, Question.active)).all()
        question_stage_counts = [
            (question_stage, bool(active), int(count or 0))
            for question_stage, active, count in question_status_rows
        ]
        approved_question_count = sum(count for _, active, count in question_stage_counts if active)
        pending_question_count = sum(count for _, active, count in question_stage_counts if not active)
        practice_no = practice_stage(course_type)
        selected_questions = {}
        for stage in stages_for(course_type):
            accepted_stages = {str(stage["no"])}
            if stage["no"] == practice_no:
                accepted_stages.update({"", "lesson"})
            if (
                course_type in {"math", "general"}
                and stage.get("key") in {"review", "interact"}
            ):
                accepted_stages.add(str(practice_no))
            stage_filter = Question.stage.in_(sorted(accepted_stages))
            if stage["no"] == practice_no:
                stage_filter = or_(
                    stage_filter,
                    Question.stage.is_(None),
                )
            rows = db.scalars(select(Question).where(
                *question_filters,
                Question.active.is_(True),
                stage_filter,
            ).order_by(Question.id).limit(24)).all()
            for question in rows:
                selected_questions[question.id] = question
        questions = list(selected_questions.values())
        rehearsal_questions = [{
            "stage": str(question.stage or "lesson"),
            "stem": question.stem,
            "knowledge": question.knowledge,
            "options": safe_options(question.options_json),
            "figure": safe_figure(question.figure_json),
        } for question in questions]
        question_review = {
            "approved_count": int(approved_question_count),
            "pending_count": int(pending_question_count),
            "approved_questions": [
                {
                    "stage": str(question.stage or "lesson"),
                    "stem": str(question.stem or "").strip(),
                    "knowledge": str(question.knowledge or "").strip(),
                    "options": safe_options(question.options_json),
                }
                for question in questions
            ],
        }
        written_approved_count = 0
        written_pending_count = 0
        written_table = implementation.Base.metadata.tables.get("weekend_written_questions")
        if written_table is not None:
            written_rows = db.execute(select(
                written_table.c.stem,
                written_table.c.hints_json,
            ).where(
                written_table.c.school_id == user.school_id,
                written_table.c.lesson_id == lesson.id,
                written_table.c.session_id == 0,
                written_table.c.teacher_id == user.id,
            ).order_by(written_table.c.id)).all()
            for row in written_rows:
                try:
                    metadata = json.loads(row.hints_json or "{}")
                except (TypeError, ValueError):
                    metadata = {}
                if isinstance(metadata, dict) and metadata.get("approved"):
                    stem = str(row.stem or "").strip()
                    if stem:
                        question = {
                            "stage": str(practice_no),
                            "stem": stem,
                            "knowledge": getattr(lesson, "core_target", "") or "",
                            "options": [],
                            "figure": safe_figure(metadata.get("figure")),
                        }
                        question_review["approved_count"] += 1
                        written_approved_count += 1
                        if len(rehearsal_questions) < 24:
                            rehearsal_questions.append(question)
                        if len(question_review["approved_questions"]) < 24:
                            question_review["approved_questions"].append({
                                key: value for key, value in question.items() if key != "figure"
                            })
                elif row.stem and str(row.stem).strip():
                    question_review["pending_count"] += 1
                    written_pending_count += 1
        question_stage_counts.extend([
            (str(practice_no), True, written_approved_count),
            (str(practice_no), False, written_pending_count),
        ])
        question_review["by_stage"] = {}
        for stage in stages_for(course_type):
            stage_counts = {
                active: sum(
                    count for question_stage, row_active, count in question_stage_counts
                    if row_active is active
                    and rehearsal.question_matches_stage(question_stage, stage, course_type)
                )
                for active in (True, False)
            }
            stage_review_questions = [
                item for item in question_review["approved_questions"]
                if rehearsal.question_matches_stage(item.get("stage"), stage, course_type)
            ]
            question_review["by_stage"][str(stage["no"])] = {
                "approved_count": stage_counts[True],
                "pending_count": stage_counts[False],
                "approved_questions": stage_review_questions,
            }
        courseware_rows = db.execute(select(courseware_table).where(
            courseware_table.c.school_id == user.school_id,
            courseware_table.c.lesson_id == lesson.id,
        ).order_by(courseware_table.c.stage_no, courseware_table.c.id)).all()
        courseware_teacher_id = (
            int(courseware_rows[0].teacher_id) if courseware_rows else int(user.id)
        )
        source_pages_by_stage = {}
        practice_sources = None

        def source_pages(stage_no: int, draft: bool = False) -> list[str]:
            cache_key = (stage_no, draft)
            if cache_key not in source_pages_by_stage:
                if stage_no == practice_no:
                    source_pages_by_stage[cache_key] = (
                        draft_practice_courseware_pages(
                            implementation, db, lesson, courseware_teacher_id,
                        )
                        if draft
                        else practice_courseware_pages(
                            implementation, db, lesson, courseware_teacher_id,
                        )
                    )
                else:
                    source_pages_by_stage[cache_key] = stage_pages(
                        lesson, stage_no, course_type,
                    )
            return source_pages_by_stage[cache_key]

        def current_source_text(
            stage_no: int,
            page: Any,
            *,
            draft: bool = False,
        ) -> str | None:
            pages = source_pages(stage_no, draft)
            if page is None:
                return pages[0] if len(pages) == 1 else None
            try:
                page_index = int(page)
            except (TypeError, ValueError):
                return None
            return pages[page_index] if 0 <= page_index < len(pages) else None

        approved_courseware = []
        for row in courseware_rows:
            for item in items_of(row):
                approved = item.get("approved")
                try:
                    stage_no = int(item.get("stage") or row.stage_no)
                except (TypeError, ValueError):
                    continue
                status = item.get("status")
                current_text = current_source_text(stage_no, item.get("page"))
                approved_text = str(
                    item.get("approvedPageText")
                    or (item.get("pageText") if status == "approved" else "")
                    or ""
                )
                draft_text = str(item.get("pageText") or "") if status == "draft" else ""
                approved_pages = source_pages(stage_no)
                draft_pages = source_pages(stage_no, draft=True)
                approved_current_text = current_source_text(stage_no, item.get("page"))
                draft_current_text = current_source_text(
                    stage_no, item.get("page"), draft=True,
                )
                source_linked = bool(approved_pages or draft_pages)
                if item.get("page") is None and not approved_pages and approved_text:
                    approved_current_text = approved_text
                if item.get("page") is None and not draft_pages and draft_text:
                    draft_current_text = draft_text
                approved_is_current = bool(
                    approved_current_text is not None
                    and approved_text.strip() == approved_current_text.strip()
                )
                draft_is_current = bool(
                    draft_current_text is not None
                    and draft_text.strip() == draft_current_text.strip()
                )
                if stage_no == practice_no and item.get("page") is not None and approved_text:
                    if practice_sources is None:
                        practice_sources = practice_courseware_sources(
                            implementation, db, lesson, courseware_teacher_id,
                        )
                    signatures = [
                        signature for stem, signature in practice_sources
                        if stem.strip() == approved_text.strip()
                    ]
                    approved_is_current = (
                        approved_is_current
                        and len(signatures) == 1
                        and item.get("approvedAnswerBinding") == signatures[0]
                    )
                is_effective_approved = (
                    status in {"approved", "draft"}
                    and approved_is_current
                    and isinstance(approved, dict)
                )
                params = item.get("params")
                display_content = (
                    approved if is_effective_approved
                    else params if status == "draft" and draft_is_current and isinstance(params, dict)
                    else None
                )
                display_courseware = None
                kind = item.get("kind") or row.kind
                if kind in courseware_service.KIND_LABEL and isinstance(display_content, dict):
                    try:
                        public_params = courseware_service.public_params(kind, display_content)
                        display_courseware = {
                            "kind": kind,
                            "kindLabel": courseware_service.KIND_LABEL[kind],
                            "params": public_params,
                            "view": courseware_service.clean_view(kind, public_params, {}),
                        }
                    except (KeyError, TypeError, ValueError):
                        display_courseware = None
                approved_courseware.append({
                    "stage": stage_no,
                    "page": item.get("page"),
                    "kind": kind,
                    "status": status,
                    "page_text": approved_text,
                    "current_page_text": current_text or "" if source_linked else "",
                    "source_linked": source_linked,
                    "approved_is_current": approved_is_current,
                    "content": approved if is_effective_approved else None,
                    "draft_page_text": draft_text,
                    "draft_is_current": draft_is_current,
                    "draft_content": params if status == "draft" and isinstance(params, dict) else None,
                    "display_courseware": display_courseware,
                })
        lesson_data = {
            key: getattr(lesson, key, "") for key in (
                "id", "subject", "title", "core_target", "teacher_plan", "ppt_json", "examples_json",
                "reading_plan", "writing_plan", "closure_training",
            )
        }
        lesson_data["program_id"] = int(lesson.program_id)
        lesson_data["course_type"] = course_type
        lesson_data["approved_courseware"] = approved_courseware
        if course_type == "writing":
            from changying.services.writing_lesson import writing_package

            _, package = writing_package(implementation, db, lesson.id)
            role_stages = {
                "review": 1,
                "model": 2,
                "model_image": 2,
                "picture": 3,
                "method": 4,
                "task": 5,
                "feedback": 6,
            }
            package_nodes = package.get("nodes", []) if isinstance(package, dict) else []
            lesson_data["writing_package_approved"] = bool(
                isinstance(package, dict) and package.get("approved")
            )
            lesson_data["writing_package_review_status"] = (
                "作文素材整包已审核"
                if lesson_data["writing_package_approved"]
                else "作文素材待审核"
            )
            lesson_data["writing_package_materials"] = [
                {
                    "stage": role_stages.get(node.get("role"), 0),
                    "role": node.get("role"),
                    "status": node.get("status") or "pending",
                    "text": node.get("text") or "",
                    "data_url": node.get("dataUrl") if node.get("kind") == "image" else "",
                    "alt": node.get("alt") or node.get("role") or "作文图片素材",
                }
                for node in package_nodes
                if isinstance(node, dict) and role_stages.get(node.get("role"))
            ]
        try:
            return rehearsal.start_rehearsal(
                school_id=int(user.school_id), teacher_id=int(user.id), lesson=lesson_data,
                grade=getattr(program, "grade", ""), stages=stages_for(course_type),
                questions=rehearsal_questions, question_review=question_review,
                student_role=body.studentRole,
                llm_call=llm(db, user),
                require_complete_courseware=True,
            )
        except rehearsal.RehearsalAIUnavailable as exc:
            raise HTTPException(503, str(exc)) from None
        except rehearsal.RehearsalCoursewareIncomplete as exc:
            raise HTTPException(409, str(exc)) from None
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None

    @router.get("/{session_id}")
    def get_session(session_id: str, user: Any = Depends(current_user)):
        need(user, "teacher")
        return owner(user, session_id)

    @router.post("/{session_id}/stage")
    def change_stage(session_id: str, body: StageBody, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        need(user, "teacher")
        require_rehearsal_ai_egress()
        AI_TEXT_LIMITER.check(user, "rehearsal_text")
        owner(user, session_id)
        try:
            return rehearsal.advance_stage(session_id, body.stage, int(user.school_id), int(user.id), llm(db, user))
        except rehearsal.RehearsalAIUnavailable as exc:
            raise HTTPException(503, str(exc)) from None
        except rehearsal.RehearsalCoursewareIncomplete as exc:
            raise HTTPException(409, str(exc)) from None
        except (KeyError, ValueError) as exc:
            raise HTTPException(400, str(exc)) from None

    @router.post("/{session_id}/step")
    def step(session_id: str, body: PodiumBody, user: Any = Depends(current_user)):
        need(user, "teacher")
        try:
            return rehearsal.podium_step(
                session_id, int(user.school_id), int(user.id), body.stage,
                body.pageIndex, body.slideIndex, body.step,
            )
        except KeyError:
            raise HTTPException(404, "没有找到这次演练") from None
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None

    @router.post("/{session_id}/courseware-page")
    def change_courseware_page(
        session_id: str,
        body: CoursewarePageBody,
        user: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(user, "teacher")
        require_rehearsal_ai_egress()
        AI_TEXT_LIMITER.check(user, "rehearsal_text")
        owner(user, session_id)
        try:
            if (body.questionIndex is None) == (body.pageIndex is None):
                raise ValueError("请选择一页课件或一道随堂题")
            return rehearsal.change_courseware_page(
                session_id,
                body.pageIndex if body.questionIndex is None else -body.questionIndex - 1,
                int(user.school_id),
                int(user.id),
                llm(db, user),
                slide_index=body.slideIndex,
            )
        except rehearsal.RehearsalAIUnavailable as exc:
            raise HTTPException(503, str(exc)) from None
        except (KeyError, ValueError) as exc:
            raise HTTPException(400, str(exc)) from None

    @router.post("/{session_id}/role")
    def change_role(session_id: str, body: StudentRoleBody, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        need(user, "teacher")
        require_rehearsal_ai_egress()
        AI_TEXT_LIMITER.check(user, "rehearsal_text")
        owner(user, session_id)
        try:
            return rehearsal.change_student_role(
                session_id, body.role, int(user.school_id), int(user.id), llm(db, user),
            )
        except rehearsal.RehearsalAIUnavailable as exc:
            raise HTTPException(503, str(exc)) from None
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None

    @router.post("/{session_id}/reply")
    def reply(session_id: str, body: ReplyBody, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        need(user, "teacher")
        require_rehearsal_ai_egress()
        AI_TEXT_LIMITER.check(user, "rehearsal_text")
        owner(user, session_id)
        try:
            return rehearsal.teacher_reply(session_id, body.text, int(user.school_id), int(user.id), llm(db, user))
        except rehearsal.RehearsalAIUnavailable as exc:
            raise HTTPException(503, str(exc)) from None
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None

    @router.post("/{session_id}/finish")
    def finish(session_id: str, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        need(user, "teacher")
        require_rehearsal_ai_egress()
        AI_TEXT_LIMITER.check(user, "rehearsal_text")
        owner(user, session_id)
        try:
            return rehearsal.finish_and_report(
                session_id,
                int(user.school_id),
                int(user.id),
                llm(db, user),
                require_complete_courseware=True,
            )
        except rehearsal.RehearsalAIUnavailable as exc:
            raise HTTPException(503, str(exc)) from None
        except rehearsal.RehearsalCoursewareIncomplete as exc:
            raise HTTPException(409, str(exc)) from None
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None

    @router.post("/tts")
    async def tts(body: TTSBody, user: Any = Depends(current_user)):
        need(user, "teacher")
        session = owner(user, body.sessionId)
        matched_msg = next(
            (
                message for message in session.get("messages", [])
                if message.get("id") == body.messageId
                and message.get("role") == "student"
                and message.get("source") == "ai"
                and message.get("text") == body.text
            ),
            None,
        )
        if not matched_msg:
            raise HTTPException(403, "只允许朗读本次演练中的模拟学生回复。")
        AI_SPEECH_LIMITER.check(user, "rehearsal_tts")
        if not teaching_document_ai_egress_approved():
            return JSONResponse({
                "ok": False,
                "fallback": "browser_speech",
                "detail": "云端语音合成尚未获批，已切换浏览器朗读。",
            })
        role_voice_map = {
            "basic": "zh-CN-XiaoyiNeural",      # 精卫：温柔小女孩
            "misconception": "zh-CN-XiaoyiNeural",
            "standard": "zh-CN-YunxiNeural",    # 马良：清亮少年
            "engaged": "zh-CN-YunxiNeural",
            "advanced": "zh-CN-YunxiaNeural",   # 哪吒：活泼灵动童声
            "hesitant": "zh-CN-YunxiaNeural",
        }
        voice_name = role_voice_map.get(str(matched_msg.get("profile") or ""), "zh-CN-XiaoyiNeural")
        try:
            audio = await asyncio.to_thread(synthesize_domestic_tts, body.text, lang="zh-CN", voice=voice_name)
            return Response(audio, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})
        except Exception:
            return JSONResponse({"ok": False, "fallback": "browser_speech", "detail": "语音合成暂不可用，请使用浏览器朗读。"})

    @router.post("/stt")
    async def stt(audio: UploadFile = File(...), user: Any = Depends(current_user)):
        need(user, "teacher")
        AI_SPEECH_LIMITER.check(user, "rehearsal_stt")
        allowed = {"audio/webm", "video/webm", "audio/mp4", "video/mp4", "audio/wav", "audio/x-wav", "audio/wave"}
        if audio.content_type not in allowed:
            return JSONResponse({"ok": False, "fallback": "browser_speech", "detail": "支持 webm、mp4 或 wav 音频；请使用浏览器语音输入。"}, status_code=200)
        data = await audio.read(8 * 1024 * 1024 + 1)
        if len(data) > 8 * 1024 * 1024:
            return JSONResponse({"ok": False, "fallback": "browser_speech", "detail": "音频超过 8 MB，请使用浏览器语音输入。"}, status_code=200)
        return JSONResponse({"ok": False, "fallback": "browser_speech", "detail": "尚未配置云端语音识别，请使用浏览器语音输入。"})

    def require_lesson(db: Any, user: Any, lesson_id: int):
        lesson = db.scalar(select(Lesson).where(
            Lesson.id == lesson_id,
            Lesson.school_id == user.school_id,
        ))
        if lesson is None:
            raise HTTPException(404, "没有找到这节课")
        return lesson

    @router.get("/lesson/{lesson_id}/notes")
    def lesson_notes(
        lesson_id: int,
        stageNo: int = Query(default=1, ge=1, le=7),
        user: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(user, "teacher")
        require_lesson(db, user, lesson_id)
        return _read_notes(
            db, notes_table, int(user.school_id), int(user.id), lesson_id, stageNo,
        )

    @router.put("/lesson/{lesson_id}/notes")
    def save_lesson_notes(
        lesson_id: int,
        body: NotesBody,
        user: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(user, "teacher")
        require_lesson(db, user, lesson_id)
        return _write_notes(
            db,
            notes_table,
            int(user.school_id),
            int(user.id),
            lesson_id,
            body.stageNo,
            body.basic.strip(),
            body.standard.strip(),
            body.advanced.strip(),
        )

    @router.get("/session/{session_id}/notes")
    def session_notes(
        session_id: int,
        stageNo: int = Query(default=1, ge=1, le=7),
        user: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(user, "teacher")
        sessions_table = implementation.Base.metadata.tables.get("weekend_sessions")
        if sessions_table is None:
            raise HTTPException(400, "周末课堂表尚未注册")
        row = db.execute(select(
            sessions_table.c.lesson_id,
        ).where(
            sessions_table.c.id == session_id,
            sessions_table.c.school_id == user.school_id,
            sessions_table.c.teacher_id == user.id,
        )).first()
        if row is None:
            raise HTTPException(404, "没有找到这节课的课堂")
        return _read_notes(
            db,
            notes_table,
            int(user.school_id),
            int(user.id),
            int(row.lesson_id),
            stageNo,
        )

    app.include_router(router)
    app.state.weekend_rehearsal_installed = True
    app.state.weekend_rehearsal_router = router
    return router


__all__ = ["install_weekend_rehearsal_views"]
