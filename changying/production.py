"""Production application loader.

Render imports ``app:app`` and never needs to know which legacy implementation
is currently promoted. Change ``PRODUCTION_MODULE`` and ``ASSET_VERSION`` only
when a newer implementation has passed CI and is ready for production.
"""

from __future__ import annotations

import importlib

from fastapi import FastAPI

from changying.compat.legacy import apply_legacy_compatibility
from changying.ops.one_time_migrations import maybe_apply_one_time_migration
from changying.web.entry_policy import install_entry_policy
from changying.web.runtime_probe import install_runtime_health

PRODUCTION_MODULE = "app_v924"
ASSET_VERSION = "924"


def _reclaim_postgres_before_import() -> None:
    """Free dead undo snapshots BEFORE importing app_v924 so DiskFull never aborts startup or blocks login."""
    import logging
    import os
    from sqlalchemy import create_engine, text

    raw_url = os.getenv("DATABASE_URL", "")
    if not raw_url or not (raw_url.startswith("postgres://") or raw_url.startswith("postgresql://")):
        return
    if raw_url.startswith("postgres://"):
        url = raw_url.replace("postgres://", "postgresql+psycopg://", 1)
    elif "+psycopg" not in raw_url:
        url = raw_url.replace("postgresql://", "postgresql+psycopg://", 1)
    else:
        url = raw_url

    log = logging.getLogger(__name__)
    engine = None
    try:
        engine = create_engine(url, pool_pre_ping=True)
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            exists = conn.execute(text("SELECT to_regclass('public.weekend_plan_import_history')")).scalar()
            before = conn.execute(text("SELECT pg_database_size(current_database())")).scalar() or 0
            if exists:
                cnt = int(conn.execute(text("SELECT COUNT(*) FROM weekend_plan_import_history")).scalar() or 0)
                if cnt > 0:
                    conn.execute(text("TRUNCATE TABLE weekend_plan_import_history"))
                    log.warning("Pre-import truncated %d rows from weekend_plan_import_history", cnt)
            for tbl in ("weekend_plan_import_history", "weekend_courseware", "teaching_lessons", "audit_logs"):
                try:
                    if conn.execute(text("SELECT to_regclass(:t)"), {"t": f"public.{tbl}"}).scalar():
                        conn.execute(text(f"VACUUM {tbl}"))
                except Exception:
                    pass
            after = conn.execute(text("SELECT pg_database_size(current_database())")).scalar() or 0
            log.warning(
                "Pre-import Postgres storage check: %.1fMB -> %.1fMB",
                before / (1024 * 1024), after / (1024 * 1024),
            )
    except Exception:
        log.exception("Pre-import Postgres reclaim skipped")
    finally:
        if engine is not None:
            try:
                engine.dispose()
            except Exception:
                pass


def load_production_app() -> FastAPI:
    _reclaim_postgres_before_import()
    implementation = importlib.import_module(PRODUCTION_MODULE)
    implementation.Base.metadata.create_all(bind=implementation.engine)
    apply_legacy_compatibility(implementation, asset_version=ASSET_VERSION)
    implementation.Base.metadata.create_all(bind=implementation.engine)
    install_entry_policy(implementation.app)
    install_runtime_health(implementation.app)
    maybe_apply_one_time_migration(implementation)
    return implementation.app


app = load_production_app()

__all__ = ["ASSET_VERSION", "PRODUCTION_MODULE", "app", "load_production_app"]
