"""Courseware pack entitlements, official AI credit wallet & 16-char cryptographic redeem codes."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta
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
    Text,
    UniqueConstraint,
    insert,
    select,
    update,
)

# Unambiguous 32-char alphabet (excludes 0/O/1/I).
REDEEM_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
PREFIX_BY_TYPE = {
    "courseware_pack": "CP",
    "ai_credit": "AC",
    "combo_bundle": "CB",
}

VISION_FEATURES = {
    "homework_parse_vision",
    "homework_notice_vision",
    "homework_help_vision",
    "weekend_written_precheck_ocr",
}
HEAVY_TEXT_FEATURES = {
    "weekend_courseware",
    "weekend_lesson_draft",
    "weekend_report",
    "weekend_report_suggest",
    "weekend_practice",
    "weekend_written_score",
}

DEFAULT_CATALOG_PACKS: tuple[dict[str, Any], ...] = (
    {
        "packCode": "single-subject-semester",
        "title": "单科一学期 6/7 阶互动课件整包（语/数/英任选）",
        "subject": "语数英任选",
        "grade": 0,
        "semester": "2026-2027",
        "priceCents": 29900,
        "lessonCount": 16,
        "summary": "16 节完整互动大屏课件 + 场景插画 + 双语音朗读 + 随堂自测，一键装课直接开讲。",
    },
    {
        "packCode": "single-grade-all-subjects",
        "title": "单年级语数英全科一学期互动课件包",
        "subject": "语数英全科",
        "grade": 0,
        "semester": "2026-2027",
        "priceCents": 79900,
        "lessonCount": 48,
        "summary": "单年级语文阅读/写作 + 数学思维 + 英语同步完整学期互动课件整包，赠 500 点体验算力。",
    },
    {
        "packCode": "studio-all-grades-semester",
        "title": "个体工作室 1-6 年级全科一学期畅享包",
        "subject": "全年级全科",
        "grade": 0,
        "semester": "2026-2027",
        "priceCents": 148000,
        "lessonCount": 240,
        "summary": "覆盖小学 1-6 年级核心学期互动大屏课件，适配晚托+周末班个体老师，赠 1,500 点官方算力。",
    },
    {
        "packCode": "school-all-grades-annual",
        "title": "社区托管机构 1-6 年级全科年度赋能包",
        "subject": "全年级全科",
        "grade": 0,
        "semester": "年度全套",
        "priceCents": 298000,
        "lessonCount": 480,
        "summary": "含春秋两季全套互动课件、多师协作与专属品牌战报海报位，赠 3,500 点官方算力。",
    },
)

AI_CREDIT_TIERS: tuple[dict[str, Any], ...] = (
    {"tierCode": "ac-500", "title": "轻享体验卡", "points": 500, "priceCents": 3900},
    {"tierCode": "ac-1500", "title": "月度主力卡", "points": 1500, "priceCents": 9900},
    {"tierCode": "ac-3500", "title": "学期常用卡", "points": 3500, "priceCents": 19900},
    {"tierCode": "ac-7500", "title": "工作室畅用卡", "points": 7500, "priceCents": 39900},
    {"tierCode": "ac-14000", "title": "机构大额卡", "points": 14000, "priceCents": 69900},
)


def feature_credit_cost(feature: str, has_images: bool = False) -> int:
    """Return official AI credit point cost for a feature call."""
    if feature == "connection_test":
        return 0
    if has_images or feature in VISION_FEATURES:
        return 5
    if feature in HEAVY_TEXT_FEATURES:
        return 3
    return 1


def _redeem_secret() -> bytes:
    raw = os.getenv("REDEEM_CODE_HMAC_SECRET") or os.getenv("JWT_SECRET") or "changying-redeem-dev-secret"
    return raw.encode("utf-8")


def normalize_redeem_code(raw: str) -> str:
    return "".join(ch for ch in (raw or "").upper() if ch.isalnum())


def format_redeem_code(normalized: str) -> str:
    return "-".join(normalized[i : i + 4] for i in range(0, len(normalized), 4))


def mask_redeem_code(normalized: str) -> str:
    if len(normalized) != 16:
        return "****-****-****-****"
    return f"{normalized[:4]}-****-****-{normalized[-4:]}"


def hash_redeem_code(normalized: str) -> str:
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _crc_two_chars(first14: str) -> str:
    digest = hmac.new(_redeem_secret(), f"redeem-crc:{first14}".encode("utf-8"), hashlib.sha256).digest()
    return REDEEM_ALPHABET[digest[0] % 32] + REDEEM_ALPHABET[digest[1] % 32]


def generate_redeem_code(code_type: str) -> str:
    prefix = PREFIX_BY_TYPE.get(code_type)
    if not prefix:
        raise ValueError(f"Unsupported code_type: {code_type}")
    body12 = "".join(secrets.choice(REDEEM_ALPHABET) for _ in range(12))
    first14 = prefix + body12
    return format_redeem_code(first14 + _crc_two_chars(first14))


def verify_redeem_code_format(raw: str) -> str:
    """Validate 16-char alphabet + 2-char HMAC checksum before hitting DB."""
    norm = normalize_redeem_code(raw)
    if len(norm) != 16 or any(ch not in REDEEM_ALPHABET for ch in norm):
        raise HTTPException(400, "卡密格式有误，请输入 16 位字母数字兑换码")
    if norm[:2] not in PREFIX_BY_TYPE.values():
        raise HTTPException(400, "卡密前缀无效，请核对后重试")
    if norm[14:] != _crc_two_chars(norm[:14]):
        raise HTTPException(400, "卡密校验位有误，请检查是否输错字符")
    return norm


def register_marketplace_tables(implementation: Any) -> dict[str, Table]:
    meta = implementation.Base.metadata
    tables: dict[str, Table] = {}

    if "official_courseware_packs" in meta.tables:
        tables["packs"] = meta.tables["official_courseware_packs"]
    else:
        tables["packs"] = Table(
            "official_courseware_packs",
            meta,
            Column("id", Integer, primary_key=True),
            Column("pack_code", String(64), nullable=False, unique=True),
            Column("title", String(160), nullable=False),
            Column("subject", String(40), nullable=False, default="全科"),
            Column("grade", Integer, nullable=False, default=0),
            Column("semester", String(40), nullable=False, default=""),
            Column("price_cents", Integer, nullable=False, default=0),
            Column("lesson_count", Integer, nullable=False, default=0),
            Column("summary", Text, nullable=False, default=""),
            Column("bundle_storage_ref", String(255), nullable=False, default=""),
            Column("active", Boolean, nullable=False, default=True),
            Column("created_at", DateTime, nullable=False, default=datetime.utcnow),
        )

    if "school_pack_entitlements" in meta.tables:
        tables["entitlements"] = meta.tables["school_pack_entitlements"]
    else:
        tables["entitlements"] = Table(
            "school_pack_entitlements",
            meta,
            Column("id", Integer, primary_key=True),
            Column("school_id", Integer, nullable=False, index=True),
            Column("pack_code", String(64), nullable=False),
            Column("source", String(32), nullable=False, default="redeem_code"),
            Column("granted_at", DateTime, nullable=False, default=datetime.utcnow),
            Column("expires_at", DateTime, nullable=True),
            UniqueConstraint("school_id", "pack_code", name="uq_school_pack_entitlement"),
        )

    if "school_ai_credit_wallets" in meta.tables:
        tables["wallets"] = meta.tables["school_ai_credit_wallets"]
    else:
        tables["wallets"] = Table(
            "school_ai_credit_wallets",
            meta,
            Column("id", Integer, primary_key=True),
            Column("school_id", Integer, nullable=False, unique=True, index=True),
            Column("balance_points", Integer, nullable=False, default=0),
            Column("total_recharged", Integer, nullable=False, default=0),
            Column("total_consumed", Integer, nullable=False, default=0),
            Column("prefer_platform_credits", Boolean, nullable=False, default=True),
            Column("updated_at", DateTime, nullable=False, default=datetime.utcnow),
        )

    if "school_ai_credit_ledger" in meta.tables:
        tables["ledger"] = meta.tables["school_ai_credit_ledger"]
    else:
        tables["ledger"] = Table(
            "school_ai_credit_ledger",
            meta,
            Column("id", Integer, primary_key=True),
            Column("school_id", Integer, nullable=False, index=True),
            Column("user_id", Integer, nullable=True),
            Column("delta_points", Integer, nullable=False),
            Column("balance_after", Integer, nullable=False),
            Column("tx_type", String(32), nullable=False),
            Column("feature", String(64), nullable=False, default=""),
            Column("ref_code", String(64), nullable=False, default=""),
            Column("note", String(255), nullable=False, default=""),
            Column("created_at", DateTime, nullable=False, default=datetime.utcnow),
        )

    if "redeem_code_batches" in meta.tables:
        tables["batches"] = meta.tables["redeem_code_batches"]
    else:
        tables["batches"] = Table(
            "redeem_code_batches",
            meta,
            Column("id", Integer, primary_key=True),
            Column("batch_no", String(40), nullable=False, unique=True),
            Column("code_type", String(24), nullable=False),
            Column("pack_code", String(64), nullable=True),
            Column("credit_points", Integer, nullable=False, default=0),
            Column("entitlement_valid_days", Integer, nullable=True),
            Column("quantity", Integer, nullable=False, default=1),
            Column("redeemed_count", Integer, nullable=False, default=0),
            Column("channel_tag", String(60), nullable=False, default=""),
            Column("unit_price_cents", Integer, nullable=False, default=0),
            Column("expires_at", DateTime, nullable=False),
            Column("note", Text, nullable=False, default=""),
            Column("created_by", String(80), nullable=False, default="commercial_operator"),
            Column("created_at", DateTime, nullable=False, default=datetime.utcnow),
        )

    if "redeem_codes" in meta.tables:
        tables["codes"] = meta.tables["redeem_codes"]
    else:
        tables["codes"] = Table(
            "redeem_codes",
            meta,
            Column("id", Integer, primary_key=True),
            Column("batch_id", Integer, nullable=False),
            Column("code_hash", String(64), nullable=False, unique=True),
            Column("code_masked", String(24), nullable=False),
            Column("code_type", String(24), nullable=False),
            Column("pack_code", String(64), nullable=True),
            Column("credit_points", Integer, nullable=False, default=0),
            Column("entitlement_valid_days", Integer, nullable=True),
            Column("status", String(20), nullable=False, default="unused"),
            Column("expires_at", DateTime, nullable=False),
            Column("redeemed_school_id", Integer, nullable=True, index=True),
            Column("redeemed_user_id", Integer, nullable=True),
            Column("redeemed_at", DateTime, nullable=True),
            Column("created_at", DateTime, nullable=False, default=datetime.utcnow),
            Index("ix_redeem_codes_batch_status", "batch_id", "status"),
        )

    return tables


def ensure_marketplace_tables(db: Any, tables: dict[str, Table]) -> None:
    bind = db.get_bind()
    for tbl in tables.values():
        tbl.create(bind=bind, checkfirst=True)


def get_or_create_wallet(db: Any, tables: dict[str, Table], school_id: int) -> Any:
    ensure_marketplace_tables(db, tables)
    wallets = tables["wallets"]
    row = db.execute(select(wallets).where(wallets.c.school_id == school_id)).first()
    if row is not None:
        return row
    now = datetime.utcnow()
    db.execute(
        insert(wallets).values(
            school_id=school_id,
            balance_points=0,
            total_recharged=0,
            total_consumed=0,
            prefer_platform_credits=True,
            updated_at=now,
        )
    )
    db.flush()
    return db.execute(select(wallets).where(wallets.c.school_id == school_id)).first()


def reserve_platform_credits(
    db: Any,
    tables: dict[str, Table],
    school_id: int,
    user_id: int | None,
    feature: str,
    has_images: bool = False,
) -> tuple[bool, int, int]:
    """Atomically deduct platform AI credits. Returns (deducted, cost, balance_after)."""
    cost = feature_credit_cost(feature, has_images=has_images)
    wallet = get_or_create_wallet(db, tables, school_id)
    if not wallet.prefer_platform_credits:
        return False, cost, int(wallet.balance_points)
    if cost == 0:
        return True, 0, int(wallet.balance_points)

    wallets = tables["wallets"]
    now = datetime.utcnow()
    res = db.execute(
        update(wallets)
        .where(wallets.c.school_id == school_id, wallets.c.balance_points >= cost)
        .values(
            balance_points=wallets.c.balance_points - cost,
            total_consumed=wallets.c.total_consumed + cost,
            updated_at=now,
        )
    )
    if int(res.rowcount or 0) != 1:
        return False, cost, int(wallet.balance_points)

    fresh = db.execute(select(wallets.c.balance_points).where(wallets.c.school_id == school_id)).first()
    bal = int(fresh[0]) if fresh else 0
    db.execute(
        insert(tables["ledger"]).values(
            school_id=school_id,
            user_id=user_id,
            delta_points=-cost,
            balance_after=bal,
            tx_type="ai_consume",
            feature=feature[:64],
            ref_code="",
            note=f"官方国产合规模型调用（{feature}）",
            created_at=now,
        )
    )
    db.commit()
    return True, cost, bal


def refund_platform_credits(
    db: Any,
    tables: dict[str, Table],
    school_id: int,
    user_id: int | None,
    feature: str,
    cost: int,
    reason: str = "",
) -> int:
    """Refund reserved credits when upstream AI call fails or times out."""
    if cost <= 0:
        return 0
    ensure_marketplace_tables(db, tables)
    wallets = tables["wallets"]
    now = datetime.utcnow()
    db.execute(
        update(wallets)
        .where(wallets.c.school_id == school_id)
        .values(
            balance_points=wallets.c.balance_points + cost,
            total_consumed=wallets.c.total_consumed - cost,
            updated_at=now,
        )
    )
    fresh = db.execute(select(wallets.c.balance_points).where(wallets.c.school_id == school_id)).first()
    bal = int(fresh[0]) if fresh else cost
    db.execute(
        insert(tables["ledger"]).values(
            school_id=school_id,
            user_id=user_id,
            delta_points=cost,
            balance_after=bal,
            tx_type="ai_error_refund",
            feature=feature[:64],
            ref_code="",
            note=(reason or "上游模型异常自动冲正退点")[:255],
            created_at=now,
        )
    )
    db.commit()
    return bal


def generate_redeem_batch(
    db: Any,
    tables: dict[str, Table],
    *,
    code_type: str,
    quantity: int,
    pack_code: str | None = None,
    credit_points: int = 0,
    entitlement_valid_days: int | None = None,
    expires_in_days: int = 180,
    channel_tag: str = "wechat_direct",
    unit_price_cents: int = 0,
    note: str = "",
    created_by: str = "commercial_operator",
) -> dict[str, Any]:
    """Generate a batch of 16-char codes, storing ONLY SHA-256 digests in DB."""
    if code_type not in PREFIX_BY_TYPE:
        raise HTTPException(400, "无效的卡密类型")
    if quantity < 1 or quantity > 500:
        raise HTTPException(400, "单批生成数量必须在 1 到 500 之间")
    if code_type in {"courseware_pack", "combo_bundle"} and not (pack_code or "").strip():
        raise HTTPException(400, "课件包或组合包卡密必须指定 pack_code")
    if code_type in {"ai_credit", "combo_bundle"} and int(credit_points or 0) <= 0:
        raise HTTPException(400, "算力码或组合包卡密必须指定正整数 credit_points")

    ensure_marketplace_tables(db, tables)
    now = datetime.utcnow()
    expires_at = now + timedelta(days=max(1, min(int(expires_in_days or 180), 1095)))
    batch_no = f"BATCH-{now.strftime('%Y%m%d%H%M%S')}-{secrets.token_hex(2).upper()}"
    res = db.execute(
        insert(tables["batches"]).values(
            batch_no=batch_no,
            code_type=code_type,
            pack_code=(pack_code or "").strip() or None,
            credit_points=max(0, int(credit_points or 0)),
            entitlement_valid_days=entitlement_valid_days,
            quantity=quantity,
            redeemed_count=0,
            channel_tag=(channel_tag or "")[:60],
            unit_price_cents=max(0, int(unit_price_cents or 0)),
            expires_at=expires_at,
            note=(note or "")[:500],
            created_by=created_by[:80],
            created_at=now,
        )
    )
    batch_id = int(res.inserted_primary_key[0])

    plain_codes: list[str] = []
    for _ in range(quantity):
        code_fmt = generate_redeem_code(code_type)
        norm = normalize_redeem_code(code_fmt)
        db.execute(
            insert(tables["codes"]).values(
                batch_id=batch_id,
                code_hash=hash_redeem_code(norm),
                code_masked=mask_redeem_code(norm),
                code_type=code_type,
                pack_code=(pack_code or "").strip() or None,
                credit_points=max(0, int(credit_points or 0)),
                entitlement_valid_days=entitlement_valid_days,
                status="unused",
                expires_at=expires_at,
                created_at=now,
            )
        )
        plain_codes.append(code_fmt)
    db.commit()
    return {
        "ok": True,
        "batchId": batch_id,
        "batchNo": batch_no,
        "codeType": code_type,
        "quantity": quantity,
        "expiresAt": expires_at.isoformat(),
        "codes": plain_codes,
    }


def redeem_code_atomic(
    db: Any,
    tables: dict[str, Table],
    *,
    raw_code: str,
    school_id: int,
    user_id: int,
) -> dict[str, Any]:
    """Atomically redeem a 16-char code with zero double-spend possibility."""
    norm = verify_redeem_code_format(raw_code)
    code_hash = hash_redeem_code(norm)
    ensure_marketplace_tables(db, tables)
    codes = tables["codes"]
    now = datetime.utcnow()

    # Single-statement atomic claim prevents concurrent double-spend.
    claim = db.execute(
        update(codes)
        .where(
            codes.c.code_hash == code_hash,
            codes.c.status == "unused",
            codes.c.expires_at > now,
        )
        .values(
            status="redeemed",
            redeemed_school_id=school_id,
            redeemed_user_id=user_id,
            redeemed_at=now,
        )
    )
    if int(claim.rowcount or 0) != 1:
        existing = db.execute(select(codes).where(codes.c.code_hash == code_hash)).first()
        if existing is None:
            raise HTTPException(404, "兑换码不存在，请核对后重试")
        if existing.status == "redeemed":
            raise HTTPException(409, "该兑换码已被核销，不可重复使用")
        if existing.status == "voided":
            raise HTTPException(410, "该兑换码已作废")
        raise HTTPException(410, "该兑换码已过期")

    row = db.execute(select(codes).where(codes.c.code_hash == code_hash)).first()
    db.execute(
        update(tables["batches"])
        .where(tables["batches"].c.id == int(row.batch_id))
        .values(redeemed_count=tables["batches"].c.redeemed_count + 1)
    )

    added_points = int(row.credit_points or 0)
    balance_after = 0
    if added_points > 0:
        get_or_create_wallet(db, tables, school_id)
        wallets = tables["wallets"]
        db.execute(
            update(wallets)
            .where(wallets.c.school_id == school_id)
            .values(
                balance_points=wallets.c.balance_points + added_points,
                total_recharged=wallets.c.total_recharged + added_points,
                updated_at=now,
            )
        )
        fresh = db.execute(select(wallets.c.balance_points).where(wallets.c.school_id == school_id)).first()
        balance_after = int(fresh[0]) if fresh else added_points
        db.execute(
            insert(tables["ledger"]).values(
                school_id=school_id,
                user_id=user_id,
                delta_points=added_points,
                balance_after=balance_after,
                tx_type="redeem_recharge",
                feature="redeem_code",
                ref_code=row.code_masked,
                note=f"卡密核销充值 +{added_points} 点",
                created_at=now,
            )
        )
    else:
        w = get_or_create_wallet(db, tables, school_id)
        balance_after = int(w.balance_points)

    unlocked_pack = None
    if row.pack_code:
        ent = tables["entitlements"]
        exp = now + timedelta(days=int(row.entitlement_valid_days)) if row.entitlement_valid_days else None
        old_ent = db.execute(
            select(ent).where(ent.c.school_id == school_id, ent.c.pack_code == row.pack_code)
        ).first()
        if old_ent is None:
            db.execute(
                insert(ent).values(
                    school_id=school_id,
                    pack_code=row.pack_code,
                    source="redeem_code",
                    granted_at=now,
                    expires_at=exp,
                )
            )
        else:
            if row.entitlement_valid_days:
                base_dt = old_ent.expires_at if (old_ent.expires_at and old_ent.expires_at > now) else now
                exp = base_dt + timedelta(days=int(row.entitlement_valid_days))
            db.execute(
                update(ent)
                .where(ent.c.id == int(old_ent.id))
                .values(granted_at=now, expires_at=exp)
            )
        unlocked_pack = row.pack_code

    db.commit()
    return {
        "ok": True,
        "codeType": row.code_type,
        "codeMasked": row.code_masked,
        "addedPoints": added_points,
        "unlockedPack": unlocked_pack,
        "balancePoints": balance_after,
    }


__all__ = [
    "AI_CREDIT_TIERS",
    "DEFAULT_CATALOG_PACKS",
    "REDEEM_ALPHABET",
    "ensure_marketplace_tables",
    "feature_credit_cost",
    "format_redeem_code",
    "generate_redeem_batch",
    "generate_redeem_code",
    "get_or_create_wallet",
    "hash_redeem_code",
    "mask_redeem_code",
    "normalize_redeem_code",
    "redeem_code_atomic",
    "refund_platform_credits",
    "register_marketplace_tables",
    "reserve_platform_credits",
    "verify_redeem_code_format",
]
