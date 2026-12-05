"""Unit tests for the tower-defense battle rules engine (pure, no DB, no clock)."""
from __future__ import annotations

import pytest

from changying.services.battle_rules import (
    BattleConfig,
    alive_guard_count,
    config_for_grade,
    damage,
    judge_winner,
    king_reduction,
    lowest_alive_tower,
    new_board,
    resolve_round,
    round_seconds,
    tower_hp,
)
from changying.services import battle_matchmaking


# ---------------------------------------------------------------- tower_hp
def test_ghost_difficulty_changes_script_and_trophy_delta_only_by_tier():
    snapshot = {"student_id": 91, "grade": 5, "accuracy": 0.6, "avg_time": 8.0}
    scripts = {
        level: battle_matchmaking.ghost_script(snapshot, 5000, seed="difficulty-test", difficulty=level)
        for level in ("beginner", "medium", "advanced")
    }
    correct_counts = {level: sum(answer["correct"] for answer in script) for level, script in scripts.items()}
    assert correct_counts["beginner"] < correct_counts["medium"] < correct_counts["advanced"]
    avg_times = {level: sum(answer["elapsed"] for answer in script) / len(script) for level, script in scripts.items()}
    assert avg_times["beginner"] > avg_times["medium"] > avg_times["advanced"]
    assert [battle_matchmaking.ghost_trophy_delta("win", level) for level in ("beginner", "medium", "advanced")] == [20, 30, 40]
    assert [battle_matchmaking.ghost_trophy_delta("draw", level) for level in ("beginner", "medium", "advanced")] == [5, 5, 5]
    assert [battle_matchmaking.ghost_trophy_delta("loss", level) for level in ("beginner", "medium", "advanced")] == [-10, -10, -10]
    assert battle_matchmaking.ghost_difficulty("unknown")["label"] == "中级"


def test_guard_tower_hp_scales_only_with_completion():
    assert tower_hp(1000, 0.0) == 1000
    assert tower_hp(1000, 0.5) == 1500
    assert tower_hp(1000, 1.0) == 2000


def test_king_tower_hp_base_and_completion():
    assert tower_hp(2000, 0.0) == 2000
    assert tower_hp(2000, 1.0) == 4000


def test_tower_hp_clamps_completion_out_of_band():
    assert tower_hp(1000, 5.0) == 2000          # >1 clamps to 1.0
    assert tower_hp(1000, -3.0) == 1000         # <0 clamps to 0.0


def test_tower_hp_defense_factor_is_one_by_default():
    assert tower_hp(1000, 1.0) == tower_hp(1000, 1.0, defense_factor=1.0)
    assert tower_hp(1000, 1.0, defense_factor=0.5) == 1000   # 2000 * 0.5


# ---------------------------------------------------------------- king_reduction
def test_king_reduction_by_guards_alive():
    assert king_reduction(2) == 0.5
    assert king_reduction(1) == 0.75
    assert king_reduction(0) == 1.0
    assert king_reduction(3) == 0.5               # ">=2 guards" all use the 0.5 tier


# ---------------------------------------------------------------- damage
def test_attacking_guard_is_never_reduced():
    for guards in (0, 1, 2, 5):
        assert damage(100, guards, "guard:0") == 100


def test_attacking_king_is_reduced_by_guards():
    assert damage(100, 2, "king") == 50
    assert damage(100, 1, "king") == 75
    assert damage(100, 0, "king") == 100


def test_damage_respects_defense_factor():
    assert damage(100, 2, "king", defense_factor=0.5) == 25    # 100 * 0.5 * 0.5


# ---------------------------------------------------------------- board helpers
def test_new_board_default_two_guards_scaled_by_completion():
    board = new_board(guard_completion=0.5, king_completion=0.5)
    assert board["guards_hp"] == [1500, 1500]
    assert board["king_hp"] == 3000


def test_alive_guard_count_and_lowest_tower():
    board = {"guards_hp": [300, 900, 0], "king_hp": 2000}
    assert alive_guard_count(board) == 2
    assert lowest_alive_tower(board) == "guard:0"


def test_lowest_tower_prefers_guard_over_equal_king_and_breaks_shield_first():
    board = {"guards_hp": [500], "king_hp": 500}
    assert lowest_alive_tower(board) == "guard:0"          # guard before king on a tie


def test_lowest_tower_returns_king_when_all_guards_dead():
    board = {"guards_hp": [0, 0], "king_hp": 1200}
    assert alive_guard_count(board) == 0
    assert lowest_alive_tower(board) == "king"


