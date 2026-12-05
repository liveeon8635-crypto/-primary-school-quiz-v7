"""知识对战 · 匹配与异步幽灵作答：同班同年级优先、战力相近、无候选则系统模拟补位.

Matchmaking freezes the snapshots at match time and only ever exposes a **pseudonymous nickname + power** to the
viewer — never another pupil's real name, raw score, or per-node mastery detail. When there is no real peer to pair
with, a deterministic system ghost is generated instead of leaving the queue empty.

The async "ghost battle" is a scripted replay of an opponent: given the opponent's historical accuracy and average
answer time (plus a seed) we generate, per question, whether they answered correctly, how long they took, and which
tower they aimed at. Feeding that script through :func:`battle_rules.resolve_round` reproduces the same board without
the opponent being online. Pure generation here; persistence / routing is a later phase.
"""
from __future__ import annotations

import random
from typing import Any, Protocol, runtime_checkable

from changying.services import battle_power as bp
from changying.services import arena_grade_profiles as agp
from changying.services import battle_rules as br

POWER_WINDOW = 150                 # 战力差在此范围内视为"相近"，可正常匹配
DEFAULT_GHOST_ACCURACY = 0.72      # 无历史数据时的兜底正确率
DEFAULT_GHOST_TIME = 7.5           # 无历史数据时的兜底平均用时（秒）
GHOST_DIFFICULTIES: dict[str, dict[str, float | int | str]] = {
    "beginner": {"label": "初级", "accuracy_delta": -0.15, "time_multiplier": 1.25, "win_trophies": 20},
    "medium": {"label": "中级", "accuracy_delta": 0.0, "time_multiplier": 1.0, "win_trophies": 30},
    "advanced": {"label": "高级", "accuracy_delta": 0.10, "time_multiplier": 0.8, "win_trophies": 40},
}


def ghost_difficulty(difficulty: str | None) -> dict[str, float | int | str]:
    """Return a validated ghost difficulty preset; old matches default to today's medium behavior."""
    return GHOST_DIFFICULTIES.get(str(difficulty or "medium"), GHOST_DIFFICULTIES["medium"])


def ghost_trophy_delta(result: str, difficulty: str | None) -> int:
    """Return ghost-match trophy changes; callers enforce the zero-balance floor."""
    outcome = str(result or "").strip().lower()
    if outcome == "win":
        return int(ghost_difficulty(difficulty)["win_trophies"])
    if outcome == "draw":
        return 5
    if outcome == "loss":
        return -10
    return 0


# -------------------------------------------------------------------------------- 对外脱敏投影
def public_projection(snapshot: dict[str, Any]) -> dict[str, Any]:
    """The only fields shown about an opponent: nickname + power (+ grade/completion band). No real name, no scores."""
    return {
        "student_id": snapshot.get("student_id"),
        "nickname": snapshot.get("nickname"),
        "power": snapshot.get("power"),
        "grade": snapshot.get("grade"),
        "overall_completion": snapshot.get("overall_completion"),
    }


# -------------------------------------------------------------------------------- 系统补位快照
def system_ghost_opponent(student_snapshot: dict[str, Any], *, seed: Any = None,
                          power_delta: int = 0, config: br.BattleConfig = br.DEFAULT_CONFIG) -> dict[str, Any]:
    """A synthetic opponent whose towers scale like the student's, so a solo queue still starts a fair battle."""
    sid = f"SYS-{student_snapshot.get('student_id')}"
    overall = max(0.0, min(1.0, float(student_snapshot.get("overall_completion", 0.0))))
    power = max(0, int(student_snapshot.get("power", 0)) + int(power_delta))
    return {
        "student_id": sid,
        "grade": student_snapshot.get("grade"),
        "class_id": None,                       # 系统对手不属于任何真实班级
        "nickname": bp.nickname_for(sid, seed=seed),
        "power": power,
        "overall_completion": round(overall, 4),
        "towers": {
            "guards_hp": [br.tower_hp(config.guard_base_hp, overall, config=config)] * config.default_guard_count,
            "king_hp": br.tower_hp(config.king_base_hp, overall, config=config),
        },
        **{key: student_snapshot[key] for key in ("king_subject", "towers", "sprint_by_subject")
           if key in student_snapshot},
        "system": True,
    }


