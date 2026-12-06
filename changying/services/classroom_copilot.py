"""In-memory classroom cue, remote-control, and rescue helpers."""

from __future__ import annotations

import hashlib
import json
import secrets
import string
import threading
import time
from typing import Any, Callable

_CUE_CACHE: dict[tuple[Any, ...], dict[str, Any]] = {}
_ROOMS: dict[str, dict[str, Any]] = {}
_LOCK = threading.RLock()
_ROOM_TTL = 12 * 60 * 60
_COMMANDS = {
    "prev_page", "next_page", "goto_page", "play_demo_audio", "random_call",
    "countdown", "sound_effect", "clear_overlay",
}


def _clean_cue(value: Any, source: str) -> dict[str, Any]:
    cue = value if isinstance(value, dict) else {}
    script = str(cue.get("script") or "").strip()
    return {
        "script": script[:360],
        "pitfall": str(cue.get("pitfall") or "")[:180],
        "promptQuestion": str(cue.get("promptQuestion") or "")[:180],
        "suggestedSeconds": _seconds(cue.get("suggestedSeconds")),
        "source": source,
    }


def _seconds(value: Any) -> int:
    try:
        return max(10, min(600, int(value)))
    except (TypeError, ValueError):
        return 90


def _cue_fallback(subject: str, page_text: str) -> dict[str, Any]:
    text = str(page_text or "").strip()
    detail = f"“{text[:35]}”" if text else "这页的关键内容"
    if subject in ("数学", "math"):
        return {"script": f"我们先不急着算，先一起读清楚{detail}。你能从题目里找出已知条件吗？把条件和问题对应起来，再选择合适的方法。", "pitfall": "注意看清单位和题目问的是什么，别只盯着数字。", "promptQuestion": "你觉得题目里哪个条件最关键？", "suggestedSeconds": 90}
    if subject in ("语文", "chinese"):
        return {"script": f"先轻声读一读{detail}，想想这句话写了什么。请你找出最能说明意思的词语，再联系上下文说说自己的理解。", "pitfall": "回答要回到原文找依据，避免只说自己的猜测。", "promptQuestion": "你从哪个词看出了这一点？", "suggestedSeconds": 90}
    return {"script": f"我们一起看看{detail}。先找出其中最重要的信息，再用自己的话说说它和本节课内容有什么联系。", "pitfall": "先确认题目要求和关键信息，再开始回答。", "promptQuestion": "你发现了哪条重要信息？", "suggestedSeconds": 90}


def resolve_teacher_cue(
    school_id: Any, lesson_id: Any, stage: Any, page: Any, subject: str,
    grade: Any, lesson_title: str, page_text: str, existing_cue: Any = None,
    llm_call: Callable[..., str] | None = None,
) -> dict[str, Any]:
    if isinstance(existing_cue, dict) and str(existing_cue.get("script") or "").strip():
        return _clean_cue(existing_cue, "preset")
    content_hash = hashlib.sha256(str(page_text or "").encode("utf-8")).hexdigest()
    key = (school_id, lesson_id, stage, page, content_hash)
    with _LOCK:
        cached = _CUE_CACHE.get(key)
        if cached:
            return {**cached, "source": "cache"}
    cue = None
    if llm_call:
        prompt = (
            f"为小学{grade or ''}年级{subject or ''}课程“{lesson_title or ''}”生成教师课堂提词。"
            f"页面内容：{str(page_text or '')[:1800]}。只返回 JSON，含 script（40至90字口语逐字稿）、"
            "pitfall（一条易错提醒）、promptQuestion（一句互动提问）、suggestedSeconds（整数，默认90）。"
        )
        try:
            candidate = json.loads(llm_call(prompt, timeout=12))
            if isinstance(candidate, dict) and str(candidate.get("script") or "").strip():
                cue = _clean_cue(candidate, "llm")
                if len(cue["script"]) < 40:
                    cue = None
        except Exception:
            cue = None
    if cue is None:
        cue = _clean_cue(_cue_fallback(subject, page_text), "fallback")
    with _LOCK:
        _CUE_CACHE[key] = dict(cue)
    return cue


def _cleanup_rooms(now: float | None = None) -> None:
    cutoff = (now if now is not None else time.time()) - _ROOM_TTL
    for room_id in [key for key, room in _ROOMS.items() if room["updated_at"] < cutoff]:
        del _ROOMS[room_id]


def _room_id() -> str:
    alphabet = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(6))


def create_room(school_id: Any, teacher_id: Any, initial_state: dict[str, Any] | None = None) -> dict[str, Any]:
    now = time.time()
    with _LOCK:
        _cleanup_rooms(now)
        while True:
            room_id = _room_id()
            if room_id not in _ROOMS:
                break
        room = {
            "room_id": room_id, "pin": secrets.token_urlsafe(6)[:8],
            "school_id": int(school_id), "teacher_id": int(teacher_id),
            "version": 1, "state": dict(initial_state or {}), "commands": [],
            "next_command_id": 1, "created_at": now, "updated_at": now,
        }
        _ROOMS[room_id] = room
        return _public_room(room, include_pin=True)


