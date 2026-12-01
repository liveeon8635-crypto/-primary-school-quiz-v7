"""知识对战（塔防 · 异步幽灵对战）规则引擎：纯函数、无 IO、不连数据库.

The tower-defense duel runs on a shared set of rules; this module encodes only those rules so the whole game
can be unit-tested without a database, a request, or a clock. Nothing here reads or writes state: callers pass a
board in and get a new board back.

Board model (one per player)::

    {"king_hp": int, "guards_hp": [int, ...]}          # guard tower count is the board's length

Towers are addressed by key: ``"king"`` or ``"guard:<index>"`` (index into ``guards_hp``).

Design facts pinned by the product spec (all overridable through :class:`BattleConfig`):
- 默认地图完成度只抬血量，防御系数固定为 1.0 —— map completion scales a tower's HP only, it never changes damage;
- 守卫塔基础血 1000、王塔基础血 2000、基础伤害 100;
- 王塔减伤：还剩两个及以上守卫 ×0.5、剩一个守卫 ×0.75、守卫全灭 ×1.0；攻击守卫塔本身不减伤;
- 每题 20 秒限时，答错即锁定；双方都答错或都超时则该题作废（不计伤害）；先答对者须在 5 秒内选塔，超时自动打
  对手当前血量最低的塔;
- 整局 180 秒（3 分钟），摧毁王塔立即获胜；到时比各自"最低塔血量"，高者胜，相等判平。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class BattleConfig:
    """All battle numbers in one frozen dataclass so rule constants stay in a single place."""

    guard_base_hp: int = 1000
    king_base_hp: int = 2000
    base_damage: int = 100
    defense_factor: float = 1.0                 # 固定 1.0：默认完成度只抬血量，不影响伤害
    hp_completion_gain: float = 1.0             # 完成度 100% 时血量翻到 ×2（0% 时 ×1）
    king_two_guards_reduction: float = 0.5      # 剩 >=2 个守卫：王塔减伤 ×0.5
    king_one_guard_reduction: float = 0.75      # 剩 1 个守卫：王塔减伤 ×0.75
    king_no_guard_reduction: float = 1.0        # 守卫全灭：王塔无减伤 ×1.0
    question_time_limit: int = 20               # 每题限时（秒）
    tower_pick_timeout: int = 5                 # 先答对后选塔限时（秒），超时自动打最低血塔
    match_duration: int = 180                   # 整局时长（秒）
    default_guard_count: int = 2                # 每方默认两座守卫塔 + 一座王塔
    answer_lock_on_wrong: bool = True           # 答错即锁定本题
    round_count: int | None = None              # 整局题量上限；None 表示沿用调用方按题库容量算出的题量


DEFAULT_CONFIG = BattleConfig()


def round_seconds(config: BattleConfig = DEFAULT_CONFIG) -> int:
    """一题可能占用的最长时间：答题窗口 + 先答对后选塔窗口（选塔计时在交卷之后才启动，是叠加的）。

    服务端依据：``changying/web/battle_views.py`` 的 answer 路由先把题目的 ``issued_at`` 定为发题时刻，
    玩家答对时写入 ``target_started_at = now``；随后选塔请求按 ``now - r.target_started_at`` 判定，
    即两个窗口各走各的计时器，选塔时间不吃答题时间。整局是硬墙：``config.match_duration``。
    """
    return int(config.question_time_limit) + int(config.tower_pick_timeout)


def _rounds_within_match(question_time_limit: int, tower_pick_timeout: int,
                         match_duration: int = 180, floor: int = 3) -> int:
    """能塞进整局硬墙的最大题量：``round_count × 单题最长时间 <= match_duration``。

    取 ``floor`` 为下限，保证低段也不会少到一局只有一两题；若某天时长的压缩让下限也装不下，
    调用方会在开局时按 ``_match_selection`` 再截一次，并把实际题量写进对局快照。
    """
    per_round = int(question_time_limit) + int(tower_pick_timeout)
    if per_round <= 0:
        return int(floor)
    return max(int(floor), int(match_duration) // per_round)


def config_for_grade(grade: int | None) -> BattleConfig:
    """Return a BattleConfig tailored to the student's grade band.

    1–2 年级低段：
    - 仅数学、语文双塔（1 王塔 + 1 守卫塔）
    - 守卫塔存活时王塔减伤系数 0.5，被破后 1.0
    - 每题限时 25 秒，先答对后选塔 10 秒；两个窗口各走各的计时器，单题最多 25 + 10 = 35 秒
    - 整局仍是 180 秒硬墙，所以题量取 5：5 × 35 = 175 <= 180（取 6 则 210 > 180，会被判超时）
    3 年级及以上（或空值）：保持标准三塔制、20s / 5s 节奏与按题库容量计算的题量。
    """
    if grade is not None and int(grade) <= 2:
        return BattleConfig(
            default_guard_count=1,
            king_one_guard_reduction=0.5,
            king_no_guard_reduction=1.0,
            question_time_limit=25,
            tower_pick_timeout=10,
            round_count=_rounds_within_match(question_time_limit=25, tower_pick_timeout=10),
        )
    return DEFAULT_CONFIG

KING = "king"


def _clamp01(value: float) -> float:
    """Clamp a completion ratio into the 0..1 band so bad input cannot inflate HP past the ceiling."""
    return max(0.0, min(1.0, float(value)))


def _is_guard(target: Any) -> bool:
    return isinstance(target, str) and target.startswith("guard:")


def _normalize_target(target: Any) -> str | None:
    """Accept ``"king"`` / ``"guard:<idx>"``; empty or blank means "did not pick" (None)."""
    if not isinstance(target, str):
        return None
    t = target.strip()
    if not t:
        return None
    return t


# -------------------------------------------------------------------------------------- HP 与伤害
def tower_hp(base_hp: int, completion: float, defense_factor: float | None = None,
             *, config: BattleConfig = DEFAULT_CONFIG) -> int:
    """Max HP of one tower given map ``completion`` (0..1). Completion only raises HP; ``defense_factor`` defaults to
    the fixed 1.0, so by design damage is untouched."""
    factor = config.defense_factor if defense_factor is None else float(defense_factor)
    hp = float(base_hp) * (1.0 + config.hp_completion_gain * _clamp01(completion)) * factor
    return int(round(hp))


def king_reduction(guards_alive: int, *, config: BattleConfig = DEFAULT_CONFIG) -> float:
    """Damage multiplier applied to an attack on the king while ``guards_alive`` guard towers still stand."""
    n = int(guards_alive)
    if n >= 2:
        return config.king_two_guards_reduction
    if n == 1:
        return config.king_one_guard_reduction
    return config.king_no_guard_reduction


def damage(base_damage: int, guards_alive: int, target: str, defense_factor: float | None = None,
           *, sprint_completion: float = 0.0, config: BattleConfig = DEFAULT_CONFIG) -> int:
    """Damage dealt to ``target``. Attacking a guard is never reduced; attacking the king is reduced by how many
    guards remain (see :func:`king_reduction`)."""
    factor = config.defense_factor if defense_factor is None else float(defense_factor)
    reduction = 1.0 if _is_guard(target) else king_reduction(guards_alive, config=config)
    return int(round(base_damage * (1.0 + _clamp01(sprint_completion)) * reduction * factor))


# -------------------------------------------------------------------------------------- 棋盘工具
def new_board(*, guard_count: int | None = None, guard_completion: float = 0.0, king_completion: float = 0.0,
              config: BattleConfig = DEFAULT_CONFIG) -> dict[str, Any]:
    """Build a fresh board: ``guard_count`` guard towers and one king, HP scaled from base by each side's map completion."""
    count = config.default_guard_count if guard_count is None else int(guard_count)
    return {
        "guards_hp": [tower_hp(config.guard_base_hp, guard_completion, config=config) for _ in range(count)],
        "king_hp": tower_hp(config.king_base_hp, king_completion, config=config),
    }


