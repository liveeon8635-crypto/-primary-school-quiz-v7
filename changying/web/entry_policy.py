"""Production entry policy for 长缨辅学.

V1 is the default product surface. The legacy teaching system remains available,
but only after an explicit transition from V1 (or an explicit ``legacy=1`` URL).
A short-lived, HTTP-only cookie keeps refreshes inside the legacy system after
that explicit transition without turning stale classic bookmarks into the
product default again.
"""

from __future__ import annotations

import os
from urllib.parse import urlsplit

import jwt
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response

V1_ENTRY = "/v1"
PUBLIC_LANDING_ENTRY = "/welcome"
LEGACY_PATH = "/classic"
LEGACY_ACCESS_COOKIE = "cy_legacy_access"
LEGACY_ACCESS_MAX_AGE = 30 * 60

# 被隔离的学科/授课/排课/模考/编班入口（只藏不删；对外产品面后端直返 404）
ISOLATED_TEACHING_EXACT: frozenset[str] = frozenset(
    {
        "/v1/weekend",
        "/v1/weekend-board",
        "/v1/weekend-plan",
        "/v1/weekend-plan-custom.js",
        "/v1/weekend-practice",
        "/v1/weekend-report",
        "/v1/exam-prep",
        "/v1/exam-paper",
        "/v1/exam-report",
        "/v1/chinese-sprints",
        "/v1/math-sprints",
        "/v1/english-sprints",
        "/v1/teacher-battle",
        "/v1/knowledge",
        "/v1/knowledge-map",
        "/v1/homework",
        "/v1/classroom-review",
        "/v1/classroom-handouts",
        "/v1/teaching-cycles",
        "/v1/training-workbench",
        "/v1/training-sandbox",
        "/v1/school-facts",
        "/join",
        "/cue",
        "/rescue",
    }
)

ISOLATED_TEACHING_PREFIXES: tuple[str, ...] = (
    "/v1/classroom-",
    "/teacher/classroom-",
    "/student/classroom-",
    "/v1/classroom-join-code/",
    "/v1/classroom-board/",
    "/teacher/weekend/",
    "/student/weekend/",
    "/weekend/",
    "/teacher/exam-goals",
    "/teaching/",
    "/student/teaching/",
    "/student/chinese-sprints",
    "/student/math-sprints",
    "/student/english-sprints",
    "/teacher/knowledge-maps",
    "/teacher/kp-cards",
    "/teacher/papers/",
    "/teacher/homework/notices",
    "/v1/teacher/history/",
)


def _is_isolated_teaching_path(path: str) -> bool:
    if path in ISOLATED_TEACHING_EXACT:
        return True
    if any(path.startswith(prefix) for prefix in ISOLATED_TEACHING_PREFIXES):
        return True
    # 精准匹配含路径参数的授课/巩固/过渡路由
    if path.startswith("/teacher/assignments/") and ("/classroom-session" in path or "/class-review" in path):
        return True
    if path.startswith("/teacher/students/") and "/reinforcement" in path:
        return True
    if path.startswith("/parent/children/") and path.endswith("/teaching"):
        return True
    if path.startswith("/v1/students/") and ("/transition-plans" in path or "/transition-snapshot" in path):
        return True
    return False


def _extract_bearer_role(request: Request) -> str:
    token = ""
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        token = auth[7:].strip()
    else:
        for cname in ("cy_token", "token", "access_token"):
            val = request.cookies.get(cname)
            if val:
                token = val.strip()
                break
    if not token or token == "demo":
        return ""
    try:
        # 仅在网关层读取角色做快速隔离拦截；真实路由鉴权仍由各路由 Depends(current_user) 验签执行。
        payload = jwt.decode(token, options={"verify_signature": False, "verify_exp": False})
        return str(payload.get("role") or "")
    except Exception:
        return ""


def _has_auth_hint(request: Request) -> bool:
    if request.headers.get("authorization"):
        return True
    for cname in ("cy_token", "token", "access_token", "session", "cy_session"):
        if request.cookies.get(cname):
            return True
    return False


def _redirect_to_landing() -> RedirectResponse:
    return RedirectResponse(
        PUBLIC_LANDING_ENTRY,
        status_code=307,
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0",
            "X-Changying-Entry": "public-landing",
        },
    )


def _came_from_v1(request: Request) -> bool:
    referer = request.headers.get("referer", "")
    if not referer:
        return False
    try:
        return urlsplit(referer).path.startswith("/v1")
    except ValueError:
        return False


def _legacy_access_explicit(request: Request) -> bool:
    return (
        request.query_params.get("legacy") == "1"
        or request.cookies.get(LEGACY_ACCESS_COOKIE) == "1"
        or _came_from_v1(request)
    )


def _redirect_to_v1() -> RedirectResponse:
    return RedirectResponse(
        V1_ENTRY,
        status_code=307,
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0",
            "X-Changying-Entry": "v1-default",
        },
    )


def install_entry_policy(app: FastAPI) -> None:
    """Make V1 the default entry and require an explicit transition to classic."""
    if getattr(app.state, "entry_policy_installed", False):
        return

    @app.middleware("http")
    async def entry_policy(request: Request, call_next) -> Response:
        path = request.url.path
        if (
            os.getenv("LEGACY_TEACHING_PUBLIC_ACCESS", "0") != "1"
            and _is_isolated_teaching_path(path)
        ):
            role = _extract_bearer_role(request)
            if role not in ("admin", "teacher"):
                return JSONResponse({"detail": "Not Found"}, status_code=404)

        if request.method == "GET" and path == "/":
            if getattr(app.state, "public_landing_installed", False) and not _has_auth_hint(request):
                return _redirect_to_landing()
            return _redirect_to_v1()

        if request.method == "GET" and path == LEGACY_PATH:
            if not _legacy_access_explicit(request):
                return _redirect_to_v1()

            response = await call_next(request)
            if request.cookies.get(LEGACY_ACCESS_COOKIE) != "1":
                response.set_cookie(
                    LEGACY_ACCESS_COOKIE,
                    "1",
                    max_age=LEGACY_ACCESS_MAX_AGE,
                    httponly=True,
                    secure=request.url.scheme == "https",
                    samesite="lax",
                    path=LEGACY_PATH,
                )
            return response

        return await call_next(request)

    app.state.entry_policy_installed = True


__all__ = [
    "LEGACY_ACCESS_COOKIE",
    "LEGACY_ACCESS_MAX_AGE",
    "LEGACY_PATH",
    "V1_ENTRY",
    "install_entry_policy",
]
