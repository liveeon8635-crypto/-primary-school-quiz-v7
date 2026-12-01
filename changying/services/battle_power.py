"""知识对战 · 战力快照与脱敏：复用现有三科知识地图与应试专项完成度读取逻辑.

A "power snapshot" freezes how strong a student currently is so matchmaking can pair similar players and so a
battle can start towers whose HP scales with map completion (see :mod:`changying.services.battle_rules`).

Reuse (the point of this module, per the product spec):
- 三科知识地图完成度 → :func:`knowledge_maps.assessed` + :func:`knowledge_maps.node_mastery` (the same primitives the
  student knowledge-map payload in ``changying/web/knowledge_map_student.py`` uses);
- 专项完成度 → :func:`exam_prep.scope_nodes` (应试专项 in-scope knowledge points; "补上" = 该知识点没有失分);
- 战力基数 → ``implementation.point_balance`` (学习积分总额, wired in ``changying/compat/legacy.py``).

Privacy: a snapshot only ever carries a **pseudonymous nickname + power**; it never includes the student's real
``User.name``, raw scores, or per-node mastery of another student. Real names/scores may flow into the *viewer's own*
private record only, which this module deliberately does not build.

Pure helpers (:func:`map_completion`, :func:`specialty_completion`, :func:`nickname_for`, :func:`power_snapshot`)
need no database; :func:`build_snapshot` is the thin DB-backed wrapper.
"""
from __future__ import annotations

import hashlib
from typing import Any, Callable

from sqlalchemy import select

from changying.services import arena_review_and_custom as arc
from changying.services import battle_rules as br
from changying.services import chinese_builtin_map, chinese_exam_sprints
from changying.services import english_builtin_map, english_exam_sprints
from changying.services import exam_sprints, math_builtin_map
from changying.services import exam_prep as ep
from changying.services import knowledge_maps as km

SUBJECTS = ("语文", "数学", "英语")          # 三科；与 kp_cards/homework_practice 的主题集合一致

COMPLETION_POWER_WEIGHT = 1000             # 地图/专项完成度对总战力的贡献上限（overall 100% → +1000）
ACCURACY_POWER_WEIGHT = 200                # 平均正确率对总战力的贡献上限

# 仅用于生成昵称的中性词库，绝不来源于真实姓名
_NICK_TITLES = ("小缨", "青缨", "长缨", "云缨", "星缨", "墨缨", "灵缨", "彩缨")
_NICK_BEASTS = ("麒麟", "白泽", "青鸾", "玄武", "朱雀", "勾陈", "腾蛇", "谛听")


# -------------------------------------------------------------------------------- 完成度（纯函数，复用 km / ep）
def map_completion(map_dict: dict[str, Any], first: dict[int, bool]) -> float:
    """Share of a map's assessed knowledge points the pupil already has a determined mastery level for (weak/pass/fluent).

    Uses the same first-attempt mastery as the student knowledge-map page; an assessed node with too little evidence
    has ``level is None`` and does not count as complete.
    """
    assessed = [n for n in map_dict.get("nodes", []) if km.assessed(map_dict, n)]
    if not assessed:
        return 0.0
    covered = sum(1 for n in assessed if km.node_mastery(n["levels"], first).get("level") is not None)
    return covered / len(assessed)


def specialty_completion(map_dict: dict[str, Any], first: dict[int, bool],
                         unit_keys: list[str] | None = None, *, limit: int = ep.TOP_LOSSES) -> float:
    """Share of the 应试专项 in-scope knowledge points with no lost marks (i.e. already closed).

    A point is closed when the pupil answered all its in-scope questions correctly on the first attempt; mirrors how
    ``exam_prep`` treats a knowledge point as no longer a 失分点.
    """
    units = unit_keys if unit_keys is not None else [u["key"] for u in map_dict.get("units", [])]
    nodes = ep.scope_nodes(map_dict, units)
    if not nodes:
        return 0.0
    closed = 0
    for n in nodes:
        asked = solved = 0
        for qid in n["levels"]:
            qi = int(qid)
            if qi in first:
                asked += 1
                solved += 1 if first[qi] else 0
        if asked > 0 and solved == asked:
            closed += 1
    return closed / len(nodes)