# ---------------------------------------------------------------- resolve_round
def test_round_is_voided_when_noone_answers_correctly():
    boards = {"A": {"guards_hp": [1000, 1000], "king_hp": 2000},
              "B": {"guards_hp": [1000, 1000], "king_hp": 2000}}
    result = resolve_round({"A": {"correct": False, "elapsed": 5},
                            "B": {"correct": False, "elapsed": 8}}, boards)
    assert result["voided"] is True
    assert result["attacker"] is None
    assert result["damage"] == 0
    assert result["boards"] == boards            # nothing changed


def test_round_double_timeout_voids_and_marks_timed_out():
    boards = {"A": {"guards_hp": [1000], "king_hp": 2000},
              "B": {"guards_hp": [1000], "king_hp": 2000}}
    result = resolve_round({"A": {"correct": False, "elapsed": None},
                            "B": {"correct": False, "elapsed": None}}, boards)
    assert result["voided"] is True
    assert result["timed_out"] == ["A", "B"]


def test_correct_attacker_strikes_opponent_guard_without_reduction():
    boards = {"A": {"guards_hp": [1000, 1000], "king_hp": 2000},
              "B": {"guards_hp": [1000, 1000], "king_hp": 2000}}
    result = resolve_round({"A": {"correct": True, "elapsed": 6, "target": "guard:0"},
                            "B": {"correct": False, "elapsed": 12, "target": None}}, boards)
    assert result["attacker"] == "A"
    assert result["defender"] == "B"
    assert result["target"] == "guard:0"
    assert result["auto_target"] is False
    assert result["damage"] == 100
    assert result["boards"]["B"]["guards_hp"] == [900, 1000]
    assert result["locked"] == ["B"]             # 答错即锁定
    assert result["boards"]["A"] == boards["A"]  # attacker board untouched


def test_king_attack_applies_guard_reduction():
    boards = {"A": {"guards_hp": [1000, 1000], "king_hp": 2000},
              "B": {"guards_hp": [1000, 1000], "king_hp": 2000}}
    result = resolve_round({"A": {"correct": True, "elapsed": 3, "target": "king"},
                            "B": {"correct": True, "elapsed": 4, "target": "king"}}, boards)
    assert result["attacker"] == "A"             # fastest correct attacker wins
    assert result["target"] == "king"
    assert result["damage"] == 50                # 2 guards still alive -> x0.5
    assert result["boards"]["B"]["king_hp"] == 1950


def test_auto_target_picks_lowest_alive_tower_when_no_selection():
    boards = {"A": {"guards_hp": [1000, 1000], "king_hp": 2000},
              "B": {"guards_hp": [900, 400], "king_hp": 2000}}
    result = resolve_round({"A": {"correct": True, "elapsed": 5, "target": None},
                            "B": {"correct": False, "elapsed": 9, "target": None}}, boards)
    assert result["auto_target"] is True
    assert result["target"] == "guard:1"         # lowest HP (400) tower
    assert result["damage"] == 100
    assert result["boards"]["B"]["guards_hp"] == [900, 300]


def test_invalid_target_falls_back_to_auto():
    boards = {"A": {"guards_hp": [1000], "king_hp": 2000},
              "B": {"guards_hp": [0, 700], "king_hp": 1500}}
    result = resolve_round({"A": {"correct": True, "elapsed": 4, "target": "guard:0"},   # guard:0 already dead
                            "B": {"correct": False, "elapsed": 4, "target": None}}, boards)
    assert result["auto_target"] is True
    assert result["target"] == "guard:1"         # next lowest alive guard


def test_wrong_answer_times_out_beyond_limit():
    boards = {"A": {"guards_hp": [1000], "king_hp": 2000},
              "B": {"guards_hp": [1000], "king_hp": 2000}}
    result = resolve_round({"A": {"correct": True, "elapsed": 21, "target": "king"},   # over the 20s limit
                            "B": {"correct": False, "elapsed": 5}}, boards)
    assert result["voided"] is True
    assert result["timed_out"] == ["A"]
    assert result["locked"] == ["B"]


def test_resolve_round_requires_exactly_two_players():
    with pytest.raises(ValueError):
        resolve_round({}, {"A": {"guards_hp": [1], "king_hp": 1}})


