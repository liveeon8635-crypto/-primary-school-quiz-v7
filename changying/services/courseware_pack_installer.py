"""Courseware pack loader & one-click installer into a school's weekend program."""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select

from changying.services.marketplace_billing import ensure_marketplace_tables

DEFAULT_PACKS_ROOT = Path(__file__).resolve().parents[1] / "courseware_packs"
PACKS_ROOT = DEFAULT_PACKS_ROOT


def packs_root() -> Path:
    custom = (os.getenv("COURSEWARE_PACKS_DIR") or "").strip()
    return Path(custom) if custom else DEFAULT_PACKS_ROOT


def _safe_pack_dir(pack_code: str) -> Path:
    code = (pack_code or "").strip()
    if not code or "/" in code or "\\" in code or ".." in code:
        raise HTTPException(400, "非法的课件包编号")
    return packs_root() / code


def _load_manifest_header(pack_code: str) -> tuple[Path, dict[str, Any]] | None:
    """Load manifest.json metadata without eagerly parsing all referenced lesson files."""
    pack_dir = _safe_pack_dir(pack_code)
    manifest_path = pack_dir / "manifest.json"
    if not manifest_path.is_file():
        return None
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise HTTPException(500, f"课件包清单解析失败：{type(exc).__name__}")
    if not isinstance(data, dict):
        return None
    return pack_dir, data


def _iter_manifest_lessons(pack_dir: Path, data: dict[str, Any]):
    """Stream lesson dicts one by one so large 16-lesson packs never spike memory."""
    pack_root_resolved = str(pack_dir.resolve())
    for entry in data.get("lessons") or []:
        if isinstance(entry, str):
            sub_path = (pack_dir / entry).resolve()
            if not str(sub_path).startswith(pack_root_resolved) or not sub_path.is_file():
                continue
            item = json.loads(sub_path.read_text(encoding="utf-8"))
            if isinstance(item, dict):
                yield item
        elif isinstance(entry, dict):
            yield entry


def load_pack_manifest(pack_code: str) -> dict[str, Any] | None:
    """Load manifest.json for a pack from changying/courseware_packs/<pack_code>/."""
    loaded = _load_manifest_header(pack_code)
    if loaded is None:
        return None
    pack_dir, data = loaded
    out = dict(data)
    out["lessons"] = list(_iter_manifest_lessons(pack_dir, data))
    return out


def list_disk_packs() -> dict[str, dict[str, Any]]:
    """Return metadata for all courseware packs available on disk."""
    result: dict[str, dict[str, Any]] = {}
    root = packs_root()
    if not root.is_dir():
        return result
    for child in sorted(root.iterdir()):
        if not child.is_dir():
            continue
        mf = child / "manifest.json"
        if not mf.is_file():
            continue
        try:
            data = json.loads(mf.read_text(encoding="utf-8"))
        except Exception:
            continue
        code = str(data.get("packCode") or child.name).strip()
        lessons = data.get("lessons") or []
        result[code] = {
            "packCode": code,
            "title": str(data.get("title") or code),
            "subject": str(data.get("subject") or "语数英"),
            "grade": int(data.get("grade") or 0),
            "semester": str(data.get("semester") or ""),
            "priceCents": int(data.get("priceCents") or 0),
            "lessonCount": len(lessons),
            "readyLessonsOnDisk": len(lessons),
            "freeDemo": bool(data.get("freeDemo", False)),
            "summary": str(data.get("summary") or ""),
        }
    return result


