"""1～6 年级上册 / 下册学期切分（Semester Split）.

不改库表、不改节点 key：每个年级地图的知识域（数学 unit / 语文英语 domain）按出现顺序
前半归「上册」、后半归「下册」；专项冲刺同理按列表顺序前半归上册、后半归下册。
接口以可选参数 ``semester`` 过滤；缺省为全学年，保持与旧版完全兼容。
"""
from __future__ import annotations

from datetime import date
from typing import Any, Iterable

SEMESTERS: tuple[str, ...] = ("上册", "下册")
ALL_SEMESTER = ""

_ALIASES = {
    "上册": "上册", "上学期": "上册", "上": "上册", "1": "上册", "first": "上册", "up": "上册", "term1": "上册",
    "下册": "下册", "下学期": "下册", "下": "下册", "2": "下册", "second": "下册", "down": "下册", "term2": "下册",
}


def normalize_semester(raw: Any) -> str:
    """规范化学期参数；空 / all / 全学年 / 非法值 → 全学年（空串）."""
    key = str(raw or "").strip().lower()
    return _ALIASES.get(key, ALL_SEMESTER)


def suggest_semester(today: date | None = None) -> str:
    """按日期推荐当前学期：2 月中旬～8 月为下册，其余为上册."""
    d = today or date.today()
    if (d.month == 2 and d.day >= 15) or 3 <= d.month <= 8:
        return "下册"
    return "上册"


def _group_of(node: dict[str, Any]) -> str:
    return str(node.get("unit") or node.get("domain") or "")


def _split_index(total: int) -> int:
    return (total + 1) // 2


def annotate_nodes(nodes: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """为同一年级的节点按知识域顺序标注 semester（返回浅拷贝）."""
    items = [dict(n) for n in nodes]
    groups: list[str] = []
    for n in items:
        g = _group_of(n)
        if g not in groups:
            groups.append(g)
    cut = _split_index(len(groups))
    sem_by_group = {g: SEMESTERS[0 if i < cut else 1] for i, g in enumerate(groups)}
    for n in items:
        n["semester"] = sem_by_group[_group_of(n)]
    return items


def annotate_groups(
    groups: Iterable[dict[str, Any]], key_field: str, nodes: Iterable[dict[str, Any]],
) -> list[dict[str, Any]]:
    """为 units / domains 列表标注 semester（与已标注节点保持一致）."""
    sem_by_group: dict[str, str] = {}
    for n in nodes:
        sem_by_group.setdefault(_group_of(n), n.get("semester", SEMESTERS[0]))
    items = [dict(g) for g in groups]
    for g in items:
        g["semester"] = sem_by_group.get(str(g.get(key_field, "")), SEMESTERS[0])
    return items


def annotate_sequence(items: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """为专项冲刺列表按顺序标注 semester（前半上册、后半下册）."""
    out = [dict(i) for i in items]
    cut = _split_index(len(out))
    for idx, it in enumerate(out):
        it["semester"] = SEMESTERS[0 if idx < cut else 1]
    return out


def filter_by_semester(items: list[dict[str, Any]], semester: str) -> list[dict[str, Any]]:
    if not semester:
        return items
    return [i for i in items if i.get("semester") == semester]


def semester_meta(active: str, items: list[dict[str, Any]]) -> dict[str, Any]:
    """构建前端学期切换胶囊元数据（含全学年）；items 须为未过滤、已标注的全量列表."""
    pills: list[dict[str, Any]] = [{
        "semester": ALL_SEMESTER, "label": "全学年",
        "count": len(items), "active": not active,
    }]
    for s in SEMESTERS:
        pills.append({
            "semester": s, "label": s,
            "count": sum(1 for i in items if i.get("semester") == s),
            "active": s == active,
        })
    return {
        "semester": active,
        "availableSemesters": pills,
        "suggestedSemester": suggest_semester(),
    }
