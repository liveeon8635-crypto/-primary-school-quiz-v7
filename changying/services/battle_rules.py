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


@dataclass(frozen=True)
class TowerBoard:
    """Immutable tower board model with optional one-shot shield flags."""

    king_hp: int
    guards_hp: tuple[int, ...] = (1000, 1000)
    king_shield: bool = False
    guards_shield: tuple[bool, ...] = (False, False)

    def to_dict(self) -> dict[str, Any]:
        g_shields = list(self.guards_shield)
        if len(g_shields) < len(self.guards_hp):
            g_shields.extend([False] * (len(self.guards_hp) - len(g_shields)))
        elif len(g_shields) > len(self.guards_hp):
            g_shields = g_shields[: len(self.guards_hp)]
        return {
            "king_hp": int(self.king_hp),
            "guards_hp": [int(hp) for hp in self.guards_hp],
            "king_shield": bool(self.king_shield),
            "guards_shield": [bool(s) for s in g_shields],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | "TowerBoard") -> "TowerBoard":
        if isinstance(data, cls):
            return data
        guards_hp = tuple(int(hp) for hp in (data.get("guards_hp") or []))
        raw_shields = data.get("guards_shield")
        if raw_shields is None:
            guards_shield = tuple(False for _ in guards_hp)
        else:
            s_list = [bool(x) for x in raw_shields]
            if len(s_list) < len(guards_hp):
                s_list.extend([False] * (len(guards_hp) - len(s_list)))
            guards_shield = tuple(s_list[: len(guards_hp)])
        return cls(
            king_hp=int(data.get("king_hp", 0)),
            guards_hp=guards_hp,
            king_shield=bool(data.get("king_shield", False)),
            guards_shield=guards_shield,
        )


def _as_board_dict(board: dict[str, Any] | TowerBoard) -> dict[str, Any]:
    if isinstance(board, TowerBoard):
        return board.to_dict()
    return board


def lane_for_target(target: str | None) -> str:
    """Map tower target key to arena bridge lane: left / right / center."""
    if target == "guard:0":
        return "left"
    if target == "guard:1":
        return "right"
    return "center"


def count_crowns(enemy_board: dict[str, Any] | TowerBoard) -> int:
    """Crowns earned against ``enemy_board``: 3 if king is down, else count of destroyed guards."""
    b = _as_board_dict(enemy_board)
    if int(b.get("king_hp", 0)) <= 0:
        return 3
    return sum(1 for hp in (b.get("guards_hp") or []) if int(hp) <= 0)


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


def _clone_board(board: dict[str, Any] | TowerBoard) -> dict[str, Any]:
    b = _as_board_dict(board)
    cloned: dict[str, Any] = {"guards_hp": list(b["guards_hp"]), "king_hp": int(b["king_hp"])}
    if "king_shield" in b:
        cloned["king_shield"] = bool(b["king_shield"])
    if "guards_shield" in b:
        cloned["guards_shield"] = [bool(s) for s in b["guards_shield"]]
    return cloned


def _ensure_shields(board: dict[str, Any]) -> None:
    g_len = len(board["guards_hp"])
    if "king_shield" not in board:
        board["king_shield"] = False
    shields = list(board.get("guards_shield") or [])
    if len(shields) < g_len:
        shields.extend([False] * (g_len - len(shields)))
    board["guards_shield"] = [bool(s) for s in shields[:g_len]]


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


def apply_attack(enemy_board: dict[str, Any] | TowerBoard, target: str, raw_damage: int) -> dict[str, Any]:
    """Apply an attack to ``enemy_board``. If the target tower has a shield, damage is halved and shield is consumed."""
    was_dataclass = isinstance(enemy_board, TowerBoard)
    board = _clone_board(enemy_board)
    has_shield_keys = "king_shield" in board or "guards_shield" in board or was_dataclass
    blocked = False
    actual_damage = max(0, int(raw_damage))
    if _valid_target(board, target) and actual_damage > 0:
        if target == KING:
            if board.get("king_shield"):
                actual_damage = int(round(actual_damage * 0.5))
                board["king_shield"] = False
                blocked = True
        elif _is_guard(target):
            idx = int(target.split(":", 1)[1])
            shields = board.get("guards_shield") or []
            if 0 <= idx < len(shields) and shields[idx]:
                actual_damage = int(round(actual_damage * 0.5))
                board["guards_shield"][idx] = False
                blocked = True
        _apply_target_damage(board, target, actual_damage)
    else:
        actual_damage = 0
    if has_shield_keys:
        _ensure_shields(board)
    out_board: Any = TowerBoard.from_dict(board) if was_dataclass else board
    return {
        "board": out_board,
        "target": target,
        "damage": actual_damage,
        "blocked_by_shield": blocked,
    }