def test_resolve_round_is_pure_returns_new_boards():
    boards = {"A": {"guards_hp": [1000, 1000], "king_hp": 2000},
              "B": {"guards_hp": [1000, 1000], "king_hp": 2000}}
    resolve_round({"A": {"correct": True, "elapsed": 1, "target": "guard:0"},
                   "B": {"correct": False, "elapsed": 1}}, boards)
    assert boards["B"]["guards_hp"] == [1000, 1000]     # input not mutated


# ---------------------------------------------------------------- judge_winner
def test_king_destroyed_gives_immediate_win_to_other_side():
    boards = {"A": {"guards_hp": [0], "king_hp": 0},
              "B": {"guards_hp": [800], "king_hp": 1800}}
    verdict = judge_winner(boards, 30)
    assert verdict["result"] == "win"
    assert verdict["winner"] == "B"
    assert verdict["reason"] == "king_destroyed"


def test_mutual_king_destruction_is_a_draw():
    boards = {"A": {"guards_hp": [0], "king_hp": 0},
              "B": {"guards_hp": [0], "king_hp": 0}}
    verdict = judge_winner(boards, 30)
    assert verdict["result"] == "draw"
    assert verdict["reason"] == "king_destroyed_mutual"


def test_before_time_out_and_kings_alive_is_ongoing():
    boards = {"A": {"guards_hp": [1000, 1000], "king_hp": 2000},
              "B": {"guards_hp": [1000, 1000], "king_hp": 2000}}
    verdict = judge_winner(boards, 179)
    assert verdict["result"] == "ongoing"


def test_time_out_compares_weakest_tower_and_higher_wins():
    boards = {"A": {"guards_hp": [10, 999], "king_hp": 1500},     # weakest = 10
              "B": {"guards_hp": [500, 600], "king_hp": 1200}}   # weakest = 500
    verdict = judge_winner(boards, 180)
    assert verdict["result"] == "win"
    assert verdict["winner"] == "B"
    assert verdict["reason"] == "time_out_weakest_tower"
    assert verdict["scores"] == {"A": 10, "B": 500}


def test_time_out_equal_weakest_is_a_draw():
    boards = {"A": {"guards_hp": [300, 900], "king_hp": 2000},
              "B": {"guards_hp": [300, 1200], "king_hp": 1500}}
    verdict = judge_winner(boards, 200)
    assert verdict["result"] == "draw"
    assert verdict["winner"] is None
    assert verdict["reason"] == "time_out_equal_weakest"


def test_judge_winner_honours_custom_config_duration():
    cfg = BattleConfig(match_duration=10)
    boards = {"A": {"guards_hp": [5, 5], "king_hp": 2000},
              "B": {"guards_hp": [9, 9], "king_hp": 2000}}
    assert judge_winner(boards, 12, config=cfg)["result"] == "win"
    assert judge_winner(boards, 5, config=cfg)["result"] == "ongoing"


# ------------------------------------------- config_for_grade 与单题耗时预算
def test_round_seconds_adds_answer_and_pick_windows():
    # 服务端两段计时叠加：答题 issued_at → 交卷，选塔 target_started_at → 选定，互不占用时间。
    assert round_seconds(BattleConfig()) == 25
    assert round_seconds(BattleConfig(question_time_limit=25, tower_pick_timeout=10)) == 35


@pytest.mark.parametrize("grade", [1, 2])
def test_low_grade_rounds_fit_inside_match_duration(grade):
    config = config_for_grade(grade)
    assert config.round_count is not None
    assert config.round_count * round_seconds(config) <= config.match_duration


@pytest.mark.parametrize("grade", [1, 2, 3, 4, 5, 6])
def test_every_grade_planned_rounds_fit_inside_match_duration(grade):
    config = config_for_grade(grade)
    if config.round_count is None:
        return
    assert config.round_count * round_seconds(config) <= config.match_duration


# ------------------------------------------- v4: 护盾攻防、皇冠计分、段位与地图解锁
def test_tower_board_roundtrip_and_backwards_compat():
    from changying.services.battle_rules import TowerBoard

    legacy = {"king_hp": 2000, "guards_hp": [1000, 1000]}
    tb = TowerBoard.from_dict(legacy)
    assert tb.king_shield is False
    assert tb.guards_shield == (False, False)
    d = tb.to_dict()
    assert d == {"king_hp": 2000, "guards_hp": [1000, 1000], "king_shield": False, "guards_shield": [False, False]}


