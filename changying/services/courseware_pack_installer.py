"""Courseware pack loader & one-click installer into a school's weekend program."""

from __future__ import annotations

import gc
import hashlib
import json
import os
from datetime import datetime
from pathlib import Path

from pydantic import ValidationError
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select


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
    pack_root_resolved = pack_dir.resolve()
    for entry in data.get("lessons") or []:
        if isinstance(entry, str):
            sub_path = (pack_dir / entry).resolve()
            if not sub_path.is_relative_to(pack_root_resolved) or not sub_path.is_file():
                raise HTTPException(422, "课件包缺少清单所列的课时文件")
            try:
                item = json.loads(sub_path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                raise HTTPException(422, "课件包课时文件读取失败") from exc
        else:
            item = entry
        if not isinstance(item, dict):
            raise HTTPException(422, "课件包课时必须是对象")
        yield item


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


def _pack_scope(manifest: dict[str, Any]) -> tuple[int, str, int]:
    grade = int(manifest.get("grade") or 0)
    label = str(manifest.get("semester") or "").strip().lower()
    term_label = str(manifest.get("term") or label).strip().lower()
    if any(x in term_label for x in ("春", "spring", "下学期", "下册")):
        term = "春季"
    elif any(x in term_label for x in ("秋", "fall", "autumn", "上学期", "上册")):
        term = "秋季"
    else:
        term = ""
    year = int(manifest.get("academicYear") or 0)
    if not year and len(label) >= 4 and label[:4].isdigit():
        year = int(label[:4])
    return grade, term, year


def _matching_programs(implementation: Any, school_id: int, manifest: dict[str, Any]):
    Program = implementation.TeachingProgram
    grade, term, year = _pack_scope(manifest)
    q = select(Program).where(Program.school_id == school_id, Program.active.is_(True))
    if grade:
        q = q.where(Program.grade == grade)
    if term:
        q = q.where(Program.term == term)
    if year:
        q = q.where(Program.academic_year == year)
    return q


def _select_weekend_program(implementation: Any, db: Any, school_id: int,
                            manifest: dict[str, Any], program_id: int | None) -> Any:
    Program = implementation.TeachingProgram
    q = _matching_programs(implementation, school_id, manifest)
    is_free_demo = bool(manifest.get("freeDemo", False))
    grade, term, year = _pack_scope(manifest)
    if not is_free_demo and (not 1 <= grade <= 6 or not term):
        raise HTTPException(422, "课件包未明确标注小学年级和学期，请先修正产品清单")
    if program_id is not None:
        row = db.scalar(q.where(Program.id == program_id))
        if row is None:
            raise HTTPException(409, "教学计划不属于本校、未启用，或与课件包的年级、学期、学年不匹配")
        return row
    if not is_free_demo:
        raise HTTPException(422, "请先选择目标教学计划并预检")
    rows = list(db.scalars(q.order_by(Program.id).limit(2)))
    if len(rows) > 1:
        raise HTTPException(409, "有多个可用教学计划，请明确选择一个")
    if rows:
        return rows[0]
    row = Program(school_id=school_id, title=f"{grade or 5}年级周末互动培优课",
                  grade=grade or 5, term=term or "秋季", academic_year=year or 2026,
                  semester="下册" if term == "春季" else "上册", active=True)
    db.add(row)
    db.flush()
    return row


def _authorized_pack(db: Any, tables: dict[str, Any], user: Any, pack_code: str):
    loaded = _load_manifest_header(pack_code)
    if loaded is None:
        raise HTTPException(404, f"课件包 {pack_code} 尚未上传内容资产，请先将标准课件包放入服务器目录")
    pack_dir, manifest = loaded

    school_id = int(user.school_id)
    is_free_demo = bool(manifest.get("freeDemo", False))
    if not is_free_demo:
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

    return pack_dir, manifest


def _pack_entries(pack_dir: Path, manifest: dict[str, Any]):
    seen = set()
    for item in _iter_manifest_lessons(pack_dir, manifest):
        if item.get("schemaVersion") == 1 and isinstance(item.get("items"), list):
            subject = str(item.get("subject") or "").strip()
            rows = item["items"]
            if len(rows) != 1 and (item.get("courseware") or {}).get("pages"):
                raise HTTPException(422, "跨课次的原生课件文件无法定位对应页面")
        else:
            subject = str(item.get("subject") or "").strip()
            rows = [item]
        for row in rows:
            try:
                no = int(row.get("lessonNo") or row.get("lesson_no") or 0)
            except (AttributeError, ValueError, TypeError):
                raise HTTPException(422, "课件包课次编号无效")
            key = f"{subject}:{no}"
            if subject not in {"数学", "语文", "英语"} or not 1 <= no <= 36 or key in seen:
                raise HTTPException(422, "课件包学科或课次无效，或同一学科课次重复")
            seen.add(key)
            payload = dict(item, items=[row]) if "items" in item and isinstance(item["items"], list) else item
            yield key, subject, no, str(row.get("title") or ""), payload


def pack_install_options(implementation: Any, db: Any, tables: dict[str, Any], user: Any, pack_code: str):
    folder, manifest = _authorized_pack(db, tables, user, pack_code)
    grade, term, _ = _pack_scope(manifest)
    if not manifest.get("freeDemo") and (not 1 <= grade <= 6 or not term):
        raise HTTPException(422, "课件包未明确标注小学年级和学期，请先修正产品清单")
    rows = db.scalars(_matching_programs(implementation, int(user.school_id), manifest).order_by(
        implementation.TeachingProgram.academic_year.desc(), implementation.TeachingProgram.id))
    return {"programs": [{"id": p.id, "title": p.title, "grade": p.grade,
                           "academicYear": p.academic_year, "term": p.term} for p in rows],
            "lessons": [{"key": k, "subject": sub, "lessonNo": n, "title": title}
                         for k, sub, n, title, _ in _pack_entries(folder, manifest)]}


def _plan_pack(implementation, db, user, folder, manifest, prog, lesson_keys, on_conflict="skip"):
    selected = set(lesson_keys) if lesson_keys is not None else None
    if selected == set() or (selected is not None and len(selected) != len(lesson_keys)):
        raise HTTPException(422, "请选择至少一课，不要重复选择")
    Lesson = implementation.TeachingLesson
    existing = {(r.subject, r.lesson_no): r for r in db.scalars(select(Lesson).where(
        Lesson.school_id == user.school_id, Lesson.program_id == prog.id))}
    receipts = []
    fingerprint = hashlib.sha256(str(prog.id).encode("ascii"))
    for key, sub, no, title, payload in _pack_entries(folder, manifest):
        if selected is not None and key not in selected:
            continue
        row = existing.get((sub, no))
        status, message = ("skipped", "目标计划已有本课，保留原课") if (row and on_conflict != "overwrite") else ("ready", "将覆盖已有课次" if row else "")
        if payload.get("schemaVersion") == 1:
            importer = implementation._import_weekend_structured_bundle
            try:
                result = importer(dict(payload, dryRun=True, onConflict="skip"), user, db, program_id=prog.id)
                if result["failed"]:
                    status, message = "invalid", result["items"][0]["error"]
            except (ValidationError, HTTPException) as exc:
                status = "invalid"
                message = str(exc.detail) if isinstance(exc, HTTPException) else "原生课件结构无效"
        fingerprint.update(json.dumps([key, payload, row.id if row else None, status],
                                      ensure_ascii=False, sort_keys=True).encode("utf-8"))
        receipts.append({"key": key, "subject": sub, "lessonNo": no, "title": title, "action": status, "message": message})
    if not receipts or (selected is not None and selected != {r["key"] for r in receipts}):
        raise HTTPException(422, "所选课次不完整或不属于该课件包")
    return {"programId": prog.id, "lessons": receipts, "receipt": fingerprint.hexdigest()}


def install_pack_for_school(
    implementation: Any,
    db: Any,
    tables: dict[str, Any],
    user: Any,
    pack_code: str,
    *,
    on_conflict: str = "skip",
    program_id: int | None = None,
    lesson_keys: list[str] | None = None,
    dry_run: bool = False,
    receipt: str | None = None,
) -> dict[str, Any]:
    """Install a courseware pack into the teacher's weekend curriculum and approve its slides."""
    if on_conflict not in {"skip", "overwrite"}:
        raise HTTPException(400, "on_conflict 仅支持 skip 或 overwrite")

    pack_dir, manifest = _authorized_pack(db, tables, user, pack_code)
    school_id = int(user.school_id)
    is_free_demo = bool(manifest.get("freeDemo", False))

    raw_lessons_entries = manifest.get("lessons") or []
    if not raw_lessons_entries:
        raise HTTPException(400, "该课件包内暂无可安装的课时数据")

    from sqlalchemy import insert, update
    from changying.services import weekend_courseware as cw_svc
    from changying.web.weekend_courseware import _serialize_courseware_items, register_courseware_table

    if (dry_run or lesson_keys is not None) and program_id is None:
        raise HTTPException(422, "请明确选择目标教学计划")
    prog = _select_weekend_program(implementation, db, school_id, manifest, program_id)
    prog_id = int(prog.id)
    if dry_run or not is_free_demo or program_id is not None:
        plan = _plan_pack(implementation, db, user, pack_dir, manifest, prog, lesson_keys, on_conflict=on_conflict)
        if dry_run:
            return plan
        if receipt != plan["receipt"]:
            raise HTTPException(409, "预检已失效或尚未预检，请重新核对后安装")
        if any(r["action"] == "invalid" for r in plan["lessons"]):
            raise HTTPException(422, "预检有不合格课次，请修正课件包或取消选择这些课")
    cw_table = register_courseware_table(implementation)
    cw_table.create(bind=db.get_bind(), checkfirst=True)
    Lesson = implementation.TeachingLesson

    installed_count = 0
    skipped_count = 0
    overwritten_count = 0
    failed_count = 0
    summary_lessons: list[dict[str, Any]] = []

    selected = set(lesson_keys) if lesson_keys is not None else None
    for key, _, _, _, item in _pack_entries(pack_dir, manifest):
        if selected is not None and key not in selected:
            continue
        # Native schemaVersion: 1 Changying bundle -> delegate lossless to structured importer!
        if isinstance(item, dict) and item.get("schemaVersion") == 1 and isinstance(item.get("items"), list):
            importer = getattr(implementation, "_import_weekend_structured_bundle", None)
            if importer is None:
                raise HTTPException(500, "原生整包导入引擎未就绪")
            payload = dict(item)
            payload["dryRun"] = False
            payload["onConflict"] = on_conflict
            payload["skipHistory"] = True
            res = importer(payload, user, db, program_id=prog_id)
            imp_cnt = int(res.get("imported") or 0)
            blk_cnt = int(res.get("blocked") or 0)
            fail_cnt = int(res.get("failed") or 0)
            failed_count += fail_cnt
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
                        "action": str(sub_it.get("status") or "skipped").replace("imported", "installed"),
                        "coursewarePages": len((payload.get("courseware") or {}).get("pages") or []),
                        "nativeSchema": 1,
                        "message": str(sub_it.get("error") or ""),
                    }
                )
            db.commit()
            del payload, res
            gc.collect()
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

        if existing is not None:
            session_table = implementation.Base.metadata.tables["weekend_sessions"]
            if db.scalar(select(session_table.c.id).where(session_table.c.lesson_id == existing.id).limit(1)) is not None:
                raise HTTPException(409, "已有课堂记录的示范课不得覆盖")
            for model in (implementation.TeachingAdaptiveSession, implementation.TeachingAttempt, implementation.TeachingEssay):
                if db.scalar(select(model.id).where(model.lesson_id == existing.id).limit(1)) is not None:
                    raise HTTPException(409, "已有学习记录的示范课不得覆盖")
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
                published=is_free_demo,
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
                        "status": "approved" if is_free_demo else "draft",
                        "params": raw_params,
                        "approved": raw_params if is_free_demo else None,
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
                    status="approved" if is_free_demo else "draft",
                    params_json=_serialize_courseware_items(items),
                    approved_json=json.dumps(approved_pairs if is_free_demo else []),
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
        "programId": prog_id,
        "packTitle": str(manifest.get("title") or pack_code),
        "installedCount": installed_count,
        "overwrittenCount": overwritten_count,
        "skippedCount": skipped_count,
        "failedCount": failed_count,
        "lessons": summary_lessons,
        "nextUrl": "/v1/weekend-plan",
    }


def install_practice_pack_for_buyer(
    pack_code: str,
    *,
    buyer_user_id: int,
) -> dict[str, Any]:
    """Load and validate a practice resource pack without writing TeachingProgram/TeachingLesson/school_id."""
    manifest = load_pack_manifest(pack_code)
    if manifest is None:
        raise HTTPException(404, f"未找到练习资源包：{pack_code}")
    items = []
    for idx, lesson in enumerate(manifest.get("lessons") or [], start=1):
        items.append(
            {
                "unitNo": int(lesson.get("lessonNo") or idx),
                "title": str(lesson.get("title") or f"练习单元 {idx}"),
                "subject": str(lesson.get("subject") or manifest.get("subject") or ""),
                "practiceCount": len(lesson.get("practiceQuestions") or lesson.get("questions") or []),
            }
        )
    return {
        "ok": True,
        "buyerUserId": int(buyer_user_id),
        "packCode": pack_code,
        "title": str(manifest.get("title") or pack_code),
        "unitCount": len(items),
        "units": items,
        "wroteTeachingSchedule": False,
    }


__all__ = [
    "PACKS_ROOT",
    "install_pack_for_school",
    "install_practice_pack_for_buyer",
    "list_disk_packs",
    "load_pack_manifest",
]
