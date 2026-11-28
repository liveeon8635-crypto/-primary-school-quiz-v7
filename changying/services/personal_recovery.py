"""个人免费版自助安全恢复码（无外部短信/邮件依赖的密码找回兜底）.

注册成功时生成 8 位字母+数字一次性恢复码，库内仅保存 SHA-256 摘要；
忘记密码时凭账号 + 恢复码重置密码并自动轮换新恢复码。
"""
from __future__ import annotations

from datetime import datetime
import hashlib
import hmac
import secrets
from typing import Any

from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, insert, select, update

from changying.services.arena_review_and_custom import ensure_tables_on_session

_RECOVERY_META = MetaData()
_RECOVERY_TABLE = Table(
    "personal_recovery_codes",
    _RECOVERY_META,
    Column("id", Integer, primary_key=True),
    Column("user_id", Integer, nullable=False, index=True),
    Column("code_hash", String(64), nullable=False),
    Column("created_at", DateTime, nullable=False),
    Column("used_at", DateTime, nullable=True),
)

_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _hash_code(user_id: int, code: str) -> str:
    norm = "".join(ch for ch in str(code or "").upper() if ch.isalnum())
    return hashlib.sha256(f"{int(user_id)}:{norm}".encode("utf-8")).hexdigest()


def issue_recovery_code(db: Any, user_id: int) -> str:
    """作废旧未使用恢复码并签发新的 8 位安全恢复码."""
    ensure_tables_on_session(db, _RECOVERY_TABLE)
    now = datetime.utcnow()
    db.execute(
        update(_RECOVERY_TABLE)
        .where(_RECOVERY_TABLE.c.user_id == int(user_id), _RECOVERY_TABLE.c.used_at.is_(None))
        .values(used_at=now)
    )
    raw = "".join(secrets.choice(_ALPHABET) for _ in range(8))
    db.execute(
        insert(_RECOVERY_TABLE).values(
            user_id=int(user_id),
            code_hash=_hash_code(int(user_id), raw),
            created_at=now,
            used_at=None,
        )
    )
    db.commit()
    return raw


def verify_and_rotate_recovery_code(db: Any, user_id: int, raw_code: str) -> str | None:
    """校验恢复码；成功则作废并签发新恢复码，失败返回 None."""
    ensure_tables_on_session(db, _RECOVERY_TABLE)
    rows = db.execute(
        select(_RECOVERY_TABLE)
        .where(_RECOVERY_TABLE.c.user_id == int(user_id), _RECOVERY_TABLE.c.used_at.is_(None))
        .order_by(_RECOVERY_TABLE.c.id.desc())
        .limit(5)
    ).all()
    candidate = _hash_code(int(user_id), raw_code)
    matched = any(hmac.compare_digest(str(r.code_hash), candidate) for r in rows)
    if not matched:
        return None
    return issue_recovery_code(db, int(user_id))
