"""M2: 按次计费（时长包 SKU、购买开通、单次核销、余额结转、按剩余退款与对账导出）。"""

from __future__ import annotations

import csv
import io
import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException
from sqlalchemy import (
    Column,
    DateTime,
    Index,
    Integer,
    String,
    Table,
    Text,
    insert,
    select,
    update,
)

from changying.services.tool_accounts import (
    DEFAULT_REFUND_RULE_VERSION,
    ensure_tool_account_tables,
    register_tool_account_tables,
)

# H3: 仅提供小额按次/时长包，严禁学期/年度/大额囤积形态。
MAX_SINGLE_PACK_UNITS = 10
MAX_SINGLE_PACK_CENTS = 20000

REFUND_RULES: dict[str, dict[str, str]] = {
    "v1.0": {
        "version": "v1.0",
        "formula": "pro_rata_remaining_units",
        "summary": "未用完次数按剩余比例原路退还（应退金额 = 实付金额 * 剩余次数 // 总次数），零手续费。",
    },
}

TOOL_TIME_PACK_SKUS: tuple[dict[str, Any], ...] = (
    {
        "packCode": "tp-1",
        "title": "单次体验时长包（30分钟）",
        "units": 1,
        "minutesPerUnit": 30,
        "priceCents": 1500,
        "validDays": 30,
        "summary": "单次结清、即买即用；未用可按剩余次数全额退费。",
    },
    {
        "packCode": "tp-5",
        "title": "5次轻量时长包（150分钟）",
        "units": 5,
        "minutesPerUnit": 30,
        "priceCents": 6900,
        "validDays": 60,
        "summary": "按次核销、余额可结转；未用次数按比例随时退费。",
    },
    {
        "packCode": "tp-10",
        "title": "10次常用时长包（300分钟）",
        "units": 10,
        "minutesPerUnit": 30,
        "priceCents": 12900,
        "validDays": 90,
        "summary": "按次结清、支持名下自定使用者共享核销；未用可退。",
    },
)

SKU_BY_CODE: dict[str, dict[str, Any]] = {s["packCode"]: s for s in TOOL_TIME_PACK_SKUS}


