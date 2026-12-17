"""M9/M10/K4: /api/tool/ops/dashboard 与 /api/tool/compliance/reports/* 接口。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field

from changying.services.tool_accounts import DEFAULT_REFUND_RULE_VERSION
from changying.services.tool_compliance import (
    compute_ops_dashboard,
    export_compliance_reports,
    generate_controllability_report,
    register_tool_compliance_tables,
)


class GenerateReportBody(BaseModel):
    teaching_ratio_threshold: float = Field(default=0.15, ge=0.0, le=1.0)
    cluster_threshold: int = Field(default=0, ge=0)
    ai_near_answer_threshold: float = Field(default=0.20, ge=0.0, le=1.0)
    frontend_refund_rule_version: str = Field(default=DEFAULT_REFUND_RULE_VERSION, max_length=32)


def install_tool_compliance_views(implementation: Any) -> Any:
    app = implementation.app
    if getattr(app.state, "tool_compliance_views_installed", False):
        return app

    tables = register_tool_compliance_tables(implementation)
    router = APIRouter(prefix="/api/tool")
    current_user = implementation.current_user
    get_db = implementation.get_db
    need = implementation.need

    @router.get("/ops/dashboard")
    def api_ops_dashboard(u: Any = Depends(current_user), db: Any = Depends(get_db)):
        need(u, "admin", "safety_officer", "introducer")
        return compute_ops_dashboard(db, tables)

    @router.post("/compliance/reports/generate")
    def api_generate_compliance_report(
        body: GenerateReportBody,
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "admin", "safety_officer", "introducer")
        return generate_controllability_report(
            db,
            tables,
            teaching_ratio_threshold=body.teaching_ratio_threshold,
            cluster_threshold=body.cluster_threshold,
            ai_near_answer_threshold=body.ai_near_answer_threshold,
            frontend_refund_rule_version=body.frontend_refund_rule_version,
        )

    @router.get("/compliance/reports/export")
    def api_export_compliance_reports(
        fmt: str = "json",
        u: Any = Depends(current_user),
        db: Any = Depends(get_db),
    ):
        need(u, "admin", "safety_officer", "introducer")
        media_type, payload = export_compliance_reports(db, tables, fmt=fmt)
        headers = {}
        if fmt == "csv":
            headers["Content-Disposition"] = 'attachment; filename="tool_compliance_reports.csv"'
        return Response(content=payload, media_type=media_type, headers=headers)

    app.include_router(router)
    app.state.tool_compliance_views_installed = True
    return app


__all__ = ["install_tool_compliance_views"]
