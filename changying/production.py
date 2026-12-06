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


def _reclaim_postgres_import_history(implementation) -> None:
    """Free dead undo snapshots on PostgreSQL startup so DiskFull never blocks login."""
    import logging
    from sqlalchemy import text
    engine = getattr(implementation, "engine", None)
    if engine is None:
        return
    dialect = str(getattr(engine.dialect, "name", "") or "").lower()
    if not dialect.startswith("postgres"):
        return
    log = logging.getLogger(__name__)
    try:
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            cnt = int(conn.execute(text("SELECT COUNT(*) FROM weekend_plan_import_history")).scalar() or 0)
            if cnt > 0:
                before = conn.execute(text("SELECT pg_database_size(current_database())")).scalar() or 0
                conn.execute(text("TRUNCATE TABLE weekend_plan_import_history"))
                for tbl in ("weekend_plan_import_history", "weekend_courseware", "audit_logs"):
                    try:
                        conn.execute(text(f"VACUUM {tbl}"))
                    except Exception:
                        pass
                after = conn.execute(text("SELECT pg_database_size(current_database())")).scalar() or 0
                log.warning(
                    "Reclaimed %d weekend_plan_import_history snapshots on startup: %.1fMB -> %.1fMB",
                    cnt, before / (1024 * 1024), after / (1024 * 1024),
                )
    except Exception:
        log.exception("Startup weekend_plan_import_history reclaim skipped")


def load_production_app() -> FastAPI:
    implementation = importlib.import_module(PRODUCTION_MODULE)
    _reclaim_postgres_import_history(implementation)
    apply_legacy_compatibility(implementation, asset_version=ASSET_VERSION)
    install_entry_policy(implementation.app)
    install_runtime_health(implementation.app)
    maybe_apply_one_time_migration(implementation)
    return implementation.app


app = load_production_app()

__all__ = ["ASSET_VERSION", "PRODUCTION_MODULE", "app", "load_production_app"]