def utc_now() -> datetime:
    """Return timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def register_tool_billing_tables(implementation: Any) -> dict[str, Table]:
    """Register M1/M2 tables including immutable billing ledger."""
    tables = register_tool_account_tables(implementation)
    meta = implementation.Base.metadata

    if "tool_billing_ledger" in meta.tables:
        tables["billing_ledger"] = meta.tables["tool_billing_ledger"]
    else:
        tables["billing_ledger"] = Table(
            "tool_billing_ledger",
            meta,
            Column("id", Integer, primary_key=True),
            Column("school_id", Integer, nullable=False, index=True),
            Column("buyer_user_id", Integer, nullable=False, index=True),
            Column("time_pack_id", Integer, nullable=True, index=True),
            Column("usage_session_id", Integer, nullable=True, index=True),
            Column("tx_type", String(24), nullable=False, index=True),  # purchase | consume | carryover_out | carryover_in | refund
            Column("units_delta", Integer, nullable=False, default=0),
            Column("amount_cents", Integer, nullable=False, default=0),
            Column("refund_rule_version", String(32), nullable=False, default=DEFAULT_REFUND_RULE_VERSION),
            Column("ref_no", String(64), nullable=False, index=True),
            Column("note", Text, nullable=False, default=""),
            Column("created_at", DateTime(timezone=True), nullable=False, default=utc_now),
            Index("ix_tool_billing_ledger_buyer_tx", "buyer_user_id", "tx_type"),
        )

    return tables


def ensure_tool_billing_tables(db: Any, tables: dict[str, Table]) -> None:
    ensure_tool_account_tables(db, tables)
    bind = db.get_bind()
    tables["billing_ledger"].create(bind=bind, checkfirst=True)


def _calc_refundable_cents(paid_cents: int, remaining_units: int, total_units: int) -> int:
    if total_units <= 0 or remaining_units <= 0 or paid_cents <= 0:
        return 0
    return int((int(paid_cents) * int(remaining_units)) // int(total_units))


def _serialize_pack(row: Any) -> dict[str, Any]:
    exp = _as_utc(row.expires_at)
    return {
        "id": int(row.id),
        "packCode": row.pack_code,
        "title": row.title,
        "totalUnits": int(row.total_units or 0),
        "remainingUnits": int(row.remaining_units or 0),
        "paidCents": int(row.paid_cents or 0),
        "refundableCents": int(row.refundable_cents or 0),
        "refundRuleVersion": row.refund_rule_version,
        "status": row.status,
        "expiresAt": exp.isoformat() if exp else None,
    }


def purchase_time_pack(
    db: Any,
    tables: dict[str, Table],
    *,
    buyer: Any,
    pack_code: str,
    payment_ref: str = "",
) -> dict[str, Any]:
    """Purchase and activate a small time-pack for buyer_user_id."""
    sku = SKU_BY_CODE.get((pack_code or "").strip())
    if sku is None:
        raise HTTPException(404, "未找到对应的时长包商品")
    if int(sku["units"]) > MAX_SINGLE_PACK_UNITS or int(sku["priceCents"]) > MAX_SINGLE_PACK_CENTS:
        raise HTTPException(400, "超出单次/小额时长包合规上限")

    ensure_tool_billing_tables(db, tables)
    now = utc_now()
    expires_at = now + timedelta(days=int(sku["validDays"]))
    units = int(sku["units"])
    price_cents = int(sku["priceCents"])
    ref_no = (payment_ref or "").strip() or f"TP-{now.strftime('%Y%m%d%H%M%S')}-{secrets.token_hex(3).upper()}"

    res = db.execute(
        insert(tables["time_packs"]).values(
            school_id=int(buyer.school_id),
            buyer_user_id=int(buyer.id),
            pack_code=sku["packCode"],
            title=sku["title"],
            total_units=units,
            remaining_units=units,
            paid_cents=price_cents,
            refundable_cents=price_cents,
            refund_rule_version=DEFAULT_REFUND_RULE_VERSION,
            status="active",
            expires_at=expires_at,
            created_at=now,
            updated_at=now,
        )
    )
    pack_id = int(res.inserted_primary_key[0])

    db.execute(
        insert(tables["billing_ledger"]).values(
            school_id=int(buyer.school_id),
            buyer_user_id=int(buyer.id),
            time_pack_id=pack_id,
            usage_session_id=None,
            tx_type="purchase",
            units_delta=units,
            amount_cents=price_cents,
            refund_rule_version=DEFAULT_REFUND_RULE_VERSION,
            ref_no=ref_no,
            note=f"购买开通 {sku['title']}",
            created_at=now,
        )
    )
    db.commit()
    row = db.execute(select(tables["time_packs"]).where(tables["time_packs"].c.id == pack_id)).first()
    return {"ok": True, "refNo": ref_no, "timePack": _serialize_pack(row)}


def _resolve_buyer_for_learner(db: Any, tables: dict[str, Table], learner_user_id: int) -> int:
    bl = tables["buyer_learners"]
    row = db.execute(
        select(bl).where(bl.c.learner_user_id == int(learner_user_id), bl.c.active == True)
    ).first()
    if row is None:
        raise HTTPException(403, "该使用者尚未绑定有效购买方")
    return int(row.buyer_user_id)


def consume_usage_session(
    db: Any,
    tables: dict[str, Table],
    *,
    actor: Any,
    learner_user_id: int | None = None,
    units: int = 1,
    session_kind: str = "self_study",
    activity_id: int | None = None,
    time_pack_id: int | None = None,
) -> dict[str, Any]:
    """Settle one usage session atomically by deducting from buyer's active time packs."""
    if int(units) <= 0 or int(units) > 5:
        raise HTTPException(400, "单次核销次数需在 1-5 次之间")

    ensure_tool_billing_tables(db, tables)
    role = getattr(actor, "role", None)
    if role == "buyer":
        buyer_user_id = int(actor.id)
        if learner_user_id is None:
            raise HTTPException(400, "请指定本次使用的自定使用者")
        bl = tables["buyer_learners"]
        own = db.execute(
            select(bl).where(
                bl.c.buyer_user_id == buyer_user_id,
                bl.c.learner_user_id == int(learner_user_id),
                bl.c.active == True,
            )
        ).first()
        if own is None:
            raise HTTPException(403, "仅可为本购买方名下的自定使用者核销")
        target_learner_id = int(learner_user_id)
    elif role in ("student", "safety_officer"):
        if role == "safety_officer":
            if learner_user_id is None:
                raise HTTPException(400, "现场核销必须指定使用者")
            target_learner_id = int(learner_user_id)
        else:
            target_learner_id = int(actor.id)
        buyer_user_id = _resolve_buyer_for_learner(db, tables, target_learner_id)
    else:
        raise HTTPException(403, "无权发起时长核销")

    now = utc_now()
    tp = tables["time_packs"]
    q = (
        select(tp)
        .where(
            tp.c.buyer_user_id == buyer_user_id,
            tp.c.status == "active",
            tp.c.remaining_units >= int(units),
        )
        .order_by(tp.c.expires_at.asc(), tp.c.id.asc())
    )
    if time_pack_id is not None:
        q = q.where(tp.c.id == int(time_pack_id))

    candidates = db.execute(q).all()
    chosen = None
    for row in candidates:
        exp = _as_utc(row.expires_at)
        if exp is not None and exp <= now:
            continue
        chosen = row
        break

    if chosen is None:
        raise HTTPException(402, "有效时长包余额不足，请先开通或结转后再使用")

    new_remaining = int(chosen.remaining_units) - int(units)
    old_refundable = int(chosen.refundable_cents)
    new_refundable = _calc_refundable_cents(int(chosen.paid_cents), new_remaining, int(chosen.total_units))
    consumed_cents = old_refundable - new_refundable
    new_status = "exhausted" if new_remaining == 0 else "active"

    upd = db.execute(
        update(tp)
        .where(tp.c.id == int(chosen.id), tp.c.remaining_units == int(chosen.remaining_units))
        .values(
            remaining_units=new_remaining,
            refundable_cents=new_refundable,
            status=new_status,
            updated_at=now,
        )
    )
    if upd.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "并发核销冲突，请重试")

    sess_res = db.execute(
        insert(tables["usage_sessions"]).values(
            school_id=int(chosen.school_id),
            buyer_user_id=buyer_user_id,
            learner_user_id=target_learner_id,
            time_pack_id=int(chosen.id),
            activity_id=int(activity_id) if activity_id is not None else None,
            session_kind=(session_kind or "self_study")[:40],
            units_consumed=int(units),
            status="settled",
            refund_rule_version=chosen.refund_rule_version,
            started_at=now,
            ended_at=now,
            settled_at=now,
            created_at=now,
        )
    )
    session_id = int(sess_res.inserted_primary_key[0])
    ref_no = f"USE-{session_id}-{secrets.token_hex(2).upper()}"

    db.execute(
        insert(tables["billing_ledger"]).values(
            school_id=int(chosen.school_id),
            buyer_user_id=buyer_user_id,
            time_pack_id=int(chosen.id),
            usage_session_id=session_id,
            tx_type="consume",
            units_delta=-int(units),
            amount_cents=consumed_cents,
            refund_rule_version=chosen.refund_rule_version,
            ref_no=ref_no,
            note=f"单次使用结清（{session_kind}，核销 {units} 次）",
            created_at=now,
        )
    )
    db.commit()
    updated_pack = db.execute(select(tp).where(tp.c.id == int(chosen.id))).first()
    return {
        "ok": True,
        "usageSessionId": session_id,
        "refNo": ref_no,
        "unitsConsumed": int(units),
        "consumedCents": consumed_cents,
        "timePack": _serialize_pack(updated_pack),
    }