# -------------------------------------------------------------------------------- 昵称（脱敏，纯函数）
def nickname_for(student_id: Any, *, seed: Any = None) -> str:
    """A stable, pseudonymous battle nickname derived only from the id (and an optional per-season seed).

    Never built from ``User.name``: the same student id always yields the same display handle, so ghost/opponent data
    cannot leak who the pupil really is.
    """
    h = hashlib.sha256(f"{seed if seed is not None else ''}|{student_id}".encode("utf-8")).hexdigest()
    title = _NICK_TITLES[int(h[:8], 16) % len(_NICK_TITLES)]
    beast = _NICK_BEASTS[int(h[8:16], 16) % len(_NICK_BEASTS)]
    return f"{title}{beast}"


# -------------------------------------------------------------------------------- 战力快照（纯函数，冻结）
def power_snapshot(student: dict[str, Any], maps: list[dict[str, Any]], *,
                   points: int | None = None, accuracy: float | None = None,
                   config: br.BattleConfig = br.DEFAULT_CONFIG) -> dict[str, Any]:
    """Freeze one student's combat snapshot: overall completion, power, and HP-scaled starting towers.

    ``student`` carries ``id`` / ``grade`` / ``class_id`` / ``school_id``; ``maps`` is a list of
    ``{"map": map_dict, "first": {qid: bool}, "subject": str}`` (the caller supplies ``first`` via
    ``knowledge_maps.first_attempts`` over the pupil's submissions). ``accuracy`` is 0..1. Towers start at HP grown
    by overall completion — completion only raises HP, matching the fixed 1.0 defense factor.
    """
    student_id = student.get("id", student.get("student_id"))
    completions: list[float] = []
    by_subject: dict[str, float] = {}
    for entry in maps:
        map_dict = entry.get("map", entry)
        first = entry.get("first", {})
        if not isinstance(first, dict):
            first = km.first_attempts([first])
        c = map_completion(map_dict, first)
        completions.append(c)
        subj = entry.get("subject") or map_dict.get("subject")
        if subj:
            by_subject[subj] = c
    overall = sum(completions) / len(completions) if completions else 0.0

    acc = 0.0 if accuracy is None else max(0.0, min(1.0, float(accuracy)))
    power = int(round((points or 0) + overall * COMPLETION_POWER_WEIGHT + acc * ACCURACY_POWER_WEIGHT))

    return {
        "student_id": student_id,
        "grade": student.get("grade"),
        "class_id": student.get("class_id"),
        "school_id": student.get("school_id"),
        "nickname": nickname_for(student_id),
        "power": power,
        "overall_completion": round(overall, 4),
        "completion_by_subject": {k: round(v, 4) for k, v in by_subject.items()},
        "points": points,
        "towers": {
            "guards_hp": [br.tower_hp(config.guard_base_hp, overall, config=config)] * config.default_guard_count,
            "king_hp": br.tower_hp(config.king_base_hp, overall, config=config),
        },
    }


# -------------------------------------------------------------------------------- 数据库侧读取（薄封装）
def build_snapshot(db: Any, student: dict[str, Any], maps: list[dict[str, Any]], *,
                   implementation: Any = None, points_balance: int | None = None,
                   academic: dict[str, Any] | None = None,
                   config: br.BattleConfig = br.DEFAULT_CONFIG) -> dict[str, Any]:
    """Resolve 战力(积分) and 平均正确率 then freeze the snapshot.

    ``points_balance`` / ``academic`` may be passed directly; otherwise, when ``implementation`` is supplied, they are
    read through the already-wired helpers ``implementation.point_balance(db, student_id, school_id)`` and
    ``implementation.student_academic_summary(db, student_id, school_id)``. Missing helpers degrade to neutral values
    rather than fabricating scores.
    """
    student_id = student.get("id", student.get("student_id"))
    school_id = student.get("school_id")

    if points_balance is None and implementation is not None:
        fn: Callable | None = getattr(implementation, "point_balance", None)
        if callable(fn):
            points_balance = fn(db, student_id, school_id)

    if academic is None and implementation is not None:
        fn2: Callable | None = getattr(implementation, "student_academic_summary", None)
        if callable(fn2):
            academic = fn2(db, student_id, school_id)

    accuracy: float | None = None
    if academic and academic.get("avgAccuracy") is not None:
        raw = float(academic["avgAccuracy"])
        accuracy = raw / 100.0  # avgAccuracy is stored as a percentage

    snap = power_snapshot(student, maps, points=points_balance, accuracy=accuracy, config=config)
    snap["nickname"] = nickname_for(student_id)               # keep a single nickname source
    return snap


