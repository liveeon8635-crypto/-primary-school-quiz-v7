"""M2: /api/tool/billing/* 时长包目录、购买、单次核销、结转、按剩余退费与对账导出接口。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field

from changying.services.tool_accounts import DEFAULT_REFUND_RULE_VERSION
from changying.services.tool_billing import (
    REFUND_RULES,
    TOOL_TIME_PACK_SKUS,
    carryover_time_pack,
    consume_usage_session,
    export_buyer_ledger,
    purchase_time_pack,
    reconcile_buyer_billing,
    refund_time_pack,
    register_tool_billing_tables,
)


class PurchaseTimePackBody(BaseModel):
    pack_code: str = Field(..., min_length=2, max_length=64)
    payment_ref: str = Field(default="", max_length=64)


class ConsumeSessionBody(BaseModel):
    learner_user_id: int | None = None
    units: int = Field(default=1, ge=1, le=5)
    session_kind: str = Field(default="self_study", max_length=40)
    activity_id: int | None = None
    time_pack_id: int | None = None


class CarryoverBody(BaseModel):
    extend_days: int = Field(default=30, ge=1, le=90)


class RefundBody(BaseModel):
    reason: str = Field(default="购买方申请按剩余退费", max_length=120)


def install_tool_billing_views(implementation: Any) -> Any:
    app = implementation.app
    if getattr(app.state, "tool_billing_views_installed", False):
        return app

    tables = register_tool_billing_tables(implementation)
    router = APIRouter(prefix="/api/tool/billing")
    current_user = implementation.current_user
    get_db = implementation.get_db
    need = implementation.need

    @router.get("/catalog")
    def api_billing_catalog():
        return {
            "timePacks": list(TOOL_TIME_PACK_SKUS),
            "refundRuleVersion": DEFAULT_REFUND_RULE_VERSION,
            "refundRule": REFUND_RULES[DEFAULT_REFUND_RULE_VERSION],
            "settlementMode": "per_use",
        }

    @router.post("/packs/purchase")
    def api_purchase_pack(
        body: PurchaseTimePackBody,
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "buyer")
        return purchase_time_pack(
            db,
            tables,
            buyer=u,
            pack_code=body.pack_code,
            payment_ref=body.payment_ref,
        )

    @router.post("/sessions/consume")
    def api_consume_session(
        body: ConsumeSessionBody,
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "buyer", "student")
        return consume_usage_session(
            db,
            tables,
            actor=u,
            learner_user_id=body.learner_user_id,
            units=body.units,
            session_kind=body.session_kind,
            activity_id=body.activity_id,
            time_pack_id=body.time_pack_id,
        )

    @router.post("/packs/{pack_id}/carryover")
    def api_carryover_pack(
        pack_id: int,
        body: CarryoverBody,
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "buyer")
        return carryover_time_pack(
            db,
            tables,
            buyer=u,
            pack_id=pack_id,
            extend_days=body.extend_days,
        )

    @router.post("/packs/{pack_id}/refund")
    def api_refund_pack(
        pack_id: int,
        body: RefundBody,
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "buyer")
        return refund_time_pack(
            db,
            tables,
            buyer=u,
            pack_id=pack_id,
            reason=body.reason,
        )

    @router.get("/reconcile")
    def api_reconcile_billing(u: Any = Depends(current_user), db: Any = Depends(get_db)):
        need(u, "buyer")
        return reconcile_buyer_billing(db, tables, buyer_user_id=int(u.id))

    @router.get("/ledger/export")
    def api_export_ledger(
        fmt: str = "json",
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "buyer")
        media_type, payload = export_buyer_ledger(db, tables, buyer_user_id=int(u.id), fmt=fmt)
        headers = {}
        if fmt == "csv":
            headers["Content-Disposition"] = 'attachment; filename="tool_billing_ledger.csv"'
        return Response(content=payload, media_type=media_type, headers=headers)

    app.include_router(router)
    app.state.tool_billing_views_installed = True
    return app


__all__ = ["install_tool_billing_views"]