def carryover_time_pack(
    db: Any,
    tables: dict[str, Table],
    *,
    buyer: Any,
    pack_id: int,
    extend_days: int = 30,
) -> dict[str, Any]:
    """Carry over remaining units & refundable balance of a pack into a new active pack."""
    if not (1 <= int(extend_days) <= 90):
        raise HTTPException(400, "结转有效期需在 1-90 天之间")

    ensure_tool_billing_tables(db, tables)
    tp = tables["time_packs"]
    old = db.execute(select(tp).where(tp.c.id == int(pack_id))).first()
    if old is None:
        raise HTTPException(404, "未找到时长包")
    if int(old.buyer_user_id) != int(buyer.id):
        raise HTTPException(403, "无权操作他人时长包")
    if old.status not in ("active", "expired") or int(old.remaining_units or 0) <= 0:
        raise HTTPException(400, "当前时长包无可用余额可结转")

    now = utc_now()
    rem_units = int(old.remaining_units)
    rem_cents = int(old.refundable_cents)
    new_exp = now + timedelta(days=int(extend_days))
    ref_no = f"CO-{pack_id}-{secrets.token_hex(2).upper()}"

    upd = db.execute(
        update(tp)
        .where(tp.c.id == int(old.id), tp.c.remaining_units == rem_units)
        .values(
            remaining_units=0,
            refundable_cents=0,
            status="carried_over",
            updated_at=now,
        )
    )
    if upd.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "并发状态冲突，请重试")

    new_res = db.execute(
        insert(tp).values(
            school_id=int(old.school_id),
            buyer_user_id=int(buyer.id),
            pack_code=old.pack_code,
            title=f"{old.title}（结转）",
            total_units=rem_units,
            remaining_units=rem_units,
            paid_cents=rem_cents,
            refundable_cents=rem_cents,
            refund_rule_version=old.refund_rule_version,
            status="active",
            expires_at=new_exp,
            created_at=now,
            updated_at=now,
        )
    )
    new_pack_id = int(new_res.inserted_primary_key[0])

    db.execute(
        insert(tables["billing_ledger"]).values(
            school_id=int(old.school_id),
            buyer_user_id=int(buyer.id),
            time_pack_id=int(old.id),
            usage_session_id=None,
            tx_type="carryover_out",
            units_delta=-rem_units,
            amount_cents=0,
            refund_rule_version=old.refund_rule_version,
            ref_no=ref_no,
            note=f"余额结转转出至新包 #{new_pack_id}",
            created_at=now,
        )
    )
    db.execute(
        insert(tables["billing_ledger"]).values(
            school_id=int(old.school_id),
            buyer_user_id=int(buyer.id),
            time_pack_id=new_pack_id,
            usage_session_id=None,
            tx_type="carryover_in",
            units_delta=rem_units,
            amount_cents=0,
            refund_rule_version=old.refund_rule_version,
            ref_no=ref_no,
            note=f"承接原包 #{old.id} 剩余 {rem_units} 次",
            created_at=now,
        )
    )
    db.commit()
    new_row = db.execute(select(tp).where(tp.c.id == new_pack_id)).first()
    return {
        "ok": True,
        "refNo": ref_no,
        "previousPackId": int(old.id),
        "newPack": _serialize_pack(new_row),
    }