def test_count_crowns_and_timeout_crown_priority():
    from changying.services.battle_rules import count_crowns

    assert count_crowns({"king_hp": 2000, "guards_hp": [1000, 1000]}) == 0
    assert count_crowns({"king_hp": 2000, "guards_hp": [0, 1000]}) == 1
    assert count_crowns({"king_hp": 2000, "guards_hp": [0, 0]}) == 2
    assert count_crowns({"king_hp": 0, "guards_hp": [1000, 1000]}) == 3

    # A 拆了 B 一座守卫塔 (1冠)，B 未拆 A 塔 (0冠)；即便 A 最低塔血量更低，超时也应按皇冠判 A 胜
    boards = {
        "A": {"guards_hp": [50, 1000], "king_hp": 2000},
        "B": {"guards_hp": [0, 900], "king_hp": 2000},
    }
    verdict = judge_winner(boards, 180)
    assert verdict["result"] == "win"
    assert verdict["winner"] == "A"
    assert verdict["reason"] == "time_out_crowns"
    assert verdict["crowns"] == {"A": 1, "B": 0}


def test_apply_defend_and_shield_blocks_half_damage():
    from changying.services.battle_rules import apply_attack, apply_defend

    board = {"king_hp": 2000, "guards_hp": [850, 1000], "king_shield": False, "guards_shield": [False, False]}
    max_board = {"king_hp": 2000, "guards_hp": [1000, 1000]}

    # 回血 round(100 * 0.8) = 80，上限 1000，并挂盾
    defended = apply_defend(board, "guard:0", 100, max_board=max_board)
    assert defended["healed"] == 80
    assert defended["board"]["guards_hp"][0] == 930
    assert defended["board"]["guards_shield"][0] is True

    # 满血塔防守不超上限
    defended_cap = apply_defend(defended["board"], "guard:1", 100, max_board=max_board)
    assert defended_cap["healed"] == 0
    assert defended_cap["board"]["guards_hp"][1] == 1000
    assert defended_cap["board"]["guards_shield"][1] is True

    # 进攻有盾塔：伤害减半且消耗护盾
    hit1 = apply_attack(defended["board"], "guard:0", 100)
    assert hit1["blocked_by_shield"] is True
    assert hit1["damage"] == 50
    assert hit1["board"]["guards_hp"][0] == 880
    assert hit1["board"]["guards_shield"][0] is False

    # 再次进攻无盾塔：全额扣血
    hit2 = apply_attack(hit1["board"], "guard:0", 100)
    assert hit2["blocked_by_shield"] is False
    assert hit2["damage"] == 100
    assert hit2["board"]["guards_hp"][0] == 780


def test_resolve_round_defend_action():
    boards = {
        "A": {"guards_hp": [700, 1000], "king_hp": 2000, "king_shield": False, "guards_shield": [False, False]},
        "B": {"guards_hp": [1000, 1000], "king_hp": 2000, "king_shield": False, "guards_shield": [False, False]},
    }
    max_boards = {
        "A": {"guards_hp": [1000, 1000], "king_hp": 2000},
        "B": {"guards_hp": [1000, 1000], "king_hp": 2000},
    }
    res = resolve_round(
        {
            "A": {"correct": True, "elapsed": 3, "action": "defend", "target": "guard:0"},
            "B": {"correct": False, "elapsed": 5},
        },
        boards,
        max_boards=max_boards,
    )
    assert res["action"] == "defend"
    assert res["lane"] == "left"
    assert res["healed"] == 80
    assert res["damage"] == 0
    assert res["boards"]["A"]["guards_hp"][0] == 780
    assert res["boards"]["A"]["guards_shield"][0] is True