# -------------------------------------------------------------------------------- 匹配
def match_student(student_snapshot: dict[str, Any], pool: list[dict[str, Any]], *,
                  power_window: int = POWER_WINDOW, seed: Any = None) -> dict[str, Any]:
    """Pick the best opponent among frozen ``pool`` snapshots.

    Priority (deterministic): 同校同班 → 同校同年级 → 同校相近战力 → 全站同年级相近战力 → 学典id 稳定排序.
    Peers beyond ``power_window`` are excluded. An empty eligible pool falls back to a system ghost.
    The returned ``opponent`` is a privacy-safe :func:`public_projection` (system ghost included).
    """
    my_id = student_snapshot.get("student_id")
    my_school = student_snapshot.get("school_id")
    my_class = student_snapshot.get("class_id")
    my_grade = student_snapshot.get("grade")
    my_power = int(student_snapshot.get("power", 0))

    def _is_same_school(s: dict[str, Any]) -> bool:
        other_school = s.get("school_id")
        if my_school is None or other_school is None:
            return True
        return int(other_school) == int(my_school)

    def rank(s: dict[str, Any]) -> tuple:
        same_school = 0 if _is_same_school(s) else 1
        same_class = 0 if (same_school == 0 and my_class is not None and s.get("class_id") == my_class) else 1
        same_grade = 0 if (my_grade is not None and s.get("grade") == my_grade) else 1
        gap = abs(int(s.get("power", 0)) - my_power)
        return (same_school, same_class, same_grade, gap, str(s.get("student_id")))

    def _is_same_stage(s: dict[str, Any]) -> bool:
        other_grade = s.get("grade")
        if my_grade is None or other_grade is None:
            return True
        return agp.stage_for_grade(other_grade) == agp.stage_for_grade(my_grade)

    candidates = [
        s for s in pool
        if s.get("student_id") != my_id and _is_same_stage(s) and rank(s)[3] <= power_window
    ]
    if not candidates:
        ghost = system_ghost_opponent(student_snapshot, seed=seed)
        return {"matched": False, "source": "system", "scope": "system", "power_close": True, "opponent": public_projection(ghost)}

    best = min(candidates, key=rank)
    scope = "same_school" if _is_same_school(best) else "cross_school"
    return {
        "matched": True,
        "source": "peer",
        "scope": scope,
        "power_close": abs(int(best.get("power", 0)) - my_power) <= power_window,
        "opponent": public_projection(best),
    }


# -------------------------------------------------------------------------------- 幽灵作答脚本
def _resolve_accuracy(snapshot: dict[str, Any], override: float | None) -> float:
    value = override
    if value is None:
        value = snapshot.get("accuracy", snapshot.get("avgAccuracy"))
        if value is not None:
            value = float(value) / 100.0 if float(value) > 1.0 else float(value)
    if value is None:
        overall = snapshot.get("overall_completion")
        value = DEFAULT_GHOST_ACCURACY if overall is None else max(0.62, min(0.92, 0.72 + (float(overall) - 0.5) * 0.4))
    return max(0.0, min(1.0, value))


def _resolve_avg_time(snapshot: dict[str, Any], override: float | None, config: br.BattleConfig) -> float:
    value = override if override is not None else snapshot.get("avg_time", snapshot.get("avgTime"))
    if value is None:
        value = DEFAULT_GHOST_TIME
    return max(1.0, min(float(config.question_time_limit), float(value)))


def ghost_script(snapshot: dict[str, Any], question_count: int, *, seed: Any = 0,
                 accuracy: float | None = None, avg_time: float | None = None,
                 subjects: list[str] | None = None, difficulty: str = "medium",
                 config: br.BattleConfig = br.DEFAULT_CONFIG) -> list[dict[str, Any]]:
    """Generate a deterministic, per-question replay for the opponent from their history + a seed.

    Each entry is ``{"index", "correct", "elapsed", "target"}``, shaped exactly like :func:`battle_rules.resolve_round`
    answers. Correct answers land around the opponent's average time (jittered, within the 20s limit); wrong answers
    come later and count as a lock; ``target`` is ``None`` so the rules engine auto-aims at the lowest-HP tower.
    """
    rng = random.Random(f"{seed}|{snapshot.get('student_id')}")
    history = snapshot.get("history_by_subject", {})
    limit = float(config.question_time_limit)

    script: list[dict[str, Any]] = []
    grade = snapshot.get("grade")
    if grade is not None and int(grade) <= 2:
        time_scale = 1.4
    elif grade is not None and int(grade) >= 7:
        time_scale = 1.25
    else:
        time_scale = 1.0

    preset = ghost_difficulty(difficulty)
    for i in range(max(0, int(question_count))):
        evidence = history.get(subjects[i], {}) if subjects else {}
        base_accuracy = _resolve_accuracy(snapshot, accuracy if accuracy is not None else evidence.get("accuracy"))
        acc = max(0.35, min(0.95, base_accuracy + float(preset["accuracy_delta"])))
        base = _resolve_avg_time(snapshot, avg_time if avg_time is not None else evidence.get("avg_time"), config)
        base = max(1.0, min(limit, base * float(preset["time_multiplier"])))
        correct = rng.random() < acc
        if correct:
            elapsed = rng.uniform(max(1.0, base * 0.6), min(limit, base * 1.4))
        else:
            elapsed = rng.uniform(min(base * 1.1, limit * 0.7), limit)
        if time_scale != 1.0:
            elapsed = min(limit, elapsed * time_scale)
        script.append({"index": i, "correct": correct, "elapsed": round(elapsed, 2), "target": None})
    return script


