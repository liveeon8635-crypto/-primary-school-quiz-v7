# -*- coding: utf-8 -*-
"""changying/web/arena_self_study_views.py

超本级自学机制 - 路由与发奖处理
表结构：arena_self_study_logs (唯一键 school+student+subject+kind+key，含 reward_claimed)
路由：
  GET  /v1/student/arena/self-study/card
  POST /v1/student/arena/self-study/complete
  POST /v1/student/arena/self-study/ai-ask
  GET  /v1/student/arena/self-study/summary
集成发奖逻辑 helper: process_self_study_reward(...)
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, UniqueConstraint, select, update

from changying.services import arena_grade_profiles as agp
from changying.services import arena_points_core as pcore
from changying.services import arena_review_and_custom as arc
from changying.services import arena_self_study
from changying.services import arena_self_study_ai
from changying.services import chinese_arena_points as capts
from changying.services import english_arena_points as eapts
from changying.services import math_arena_points as mapts

logger = logging.getLogger(__name__)


_SELF_STUDY_META = MetaData()


def register_arena_self_study_table(implementation: Any = None) -> Table:
    """注册 arena_self_study_logs 表元数据 (使用独立 MetaData 避免污染 Base.metadata 导致全量清洗检查失败)."""
    if "arena_self_study_logs" not in _SELF_STUDY_META.tables:
        Table(
            "arena_self_study_logs",
            _SELF_STUDY_META,
            Column("id", Integer, primary_key=True),
            Column("school_id", Integer, nullable=False, index=True),
            Column("student_id", Integer, nullable=False, index=True),
            Column("subject", String(16), nullable=False, index=True),
            Column("target_kind", String(16), nullable=False),  # map | sprint
            Column("target_key", String(64), nullable=False),
            Column("target_name", String(120), nullable=False),
            Column("target_grade", Integer, nullable=False),
            Column("status", String(16), nullable=False, default="in_progress"),  # in_progress | completed
            Column("reward_claimed", Integer, nullable=False, default=0),  # 0: 未领, 1: 已领
            Column("completed_at", DateTime, nullable=True),
            Column("created_at", DateTime, nullable=False),
            Column("updated_at", DateTime, nullable=False),
            UniqueConstraint(
                "school_id", "student_id", "subject", "target_kind", "target_key",
                name="uq_arena_self_study_log_entry",
            ),
        )
    return _SELF_STUDY_META.tables["arena_self_study_logs"]


class CompleteSelfStudyBody(BaseModel):
    subject: str = Field(..., description="学科，如 数学/英语/语文")
    target_kind: str = Field(..., description="目标类型：map | sprint")
    target_key: str = Field(..., description="节点 key 或 sprint slug")
    target_grade: int | None = Field(None, description="目标年级")


class AiAskBody(BaseModel):
    subject: str
    target_kind: str = Field("map")
    target_key: str
    target_name: str | None = None
    target_grade: int | None = None
    prompt_kind: str = Field("life_example", description="life_example | why_step | common_pitfall | free")
    query: str = Field("", description="学生追问文本")


def get_subject_cfg(subject: str) -> pcore.SubjectPointsConfig:
    """按学科获取 PointsConfig."""
    s = str(subject).strip()
    if s in ("数学", "math"):
        return mapts._CFG
    if s in ("英语", "english"):
        return eapts._CFG
    return capts._CFG


def process_self_study_reward(
    implementation: Any,
    db: Any,
    user: Any,
    *,
    subject: str,
    target_kind: str,
    target_key: str,
) -> dict[str, Any]:
    """在测试通过分支触发超本级自学发奖.

    规则：
    若存在 status=='completed' 且 reward_claimed==0 的自学记录：
    调用 award_once(cfg, implementation, db, user, source="self_study", raw_points=2, ...)
    成功则置 reward_claimed=1。
    若已存在或上限截断或成功，均更新 reward_claimed=1，避免重复刷奖。
    """
    tbl = register_arena_self_study_table(implementation)
    arc.ensure_tables_on_session(db, tbl)

    subj_norm = "数学" if subject in ("数学", "math") else ("英语" if subject in ("英语", "english") else "语文")
    row = db.execute(
        select(tbl).where(
            tbl.c.school_id == int(user.school_id),
            tbl.c.student_id == int(user.id),
            tbl.c.subject == subj_norm,
            tbl.c.target_kind == target_kind,
            tbl.c.target_key == target_key,
        )
    ).first()

    if row is None or row.status != "completed" or int(row.reward_claimed or 0) != 0:
        return {"awarded": 0, "status": "no_pending_reward"}

    cfg = get_subject_cfg(subj_norm)
    idempotency_key = f"self_study:{subj_norm}:{target_kind}:{target_key}:{int(user.id)}"
    reason = f"超本级自学测试通过奖励·{row.target_name}"
    note = f"完成超本级自学导读并成功通过测试 ({subj_norm} {target_kind}:{target_key})"

    res = pcore.award_once(
        cfg=cfg,
        implementation=implementation,
        db=db,
        user=user,
        source="self_study",
        raw_points=2,
        reason=reason,
        note=note,
        idempotency_key=idempotency_key,
    )

    # 无论实际发放积分是多少（可能因触及上限为0，或已发放），标记 reward_claimed=1
    db.execute(
        update(tbl)
        .where(tbl.c.id == row.id)
        .values(reward_claimed=1, updated_at=datetime.utcnow())
    )
    return res


def install_arena_self_study_views(implementation: Any) -> APIRouter:
    """挂载超本级自学路由."""
    app = implementation.app
    if getattr(app.state, "arena_self_study_installed", False):
        return app.state.arena_self_study_router

    tbl = register_arena_self_study_table(implementation)
    current_user = implementation.current_user
    get_db = implementation.get_db
    need = implementation.need
    router = APIRouter()

    def _ensure(db: Any) -> None:
        arc.ensure_tables_on_session(db, tbl)

    @router.get("/v1/student/arena/self-study/card")
    def get_self_study_card(
        subject: str = Query(..., description="数学 / 英语 / 语文"),
        target_kind: str = Query(..., description="map / sprint"),
        target_key: str = Query(..., description="节点 key 或 sprint slug"),
        grade: int | None = Query(None, description="目标年级，缺省由系统推断"),
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "student")
        stu_grade = agp.detect_user_grade(implementation, db, u)
        if grade is None:
            if target_kind == "sprint":
                target_grade = agp.infer_grade_from_sprint_slug(target_key, stu_grade)
            else:
                target_grade = agp.infer_grade_from_node_key(target_key, stu_grade)
        else:
            target_grade = int(grade)

        card = arena_self_study.build_self_study_card(
            subject=subject,
            target_kind=target_kind,
            target_key=target_key,
            grade=target_grade,
            db=db,
            student_id=int(u.id),
        )

        # 查询该生历史自学记录（GET 读路由不执行建表 DDL，若表未初始化则优雅降级）
        row = None
        try:
            q_stmt = select(tbl).where(
                tbl.c.school_id == int(u.school_id),
                tbl.c.student_id == int(u.id),
                tbl.c.subject == subject,
                tbl.c.target_kind == target_kind,
                tbl.c.target_key == target_key,
            )
            if hasattr(db, "begin_nested"):
                with db.begin_nested():
                    row = db.execute(q_stmt).first()
            else:
                row = db.execute(q_stmt).first()
        except Exception:
            row = None

        card["studyStatus"] = row.status if row else "not_started"
        card["rewardClaimed"] = bool(row and row.reward_claimed)
        card["studentGrade"] = stu_grade
        return {"ok": True, "card": card}

    @router.post("/v1/student/arena/self-study/complete")
    def complete_self_study(
        body: CompleteSelfStudyBody,
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "student")
        _ensure(db)
        stu_grade = agp.detect_user_grade(implementation, db, u)
        target_grade = body.target_grade
        if target_grade is None:
            if body.target_kind == "sprint":
                target_grade = agp.infer_grade_from_sprint_slug(body.target_key, stu_grade)
            else:
                target_grade = agp.infer_grade_from_node_key(body.target_key, stu_grade)

        card = arena_self_study.build_self_study_card(
            subject=body.subject,
            target_kind=body.target_kind,
            target_key=body.target_key,
            grade=target_grade,
        )
        target_name = card.get("targetName") or body.target_key

        now = datetime.utcnow()
        row = db.execute(
            select(tbl).where(
                tbl.c.school_id == int(u.school_id),
                tbl.c.student_id == int(u.id),
                tbl.c.subject == body.subject,
                tbl.c.target_kind == body.target_kind,
                tbl.c.target_key == body.target_key,
            )
        ).first()

        if row is None:
            db.execute(
                tbl.insert().values(
                    school_id=int(u.school_id),
                    student_id=int(u.id),
                    subject=body.subject,
                    target_kind=body.target_kind,
                    target_key=body.target_key,
                    target_name=target_name,
                    target_grade=target_grade,
                    status="completed",
                    reward_claimed=0,
                    completed_at=now,
                    created_at=now,
                    updated_at=now,
                )
            )
        else:
            db.execute(
                update(tbl)
                .where(tbl.c.id == row.id)
                .values(
                    status="completed",
                    completed_at=now,
                    updated_at=now,
                )
            )
        db.commit()

        # 明确说明：仅点击完成自学不加分，通过后续测试才加分
        return {
            "ok": True,
            "status": "completed",
            "pointsAwarded": 0,
            "message": "已完成自学，快去挑战测试获取积分吧！",
        }

    @router.post("/v1/student/arena/self-study/ai-ask")
    def ai_ask_self_study(
        body: AiAskBody,
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "student")
        stu_grade = agp.detect_user_grade(implementation, db, u)
        target_grade = body.target_grade or stu_grade
        target_name = body.target_name or body.target_key

        result = arena_self_study_ai.ask_self_study_tutor(
            db=db,
            implementation=implementation,
            user=u,
            subject=body.subject,
            target_kind=body.target_kind,
            target_key=body.target_key,
            target_name=target_name,
            grade=target_grade,
            prompt_kind=body.prompt_kind,
            query=body.query,
        )
        return {"ok": True, **result}

    @router.get("/v1/student/arena/self-study/summary")
    def get_self_study_summary(
        subject: str | None = Query(None),
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "student")
        query = select(tbl).where(
            tbl.c.school_id == int(u.school_id),
            tbl.c.student_id == int(u.id),
        )
        if subject:
            query = query.where(tbl.c.subject == subject)
        try:
            if hasattr(db, "begin_nested"):
                with db.begin_nested():
                    rows = db.execute(query.order_by(tbl.c.updated_at.desc())).all()
            else:
                rows = db.execute(query.order_by(tbl.c.updated_at.desc())).all()
        except Exception:
            rows = []

        completed_count = sum(1 for r in rows if r.status == "completed")
        rewarded_count = sum(1 for r in rows if r.reward_claimed == 1)

        items = [
            {
                "id": r.id,
                "subject": r.subject,
                "targetKind": r.target_kind,
                "targetKey": r.target_key,
                "targetName": r.target_name,
                "targetGrade": r.target_grade,
                "status": r.status,
                "rewardClaimed": bool(r.reward_claimed),
                "completedAt": r.completed_at.isoformat() if r.completed_at else None,
                # 兼容蛇形命名
                "target_kind": r.target_kind,
                "target_key": r.target_key,
                "target_name": r.target_name,
                "target_grade": r.target_grade,
                "reward_claimed": int(r.reward_claimed or 0),
            }
            for r in rows
        ]

        return {
            "ok": True,
            "totalCount": len(rows),
            "completedCount": completed_count,
            "rewardedCount": rewarded_count,
            "items": items,
        }

    app.include_router(router)
    app.state.arena_self_study_installed = True
    app.state.arena_self_study_router = router
    return router