HERO_SKILL_META: dict[str, dict[str, str]] = {
    "数学": {"id": "nezha_pierce", "hero": "哪吒", "name": "火尖枪破盾", "desc": "1.6倍伤害并无视护盾（觉醒2.0倍）"},
    "语文": {"id": "maliang_heal", "hero": "马良", "name": "神笔绘城", "desc": "全塔回150血并刷盾（觉醒回250血）"},
    "英语": {"id": "jingwei_splash", "hero": "精卫", "name": "填海溅射", "desc": "主目标+溅射其余敌塔50%（觉醒75%）"},
}

HERO_RELIC_META: dict[str, dict[str, str]] = {
    "数学": {"id": "wind_fire_wheels", "hero": "哪吒", "name": "风火轮", "desc": "答对进攻额外+15%伤害"},
    "语文": {"id": "gold_inkstone", "hero": "马良", "name": "金墨砚", "desc": "筑盾防守额外多回40HP"},
    "英语": {"id": "xishan_stone", "hero": "精卫", "name": "西山石", "desc": "攻击护盾额外+30%破盾伤害"},
}


def arena_snapshot(db: Any, user: Any, grade: int, tables: dict, king_subject: str) -> dict[str, Any]:
    """Read the same mastery and sprint evidence as the three student arenas."""
    sources = {
        "数学": (math_builtin_map.get_builtin_math_map, math_builtin_map.compute_node_light_state, exam_sprints.list_sprints, (1, 2, 3, 4, 5, 6)),
        "语文": (chinese_builtin_map.get_map_blueprint, chinese_builtin_map.compute_light_state, chinese_exam_sprints.list_sprints, (1, 2, 3, 4, 5, 6)),
        "英语": (english_builtin_map.get_map_blueprint, english_builtin_map.compute_light_state, english_exam_sprints.list_sprints, (3, 4, 5, 6)),
    }
    completion, sprints, history, hero_skills, hero_relics = {}, {}, {}, {}, {}
    for subject, (blueprint, light_state, list_sprints, all_grades) in sources.items():
        mastery, quizzes, attempts = (tables[subject][key] for key in ("mastery", "quizzes", "sprints"))
        arc.ensure_tables_on_session(db, mastery, quizzes, attempts)

        def owned(table):
            return select(table).where(table.c.school_id == user.school_id, table.c.student_id == user.id)

        nodes = {node["key"] for node in blueprint(grade)["nodes"]}
        lit = 0
        for row in db.execute(owned(mastery).where(mastery.c.node_key.in_(nodes))):
            rate = int(row.best_quiz_rate_pct)
            rate_args = {"best_quiz_rate": rate / 100} if subject == "数学" else {"best_quiz_rate_pct": rate}
            state = light_state(attempts=row.attempts, correct=row.correct, hard_correct=row.hard_correct,
                                sprint_boost_stars=row.sprint_boost_stars, needs_repair=bool(row.needs_repair), **rate_args)
            lit += state["state"] in ("lit", "mastered")
        total_nodes = len(nodes)
        completion[subject] = lit / total_nodes if total_nodes else 0.0
        grade_unlocked = total_nodes > 0 and lit >= total_nodes

        # 检查是否跨全年级 100% 满阶觉醒（仅当本年级已 100% 时才检查，避免额外开销）
        awakened = False
        if grade_unlocked:
            all_nodes: set[str] = set()
            for g in all_grades:
                try:
                    all_nodes.update(n["key"] for n in blueprint(g)["nodes"])
                except Exception:
                    pass
            if all_nodes:
                all_lit = 0
                for row in db.execute(owned(mastery).where(mastery.c.node_key.in_(all_nodes))):
                    rate = int(row.best_quiz_rate_pct)
                    rate_args = {"best_quiz_rate": rate / 100} if subject == "数学" else {"best_quiz_rate_pct": rate}
                    st = light_state(attempts=row.attempts, correct=row.correct, hard_correct=row.hard_correct,
                                     sprint_boost_stars=row.sprint_boost_stars, needs_repair=bool(row.needs_repair), **rate_args)
                    all_lit += st["state"] in ("lit", "mastered")
                awakened = all_lit >= len(all_nodes)

        smeta = HERO_SKILL_META[subject]
        hero_skills[subject] = {
            "id": smeta["id"],
            "hero": smeta["hero"],
            "name": smeta["name"],
            "desc": smeta["desc"],
            "unlocked": grade_unlocked,
            "awakened": awakened,
            "gradePct": round(completion[subject] * 100),
            "remainingNodes": max(0, total_nodes - lit),
        }

        slugs = {sprint["slug"] for sprint in list_sprints(subject, grade=grade)}
        passed = {tier["code"] for tier in exam_sprints.TIERS if tier["passed"]}
        completed = {row.slug for row in db.execute(owned(attempts).where(
            attempts.c.slug.in_(slugs), attempts.c.status == "submitted", attempts.c.tier_code.in_(passed)))}
        total_sprints = len(slugs)
        sprints[subject] = len(completed) / total_sprints if total_sprints else 0.0
        rmeta = HERO_RELIC_META[subject]
        hero_relics[subject] = {
            "id": rmeta["id"],
            "hero": rmeta["hero"],
            "name": rmeta["name"],
            "desc": rmeta["desc"],
            "unlocked": total_sprints > 0 and len(completed) >= total_sprints,
            "sprintPct": round(sprints[subject] * 100),
            "critRatePct": round(sprints[subject] * 30),
            "remainingSprints": max(0, total_sprints - len(completed)),
        }

        recent = db.execute(owned(quizzes).where(quizzes.c.node_key.in_(nodes), quizzes.c.status == "submitted",
                            quizzes.c.total > 0, quizzes.c.submitted_at.is_not(None))
                            .order_by(quizzes.c.submitted_at.desc(), quizzes.c.id.desc()).limit(30)).all()
        total = sum(row.total for row in recent)
        if total:
            history[subject] = {"accuracy": sum(row.correct or 0 for row in recent) / total,
                                "avg_time": sum(max(0, (row.submitted_at - row.created_at).total_seconds()) for row in recent) / total}

    unlocked_skill_cnt = sum(1 for v in hero_skills.values() if v["unlocked"])
    unlocked_relic_cnt = sum(1 for v in hero_relics.values() if v["unlocked"])
    power_score = round(
        (sum(completion.values()) / len(SUBJECTS)) * 600
        + (sum(sprints.values()) / len(SUBJECTS)) * 400
        + unlocked_skill_cnt * 150
        + unlocked_relic_cnt * 120
    )
    return {"completion_by_subject": completion, "sprint_by_subject": sprints, "history_by_subject": history,
            "overall_completion": sum(completion.values()) / len(SUBJECTS), "king_subject": king_subject,
            "hero_skills": hero_skills, "hero_relics": hero_relics, "power_score": power_score,
            "towers": {"king_hp": br.tower_hp(br.DEFAULT_CONFIG.king_base_hp, completion[king_subject]),
                       "guards_hp": [br.tower_hp(br.DEFAULT_CONFIG.guard_base_hp, completion[subject])
                                     for subject in SUBJECTS if subject != king_subject]}}


__all__ = [
    "SUBJECTS",
    "build_snapshot",
    "map_completion",
    "nickname_for",
    "power_snapshot",
    "specialty_completion",
]