def refund_time_pack(
    db: Any,
    tables: dict[str, Table],
    *,
    buyer: Any,
    pack_id: int,
    reason: str = "购买方申请按剩余退费",
) -> dict[str, Any]:
    """Refund remaining balance strictly according to pack's refund_rule_version (H6)."""
    ensure_tool_billing_tables(db, tables)
    tp = tables["time_packs"]
    row = db.execute(select(tp).where(tp.c.id == int(pack_id))).first()
    if row is None:
        raise HTTPException(404, "未找到时长包")
    if int(row.buyer_user_id) != int(buyer.id):
        raise HTTPException(403, "无权退费他人时长包")
    if row.status in ("refunded", "carried_over") or int(row.remaining_units or 0) <= 0:
        raise HTTPException(400, "当前时长包无可退剩余次数")

    rem_units = int(row.remaining_units)
    expected_refund = _calc_refundable_cents(int(row.paid_cents), rem_units, int(row.total_units))
    refund_cents = int(row.refundable_cents) if int(row.refundable_cents) == expected_refund else expected_refund
    rule_ver = row.refund_rule_version or DEFAULT_REFUND_RULE_VERSION
    now = utc_now()
    ref_no = f"RF-{pack_id}-{secrets.token_hex(2).upper()}"

    upd = db.execute(
        update(tp)
        .where(tp.c.id == int(row.id), tp.c.remaining_units == rem_units)
        .values(
            remaining_units=0,
            refundable_cents=0,
            status="refunded",
            updated_at=now,
        )
    )
    if upd.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "并发退费冲突，请重试")

    db.execute(
        insert(tables["billing_ledger"]).values(
            school_id=int(row.school_id),
            buyer_user_id=int(buyer.id),
            time_pack_id=int(row.id),
            usage_session_id=None,
            tx_type="refund",
            units_delta=-rem_units,
            amount_cents=-refund_cents,
            refund_rule_version=rule_ver,
            ref_no=ref_no,
            note=f"{reason[:120]}（按规则 {rule_ver} 退回剩余 {rem_units} 次）",
            created_at=now,
        )
    )
    db.commit()
    return {
        "ok": True,
        "refNo": ref_no,
        "packId": int(row.id),
        "refundedUnits": rem_units,
        "refundedCents": refund_cents,
        "refundRuleVersion": rule_ver,
        "refundRule": REFUND_RULES.get(rule_ver, REFUND_RULES[DEFAULT_REFUND_RULE_VERSION]),
    }