def _ensure_weekend_program(
    implementation: Any,
    db: Any,
    school_id: int,
    *,
    grade: int = 0,
    semester: str = "",
) -> Any:
    Program = implementation.TeachingProgram
    target_grade = int(grade or 0)
    target_semester = str(semester or "").strip()

    if target_grade > 0:
        sem_lower = target_semester.lower()
        target_term = "春季" if ("春" in target_semester or "spring" in sem_lower) else "秋季"
        q = select(Program).where(
            Program.school_id == school_id,
            Program.grade == target_grade,
        )
        if hasattr(Program, "term"):
            q = q.where(Program.term == target_term)
        matched = db.scalar(q.order_by(Program.id.asc()))
        if matched is not None:
            return matched
        sem_label = target_semester or "2026-2027"
        kwargs: dict[str, Any] = dict(
            school_id=school_id,
            title=f"{target_grade}年级{target_semester}周末互动培优课" if target_semester else f"{target_grade}年级周末互动培优课",
            grade=target_grade,
            semester=sem_label,
            active=True,
        )
        if hasattr(Program, "term"):
            kwargs["term"] = target_term
        row = Program(**kwargs)
        db.add(row)
        db.flush()
        return row

    row = db.scalar(
        select(Program)
        .where(Program.school_id == school_id, Program.active == True)
        .order_by(Program.id.asc())
    )
    if row is not None:
        return row
    any_prog = db.scalar(
        select(Program).where(Program.school_id == school_id).order_by(Program.id.asc())
    )
    if any_prog is not None:
        return any_prog
    row = Program(
        school_id=school_id,
        title="周末互动培优课",
        grade=5,
        semester="2026-2027",
        active=True,
    )
    db.add(row)
    db.flush()
    return row


