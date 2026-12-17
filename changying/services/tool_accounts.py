"""M1: 工具账号、购买方/自定使用者绑定、共享工具租户与时长包权益表结构。"""

from __future__ import annotations

import secrets
from datetime import datetime
from typing import Any

from fastapi import HTTPException
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Index,
    Integer,
    String,
    Table,
    UniqueConstraint,
    insert,
    select,
)

TOOL_TENANT_CODE = "changying_tool_tenant"
TOOL_TENANT_NAME = "长缨效率工具共享工作区"
TOOL_ROLES = frozenset({"buyer", "student", "introducer", "safety_officer"})
STAFF_ROLES = frozenset({"introducer", "safety_officer"})
DEFAULT_REFUND_RULE_VERSION = "v1.0"


def register_tool_account_tables(implementation: Any) -> dict[str, Table]:
    """Register M1/M2 tool account, buyer-learner, staff, time-pack and usage-session tables."""
    meta = implementation.Base.metadata
    tables: dict[str, Table] = {}

    if "tool_buyer_learners" in meta.tables:
        tables["buyer_learners"] = meta.tables["tool_buyer_learners"]
    else:
        tables["buyer_learners"] = Table(
            "tool_buyer_learners",
            meta,
            Column("id", Integer, primary_key=True),
            Column("school_id", Integer, nullable=False, index=True),
            Column("buyer_user_id", Integer, nullable=False, index=True),
            Column("learner_user_id", Integer, nullable=False, index=True),
            Column("nickname", String(100), nullable=False),
            Column("grade", Integer, nullable=True),
            Column("relation_label", String(40), nullable=False, default="监护人自定"),
            Column("active", Boolean, nullable=False, default=True),
            Column("created_at", DateTime, nullable=False, default=datetime.utcnow),
            UniqueConstraint("buyer_user_id", "learner_user_id", name="uq_tool_buyer_learner"),
        )

    if "tool_staff_profiles" in meta.tables:
        tables["staff_profiles"] = meta.tables["tool_staff_profiles"]
    else:
        tables["staff_profiles"] = Table(
            "tool_staff_profiles",
            meta,
            Column("id", Integer, primary_key=True),
            Column("school_id", Integer, nullable=False, index=True),
            Column("user_id", Integer, nullable=False, unique=True, index=True),
            Column("staff_role", String(32), nullable=False, index=True),
            Column("display_name", String(100), nullable=False),
            Column("active", Boolean, nullable=False, default=True),
            Column("created_at", DateTime, nullable=False, default=datetime.utcnow),
        )

    if "tool_time_packs" in meta.tables:
        tables["time_packs"] = meta.tables["tool_time_packs"]
    else:
        tables["time_packs"] = Table(
            "tool_time_packs",
            meta,
            Column("id", Integer, primary_key=True),
            Column("school_id", Integer, nullable=False, index=True),
            Column("buyer_user_id", Integer, nullable=False, index=True),
            Column("pack_code", String(64), nullable=False, index=True),
            Column("title", String(160), nullable=False),
            Column("total_units", Integer, nullable=False, default=0),
            Column("remaining_units", Integer, nullable=False, default=0),
            Column("paid_cents", Integer, nullable=False, default=0),
            Column("refundable_cents", Integer, nullable=False, default=0),
            Column("refund_rule_version", String(32), nullable=False, default=DEFAULT_REFUND_RULE_VERSION),
            Column("status", String(24), nullable=False, default="active", index=True),
            Column("expires_at", DateTime, nullable=True, index=True),
            Column("created_at", DateTime, nullable=False, default=datetime.utcnow),
            Column("updated_at", DateTime, nullable=False, default=datetime.utcnow),
            Index("ix_tool_time_packs_buyer_status", "buyer_user_id", "status"),
        )

    if "tool_usage_sessions" in meta.tables:
        tables["usage_sessions"] = meta.tables["tool_usage_sessions"]
    else:
        tables["usage_sessions"] = Table(
            "tool_usage_sessions",
            meta,
            Column("id", Integer, primary_key=True),
            Column("school_id", Integer, nullable=False, index=True),
            Column("buyer_user_id", Integer, nullable=False, index=True),
            Column("learner_user_id", Integer, nullable=False, index=True),
            Column("time_pack_id", Integer, nullable=True, index=True),
            Column("activity_id", Integer, nullable=True, index=True),
            Column("session_kind", String(40), nullable=False, default="self_study"),
            Column("units_consumed", Integer, nullable=False, default=1),
            Column("status", String(24), nullable=False, default="settled", index=True),
            Column("refund_rule_version", String(32), nullable=False, default=DEFAULT_REFUND_RULE_VERSION),
            Column("started_at", DateTime, nullable=False, default=datetime.utcnow),
            Column("ended_at", DateTime, nullable=True),
            Column("settled_at", DateTime, nullable=True),
            Column("created_at", DateTime, nullable=False, default=datetime.utcnow),
        )

    return tables


