"""Unified learning sync: aggregate weekend, after-school homework, and map weak nodes."""
from __future__ import annotations

from typing import Any

from sqlalchemy import select, text

SUBJECT_MAP_ROUTES = {
    "数学": "/v1/math-star-map",
    "语文": "/v1/chinese-star-map",
    "英语": "/v1/english-star-map",
}

SUBJECT_SPRINT_ROUTES = {
    "数学": "/v1/math-sprints",
    "语文": "/v1/chinese-sprints",
    "英语": "/v1/english-sprints",
}


def collect_student_weak_nodes(
    db: Any,
    implementation: Any,
    arena_tables: dict[str, Any],
    *,
    school_id: int,
    student_id: int,
    grade: int,
    limit: int = 12,
) -> dict[str, Any]:
    """Read-only aggregation of weak knowledge points across map, homework, and weekend classes.

    Safe by design: missing optional tables never raise; always returns a structured summary.
    """
    weak_items: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    def _add(subject: str, node_key: str, source: str, weight: int = 1) -> None:
        subj = subject if subject in SUBJECT_MAP_ROUTES else "数学"
        key = str(node_key or "").strip()[:48]
        if not key:
            return
        pair = (subj, key)
        if pair in seen:
            return
        seen.add(pair)
        weak_items.append({
            "subject": subj,
            "nodeKey": key,
            "source": source,
            "weight": weight,
            "mapUrl": f"{SUBJECT_MAP_ROUTES[subj]}?nodeKey={key}",
            "sprintUrl": f"{SUBJECT_SPRINT_ROUTES[subj]}?grade={int(grade or 5)}",
        })

    # 1. 三科知识地图待修补节点（needs_repair = 1）
    for subj in ("数学", "语文", "英语"):
        if subj == "英语" and int(grade or 5) < 3:
            continue
        tbl = (arena_tables.get(subj) or {}).get("mastery")
        if tbl is None:
            continue
        try:
            rows = db.execute(
                select(tbl.c.node_key)
                .where(
                    tbl.c.school_id == int(school_id),
                    tbl.c.student_id == int(student_id),
                    tbl.c.needs_repair == 1,
                )
                .limit(6)
            ).all()
            for r in rows:
                _add(subj, r.node_key, "地图待修补", weight=3)
        except Exception:
            pass

    # 2. 晚托作业错题 / 知识点薄弱记录（若表存在则只读聚合）
    try:
        hw_rows = db.execute(
            text(
                "SELECT subject, knowledge_point FROM homework_submissions "
                "WHERE student_id = :sid AND score IS NOT NULL AND score < 80 "
                "ORDER BY id DESC LIMIT 10"
            ),
            {"sid": int(student_id)},
        ).fetchall()
        for r in hw_rows:
            _add(str(r[0] or "数学"), str(r[1] or ""), "晚托作业", weight=2)
    except Exception:
        pass

    # 3. 周末课答题薄弱记录（若表存在则只读聚合）
    try:
        wk_rows = db.execute(
            text(
                "SELECT subject, knowledge_tag FROM weekend_answers "
                "WHERE student_id = :sid AND is_correct = 0 "
                "ORDER BY id DESC LIMIT 10"
            ),
            {"sid": int(student_id)},
        ).fetchall()
        for r in wk_rows:
            _add(str(r[0] or "语文"), str(r[1] or ""), "周末课", weight=2)
    except Exception:
        pass

    weak_items.sort(key=lambda x: -int(x.get("weight", 1)))
    weak_items = weak_items[:limit]

    # 按科目汇总推荐应试专项 Top 3
    subj_counts: dict[str, int] = {}
    for item in weak_items:
        s = item["subject"]
        subj_counts[s] = subj_counts.get(s, 0) + int(item.get("weight", 1))
    rec_subjects = sorted(subj_counts.keys(), key=lambda s: -subj_counts[s])[:3]
    if not rec_subjects:
        rec_subjects = ["数学", "语文"] if int(grade or 5) < 3 else ["数学", "语文", "英语"]
    recommended_sprints = [
        {
            "subject": s,
            "reason": f"全站归总 {subj_counts.get(s, 0)} 处薄弱关联" if subj_counts.get(s, 0) > 0 else "日常巩固推荐",
            "sprintUrl": f"{SUBJECT_SPRINT_ROUTES[s]}?grade={int(grade or 5)}",
        }
        for s in rec_subjects
    ]
    return {
        "weakNodes": weak_items,
        "weakNodeKeys": {item["nodeKey"] for item in weak_items},
        "weakSourceByKey": {item["nodeKey"]: item["source"] for item in weak_items},
        "recommendedSprints": recommended_sprints,
    }


__all__ = ["collect_student_weak_nodes"]
