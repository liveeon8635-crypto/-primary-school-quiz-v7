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


# ---------------------------------------------------------------- tower_hp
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