def ensure_tool_account_tables(db: Any, tables: dict[str, Table]) -> None:
    bind = db.get_bind()
    for tbl in tables.values():
        tbl.create(bind=bind, checkfirst=True)


def get_or_create_tool_tenant(db: Any, implementation: Any) -> Any:
    """Return the shared non-individual School tenant for tool users (no SchoolClass created)."""
    School = implementation.School
    tenant = db.scalar(select(School).where(School.code == TOOL_TENANT_CODE))
    if tenant is not None:
        if getattr(tenant, "individual", False):
            tenant.individual = False
            db.flush()
        return tenant
    tenant = School(
        name=TOOL_TENANT_NAME,
        code=TOOL_TENANT_CODE,
        active=True,
        individual=False,
    )
    db.add(tenant)
    db.flush()
    return tenant


def register_buyer(
    db: Any,
    implementation: Any,
    tables: dict[str, Table],
    *,
    username: str,
    password: str,
    name: str,
    agreed_terms: bool,
    agreed_children_privacy: bool,
) -> dict[str, Any]:
    """Register a standalone buyer account inside the shared tool tenant."""
    if not agreed_terms:
        raise HTTPException(400, "请先阅读并同意《用户协议》与《隐私政策》")
    if not agreed_children_privacy:
        raise HTTPException(400, "请先单独阅读并同意《儿童个人信息保护规则》")

    clean_username = (username or "").strip()
    clean_name = (name or "").strip()
    if not clean_name or len(clean_name) > 50:
        raise HTTPException(400, "请填写 1-50 字姓名")
    if not clean_username or len(clean_username) < 3 or len(clean_username) > 40:
        raise HTTPException(400, "账号长度需在 3-40 位之间")
    if not implementation.password_ok(password or ""):
        raise HTTPException(400, "密码至少8位，并同时包含字母和数字")

    User = implementation.User
    if db.scalar(select(User).where(User.username == clean_username)) is not None:
        raise HTTPException(409, "该账号已被使用")

    ensure_tool_account_tables(db, tables)
    tenant = get_or_create_tool_tenant(db, implementation)

    user = User(
        school_id=int(tenant.id),
        username=clean_username,
        password_hash=implementation.hash_password(password),
        name=clean_name,
        role="buyer",
        grade=None,
        active=True,
    )
    db.add(user)
    db.flush()

    sec = implementation.security_for(db, user)
    sec.must_change_password = False
    sec.password_changed_at = datetime.utcnow()
    implementation.audit(db, user, "tool.buyer.register", f"tenant={tenant.code}")
    db.commit()
    db.refresh(user)

    token = implementation.make_token(user, sec, False)
    return {
        "ok": True,
        "token": token,
        "buyer": {
            "userId": int(user.id),
            "username": user.username,
            "name": user.name,
            "role": user.role,
            "schoolId": int(user.school_id),
            "schoolIndividual": False,
        },
    }


def add_buyer_learner(
    db: Any,
    implementation: Any,
    tables: dict[str, Table],
    *,
    buyer: Any,
    nickname: str,
    grade: int | None = None,
    relation_label: str = "监护人自定",
    username: str | None = None,
    password: str | None = None,
) -> dict[str, Any]:
    """Create a buyer-defined learner account without creating any SchoolClass or ClassStudent."""
    clean_nick = (nickname or "").strip()
    if not clean_nick or len(clean_nick) > 50:
        raise HTTPException(400, "请填写 1-50 字使用者称呼")
    if grade is not None and not (1 <= int(grade) <= 9):
        raise HTTPException(400, "年级范围需在 1-9 之间")

    ensure_tool_account_tables(db, tables)
    User = implementation.User
    ParentStudent = implementation.ParentStudent

    clean_uname = (username or "").strip() or f"learner_{buyer.id}_{secrets.token_hex(4)}"
    if db.scalar(select(User).where(User.username == clean_uname)) is not None:
        raise HTTPException(409, "使用者账号已被占用")

    raw_pw = password or f"Tool{secrets.token_hex(4)}9"
    if not implementation.password_ok(raw_pw):
        raise HTTPException(400, "使用者密码至少8位，并同时包含字母和数字")

    learner = User(
        school_id=int(buyer.school_id),
        username=clean_uname,
        password_hash=implementation.hash_password(raw_pw),
        name=clean_nick,
        role="student",
        grade=int(grade) if grade is not None else None,
        active=True,
    )
    db.add(learner)
    db.flush()

    sec = implementation.security_for(db, learner)
    sec.must_change_password = False
    sec.password_changed_at = datetime.utcnow()

    # Reuse parent_students so guardian AI consent checks work without class_students.
    existing_ps = db.scalar(
        select(ParentStudent).where(
            ParentStudent.parent_id == int(buyer.id),
            ParentStudent.student_id == int(learner.id),
        )
    )
    if existing_ps is None:
        db.add(ParentStudent(parent_id=int(buyer.id), student_id=int(learner.id)))

    now = datetime.utcnow()
    db.execute(
        insert(tables["buyer_learners"]).values(
            school_id=int(buyer.school_id),
            buyer_user_id=int(buyer.id),
            learner_user_id=int(learner.id),
            nickname=clean_nick,
            grade=int(grade) if grade is not None else None,
            relation_label=(relation_label or "监护人自定").strip()[:40],
            active=True,
            created_at=now,
        )
    )
    implementation.audit(db, buyer, "tool.buyer.add_learner", f"learner_id={learner.id}")
    db.commit()

    return {
        "learnerUserId": int(learner.id),
        "username": learner.username,
        "nickname": clean_nick,
        "grade": int(grade) if grade is not None else None,
        "relationLabel": (relation_label or "监护人自定").strip()[:40],
        "role": "student",
        "schoolId": int(learner.school_id),
        "active": True,
    }


