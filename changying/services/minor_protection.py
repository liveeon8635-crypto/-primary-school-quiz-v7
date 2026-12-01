"""Minor protection rules (curfew & safe review allowance) for Changying."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException

from changying.utils.datetime_tools import SCHOOL_TZ


def _env_bool(name: str, default: bool = True) -> bool:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() not in {"0", "false", "no", "off"}


def _env_hour(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        val = int(raw.strip())
        if 0 <= val <= 23:
            return val
    except ValueError:
        pass
    return default


def is_curfew_hour(hour: int, start_hour: int, end_hour: int) -> bool:
    """Return True if local hour falls inside [start_hour, end_hour) wrapping midnight."""
    if start_hour == end_hour:
        return False
    if start_hour > end_hour:
        return hour >= start_hour or hour < end_hour
    return start_hour <= hour < end_hour


def battle_curfew_state(now_utc: datetime | None = None) -> dict[str, Any]:
    """Compute current minor night-curfew status in Asia/Shanghai (UTC+8)."""
    enabled = _env_bool("MINOR_CURFEW_ENABLED", True)
    start_hour = _env_hour("MINOR_CURFEW_START_HOUR", 22)
    end_hour = _env_hour("MINOR_CURFEW_END_HOUR", 8)

    if now_utc is None:
        now_aware = datetime.now(timezone.utc)
    elif now_utc.tzinfo is None:
        now_aware = now_utc.replace(tzinfo=timezone.utc)
    else:
        now_aware = now_utc.astimezone(timezone.utc)

    local_dt = now_aware.astimezone(SCHOOL_TZ)
    active = enabled and is_curfew_hour(local_dt.hour, start_hour, end_hour)
    window = f"{start_hour:02d}:00-{end_hour:02d}:00"
    resume_at = f"{end_hour:02d}:00"
    message = (
        f"🌙 {window} 为未成年人夜间休息保护时段，神话英雄已入睡，明早 {resume_at} 再战！现在仍可安静查看错题本复盘。"
        if active
        else ""
    )
    return {
        "enabled": enabled,
        "active": active,
        "localTime": local_dt.strftime("%H:%M"),
        "window": window,
        "resumeAt": resume_at,
        "message": message,
        "wrongbookUrl": "/v1/arena-wrongbook",
    }


def enforce_student_battle_curfew(user: Any, now_utc: datetime | None = None) -> None:
    """Block student battle gameplay during 22:00-08:00 local time while leaving review open."""
    if getattr(user, "role", "") != "student":
        return
    state = battle_curfew_state(now_utc)
    if state["active"]:
        raise HTTPException(status_code=403, detail=state["message"])


__all__ = [
    "battle_curfew_state",
    "enforce_student_battle_curfew",
    "is_curfew_hour",
]