def replay_ghost(snapshot: dict[str, Any], question_count: int, *, seed: Any = 0,
                 accuracy: float | None = None, avg_time: float | None = None,
                 config: br.BattleConfig = br.DEFAULT_CONFIG):
    """Convenience: produce ``(script, boards)`` where ``boards`` holds the viewer's board and the ghost's starting board.

    The ghost's starting towers come straight from the snapshot; the caller supplies its own board as ``viewer_board``.
    Kept thin so phase 2 routing can drive rounds itself.
    """
    script = ghost_script(snapshot, question_count, seed=seed, accuracy=accuracy, avg_time=avg_time, config=config)
    towers = snapshot.get("towers", {})
    ghost_board = {"guards_hp": list(towers.get("guards_hp", [])), "king_hp": towers.get("king_hp", 0)}
    return script, ghost_board


# -------------------------------------------------------------------------------- OpponentProvider 抽象
@runtime_checkable
class OpponentProvider(Protocol):
    """Protocol for battle matchmaking and round script generation."""

    def match(self, db: Any, student: Any, snapshot: dict[str, Any], *,
              mode: str = "ghost", seed: Any = None) -> dict[str, Any]:
        ...

    def build_round_script(self, match_ctx: dict[str, Any], round_index: int,
                           question: dict[str, Any]) -> dict[str, Any]:
        ...


class GhostOpponentProvider:
    """Standard async ghost provider using historical peer snapshots or system ghost fallback."""

    def match(self, db: Any, student: Any, snapshot: dict[str, Any], *,
              mode: str = "ghost", seed: Any = None) -> dict[str, Any]:
        pool = snapshot.get("candidate_pool", [])
        return match_student(snapshot, pool, seed=seed)

    def build_round_script(self, match_ctx: dict[str, Any], round_index: int,
                           question: dict[str, Any]) -> dict[str, Any]:
        snapshot = match_ctx.get("opponent_snapshot", {})
        config = match_ctx.get("config", br.DEFAULT_CONFIG)
        subject = question.get("subject")
        subjects = [subject] if subject else None
        script = ghost_script(snapshot, 1, seed=f"{match_ctx.get('seed', 0)}_{round_index}",
                              subjects=subjects, config=config)
        return script[0] if script else {"index": round_index, "correct": False, "elapsed": float(config.question_time_limit), "target": None}


_OPPONENT_PROVIDERS: dict[str, OpponentProvider] = {
    "ghost": GhostOpponentProvider(),
}


def register_opponent_provider(mode: str, provider: OpponentProvider) -> None:
    _OPPONENT_PROVIDERS[mode] = provider


def get_opponent_provider(mode: str = "ghost") -> OpponentProvider:
    """Factory function for opponent matchmaking providers."""
    if mode not in _OPPONENT_PROVIDERS:
        raise ValueError(f"Unknown opponent mode: {mode!r}. Supported modes: {sorted(_OPPONENT_PROVIDERS)}")
    return _OPPONENT_PROVIDERS[mode]


__all__ = [
    "DEFAULT_GHOST_ACCURACY",
    "DEFAULT_GHOST_TIME",
    "GhostOpponentProvider",
    "OpponentProvider",
    "POWER_WINDOW",
    "get_opponent_provider",
    "ghost_script",
    "match_student",
    "public_projection",
    "register_opponent_provider",
    "replay_ghost",
    "system_ghost_opponent",
]