def list_buyer_learners(db: Any, tables: dict[str, Table], *, buyer_user_id: int) -> list[dict[str, Any]]:
    """List learners strictly isolated by buyer_user_id."""
    ensure_tool_account_tables(db, tables)
    tbl = tables["buyer_learners"]
    rows = db.execute(
        select(tbl)
        .where(tbl.c.buyer_user_id == int(buyer_user_id), tbl.c.active == True)
        .order_by(tbl.c.id.asc())
    ).all()
    return [
        {
            "id": int(r.id),
            "learnerUserId": int(r.learner_user_id),
            "nickname": r.nickname,
            "grade": r.grade,
            "relationLabel": r.relation_label,
            "active": bool(r.active),
            "createdAt": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


def list_buyer_time_packs(db: Any, tables: dict[str, Table], *, buyer_user_id: int) -> list[dict[str, Any]]:
    """List time packs owned by buyer_user_id."""
    ensure_tool_account_tables(db, tables)
    tbl = tables["time_packs"]
    rows = db.execute(
        select(tbl)
        .where(tbl.c.buyer_user_id == int(buyer_user_id))
        .order_by(tbl.c.id.desc())
    ).all()
    return [
        {
            "id": int(r.id),
            "packCode": r.pack_code,
            "title": r.title,
            "totalUnits": int(r.total_units or 0),
            "remainingUnits": int(r.remaining_units or 0),
            "paidCents": int(r.paid_cents or 0),
            "refundableCents": int(r.refundable_cents or 0),
            "refundRuleVersion": r.refund_rule_version,
            "status": r.status,
            "expiresAt": r.expires_at.isoformat() if r.expires_at else None,
        }
        for r in rows
    ]


def create_tool_staff(
    db: Any,
    implementation: Any,
    tables: dict[str, Table],
    *,
    username: str,
    password: str,
    display_name: str,
    staff_role: str,
) -> dict[str, Any]:
    """Create an introducer or safety_officer account in the shared tool tenant."""
    if staff_role not in STAFF_ROLES:
        raise HTTPException(400, "staff_role 仅支持 introducer 或 safety_officer")
    if not implementation.password_ok(password or ""):
        raise HTTPException(400, "密码至少8位，并同时包含字母和数字")

    ensure_tool_account_tables(db, tables)
    User = implementation.User
    if db.scalar(select(User).where(User.username == username)) is not None:
        raise HTTPException(409, "账号已被使用")

    tenant = get_or_create_tool_tenant(db, implementation)
    user = User(
        school_id=int(tenant.id),
        username=username,
        password_hash=implementation.hash_password(password),
        name=display_name,
        role=staff_role,
        grade=None,
        active=True,
    )
    db.add(user)
    db.flush()

    sec = implementation.security_for(db, user)
    sec.must_change_password = False
    sec.password_changed_at = datetime.utcnow()

    db.execute(
        insert(tables["staff_profiles"]).values(
            school_id=int(tenant.id),
            user_id=int(user.id),
            staff_role=staff_role,
            display_name=display_name,
            active=True,
            created_at=datetime.utcnow(),
        )
    )
    db.commit()
    db.refresh(user)
    return {
        "userId": int(user.id),
        "username": user.username,
        "role": user.role,
        "schoolId": int(user.school_id),
        "schoolIndividual": False,
    }


__all__ = [
    "DEFAULT_REFUND_RULE_VERSION",
    "STAFF_ROLES",
    "TOOL_ROLES",
    "TOOL_TENANT_CODE",
    "add_buyer_learner",
    "create_tool_staff",
    "ensure_tool_account_tables",
    "get_or_create_tool_tenant",
    "list_buyer_learners",
    "list_buyer_time_packs",
    "register_buyer",
    "register_tool_account_tables",
]