def apply_defend(
    friendly_board: dict[str, Any] | TowerBoard,
    target: str | None,
    base_damage: int,
    max_board: dict[str, Any] | TowerBoard | None = None,
) -> dict[str, Any]:
    """Heal a chosen alive friendly tower by ``round(base_damage * 0.8)`` (capped at max_hp) and grant a shield."""
    was_dataclass = isinstance(friendly_board, TowerBoard)
    board = _clone_board(friendly_board)
    _ensure_shields(board)
    chosen = _normalize_target(target)
    auto = False
    if not _valid_target(board, chosen):
        chosen = lowest_alive_tower(board)
        auto = True
    heal_amount = max(0, int(round(float(base_damage) * 0.8)))
    healed = 0
    max_dict = _as_board_dict(max_board) if max_board is not None else None
    if chosen == KING:
        before = int(board["king_hp"])
        cap = int(max_dict["king_hp"]) if max_dict and "king_hp" in max_dict else before + heal_amount
        after = min(cap, before + heal_amount)
        board["king_hp"] = max(before, after)
        healed = max(0, board["king_hp"] - before)
        board["king_shield"] = True
    elif chosen is not None and _is_guard(chosen):
        idx = int(chosen.split(":", 1)[1])
        before = int(board["guards_hp"][idx])
        if max_dict and "guards_hp" in max_dict and 0 <= idx < len(max_dict["guards_hp"]):
            cap = int(max_dict["guards_hp"][idx])
        else:
            cap = before + heal_amount
        after = min(cap, before + heal_amount)
        board["guards_hp"][idx] = max(before, after)
        healed = max(0, board["guards_hp"][idx] - before)
        board["guards_shield"][idx] = True
    out_board: Any = TowerBoard.from_dict(board) if was_dataclass else board
    return {
        "board": out_board,
        "target": chosen,
        "auto_target": auto,
        "healed": healed,
        "shielded": chosen is not None,
    }