def install_pack_for_school(
    implementation: Any,
    db: Any,
    tables: dict[str, Any],
    user: Any,
    pack_code: str,
    *,
    on_conflict: str = "skip",
) -> dict[str, Any]:
    """Install a courseware pack into the teacher's weekend curriculum and approve its slides."""
    if on_conflict not in {"skip", "overwrite"}:
        raise HTTPException(400, "on_conflict 仅支持 skip 或 overwrite")

    loaded = _load_manifest_header(pack_code)
    if loaded is None:
        raise HTTPException(404, f"课件包 {pack_code} 尚未上传内容资产，请先将标准课件包放入服务器目录")
    pack_dir, manifest = loaded

    school_id = int(user.school_id)
    is_free_demo = bool(manifest.get("freeDemo", False))
    if not is_free_demo:
        ensure_marketplace_tables(db, tables)
        ent = db.execute(
            select(tables["entitlements"]).where(
                tables["entitlements"].c.school_id == school_id,
                tables["entitlements"].c.pack_code == pack_code,
            )
        ).first()
        if ent is None:
            raise HTTPException(403, "您尚未解锁该课件包，请先输入 16 位官方兑换卡密激活")
        if ent.expires_at is not None and ent.expires_at <= datetime.utcnow():
            raise HTTPException(403, "该课件包授权已到期，请续期后使用")

    raw_lessons_entries = manifest.get("lessons") or []
    if not raw_lessons_entries:
        raise HTTPException(400, "该课件包内暂无可安装的课时数据")

    from sqlalchemy import insert, update
    from changying.services import weekend_courseware as cw_svc
    from changying.web.weekend_courseware import _serialize_courseware_items, register_courseware_table

    cw_table = register_courseware_table(implementation)
    cw_table.create(bind=db.get_bind(), checkfirst=True)
    prog = _ensure_weekend_program(
        implementation,
        db,
        school_id,
        grade=int(manifest.get("grade") or 0),
        semester=str(manifest.get("semester") or ""),
    )
    Lesson = implementation.TeachingLesson

    installed_count = 0
    skipped_count = 0
    overwritten_count = 0
    summary_lessons: list[dict[str, Any]] = []

    for item in _iter_manifest_lessons(pack_dir, manifest):
        # Native schemaVersion: 1 Changying bundle -> delegate lossless to structured importer!
        if isinstance(item, dict) and item.get("schemaVersion") == 1 and isinstance(item.get("items"), list):
            importer = getattr(implementation, "_import_weekend_structured_bundle", None)
            if importer is None:
                raise HTTPException(500, "原生整包导入引擎未就绪")
            payload = dict(item)
            payload["dryRun"] = False
            payload["onConflict"] = on_conflict
            if on_conflict == "overwrite":
                subj_str = str(payload.get("subject") or "").strip()
                md_tables = implementation.Base.metadata.tables
                for sub_raw in payload.get("items") or []:
                    lno = int((sub_raw or {}).get("lessonNo") or 0)
                    if not subj_str or lno <= 0:
                        continue
                    existing_lessons = (
                        db.query(implementation.TeachingLesson)
                        .filter_by(
                            school_id=int(user.school_id),
                            subject=subj_str,
                            lesson_no=lno,
                        )
                        .all()
                    )
                    for existing_lesson in existing_lessons:
                        for q_tbl_name in ("teaching_questions", "weekend_written_questions"):
                            q_tbl = md_tables.get(q_tbl_name)
                            if q_tbl is not None and "lesson_id" in q_tbl.c:
                                db.execute(q_tbl.delete().where(q_tbl.c.lesson_id == existing_lesson.id))
                    if existing_lessons:
                        db.flush()
            res = importer(payload, user, db)
            imp_cnt = int(res.get("imported") or 0)
            blk_cnt = int(res.get("blocked") or 0)
            fail_cnt = int(res.get("failed") or 0)
            if fail_cnt > 0:
                raise HTTPException(400, f"原生整包导入失败：{res.get('message') or '请检查整包字段'}")
            if on_conflict == "overwrite" and imp_cnt > 0:
                overwritten_count += imp_cnt
            else:
                installed_count += imp_cnt
            skipped_count += blk_cnt
            for sub_it in res.get("items") or []:
                summary_lessons.append(
                    {
                        "lessonId": int(sub_it.get("lessonId") or 0),
                        "subject": str(payload.get("subject") or ""),
                        "lessonNo": int(sub_it.get("lessonNo") or 0),
                        "title": str(sub_it.get("title") or ""),
                        "action": "installed" if imp_cnt > 0 else "skipped",
                        "coursewarePages": len((payload.get("courseware") or {}).get("pages") or []),
                        "nativeSchema": 1,
                    }
                )
            continue

        subject = str(item.get("subject") or "数学").strip()
        lesson_no = int(item.get("lessonNo") or item.get("lesson_no") or 1)
        title = str(item.get("title") or f"{subject}第 {lesson_no} 课").strip()[:160]
        unit = str(item.get("unit") or manifest.get("title") or "官方精选单元").strip()[:120]
        core_target = str(item.get("coreTarget") or item.get("core_target") or "掌握本课核心知识点并完成随堂巩固").strip()
        duration_min = int(item.get("durationMin") or 120)
        teacher_plan = str(item.get("teacherPlan") or item.get("teacher_plan") or "")
        reading_plan = str(item.get("readingPlan") or item.get("reading_plan") or "")
        writing_plan = str(item.get("writingPlan") or item.get("writing_plan") or "")
        examples = item.get("examples") or []
        ppt_outline = item.get("pptOutline") or ["本课目标", "核心知识点", "例题精讲", "分层练习", "总结复盘"]
        courseware_pages = item.get("coursewarePages") or []

        existing = db.scalar(
            select(Lesson).where(
                Lesson.school_id == school_id,
                Lesson.program_id == prog.id,
                Lesson.subject == subject,
                Lesson.lesson_no == lesson_no,
            )
        )
        if existing is not None and on_conflict == "skip":
            skipped_count += 1
            summary_lessons.append(
                {
                    "lessonId": int(existing.id),
                    "subject": subject,
                    "lessonNo": lesson_no,
                    "title": existing.title,
                    "action": "skipped",
                    "coursewarePages": 0,
                }
            )
            continue

        if existing is None:
            lesson_row = Lesson(
                school_id=school_id,
                program_id=prog.id,
                subject=subject,
                lesson_no=lesson_no,
                unit=unit,
                title=title,
                core_target=core_target,
                duration_min=duration_min,
                teacher_plan=teacher_plan,
                reading_plan=reading_plan,
                writing_plan=writing_plan,
                examples_json=json.dumps(examples, ensure_ascii=False),
                ppt_json=json.dumps(ppt_outline, ensure_ascii=False),
                closure_training=str(item.get("closureTraining") or ""),
                essay_review=str(item.get("essayReview") or ""),
                published=True,
            )
            db.add(lesson_row)
            db.flush()
            action = "installed"
            installed_count += 1
        else:
            existing.unit = unit
            existing.title = title
            existing.core_target = core_target
            existing.duration_min = duration_min
            existing.teacher_plan = teacher_plan
            existing.reading_plan = reading_plan
            existing.writing_plan = writing_plan
            existing.examples_json = json.dumps(examples, ensure_ascii=False)
            existing.ppt_json = json.dumps(ppt_outline, ensure_ascii=False)
            existing.published = True
            lesson_row = existing
            db.flush()
            action = "overwritten"
            overwritten_count += 1

        imported_pages = 0
        if courseware_pages:
            now_str = datetime.now(implementation.SCHOOL_TZ).strftime("%Y-%m-%d %H:%M")
            default_kind = next(iter(cw_svc.TEMPLATES.get(subject) or ["step_cards"]), "step_cards")
            items: list[dict[str, Any]] = []
            for p_idx, pg in enumerate(courseware_pages):
                if not isinstance(pg, dict):
                    continue
                stage_no = int(pg.get("stageNo") or pg.get("stage") or 3)
                page_no = int(pg.get("page") if pg.get("page") is not None else p_idx)
                kind = str(pg.get("kind") or default_kind)
                if kind not in (cw_svc.TEMPLATES.get(subject) or ()):
                    kind = default_kind
                raw_params = dict(pg.get("params") or {})
                if not raw_params:
                    raw_params = {
                        "title": str(pg.get("title") or title)[:120],
                        "goal": str(pg.get("goal") or core_target)[:200],
                        "problem": str(pg.get("problem") or "")[:600],
                        "steps": [str(s)[:200] for s in (pg.get("steps") or [])][:6],
                        "answer": str(pg.get("answer") or "")[:300],
                    }
                    if pg.get("figure"):
                        raw_params["figure"] = pg["figure"]
                page_text = str(pg.get("pageText") or pg.get("problem") or pg.get("title") or title)
                items.append(
                    {
                        "stage": stage_no,
                        "page": page_no,
                        "kind": kind,
                        "status": "approved",
                        "params": raw_params,
                        "approved": raw_params,
                        "writtenTask": bool(pg.get("writtenTask", False)),
                        "templateId": None,
                        "pageText": page_text,
                        "updatedAt": now_str,
                    }
                )
            if items:
                approved_pairs = [[int(it["stage"]), it.get("page")] for it in items]
                cw_values = dict(
                    teacher_id=int(user.id),
                    kind="multi",
                    stage_no=int(items[0]["stage"]),
                    status="approved",
                    params_json=_serialize_courseware_items(items),
                    approved_json=json.dumps(approved_pairs),
                    approved_stage=None,
                    template_id=None,
                    updated_at=datetime.utcnow(),
                )
                old_cw = db.execute(
                    select(cw_table).where(
                        cw_table.c.school_id == school_id,
                        cw_table.c.lesson_id == lesson_row.id,
                    )
                ).first()
                if old_cw is None:
                    db.execute(
                        insert(cw_table).values(
                            school_id=school_id,
                            lesson_id=lesson_row.id,
                            live_json="{}",
                            **cw_values,
                        )
                    )
                else:
                    db.execute(
                        update(cw_table).where(cw_table.c.id == old_cw.id).values(**cw_values)
                    )
                imported_pages = len(items)

        summary_lessons.append(
            {
                "lessonId": int(lesson_row.id),
                "subject": subject,
                "lessonNo": lesson_no,
                "title": lesson_row.title,
                "action": action,
                "coursewarePages": imported_pages,
            }
        )

    implementation.audit(
        db,
        user,
        "store.pack.install",
        f"pack={pack_code};installed={installed_count};overwritten={overwritten_count};skipped={skipped_count}",
    )
    db.commit()
    return {
        "ok": True,
        "packCode": pack_code,
        "packTitle": str(manifest.get("title") or pack_code),
        "installedCount": installed_count,
        "overwrittenCount": overwritten_count,
        "skippedCount": skipped_count,
        "lessons": summary_lessons,
        "nextUrl": "/v1/weekend-plan",
    }


__all__ = [
    "PACKS_ROOT",
    "install_pack_for_school",
    "list_disk_packs",
    "load_pack_manifest",
]