def test_battle_maps_tiers_and_trophy_protection():
    from changying.web.battle_maps import (
        apply_ghost_trophy_delta,
        apply_trophy_delta,
        maps_for_trophies,
        newly_unlocked_map,
        tier_for_trophies,
    )

    assert tier_for_trophies(0)["tier"] == "bronze"
    assert tier_for_trophies(100)["tier"] == "silver"
    assert tier_for_trophies(260)["tier"] == "gold"
    assert tier_for_trophies(500)["tier"] == "king"

    # 真人排位沿用原结算：胜 +30、平 +5，失败不扣杯
    assert apply_trophy_delta(80, "win") == (110, 30)
    assert apply_trophy_delta(80, "draw") == (85, 5)
    assert apply_trophy_delta(80, "loss") == (80, 0)

    # 真人排位失败仍不扣杯。
    assert apply_trophy_delta(105, "loss") == (105, 0)
    assert apply_trophy_delta(100, "loss") == (100, 0)
    assert apply_trophy_delta(0, "loss") == (0, 0)

    # 幽灵失败扣 10 杯，并受当前段位保护线约束
    assert apply_ghost_trophy_delta(80, "loss") == (70, -10)
    assert apply_ghost_trophy_delta(105, "loss") == (100, -5)
    assert apply_ghost_trophy_delta(100, "loss") == (100, 0)
    assert apply_ghost_trophy_delta(0, "loss") == (0, 0)

    maps_bronze = maps_for_trophies(0)
    assert len(maps_bronze) == 4
    assert [m["unlocked"] for m in maps_bronze] == [True, True, True, True]
    assert all(m["imageUrl"].startswith("/v1/battle-maps/") for m in maps_bronze)

    unlocked = newly_unlocked_map(80, 110)
    assert unlocked is not None and unlocked["id"] == "maliang"
    assert newly_unlocked_map(110, 140) is None


def test_double_damage_phase_and_overtime_sudden_death():
    from changying.services.battle_rules import (
        DOUBLE_DAMAGE_MULTIPLIER,
        is_double_damage_phase,
        judge_overtime_sudden_death,
        should_enter_overtime,
    )

    assert not is_double_damage_phase(60)
    assert is_double_damage_phase(120)
    assert is_double_damage_phase(10, in_overtime=True)

    tied_boards = {
        "p1": {"guards_hp": [1000, 1000], "king_hp": 2000},
        "p2": {"guards_hp": [1000, 1000], "king_hp": 2000},
    }
    assert should_enter_overtime(tied_boards, 180)
    assert not should_enter_overtime(tied_boards, 100)

    # 加时赛拆掉对方一座守卫塔 → 突然死亡即胜
    sd_boards = {
        "p1": {"guards_hp": [1000, 1000], "king_hp": 2000},
        "p2": {"guards_hp": [0, 1000], "king_hp": 2000},
    }
    res = judge_overtime_sudden_death(sd_boards, {"p1": 0, "p2": 0}, overtime_elapsed=15)
    assert res["result"] == "win" and res["winner"] == "p1" and res["reason"] == "sudden_death"

    # 双倍爆发伤害倍率生效
    r = resolve_round(
        {"p1": {"correct": True, "elapsed": 4, "target": "guard:0", "damage_multiplier": DOUBLE_DAMAGE_MULTIPLIER},
         "p2": {"correct": False, "elapsed": 8, "target": None}},
        tied_boards,
    )
    assert r["damage"] == 150


def test_match_student_four_tier_priority_and_privacy():
    from changying.services.battle_matchmaking import match_student

    me = {"student_id": 1, "school_id": 10, "class_id": 101, "grade": 5, "power": 500, "overall_completion": 0.6}
    same_class = {"student_id": 2, "school_id": 10, "class_id": 101, "grade": 5, "power": 580, "nickname": "同班小明"}
    same_school = {"student_id": 3, "school_id": 10, "class_id": 102, "grade": 5, "power": 505, "nickname": "同校小红"}
    cross_school = {"student_id": 4, "school_id": 20, "class_id": 201, "grade": 5, "power": 500, "nickname": "外校小蓝"}

    # 1. 同班优先于同校与跨校
    r1 = match_student(me, [cross_school, same_school, same_class])
    assert r1["source"] == "peer" and r1["scope"] == "same_school"
    assert r1["opponent"]["student_id"] == 2

    # 2. 无同班时，同校优先于跨校（即使跨校战力更接近）
    r2 = match_student(me, [cross_school, same_school])
    assert r2["source"] == "peer" and r2["scope"] == "same_school"
    assert r2["opponent"]["student_id"] == 3

    # 3. 同校无候选时，命中全站同年级脱敏快照且不暴露 school_id / class_id
    r3 = match_student(me, [cross_school])
    assert r3["source"] == "peer" and r3["scope"] == "cross_school"
    assert r3["opponent"]["student_id"] == 4
    assert "school_id" not in r3["opponent"] and "class_id" not in r3["opponent"]

    # 4. 全部超出战力窗口时，无缝回退系统镜像幽灵
    far_cross = {**cross_school, "power": 900}
    r4 = match_student(me, [far_cross])
    assert r4["source"] == "system" and r4["scope"] == "system"
    assert r4["opponent"]["power"] == 500