def alive_guard_count(board: dict[str, Any]) -> int:
    return sum(1 for hp in board["guards_hp"] if hp > 0)


def king_alive(board: dict[str, Any]) -> bool:
    return board["king_hp"] > 0


def _tower_entries(board: dict[str, Any]) -> list[tuple[str, int]]:
    out = [(KING, board["king_hp"])]
    out += [(f"guard:{i}", hp) for i, hp in enumerate(board["guards_hp"])]
    return out


def lowest_alive_tower(board: dict[str, Any]) -> str | None:
    """The alive tower with the least HP. Ties prefer a guard over the king (break the shield first), then index."""
    alive = [(key, hp) for key, hp in _tower_entries(board) if hp > 0]
    if not alive:
        return None
    return min(alive, key=lambda item: (item[1], 0 if _is_guard(item[0]) else 1, item[0]))[0]


def _clone_board(board: dict[str, Any]) -> dict[str, Any]:
    return {"guards_hp": list(board["guards_hp"]), "king_hp": board["king_hp"]}


def _valid_target(board: dict[str, Any], target: str | None) -> bool:
    if target is None:
        return False
    if target == KING:
        return board["king_hp"] > 0
    if _is_guard(target):
        try:
            idx = int(target.split(":", 1)[1])
        except ValueError:
            return False
        return 0 <= idx < len(board["guards_hp"]) and board["guards_hp"][idx] > 0
    return False


def _apply_target_damage(board: dict[str, Any], target: str, amount: int) -> None:
    if target == KING:
        board["king_hp"] = max(0, board["king_hp"] - amount)
    else:
        idx = int(target.split(":", 1)[1])
        board["guards_hp"][idx] = max(0, board["guards_hp"][idx] - amount)


