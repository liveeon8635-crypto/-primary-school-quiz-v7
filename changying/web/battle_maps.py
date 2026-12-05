"""知识对战神话故事竞技场地图元数据、段位奖杯体系与静态资源路由。"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

STATIC_MAPS_DIR = Path(__file__).resolve().parent / "static" / "battle_maps"
STATIC_HEROES_3D_DIR = Path(__file__).resolve().parent / "static" / "battle_heroes_3d"
_ALLOWED_HERO_3D_FILES: set[str] = {
    "nezha_3d.png",
    "maliang_3d.png",
    "jingwei_3d.png",
    "wukong_3d.png",
}

BATTLE_MAPS: tuple[dict[str, Any], ...] = (
    {
        "id": "chentang",
        "name": "陈塘关海滨",
        "story": "哪吒闹海",
        "hero": "哪吒",
        "tier": "bronze",
        "tierLabel": "青铜·童生",
        "minTrophies": 0,
        "assetFile": "map_chentang.png",
    },
    {
        "id": "maliang",
        "name": "兰亭墨韵画卷",
        "story": "仓颉造字",
        "hero": "仓颉",
        "tier": "silver",
        "tierLabel": "白银·秀才",
        "minTrophies": 100,
        "assetFile": "map_maliang.png",
    },
    {
        "id": "jingwei",
        "name": "东海填海仙山",
        "story": "精卫填海",
        "hero": "精卫",
        "tier": "gold",
        "tierLabel": "黄金·举人",
        "minTrophies": 260,
        "assetFile": "map_jingwei.png",
    },
    {
        "id": "wukong",
        "name": "凌霄花果天宫",
        "story": "大圣齐天",
        "hero": "悟空",
        "tier": "king",
        "tierLabel": "王者·状元",
        "minTrophies": 500,
        "assetFile": "map_wukong.png",
    },
)

DEFAULT_MAP_ID = "chentang"
_MAPS_BY_ID: dict[str, dict[str, Any]] = {m["id"]: m for m in BATTLE_MAPS}
_ALLOWED_ASSET_FILES: set[str] = {m["assetFile"] for m in BATTLE_MAPS}

TROPHY_DELTAS: dict[str, int] = {
    "win": 30,
    "draw": 5,
    "loss": -10,
}


def _file_short_hash(path: Path) -> str:
    if not path.is_file():
        return "dev"
    try:
        data = path.read_bytes()
    except OSError:
        return "dev"
    return hashlib.sha256(data).hexdigest()[:8]


def battle_map_url(filename: str) -> str:
    """Return versioned static URL for a battle map asset file."""
    safe_name = Path(filename).name
    version = _file_short_hash(STATIC_MAPS_DIR / safe_name)
    return f"/v1/battle-maps/{safe_name}?v={version}"


def battle_hero_3d_url(filename: str) -> str:
    """Return versioned static URL for a 3D hero figurine asset file."""
    safe_name = Path(filename).name
    version = _file_short_hash(STATIC_HEROES_3D_DIR / safe_name)
    return f"/v1/battle-heroes-3d/{safe_name}?v={version}"


def tier_for_trophies(trophies: int) -> dict[str, Any]:
    """Return the current tier metadata for the given trophy count."""
    val = max(0, int(trophies))
    current = BATTLE_MAPS[0]
    next_min: int | None = None
    for idx, entry in enumerate(BATTLE_MAPS):
        if val >= int(entry["minTrophies"]):
            current = entry
            next_min = int(BATTLE_MAPS[idx + 1]["minTrophies"]) if idx + 1 < len(BATTLE_MAPS) else None
    return {
        "tier": current["tier"],
        "tierLabel": current["tierLabel"],
        "minTrophies": int(current["minTrophies"]),
        "nextTierTrophies": next_min,
    }


def apply_trophy_delta(trophies: int, result: str) -> tuple[int, int]:
    """Apply the ranked PvP trophy delta, preserving its existing no-loss-penalty rule."""
    current = max(0, int(trophies))
    raw_delta = max(0, int(TROPHY_DELTAS.get(str(result or "").strip().lower(), 0)))
    new_trophies = current + raw_delta
    return new_trophies, new_trophies - current


def apply_ghost_trophy_delta(trophies: int, result: str) -> tuple[int, int]:
    """Apply ghost-match results with a loss penalty protected by the current tier floor."""
    current = max(0, int(trophies))
    raw_delta = int(TROPHY_DELTAS.get(str(result or "").strip().lower(), 0))
    floor = int(tier_for_trophies(current)["minTrophies"]) if raw_delta < 0 else 0
    new_trophies = max(floor, current + raw_delta)
    return new_trophies, new_trophies - current


def format_map_entry(entry: dict[str, Any], trophies: int) -> dict[str, Any]:
    min_t = int(entry["minTrophies"])
    return {
        "id": entry["id"],
        "name": entry["name"],
        "story": entry["story"],
        "hero": entry["hero"],
        "tier": entry["tier"],
        "tierLabel": entry["tierLabel"],
        "minTrophies": min_t,
        "unlocked": True,
        "imageUrl": battle_map_url(entry["assetFile"]),
    }


def maps_for_trophies(trophies: int) -> list[dict[str, Any]]:
    """Return all 4 mythology maps with unlock status and versioned image URLs."""
    return [format_map_entry(entry, trophies) for entry in BATTLE_MAPS]


def get_map_by_id(map_id: str | None, trophies: int = 0) -> dict[str, Any] | None:
    if not map_id:
        return None
    entry = _MAPS_BY_ID.get(str(map_id).strip())
    if entry is None:
        return None
    return format_map_entry(entry, trophies)


def newly_unlocked_map(old_trophies: int, new_trophies: int) -> dict[str, Any] | None:
    """If crossing from old_trophies to new_trophies unlocked a higher-tier map, return it."""
    old_val = max(0, int(old_trophies))
    new_val = max(0, int(new_trophies))
    if new_val <= old_val:
        return None
    unlocked_now = [
        entry for entry in BATTLE_MAPS
        if old_val < int(entry["minTrophies"]) <= new_val
    ]
    if not unlocked_now:
        return None
    return format_map_entry(unlocked_now[-1], new_val)


def install_battle_map_routes(router: APIRouter) -> None:
    """Register `/v1/battle-maps/{filename}` and `/v1/battle-heroes-3d/{filename}` static routes."""
    @router.get("/v1/battle-maps/{filename}", include_in_schema=False)
    def serve_battle_map(filename: str):
        safe_name = Path(filename).name
        if safe_name != filename or safe_name not in _ALLOWED_ASSET_FILES:
            raise HTTPException(404, "地图资源不存在")
        target = STATIC_MAPS_DIR / safe_name
        if not target.is_file():
            raise HTTPException(404, "地图图片尚未生成")
        media_type = "image/webp" if safe_name.endswith(".webp") else "image/png"
        return FileResponse(
            path=str(target),
            media_type=media_type,
            headers={"Cache-Control": "public, max-age=86400"},
        )

    @router.get("/v1/battle-heroes-3d/{filename}", include_in_schema=False)
    def serve_battle_hero_3d(filename: str):
        safe_name = Path(filename).name
        if safe_name != filename or safe_name not in _ALLOWED_HERO_3D_FILES:
            raise HTTPException(404, "3D人物资源不存在")
        target = STATIC_HEROES_3D_DIR / safe_name
        if not target.is_file():
            raise HTTPException(404, "3D人物图片尚未生成")
        return FileResponse(
            path=str(target),
            media_type="image/png",
            headers={"Cache-Control": "public, max-age=86400"},
        )


__all__ = [
    "BATTLE_MAPS",
    "DEFAULT_MAP_ID",
    "STATIC_MAPS_DIR",
    "TROPHY_DELTAS",
    "apply_ghost_trophy_delta",
    "apply_trophy_delta",
    "battle_map_url",
    "format_map_entry",
    "get_map_by_id",
    "install_battle_map_routes",
    "maps_for_trophies",
    "newly_unlocked_map",
    "tier_for_trophies",
]
