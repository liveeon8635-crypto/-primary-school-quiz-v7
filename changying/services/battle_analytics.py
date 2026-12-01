"""知识对战学情聚合与星图回流服务。

提供学生/教师/家长对战学情脱敏分析，以及答错题目的星图节点 needs_repair 标记。
防刷分硬约束：
- 仅在对应科目 *_node_mastery 已有记录上将 needs_repair 置为 1；
- 严禁伪造/新增 *_node_mastery 记录；
- 严禁修改 attempts、correct、best_quiz_rate_pct、sprint_boost_stars。
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import desc, select, update

SUBJECT_MAP_ROUTES = {
    "数学": "/v1/math-star-map",
    "语文": "/v1/chinese-star-map",
    "英语": "/v1/english-star-map",
}


def mark_battle_wrong_node_for_repair(
    implementation: Any,
    db: Any,
    *,
    school_id: int,
    student_id: int,
    subject: str,
    node_key: str,
) -> bool:
    """对战答错且有有效 nodeKey 时，仅在对应科目星图已有掌握记录上将 needs_repair 置为 1。

    若学生尚未点亮该节点（无记录），直接返回 False，绝不新增点亮记录，防刷分。
    """
    if not node_key or not subject:
        return False

    sid = int(school_id)
    uid = int(student_id)

    mastery_table = None
    if subject == "数学":
        from changying.web.math_arena_views import register_math_arena_tables
        tables = register_math_arena_tables(implementation)
        mastery_table = tables.get("mastery")
    elif subject == "语文":
        from changying.web.chinese_arena_views import register_chinese_arena_tables
        tables = register_chinese_arena_tables(implementation)
        mastery_table = tables.get("mastery")
    elif subject == "英语":
        from changying.web.english_arena_views import register_english_arena_tables
        tables = register_english_arena_tables(implementation)
        mastery_table = tables.get("mastery")

    if mastery_table is None:
        return False

    # 检查是否存在记录
    row = db.execute(
        select(mastery_table.c.id, mastery_table.c.needs_repair).where(
            mastery_table.c.school_id == sid,
            mastery_table.c.student_id == uid,
            mastery_table.c.node_key == str(node_key),
        )
    ).first()

    if not row:
        return False

    # 若已需要修补，无需重复更新
    if getattr(row, "needs_repair", 0) == 1:
        return True

    # 仅更新 needs_repair，绝不触碰 attempts/correct/best_quiz_rate_pct/sprint_boost_stars
    db.execute(
        update(mastery_table)
        .where(
            mastery_table.c.school_id == sid,
            mastery_table.c.student_id == uid,
            mastery_table.c.node_key == str(node_key),
        )
        .values(needs_repair=1)
    )
    return True


def summarize_student_battle_learning(
    db: Any,
    tables: tuple[Any, Any],
    school_id: int,
    student_id: int,
    *,
    days: int = 30,
) -> dict[str, Any]:
    """汇总指定学生在最近 days 天内的对战学情。"""
    matches_table, rounds_table = tables
    sid = int(school_id)
    uid = int(student_id)
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=max(1, int(days)))

    # 查询最近对局
    match_rows = db.execute(
        select(matches_table)
        .where(
            matches_table.c.school_id == sid,
            matches_table.c.student_id == uid,
            matches_table.c.started_at >= cutoff,
        )
        .order_by(desc(matches_table.c.started_at))
    ).fetchall()

    total_matches = len(match_rows)
    wins = sum(1 for m in match_rows if getattr(m, "result", None) == "win")
    losses = sum(1 for m in match_rows if getattr(m, "result", None) == "loss")
    draws = sum(1 for m in match_rows if getattr(m, "result", None) == "draw")
    win_rate_pct = round((wins / total_matches * 100.0), 1) if total_matches > 0 else 0.0

    recent_matches = []
    match_ids = []
    for m in match_rows[:5]:
        mid = int(m.id)
        match_ids.append(mid)
        recent_matches.append({
            "matchId": mid,
            "result": getattr(m, "result", None) or "ongoing",
            "startedAt": m.started_at.isoformat() if m.started_at else None,
            "grade": getattr(m, "grade", 5),
            "pointsAwarded": getattr(m, "points_awarded", 0),
        })

    # 查询所有回合的题目做题记录以按科目统计与统计薄弱节点
    # 如果 match_rows 很多，仅取近 days 的对局 round
    all_match_ids = [int(m.id) for m in match_rows]
    subject_stats = {
        "数学": {"total": 0, "correct": 0, "wrongNodes": {}},
        "语文": {"total": 0, "correct": 0, "wrongNodes": {}},
        "英语": {"total": 0, "correct": 0, "wrongNodes": {}},
    }

    if all_match_ids:
        round_rows = db.execute(
            select(
                rounds_table.c.question_json,
                rounds_table.c.correct,
                rounds_table.c.answered_at,
            ).where(rounds_table.c.match_id.in_(all_match_ids))
        ).fetchall()

        for r in round_rows:
            if not r.answered_at:
                continue
            q_data = {}
            if r.question_json:
                try:
                    q_data = json.loads(r.question_json)
                except Exception:
                    q_data = {}
            subj = q_data.get("subject", "数学")
            if subj not in subject_stats:
                subject_stats[subj] = {"total": 0, "correct": 0, "wrongNodes": {}}

            st = subject_stats[subj]
            st["total"] += 1
            is_corr = bool(r.correct == 1)
            if is_corr:
                st["correct"] += 1
            else:
                nkey = q_data.get("nodeKey") or q_data.get("node_key")
                nname = q_data.get("nodeName") or q_data.get("node_name") or nkey or "基础题"
                if nkey:
                    if nkey not in st["wrongNodes"]:
                        st["wrongNodes"][nkey] = {"nodeKey": nkey, "nodeName": nname, "count": 0}
                    st["wrongNodes"][nkey]["count"] += 1

    by_subject: dict[str, Any] = {}
    weak_nodes_list: list[dict[str, Any]] = []

    for s, st in subject_stats.items():
        tot = st["total"]
        corr = st["correct"]
        acc_pct = round((corr / tot * 100.0), 1) if tot > 0 else 0.0
        # top 3 wrong nodes
        sorted_nodes = sorted(st["wrongNodes"].values(), key=lambda x: -x["count"])
        top3 = sorted_nodes[:3]
        by_subject[s] = {
            "totalQuestions": tot,
            "correctQuestions": corr,
            "accuracyPct": acc_pct,
            "topWrongNodes": top3,
        }
        for wn in sorted_nodes:
            map_base = SUBJECT_MAP_ROUTES.get(s, "/v1/math-star-map")
            weak_nodes_list.append({
                "subject": s,
                "nodeKey": wn["nodeKey"],
                "nodeName": wn["nodeName"],
                "wrongCount": wn["count"],
                "mapUrl": f"{map_base}?nodeKey={wn['nodeKey']}",
            })

    # 按失分次数全局排序
    weak_nodes_list.sort(key=lambda x: -x["wrongCount"])

    return {
        "studentId": uid,
        "days": days,
        "totalMatches": total_matches,
        "wins": wins,
        "losses": losses,
        "draws": draws,
        "winRatePct": win_rate_pct,
        "recentMatches": recent_matches,
        "bySubject": by_subject,
        "weakNodes": weak_nodes_list[:10],
    }


__all__ = [
    "SUBJECT_MAP_ROUTES",
    "mark_battle_wrong_node_for_repair",
    "summarize_student_battle_learning",
]