# -------------------------------------------------------------------------------------- 回合结算
def resolve_round(answers: dict[str, Any], boards: dict[str, Any], *,
                  config: BattleConfig = DEFAULT_CONFIG) -> dict[str, Any]:
    """Apply one question to a two-player board set and return the next boards plus what happened.

    ``answers`` maps a player id to ``{"correct": bool, "elapsed": seconds, "target": "king"|"guard:i"|None}``.
    The fastest player who answered correctly within the time limit is the attacker (others do not strike). With no
    valid attacker the round is voided (双错/超时作废). An attacker whose ``target`` is missing or not currently a
    live tower is auto-aimed at the opponent's lowest-HP tower (先答对 5 秒内选塔超时自动打最低血塔). Wrong answers
    lock that player's attempt when ``config.answer_lock_on_wrong`` is set.
    """
    pids = sorted(boards)
    if len(pids) != 2:
        raise ValueError("resolve_round 需要且仅需要两名玩家")
    left, right = pids
    opp = {left: right, right: left}

    eligible: list[tuple[float, str]] = []
    locked: list[str] = []
    timed_out: list[str] = []
    for pid in pids:
        rec = answers.get(pid) or {}
        correct = bool(rec.get("correct"))
        elapsed = rec.get("elapsed")
        within_limit = elapsed is not None and float(elapsed) <= config.question_time_limit
        if correct and within_limit:
            eligible.append((float(elapsed), pid))
        elif correct:                                   # 答对但超时 → 视作超时
            timed_out.append(pid)
        elif elapsed is None:                           # 没作答 → 超时
            timed_out.append(pid)
        else:                                           # 答错 → 锁定
            if config.answer_lock_on_wrong:
                locked.append(pid)

    new_boards = {pid: _clone_board(boards[pid]) for pid in pids}
    if not eligible:
        return {"attacker": None, "defender": None, "target": None, "auto_target": False,
                "damage": 0, "voided": True, "locked": sorted(locked), "timed_out": sorted(timed_out),
                "boards": new_boards}

    eligible.sort(key=lambda e: (e[0], e[1]))
    _, attacker = eligible[0]
    defender = opp[attacker]
    dboard = new_boards[defender]

    target = _normalize_target((answers.get(attacker) or {}).get("target"))
    auto = False
    if not _valid_target(dboard, target):
        target = lowest_alive_tower(dboard)
        auto = True

    guards_alive = alive_guard_count(dboard)
    dealt = damage(config.base_damage, guards_alive, target,
                   sprint_completion=float(answers[attacker].get("sprint_completion", 0.0)), config=config)
    if target is not None and dealt > 0:
        _apply_target_damage(dboard, target, dealt)
    else:
        dealt = 0

    return {"attacker": attacker, "defender": defender, "target": target, "auto_target": auto,
            "damage": dealt, "voided": False, "locked": sorted(locked), "timed_out": sorted(timed_out),
            "boards": new_boards}


# -------------------------------------------------------------------------------------- 胜负判定
def judge_winner(boards: dict[str, Any], elapsed_seconds: float, *,
                 config: BattleConfig = DEFAULT_CONFIG) -> dict[str, Any]:
    """Decide the outcome for ``boards`` (player id -> board) after ``elapsed_seconds``.

    A destroyed king ends the duel immediately for the other side; if both kings fall together it is a draw.
    When time runs out with kings standing, the side whose weakest (lowest-HP) tower is stronger wins; equal weakest
    towers draw.
    """
    down = sorted(pid for pid, b in boards.items() if not king_alive(b))

    if len(down) == 1:
        winner = next(pid for pid in boards if pid not in down)
        return {"result": "win", "winner": winner, "reason": "king_destroyed", "scores": _weakest_map(boards)}
    if len(down) >= 2:
        return {"result": "draw", "winner": None, "reason": "king_destroyed_mutual", "scores": _weakest_map(boards)}

    if float(elapsed_seconds) >= config.match_duration:
        scores = _weakest_map(boards)
        ranked = sorted(scores, key=lambda pid: (-scores[pid], pid))
        best = scores[ranked[0]]
        rest = scores[ranked[1]] if len(ranked) > 1 else best
        if best > rest:
            return {"result": "win", "winner": ranked[0], "reason": "time_out_weakest_tower", "scores": scores}
        return {"result": "draw", "winner": None, "reason": "time_out_equal_weakest", "scores": scores}

    return {"result": "ongoing", "winner": None, "reason": "ongoing", "scores": _weakest_map(boards)}


def _weakest_map(boards: dict[str, Any]) -> dict[str, int]:
    return {pid: min((hp for _, hp in _tower_entries(b) if True), default=0) for pid, b in boards.items()}


__all__ = [
    "BattleConfig",
    "DEFAULT_CONFIG",
    "KING",
    "alive_guard_count",
    "config_for_grade",
    "damage",
    "judge_winner",
    "king_reduction",
    "lowest_alive_tower",
    "new_board",
    "resolve_round",
    "round_seconds",
    "tower_hp",
]