def _public_room(room: dict[str, Any], include_pin: bool = False) -> dict[str, Any]:
    result = {
        "roomId": room["room_id"], "version": room["version"],
        "state": dict(room["state"]), "commands": [dict(item) for item in room["commands"]],
        "createdAt": room["created_at"], "updatedAt": room["updated_at"],
    }
    if include_pin:
        result["pin"] = room["pin"]
    return result


def _get_room(room_id: str) -> dict[str, Any]:
    _cleanup_rooms()
    room = _ROOMS.get(room_id)
    if room is None:
        raise KeyError("房间不存在或已过期")
    return room


def _teacher_room(room_id: str, school_id: Any, teacher_id: Any) -> dict[str, Any]:
    room = _get_room(room_id)
    if room["school_id"] != int(school_id) or room["teacher_id"] != int(teacher_id):
        raise PermissionError("无权访问这个房间")
    return room


def update_room_state(room_id: str, school_id: Any, teacher_id: Any, state_patch: dict[str, Any]) -> dict[str, Any]:
    with _LOCK:
        room = _teacher_room(room_id, school_id, teacher_id)
        room["state"].update(state_patch)
        room["version"] += 1
        room["updated_at"] = time.time()
        return _public_room(room)


def push_command(
    room_id: str, pin_or_none: str | None, school_id_or_none: Any,
    cmd_type: str, payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if cmd_type not in _COMMANDS:
        raise ValueError("不支持的遥控指令")
    with _LOCK:
        room = _get_room(room_id)
        if pin_or_none:
            if not secrets.compare_digest(str(pin_or_none), room["pin"]):
                raise PermissionError("房间密钥无效")
        elif school_id_or_none is None or room["school_id"] != int(school_id_or_none):
            raise PermissionError("无权访问这个房间")
        item = {"id": room["next_command_id"], "type": cmd_type, "payload": dict(payload or {}), "createdAt": time.time()}
        room["commands"].append(item)
        room["next_command_id"] += 1
        room["version"] += 1
        room["updated_at"] = time.time()
        return {"command": dict(item), "version": room["version"]}


def get_room_snapshot(
    room_id: str, pin_or_none: str | None = None, school_id_or_none: Any = None,
) -> dict[str, Any]:
    with _LOCK:
        room = _get_room(room_id)
        if pin_or_none:
            if not secrets.compare_digest(str(pin_or_none), room["pin"]):
                raise PermissionError("房间密钥无效")
        elif school_id_or_none is None or room["school_id"] != int(school_id_or_none):
            raise PermissionError("无权访问这个房间")
        return _public_room(room)


def get_room_teacher(room_id: str, pin: str) -> tuple[int, int]:
    with _LOCK:
        room = _get_room(room_id)
        if not secrets.compare_digest(str(pin), room["pin"]):
            raise PermissionError("房间密钥无效")
        return room["school_id"], room["teacher_id"]


def ack_commands(room_id: str, school_id: Any, teacher_id: Any, up_to_id: int) -> dict[str, Any]:
    with _LOCK:
        room = _teacher_room(room_id, school_id, teacher_id)
        room["commands"] = [item for item in room["commands"] if item["id"] > int(up_to_id)]
        room["version"] += 1
        room["updated_at"] = time.time()
        return _public_room(room)


def ai_rescue(
    subject: str, grade: Any, lesson_title: str, page_text: str, teacher_cue: Any,
    question: str, llm_call: Callable[..., str] | None = None,
) -> dict[str, Any]:
    if llm_call:
        prompt = (
            f"为小学{grade or ''}年级{subject or ''}老师生成30秒内口语化课堂救场话术。"
            f"课程：{lesson_title or ''}；页面：{str(page_text or '')[:800]}；提词：{str(teacher_cue or '')[:500]}；"
            f"老师问题：{str(question or '')[:500]}。只返回 JSON：answer（不超过120字）、blackboardTip（一句）。"
        )
        try:
            result = json.loads(llm_call(prompt, timeout=8))
            if isinstance(result, dict) and result.get("answer") and result.get("blackboardTip"):
                return {"answer": str(result["answer"])[:120], "blackboardTip": str(result["blackboardTip"])[:100], "source": "llm"}
        except Exception:
            pass
    excerpt = str(page_text or lesson_title or "刚才的知识点").strip()[:35]
    return {
        "answer": f"我们先把问题拆小一点：回到“{excerpt}”，找出已知信息，再试着用一个简单例子说明。谁愿意说说第一步？"[:120],
        "blackboardTip": "板书：已知条件 → 关键关系 → 一步一步验证。",
        "source": "fallback",
    }
