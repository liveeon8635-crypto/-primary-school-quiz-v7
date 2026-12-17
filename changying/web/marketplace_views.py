"""Marketplace catalog, teacher billing/redeem APIs & operator code batch console."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import desc, select, update

from changying.security.login_rate import BoundedLoginRateLimiter, LoginRateLimitExceeded
from changying.services.billing_ai_router import platform_ai_config
from changying.services.courseware_pack_installer import install_pack_for_school, list_disk_packs
from changying.services.marketplace_billing import (
    AI_CREDIT_TIERS,
    DEFAULT_CATALOG_PACKS,
    LEGACY_SEMESTER_PACK_CODES,
    ensure_marketplace_tables,
    generate_redeem_batch,
    get_or_create_wallet,
    redeem_code_atomic,
    register_marketplace_tables,
)
from changying.services.tool_billing import TOOL_TIME_PACK_SKUS


class RedeemCodeBody(BaseModel):
    code: str = ""


class BillingPreferenceBody(BaseModel):
    prefer_platform_credits: bool = True


class PackInstallBody(BaseModel):
    on_conflict: str = "skip"
    programId: int | None = None
    lessonKeys: list[str] | None = None
    dryRun: bool = False
    receipt: str | None = None


class GenerateBatchBody(BaseModel):
    code_type: str = "ai_credit"
    quantity: int = 10
    pack_code: str | None = None
    credit_points: int = 500
    entitlement_valid_days: int | None = None
    expires_in_days: int = 180
    channel_tag: str = "wechat_direct"
    unit_price_cents: int = 3900
    note: str = ""


def install_marketplace_views(implementation: Any) -> Any:
    app = implementation.app
    if getattr(app.state, "marketplace_views_installed", False):
        return app

    tables = register_marketplace_tables(implementation)
    router = APIRouter()
    current_user = implementation.current_user
    get_db = implementation.get_db
    need = implementation.need
    commercial_operator = implementation.commercial_operator

    # Brute-force protection: max 8 failed attempts per IP or school in 15 minutes.
    redeem_limiter = BoundedLoginRateLimiter(max_attempts=8, window_seconds=900)

    @router.get("/public/storefront/catalog")
    def public_storefront_catalog(db: Any = Depends(get_db)):
        ensure_marketplace_tables(db, tables)
        rows = db.execute(
            select(tables["packs"]).where(tables["packs"].c.active == True).order_by(tables["packs"].c.price_cents.asc())
        ).all()
        packs = [
            {
                "packCode": r.pack_code,
                "title": r.title,
                "subject": r.subject,
                "grade": int(r.grade or 0),
                "semester": r.semester,
                "priceCents": int(r.price_cents or 0),
                "lessonCount": int(r.lesson_count or 0),
                "summary": r.summary,
            }
            for r in rows
            if r.pack_code not in LEGACY_SEMESTER_PACK_CODES
        ]
        if not packs:
            packs = [dict(p) for p in DEFAULT_CATALOG_PACKS if p.get("packCode") not in LEGACY_SEMESTER_PACK_CODES]
        disk_packs = list_disk_packs()
        known_codes = {p["packCode"] for p in packs}
        for p in packs:
            dp = disk_packs.get(p["packCode"])
            p["readyLessonsOnDisk"] = int(dp["readyLessonsOnDisk"]) if dp else 0
            p["freeDemo"] = bool(dp["freeDemo"]) if dp else False
        for code, dp in disk_packs.items():
            if code not in known_codes and code not in LEGACY_SEMESTER_PACK_CODES:
                packs.insert(0, dp)
        for p in packs:
            g = int(p.get("grade") or 0)
            p.setdefault("stage", "junior" if g >= 7 else "primary")
        return {
            "packs": packs,
            "timePacks": list(TOOL_TIME_PACK_SKUS),
            "aiCreditTiers": list(AI_CREDIT_TIERS),
            "platformAiAvailable": platform_ai_config()["available"],
        }

    @router.get("/teacher/billing/overview")
    def teacher_billing_overview(user: Any = Depends(current_user), db: Any = Depends(get_db)):
        need(user, "teacher", "admin")
        school_id = int(user.school_id)
        wallet = get_or_create_wallet(db, tables, school_id)
        ents = db.execute(
            select(tables["entitlements"])
            .where(tables["entitlements"].c.school_id == school_id)
            .order_by(desc(tables["entitlements"].c.granted_at))
        ).all()
        logs = db.execute(
            select(tables["ledger"])
            .where(tables["ledger"].c.school_id == school_id)
            .order_by(desc(tables["ledger"].c.id))
            .limit(20)
        ).all()
        ai_cfg = db.scalar(
            select(implementation.SchoolAIConfig).where(implementation.SchoolAIConfig.school_id == school_id)
        )
        return {
            "wallet": {
                "balancePoints": int(wallet.balance_points),
                "totalRecharged": int(wallet.total_recharged),
                "totalConsumed": int(wallet.total_consumed),
                "preferPlatformCredits": bool(wallet.prefer_platform_credits),
                "platformAvailable": platform_ai_config()["available"],
            },
            "entitlements": [
                {
                    "packCode": e.pack_code,
                    "source": e.source,
                    "grantedAt": e.granted_at.isoformat() if e.granted_at else None,
                    "expiresAt": e.expires_at.isoformat() if e.expires_at else None,
                }
                for e in ents
            ],
            "recentLedger": [
                {
                    "id": int(l.id),
                    "deltaPoints": int(l.delta_points),
                    "balanceAfter": int(l.balance_after),
                    "txType": l.tx_type,
                    "feature": l.feature,
                    "refCode": l.ref_code,
                    "note": l.note,
                    "createdAt": l.created_at.isoformat() if l.created_at else None,
                }
                for l in logs
            ],
            "byoKeyConfigured": bool(ai_cfg and getattr(ai_cfg, "api_key_cipher", "")),
        }

    @router.post("/teacher/billing/redeem")
    def teacher_billing_redeem(
        body: RedeemCodeBody,
        request: Request,
        user: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(user, "teacher", "admin")
        school_id = int(user.school_id)
        ip = request.client.host if request.client else "unknown"
        rate_key = f"redeem:{school_id}:{ip}"
        try:
            redeem_limiter.check(rate_key)
        except LoginRateLimitExceeded:
            raise HTTPException(429, "兑换尝试过于频繁，请 15 分钟后再试")

        try:
            result = redeem_code_atomic(
                db,
                tables,
                raw_code=body.code,
                school_id=school_id,
                user_id=int(user.id),
            )
            redeem_limiter.clear(rate_key)
            # If credits were added and platform AI is enabled, ensure SchoolAIConfig.enabled=True
            # while keeping allow_student_data=False intact for guardian consent compliance.
            if result.get("addedPoints", 0) > 0 and platform_ai_config()["available"]:
                try:
                    ai_cfg = implementation.ai_config_for(db, school_id, create=True)
                    if ai_cfg is not None and not ai_cfg.enabled:
                        ai_cfg.enabled = True
                        db.commit()
                except Exception:
                    db.rollback()
            return result
        except HTTPException:
            redeem_limiter.failure(rate_key)
            raise

    @router.put("/teacher/billing/preferences")
    def teacher_billing_preferences(
        body: BillingPreferenceBody,
        user: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(user, "teacher", "admin")
        school_id = int(user.school_id)
        get_or_create_wallet(db, tables, school_id)
        db.execute(
            update(tables["wallets"])
            .where(tables["wallets"].c.school_id == school_id)
            .values(prefer_platform_credits=bool(body.prefer_platform_credits), updated_at=datetime.utcnow())
        )
        db.commit()
        return {"ok": True, "preferPlatformCredits": bool(body.prefer_platform_credits)}

    @router.get("/teacher/store/packs/{pack_code}/install-options")
    def teacher_pack_install_options(pack_code: str, user: Any = Depends(current_user),
                                     db: Any = Depends(get_db)):
        from changying.services.courseware_pack_installer import pack_install_options

        need(user, "teacher", "admin")
        return pack_install_options(implementation, db, tables, user, pack_code)

    @router.post("/teacher/store/packs/{pack_code}/install")
    def teacher_install_courseware_pack(
        pack_code: str,
        body: PackInstallBody = PackInstallBody(),
        user: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(user, "teacher", "admin")
        try:
            return install_pack_for_school(
                implementation,
                db,
                tables,
                user,
                pack_code,
                on_conflict=body.on_conflict,
                program_id=body.programId,
                lesson_keys=body.lessonKeys,
                dry_run=body.dryRun,
                receipt=body.receipt,
            )
        except HTTPException:
            raise
        except Exception as exc:
            import logging
            logging.getLogger(__name__).exception("install_pack_for_school failed for pack=%s", pack_code)
            try:
                db.rollback()
            except Exception:
                pass
            raise HTTPException(500, f"安装异常（{type(exc).__name__}）：{str(exc)[:240]}") from exc

    @router.post("/teacher/store/reclaim-storage")
    def teacher_reclaim_courseware_storage(
        user: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        """Reclaim Postgres/SQLite disk space occupied by historical import undo snapshots."""
        need(user, "teacher", "admin")
        from sqlalchemy import text
        try:
            db.rollback()
        except Exception:
            pass
        engine = getattr(implementation, "engine", None) or db.get_bind()
        dialect = str(getattr(engine.dialect, "name", "") or "").lower()
        before_mb = None
        after_mb = None
        cleared_rows = 0
        top_tables: list[dict[str, Any]] = []
        try:
            with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
                if dialect.startswith("postgres"):
                    before_bytes = conn.execute(text("SELECT pg_database_size(current_database())")).scalar()
                    before_mb = round((before_bytes or 0) / (1024 * 1024), 1)
                    try:
                        cleared_rows = int(conn.execute(text("SELECT COUNT(*) FROM weekend_plan_import_history")).scalar() or 0)
                        conn.execute(text("TRUNCATE TABLE weekend_plan_import_history"))
                    except Exception:
                        pass
                    for tbl in ("weekend_plan_import_history", "weekend_courseware", "teaching_questions"):
                        try:
                            conn.execute(text(f"VACUUM {tbl}"))
                        except Exception:
                            pass
                    after_bytes = conn.execute(text("SELECT pg_database_size(current_database())")).scalar()
                    after_mb = round((after_bytes or 0) / (1024 * 1024), 1)
                    try:
                        rows = conn.execute(text(
                            "SELECT relname, pg_total_relation_size(relid) AS sz "
                            "FROM pg_catalog.pg_statio_user_tables ORDER BY sz DESC LIMIT 5"
                        )).all()
                        top_tables = [{"table": str(r[0]), "mb": round((r[1] or 0) / (1024 * 1024), 1)} for r in rows]
                    except Exception:
                        pass
                else:
                    try:
                        cleared_rows = int(conn.execute(text("SELECT COUNT(*) FROM weekend_plan_import_history")).scalar() or 0)
                        conn.execute(text("DELETE FROM weekend_plan_import_history"))
                    except Exception:
                        pass
                    try:
                        conn.execute(text("VACUUM"))
                    except Exception:
                        pass
        except Exception as exc:
            raise HTTPException(500, f"空间清理失败（{type(exc).__name__}）：{str(exc)[:200]}") from exc
        freed_mb = round(max(0.0, (before_mb or 0.0) - (after_mb or 0.0)), 1) if (before_mb is not None and after_mb is not None) else None
        return {
            "ok": True,
            "dialect": dialect,
            "clearedSnapshots": cleared_rows,
            "beforeMB": before_mb,
            "afterMB": after_mb,
            "freedMB": freed_mb,
            "topTables": top_tables,
        }

    @router.post("/operator/redeem-batches/generate")
    def operator_generate_redeem_batch(
        body: GenerateBatchBody,
        _ok: bool = Depends(commercial_operator),
        db: Any = Depends(get_db),
    ):
        return generate_redeem_batch(
            db,
            tables,
            code_type=body.code_type,
            quantity=body.quantity,
            pack_code=body.pack_code,
            credit_points=body.credit_points,
            entitlement_valid_days=body.entitlement_valid_days,
            expires_in_days=body.expires_in_days,
            channel_tag=body.channel_tag,
            unit_price_cents=body.unit_price_cents,
            note=body.note,
        )

    @router.get("/operator/redeem-batches")
    def operator_list_redeem_batches(
        _ok: bool = Depends(commercial_operator),
        db: Any = Depends(get_db),
    ):
        ensure_marketplace_tables(db, tables)
        rows = db.execute(select(tables["batches"]).order_by(desc(tables["batches"].c.id)).limit(50)).all()
        return {
            "batches": [
                {
                    "id": int(r.id),
                    "batchNo": r.batch_no,
                    "codeType": r.code_type,
                    "packCode": r.pack_code,
                    "creditPoints": int(r.credit_points or 0),
                    "quantity": int(r.quantity or 0),
                    "redeemedCount": int(r.redeemed_count or 0),
                    "channelTag": r.channel_tag,
                    "unitPriceCents": int(r.unit_price_cents or 0),
                    "expiresAt": r.expires_at.isoformat() if r.expires_at else None,
                    "createdAt": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
            ]
        }

    @router.post("/operator/redeem-batches/{batch_id}/void-unused")
    def operator_void_unused_batch(
        batch_id: int,
        _ok: bool = Depends(commercial_operator),
        db: Any = Depends(get_db),
    ):
        ensure_marketplace_tables(db, tables)
        res = db.execute(
            update(tables["codes"])
            .where(tables["codes"].c.batch_id == batch_id, tables["codes"].c.status == "unused")
            .values(status="voided")
        )
        db.commit()
        return {"ok": True, "voidedCount": int(res.rowcount or 0)}

    app.include_router(router)
    app.state.marketplace_views_installed = True
    return router


__all__ = ["install_marketplace_views"]