def reconcile_buyer_billing(db: Any, tables: dict[str, Table], *, buyer_user_id: int) -> dict[str, Any]:
    """Reconcile purchase, consumption, refund and remaining refundable balance for buyer."""
    ensure_tool_billing_tables(db, tables)
    ledger_rows = db.execute(
        select(tables["billing_ledger"])
        .where(tables["billing_ledger"].c.buyer_user_id == int(buyer_user_id))
        .order_by(tables["billing_ledger"].c.id.asc())
    ).all()
    pack_rows = db.execute(
        select(tables["time_packs"])
        .where(tables["time_packs"].c.buyer_user_id == int(buyer_user_id))
        .order_by(tables["time_packs"].c.id.asc())
    ).all()

    purchased_cents = sum(int(r.amount_cents) for r in ledger_rows if r.tx_type == "purchase")
    consumed_cents = sum(int(r.amount_cents) for r in ledger_rows if r.tx_type == "consume")
    refunded_cents = sum(abs(int(r.amount_cents)) for r in ledger_rows if r.tx_type == "refund")
    remaining_refundable_cents = sum(int(p.refundable_cents or 0) for p in pack_rows if p.status in ("active", "expired"))
    remaining_units = sum(int(p.remaining_units or 0) for p in pack_rows if p.status in ("active", "expired"))

    balanced = (purchased_cents - consumed_cents - refunded_cents) == remaining_refundable_cents
    return {
        "buyerUserId": int(buyer_user_id),
        "purchasedCents": purchased_cents,
        "consumedCents": consumed_cents,
        "refundedCents": refunded_cents,
        "remainingRefundableCents": remaining_refundable_cents,
        "remainingUnits": remaining_units,
        "balanced": balanced,
        "refundRuleVersions": sorted({r.refund_rule_version for r in ledger_rows} or {DEFAULT_REFUND_RULE_VERSION}),
        "ledgerCount": len(ledger_rows),
    }


def export_buyer_ledger(
    db: Any,
    tables: dict[str, Table],
    *,
    buyer_user_id: int,
    fmt: str = "json",
) -> tuple[str, str]:
    """Export auditable billing ledger with refund rule version snapshots (H6)."""
    ensure_tool_billing_tables(db, tables)
    rows = db.execute(
        select(tables["billing_ledger"])
        .where(tables["billing_ledger"].c.buyer_user_id == int(buyer_user_id))
        .order_by(tables["billing_ledger"].c.id.asc())
    ).all()
    items = [
        {
            "id": int(r.id),
            "refNo": r.ref_no,
            "txType": r.tx_type,
            "timePackId": r.time_pack_id,
            "usageSessionId": r.usage_session_id,
            "unitsDelta": int(r.units_delta),
            "amountCents": int(r.amount_cents),
            "refundRuleVersion": r.refund_rule_version,
            "refundRuleFormula": REFUND_RULES.get(r.refund_rule_version, {}).get("formula", ""),
            "note": r.note,
            "createdAt": _as_utc(r.created_at).isoformat() if r.created_at else None,
        }
        for r in rows
    ]
    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.DictWriter(
            buf,
            fieldnames=[
                "id",
                "refNo",
                "txType",
                "timePackId",
                "usageSessionId",
                "unitsDelta",
                "amountCents",
                "refundRuleVersion",
                "refundRuleFormula",
                "note",
                "createdAt",
            ],
        )
        writer.writeheader()
        writer.writerows(items)
        return "text/csv; charset=utf-8", buf.getvalue()
    return "application/json; charset=utf-8", json.dumps(
        {
            "buyerUserId": int(buyer_user_id),
            "refundRules": REFUND_RULES,
            "reconcile": reconcile_buyer_billing(db, tables, buyer_user_id=buyer_user_id),
            "entries": items,
        },
        ensure_ascii=False,
    )


__all__ = [
    "MAX_SINGLE_PACK_CENTS",
    "MAX_SINGLE_PACK_UNITS",
    "REFUND_RULES",
    "SKU_BY_CODE",
    "TOOL_TIME_PACK_SKUS",
    "carryover_time_pack",
    "consume_usage_session",
    "ensure_tool_billing_tables",
    "export_buyer_ledger",
    "purchase_time_pack",
    "reconcile_buyer_billing",
    "refund_time_pack",
    "register_tool_billing_tables",
]