# -------------------------------------------------------------------------------------- 回合结算
def resolve_round(answers: dict[str, Any], boards: dict[str, Any], *,
                  config: BattleConfig = DEFAULT_CONFIG,
                  max_boards: dict[str, Any] | None = None) -> dict[str, Any]:
    """Apply one question to a two-player board set and return the next boards plus what happened.

    ``answers`` maps a player id to ``{"correct": bool, "elapsed": seconds, "target": "king"|"guard:i"|None, "action": "attack"|"defend"}``.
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
                "action": "attack", "lane": "center", "blockedByShield": False, "healed": 0,
                "damage": 0, "voided": True, "locked": sorted(locked), "timed_out": sorted(timed_out),
                "boards": new_boards}

    eligible.sort(key=lambda e: (e[0], e[1]))
    _, attacker = eligible[0]
    defender = opp[attacker]
    rec = answers.get(attacker) or {}
    action = str(rec.get("action") or "attack").strip().lower()
    if action not in ("attack", "defend", "skill"):
        action = "attack"
    sprint_comp = float(rec.get("sprint_completion", 0.0))
    map_comp = float(rec.get("map_completion", 0.0))
    relics = rec.get("relics") or {}
    is_crit = bool(rec.get("crit", False))
    dmg_mult = float(rec.get("damage_multiplier", 1.0))
    if dmg_mult <= 0:
        dmg_mult = 1.0

    if action == "skill":
        skill_subj = str(rec.get("skill_subject") or "数学")
        awakened = bool(rec.get("awakened", False))
        scaled_base = int(round(config.base_damage * (1.0 + 0.3 * _clamp01(map_comp) + 0.7 * _clamp01(sprint_comp))))
        if is_crit:
            scaled_base = int(round(scaled_base * 1.5))
        dboard = new_boards[defender]
        target = _normalize_target(rec.get("target"))
        auto = False
        if skill_subj == "语文":
            # 马良「神笔绘城」：全存活塔回 150(觉醒250) HP + 刷新护盾
            heal_amt = 250 if awakened else 150
            if relics.get("语文"):
                heal_amt += 40
            ab = _as_board_dict(new_boards[attacker])
            mb = _as_board_dict((max_boards or {}).get(attacker)) if (max_boards or {}).get(attacker) else None
            total_healed = 0
            if ab["king_hp"] > 0:
                cap = int(mb["king_hp"]) if mb else ab["king_hp"] + heal_amt
                nh = min(cap, ab["king_hp"] + heal_amt)
                total_healed += max(0, nh - ab["king_hp"])
                ab["king_hp"] = nh
                ab["king_shield"] = True
            gh = list(ab["guards_hp"])
            gs = list(ab["guards_shield"])
            mgh = list(mb["guards_hp"]) if mb else []
            for idx, hp in enumerate(gh):
                if hp > 0:
                    cap = int(mgh[idx]) if idx < len(mgh) else hp + heal_amt
                    nh = min(cap, hp + heal_amt)
                    total_healed += max(0, nh - hp)
                    gh[idx] = nh
                    gs[idx] = True
            ab["guards_hp"] = gh
            ab["guards_shield"] = gs
            new_boards[attacker] = ab
            return {"attacker": attacker, "defender": defender, "target": "king", "auto_target": False,
                    "action": "skill", "skillSubject": "语文", "skillName": "神笔绘城", "awakened": awakened,
                    "lane": "center", "blockedByShield": False, "healed": total_healed, "crit": is_crit,
                    "damage": 0, "voided": False, "locked": sorted(locked), "timed_out": sorted(timed_out),
                    "effects": [{"type": "maliang_heal", "healed": total_healed, "awakened": awakened}],
                    "boards": new_boards}
        if not _valid_target(dboard, target):
            target = lowest_alive_tower(dboard)
            auto = True
        if skill_subj == "数学":
            # 哪吒「火尖枪破盾」：1.6x(觉醒2.0x)伤害并无视且击碎护盾
            mult = 2.0 if awakened else 1.6
            if relics.get("数学"):
                mult *= 1.15
            dealt = int(round(scaled_base * mult))
            db_dict = _as_board_dict(dboard)
            if target == "king":
                db_dict["king_hp"] = max(0, db_dict["king_hp"] - dealt)
                db_dict["king_shield"] = False
            elif target and target.startswith("guard:"):
                idx = int(target.split(":")[1])
                gh = list(db_dict["guards_hp"])
                gs = list(db_dict["guards_shield"])
                if 0 <= idx < len(gh):
                    gh[idx] = max(0, gh[idx] - dealt)
                    gs[idx] = False
                db_dict["guards_hp"] = gh
                db_dict["guards_shield"] = gs
            new_boards[defender] = db_dict
            return {"attacker": attacker, "defender": defender, "target": target, "auto_target": auto,
                    "action": "skill", "skillSubject": "数学", "skillName": "火尖枪破盾", "awakened": awakened,
                    "lane": lane_for_target(target), "blockedByShield": False, "healed": 0, "crit": is_crit,
                    "damage": dealt, "voided": False, "locked": sorted(locked), "timed_out": sorted(timed_out),
                    "effects": [{"type": "nezha_pierce", "damage": dealt, "awakened": awakened}],
                    "boards": new_boards}
        # 英语 精卫「填海溅射」：主目标 1.0x(觉醒1.1x) + 其余存活敌塔溅射 50%(觉醒75%)
        main_mult = 1.1 if awakened else 1.0
        splash_mult = 0.75 if awakened else 0.5
        main_raw = int(round(scaled_base * main_mult))
        splash_raw = int(round(scaled_base * splash_mult))
        atk_res = apply_attack(dboard, target, main_raw) if target else {"board": _as_board_dict(dboard), "damage": 0, "blocked_by_shield": False}
        db_dict = atk_res["board"]
        total_dealt = int(atk_res["damage"])
        for t_key in (["king"] + [f"guard:{i}" for i in range(len(db_dict["guards_hp"]))]):
            if t_key == target:
                continue
            if _valid_target(db_dict, t_key):
                sp = apply_attack(db_dict, t_key, splash_raw)
                db_dict = sp["board"]
                total_dealt += int(sp["damage"])
        new_boards[defender] = db_dict
        return {"attacker": attacker, "defender": defender, "target": target, "auto_target": auto,
                "action": "skill", "skillSubject": "英语", "skillName": "填海溅射", "awakened": awakened,
                "lane": lane_for_target(target), "blockedByShield": bool(atk_res["blocked_by_shield"]),
                "healed": 0, "crit": is_crit, "damage": total_dealt, "voided": False,
                "locked": sorted(locked), "timed_out": sorted(timed_out),
                "effects": [{"type": "jingwei_splash", "damage": total_dealt, "awakened": awakened}],
                "boards": new_boards}

    if action == "defend":
        scaled_base = int(round(config.base_damage * (1.0 + _clamp01(sprint_comp)) * config.defense_factor))
        if relics.get("语文"):
            scaled_base += 50  # 0.8 * 50 = +40 HP 金墨砚加成
        max_b = (max_boards or {}).get(attacker)
        def_res = apply_defend(new_boards[attacker], rec.get("target"), scaled_base, max_board=max_b)
        new_boards[attacker] = def_res["board"]
        chosen_target = def_res["target"]
        return {"attacker": attacker, "defender": defender, "target": chosen_target,
                "auto_target": bool(def_res["auto_target"]),
                "action": "defend", "lane": lane_for_target(chosen_target),
                "blockedByShield": False, "healed": int(def_res["healed"]), "crit": False,
                "damage": 0, "voided": False, "locked": sorted(locked), "timed_out": sorted(timed_out),
                "boards": new_boards}

    dboard = new_boards[defender]
    target = _normalize_target(rec.get("target"))
    auto = False
    if not _valid_target(dboard, target):
        target = lowest_alive_tower(dboard)
        auto = True

    guards_alive = alive_guard_count(dboard)
    eff_comp = 0.3 * _clamp01(map_comp) + 0.7 * _clamp01(sprint_comp) if map_comp > 0 else _clamp01(sprint_comp)
    raw_dealt = damage(config.base_damage, guards_alive, target,
                       sprint_completion=eff_comp, config=config)
    if dmg_mult != 1.0:
        raw_dealt = int(round(raw_dealt * dmg_mult))
    if relics.get("数学"):
        raw_dealt = int(round(raw_dealt * 1.15))
    if is_crit:
        raw_dealt = int(round(raw_dealt * 1.5))
    if target is not None and raw_dealt > 0:
        d_dict = _as_board_dict(dboard)
        g_shields = d_dict.get("guards_shield") or ()
        if target == "king":
            has_sh = bool(d_dict.get("king_shield", False))
        elif target.startswith("guard:"):
            g_idx = int(target.split(":")[1])
            has_sh = bool(g_shields[g_idx]) if 0 <= g_idx < len(g_shields) else False
        else:
            has_sh = False
        if has_sh and relics.get("英语"):
            raw_dealt = int(round(raw_dealt * 1.3))
        atk_res = apply_attack(dboard, target, raw_dealt)
        new_boards[defender] = atk_res["board"]
        dealt = int(atk_res["damage"])
        blocked = bool(atk_res["blocked_by_shield"])
    else:
        dealt = 0
        blocked = False

    return {"attacker": attacker, "defender": defender, "target": target, "auto_target": auto,
            "action": "attack", "lane": lane_for_target(target),
            "blockedByShield": blocked, "healed": 0, "crit": is_crit,
            "damage": dealt, "voided": False, "locked": sorted(locked), "timed_out": sorted(timed_out),
            "boards": new_boards}


# -------------------------------------------------------------------------------------- 胜负判定
def _crowns_map(boards: dict[str, Any]) -> dict[str, int]:
    pids = list(boards.keys())
    if len(pids) != 2:
        return {pid: 0 for pid in pids}
    a, b = pids[0], pids[1]
    return {a: count_crowns(boards[b]), b: count_crowns(boards[a])}


def judge_winner(boards: dict[str, Any], elapsed_seconds: float, *,
                 config: BattleConfig = DEFAULT_CONFIG) -> dict[str, Any]:
    """Decide the outcome for ``boards`` (player id -> board) after ``elapsed_seconds``.

    A destroyed king ends the duel immediately for the other side; if both kings fall together it is a draw.
    When time runs out with kings standing, first compare crowns earned (destroyed enemy towers); if tied,
    the side whose weakest (lowest-HP) tower is stronger wins; equal weakest towers draw.
    """
    down = sorted(pid for pid, b in boards.items() if not king_alive(_as_board_dict(b)))
    crowns = _crowns_map(boards)

    if len(down) == 1:
        winner = next(pid for pid in boards if pid not in down)
        return {"result": "win", "winner": winner, "reason": "king_destroyed",
                "scores": _weakest_map(boards), "crowns": crowns}
    if len(down) >= 2:
        return {"result": "draw", "winner": None, "reason": "king_destroyed_mutual",
                "scores": _weakest_map(boards), "crowns": crowns}

    if float(elapsed_seconds) >= config.match_duration:
        crown_ranked = sorted(crowns, key=lambda pid: (-crowns[pid], pid))
        if len(crown_ranked) >= 2 and crowns[crown_ranked[0]] > crowns[crown_ranked[1]]:
            return {"result": "win", "winner": crown_ranked[0], "reason": "time_out_crowns",
                    "scores": _weakest_map(boards), "crowns": crowns}
        scores = _weakest_map(boards)
        ranked = sorted(scores, key=lambda pid: (-scores[pid], pid))
        best = scores[ranked[0]]
        rest = scores[ranked[1]] if len(ranked) > 1 else best
        if best > rest:
            return {"result": "win", "winner": ranked[0], "reason": "time_out_weakest_tower",
                    "scores": scores, "crowns": crowns}
        return {"result": "draw", "winner": None, "reason": "time_out_equal_weakest",
                "scores": scores, "crowns": crowns}

    return {"result": "ongoing", "winner": None, "reason": "ongoing",
            "scores": _weakest_map(boards), "crowns": crowns}


DOUBLE_DAMAGE_WINDOW_SECONDS = 60
OVERTIME_SECONDS = 120
DOUBLE_DAMAGE_MULTIPLIER = 1.5


def is_double_damage_phase(elapsed_seconds: float, *, in_overtime: bool = False,
                           config: BattleConfig = DEFAULT_CONFIG) -> bool:
    """Return True during the final 60s of regular time or any overtime period."""
    if in_overtime:
        return True
    limit = float(getattr(config, "match_duration", getattr(config, "match_time_limit", 180)))
    remaining = limit - float(elapsed_seconds)
    return remaining <= DOUBLE_DAMAGE_WINDOW_SECONDS


def should_enter_overtime(boards: dict[str, Any], elapsed_seconds: float, *,
                          in_overtime: bool = False,
                          config: BattleConfig = DEFAULT_CONFIG) -> bool:
    """Return True if regular time expired with both kings alive and tied crowns."""
    limit = float(getattr(config, "match_duration", getattr(config, "match_time_limit", 180)))
    if in_overtime or float(elapsed_seconds) < limit:
        return False
    if any(not king_alive(_as_board_dict(b)) for b in boards.values()):
        return False
    crowns = _crowns_map(boards)
    vals = list(crowns.values())
    return len(vals) == 2 and vals[0] == vals[1]


def judge_overtime_sudden_death(boards: dict[str, Any], start_crowns: dict[str, int],
                                overtime_elapsed: float) -> dict[str, Any]:
    """Clash Royale sudden-death overtime: first side to destroy any extra tower wins immediately."""
    down = sorted(pid for pid, b in boards.items() if not king_alive(_as_board_dict(b)))
    crowns = _crowns_map(boards)
    if len(down) == 1:
        winner = next(pid for pid in boards if pid not in down)
        return {"result": "win", "winner": winner, "reason": "king_destroyed",
                "scores": _weakest_map(boards), "crowns": crowns}
    pids = sorted(boards)
    a, b = pids[0], pids[1]
    a_gained = crowns[a] > int(start_crowns.get(a, 0))
    b_gained = crowns[b] > int(start_crowns.get(b, 0))
    if a_gained and not b_gained:
        return {"result": "win", "winner": a, "reason": "sudden_death",
                "scores": _weakest_map(boards), "crowns": crowns}
    if b_gained and not a_gained:
        return {"result": "win", "winner": b, "reason": "sudden_death",
                "scores": _weakest_map(boards), "crowns": crowns}
    if float(overtime_elapsed) < OVERTIME_SECONDS:
        return {"result": "ongoing", "winner": None, "reason": "overtime_ongoing",
                "scores": _weakest_map(boards), "crowns": crowns}
    # 加时耗尽 → 决胜时刻（Tiebreaker）
    scores = _weakest_map(boards)
    if scores[a] != scores[b]:
        winner = a if scores[a] > scores[b] else b
        return {"result": "win", "winner": winner, "reason": "tiebreaker_weakest_tower",
                "scores": scores, "crowns": crowns}
    return {"result": "draw", "winner": None, "reason": "overtime_draw",
            "scores": scores, "crowns": crowns}


def _weakest_map(boards: dict[str, Any]) -> dict[str, int]:
    return {pid: min((hp for _, hp in _tower_entries(_as_board_dict(b)) if True), default=0) for pid, b in boards.items()}


__all__ = [
    "BattleConfig",
    "DEFAULT_CONFIG",
    "KING",
    "TowerBoard",
    "alive_guard_count",
    "apply_attack",
    "apply_defend",
    "config_for_grade",
    "count_crowns",
    "damage",
    "judge_winner",
    "king_reduction",
    "lane_for_target",
    "lowest_alive_tower",
    "new_board",
    "resolve_round",
    "round_seconds",
    "tower_hp",
]
