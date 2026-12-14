"""知识对战 API：公共题库、异步幽灵结算与学生历史。"""
from __future__ import annotations

import hashlib
import itertools
import json
import os
import random
import re
import secrets
import unicodedata
from datetime import datetime
from functools import lru_cache
from math import ceil
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Column, DateTime, Integer, String, Table, Text, UniqueConstraint, func, insert, select, update
from sqlalchemy.exc import IntegrityError

from changying.services import arena_points_core as pcore
from changying.services import arena_review_and_custom as arc
from changying.services import battle_analytics as analytics
from changying.services import battle_matchmaking as matchmaking
from changying.services import battle_power as power
from changying.services import battle_rules as rules
from changying.services.builtin_question_bank import built_in_question_specs
from changying.services import chinese_builtin_map, english_builtin_map, math_builtin_map
from changying.web.arena_wrongbook import record_arena_outcomes, register_arena_wrongbook_table
from changying.web import battle_maps as bmaps
from changying.web.math_arena_views import register_math_arena_tables
from changying.web.chinese_arena_views import register_chinese_arena_tables
from changying.web.english_arena_views import register_english_arena_tables
from changying.services.arena_points_core import SubjectPointsConfig

SUBJECTS = ("语文", "数学", "英语")
GRADES = tuple(range(1, 7))
DAILY_MATCH_LIMIT = max(1, int(os.getenv("BATTLE_DAILY_LIMIT", "10")))
LEGACY_ROUNDS = 9
MAX_ROUNDS = 72
MIN_PER_SUBJECT = 3
POINTS_CONFIG = SubjectPointsConfig("知识对战", "battle", "battle", "知识对战", "知识对战", daily_cap=30)


def register_battle_profile_table(implementation: Any) -> Table:
    """Register the additive battle_profiles table in existing metadata."""
    md = implementation.Base.metadata
    if "battle_profiles" not in md.tables:
        Table(
            "battle_profiles",
            md,
            Column("id", Integer, primary_key=True),
            Column("school_id", Integer, nullable=False, index=True),
            Column("student_id", Integer, nullable=False, index=True),
            Column("trophies", Integer, nullable=False, default=0, server_default="0"),
            Column("selected_map_id", String(32), nullable=False, default=bmaps.DEFAULT_MAP_ID, server_default=bmaps.DEFAULT_MAP_ID),
            Column("updated_at", DateTime, nullable=False),
            UniqueConstraint("school_id", "student_id", name="uq_battle_profile_student"),
        )
    return md.tables["battle_profiles"]


def register_battle_tables(implementation: Any) -> tuple[Table, Table]:
    """Register the additive battle tables in the existing metadata."""
    md = implementation.Base.metadata
    if "battle_matches" not in md.tables:
        Table("battle_matches", md,
              Column("id", Integer, primary_key=True),
              Column("school_id", Integer, nullable=False, index=True),
              Column("student_id", Integer, nullable=False, index=True),
              Column("local_day", String(10), nullable=False), Column("daily_slot", Integer, nullable=False),
              Column("idempotency_key", String(120), nullable=False), Column("grade", Integer, nullable=False),
              Column("status", String(16), nullable=False), Column("started_at", DateTime, nullable=False),
              Column("finished_at", DateTime), Column("current_round", Integer, nullable=False, default=0),
              Column("player_board_json", Text, nullable=False), Column("opponent_board_json", Text, nullable=False),
              Column("opponent_json", Text, nullable=False), Column("player_snapshot_json", Text, nullable=False),
              Column("ghost_script_json", Text, nullable=False),
              Column("result", String(16)), Column("result_reason", String(40)), Column("points_awarded", Integer, nullable=False, default=0),
              Column("mode", String(24), nullable=False, server_default="ghost"),
              Column("season_id", String(32), nullable=True),
              Column("rules_version", String(16), nullable=False, server_default="v1"),
              Column("ext_json", Text, nullable=True),
              UniqueConstraint("school_id", "student_id", "idempotency_key", name="uq_battle_start_idempotency"),
              UniqueConstraint("school_id", "student_id", "local_day", "daily_slot", name="uq_battle_daily_slot"))
    if "battle_rounds" not in md.tables:
        Table("battle_rounds", md,
              Column("id", Integer, primary_key=True), Column("match_id", Integer, nullable=False, index=True),
              Column("round_index", Integer, nullable=False), Column("question_json", Text, nullable=False),
              Column("ghost_answer_json", Text, nullable=False), Column("issued_at", DateTime, nullable=False),
              Column("target_started_at", DateTime), Column("answered_at", DateTime),
              Column("answer_idempotency_key", String(120)),
              Column("selected_index", Integer), Column("correct", Integer), Column("elapsed_seconds", Integer),
              Column("target", String(16)), Column("outcome_json", Text),
              UniqueConstraint("match_id", "round_index", name="uq_battle_round_index"))
    register_battle_profile_table(implementation)
    return md.tables["battle_matches"], md.tables["battle_rounds"]


def ensure_battle_columns(db: Any) -> None:
    """Idempotently add new Phase 3 columns to battle_matches on existing instances."""
    from sqlalchemy import inspect, text as sql_text
    conn = db.connection()
    inspector = inspect(conn)
    if not inspector.has_table("battle_matches"):
        return
    existing_cols = {c["name"] for c in inspector.get_columns("battle_matches")}
    wanted = [
        ("mode", "VARCHAR(24) DEFAULT 'ghost' NOT NULL"),
        ("season_id", "VARCHAR(32)"),
        ("rules_version", "VARCHAR(16) DEFAULT 'v1' NOT NULL"),
        ("ext_json", "TEXT"),
    ]
    for col_name, ddl_type in wanted:
        if col_name not in existing_cols:
            conn.execute(sql_text(f"ALTER TABLE battle_matches ADD COLUMN {col_name} {ddl_type}"))


class StartBody(BaseModel):
    idempotency_key: str = Field(min_length=8, max_length=120)
    king_subject: Literal["语文", "数学", "英语"] = "数学"
    map_id: str | None = Field(default=None, max_length=32)


class AnswerBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    round_index: int = Field(ge=0, le=MAX_ROUNDS - 1)
    selected_index: int | None = Field(default=None, ge=-1, le=20)
    answer_text: str | None = Field(default=None, max_length=200)
    target: str | None = Field(default=None, max_length=16)
    action: Literal["attack", "defend", "skill"] = "attack"
    skill_subject: str | None = Field(default=None, max_length=12)
    idempotency_key: str = Field(min_length=8, max_length=120)


class FinishBody(BaseModel):
    forfeit: bool = False


def _load_json(value: Any, fallback: Any) -> Any:
    try:
        return json.loads(value) if value else fallback
    except (ValueError, TypeError):
        return fallback


_CHOICE_KINDS = {
    "single_choice", "basic_choice", "sentence_choice", "reading_choice",
    "phonics_choice", "listen_choice", "grammar_choice", "error_spot",
}
_TF_KINDS = {"true_false", "listen_tf"}
_FILL_KINDS = {
    "fill_blank", "word_spell", "sentence_fill", "word_fill",
    "poem_fill", "dictation_spell",
}
_PINYIN_FILL_RE = re.compile(
    r"看拼音|根据拼音|拼音写|读拼音|[āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜĀÁǍÀĒÉĚÈĪÍǏÌŌÓǑÒŪÚǓÙǕǗǙǛ]"
)


def _is_pinyin_fill_blank(text: str) -> bool:
    """Return True if a fill_blank prompt is a pinyin-to-hanzi typing item."""
    return bool(_PINYIN_FILL_RE.search(text or ""))


def _arena_specs(grade: int, subject: str, seed: int = 0):
    if subject == "数学":
        groups = (
            (node, math_builtin_map.generate_node_questions(
                node["key"], count=20, seed=seed,
                types=["single_choice", "true_false", "fill_blank"],
            ))
            for node in math_builtin_map.get_builtin_math_map(grade)["nodes"]
        )
    else:
        bank = chinese_builtin_map if subject == "语文" else english_builtin_map
        if subject == "英语" and grade < 3:
            return
        groups = ((node, bank.QUESTION_BANK.get(node["key"], [])) for node in bank.get_map_blueprint(grade)["nodes"])
    for node, items in groups:
        for item in items:
            kind = str(item.get("questionType") or "").strip().lower()
            if kind in _TF_KINDS:
                mapped_kind = "true_false"
            elif kind in _CHOICE_KINDS:
                mapped_kind = "single_choice"
            elif kind in _FILL_KINDS:
                mapped_kind = "fill_blank"
            else:
                continue
            yield {
                **item,
                "question_type": mapped_kind,
                "correct_index": item.get("correctIndex"),
                "knowledge": node["name"],
            }


def _build_specs(grade: int, subject: str, seed: int = 0) -> list[dict[str, Any]]:
    """Merge built-in public bank and arena map specs, deduplicating by normalized stem."""
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    combined = itertools.chain(
        built_in_question_specs(grade, subject) or (),
        _arena_specs(grade, subject, seed=seed),
    )
    for raw in combined:
        spec = dict(raw)
        text = str(spec.get("text") or "").strip()
        if not text:
            continue
        options = spec.get("options")
        kind = str(spec.get("question_type") or spec.get("questionType") or "").strip().lower()
        if kind in _TF_KINDS:
            kind = "true_false"
        elif kind in _CHOICE_KINDS:
            kind = "single_choice"
        elif kind in _FILL_KINDS:
            kind = "fill_blank"

        if kind == "fill_blank":
            if _is_pinyin_fill_blank(text):
                continue
            answer_val = str(spec.get("answer") or "").strip()
            if not answer_val:
                answer_json = spec.get("answer_json") or {}
                if isinstance(answer_json, str):
                    answer_json = _load_json(answer_json, {})
                answer_val = str(answer_json.get("answer") or "").strip()
            if not answer_val:
                continue
            correct = -1
            spec["options"] = []
            spec["answer"] = answer_val
        else:
            try:
                correct = int(spec.get("correct_index", -1))
            except (TypeError, ValueError):
                continue
            if not kind and isinstance(options, list) and len(options) >= 2 and 0 <= correct < len(options):
                kind = "single_choice"
            if kind not in {"single_choice", "true_false"} or not isinstance(options, list) or len(options) < 2 or not 0 <= correct < len(options):
                continue

        spec["question_type"] = kind
        stem = " ".join(text.split())
        media_sig = (
            " ".join(str(spec.get("audioText") or "").split()),
            " ".join(str(spec.get("passage") or "").split())[:80],
        )
        dedup_key = (stem, media_sig)
        if dedup_key in seen:
            continue
        seen.add(dedup_key)
        identity = "|".join((str(grade), subject, text, media_sig[0], media_sig[1], str(spec.get("unit")), str(spec.get("knowledge"))))
        spec.update(
            id=hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24],
            grade=grade,
            subject=subject,
            correct_index=correct,
        )
        result.append(spec)
    return result


@lru_cache(maxsize=18)
def _cached_static_specs(grade: int, subject: str) -> tuple[dict[str, Any], ...]:
    return tuple(_build_specs(grade, subject, seed=0))


def _specs(grade: int, subject: str, seed: int | None = None) -> list[dict[str, Any]]:
    """Return battle-ready specs. Math supports dynamic seed per match; default seed=0 is cached."""
    if subject == "数学" and seed is not None and seed != 0:
        return _build_specs(grade, subject, seed=int(seed))
    return list(_cached_static_specs(grade, subject))


def _normalize_fill_answer(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).strip().lower()
    text = re.sub(r"\s+", " ", text)
    text = text.rstrip(".。!！?？")
    return text.strip()


def _is_answer_correct(question: dict[str, Any], selected_index: int | None, answer_text: str | None) -> bool:
    qtype = str(question.get("questionType") or "single_choice")
    if qtype == "fill_blank":
        given = _normalize_fill_answer(answer_text)
        if not given:
            return False
        candidates = [question.get("answer", "")]
        extra = question.get("acceptableAnswers") or []
        if isinstance(extra, list):
            candidates.extend(extra)
        return any(given == _normalize_fill_answer(c) for c in candidates if str(c or "").strip())
    return selected_index is not None and int(selected_index) >= 0 and int(selected_index) == int(question.get("correctIndex", -1))


def _recent_battle_question_keys(
    db: Any,
    matches: Table,
    rounds: Table,
    school_id: int,
    student_id: int,
    recent_matches: int = 5,
) -> tuple[dict[str, int], dict[str, int]]:
    """Return (id_rank, stem_rank) from student's most recent matches; rank 0 is most recent."""
    match_ids = list(
        db.scalars(
            select(matches.c.id)
            .where(matches.c.school_id == int(school_id), matches.c.student_id == int(student_id))
            .order_by(matches.c.started_at.desc(), matches.c.id.desc())
            .limit(max(1, int(recent_matches)))
        ).all()
    )
    if not match_ids:
        return {}, {}
    rank_map = {int(mid): idx for idx, mid in enumerate(match_ids)}
    rows = db.execute(
        select(rounds.c.match_id, rounds.c.question_json).where(rounds.c.match_id.in_(match_ids))
    ).all()
    recent_ids: dict[str, int] = {}
    recent_stems: dict[str, int] = {}
    for row in rows:
        rank = rank_map.get(int(row.match_id), recent_matches)
        q = _load_json(row.question_json, {})
        qid = str(q.get("id") or "").strip()
        stem = " ".join(str(q.get("text") or "").split())
        if qid and (qid not in recent_ids or rank < recent_ids[qid]):
            recent_ids[qid] = rank
        if stem and (stem not in recent_stems or rank < recent_stems[stem]):
            recent_stems[stem] = rank
    return recent_ids, recent_stems


def _sample_with_cooldown(
    pool: list[dict[str, Any]],
    want: int,
    rng: random.Random,
    recent_ids: dict[str, int],
    recent_stems: dict[str, int],
) -> list[dict[str, Any]]:
    """Prefer fresh questions not seen in recent matches; backfill oldest-seen first if needed."""
    if want <= 0 or not pool:
        return []
    fresh: list[dict[str, Any]] = []
    cooling: list[tuple[int, float, dict[str, Any]]] = []
    for item in pool:
        qid = str(item.get("id") or "")
        stem = " ".join(str(item.get("text") or "").split())
        ranks = [r for r in (recent_ids.get(qid), recent_stems.get(stem)) if r is not None]
        if not ranks:
            fresh.append(item)
        else:
            cooling.append((min(ranks), rng.random(), item))
    if len(fresh) >= want:
        return rng.sample(fresh, want)
    picked = list(fresh)
    rng.shuffle(picked)
    # Higher rank means seen longer ago -> backfill oldest-seen first
    cooling.sort(key=lambda entry: (-entry[0], entry[1]))
    need = min(want, len(pool)) - len(picked)
    picked.extend(entry[2] for entry in cooling[:need])
    return picked


_ORDER_SENSITIVE_OPT_RE = re.compile(r"(以上都|以上均|全选|全对|全错|都对|都不对|[A-D]\s*[和与及]\s*[A-D])")


def _question(spec: dict[str, Any], index: int) -> dict[str, Any]:
    answer_json = spec.get("answer_json") or {}
    if isinstance(answer_json, str):
        answer_json = _load_json(answer_json, {})
    qtype = str(spec.get("question_type") or "single_choice")
    options = [str(x) for x in (spec.get("options") or [])]
    correct_index = int(spec.get("correct_index", -1))
    # 动态洗牌选择题选项，避免同一题复用时通过背诵 A/B/C/D 位置作答
    if (
        qtype == "single_choice"
        and len(options) >= 2
        and 0 <= correct_index < len(options)
        and not any(_ORDER_SENSITIVE_OPT_RE.search(opt) for opt in options)
    ):
        indexed = list(enumerate(options))
        random.shuffle(indexed)
        options = [opt for _, opt in indexed]
        correct_index = next(i for i, (orig_i, _) in enumerate(indexed) if orig_i == correct_index)
    answer = str(
        spec.get("answer")
        or answer_json.get("answer")
        or (options[correct_index] if 0 <= correct_index < len(options) else "")
    )
    out: dict[str, Any] = {
        "id": spec["id"],
        "index": index,
        "grade": spec["grade"],
        "subject": spec["subject"],
        "knowledge": str(spec.get("knowledge") or "")[:120],
        "text": str(spec.get("text") or ""),
        "options": options,
        "questionType": qtype,
        "correctIndex": correct_index,
        "answer": answer,
        "explanation": str(spec.get("explanation") or ""),
    }
    if spec.get("acceptableAnswers"):
        out["acceptableAnswers"] = [str(x) for x in spec["acceptableAnswers"] if str(x).strip()]
    if spec.get("passage"):
        out["passage"] = str(spec["passage"])
    if spec.get("audioText"):
        out["audioText"] = str(spec["audioText"])
    if spec.get("figure"):
        out["figure"] = spec["figure"]
    return out


def _public_question(q: dict[str, Any]) -> dict[str, Any]:
    return {
        key: q[key]
        for key in (
            "id", "index", "grade", "subject", "knowledge", "text",
            "options", "questionType", "passage", "audioText", "figure",
        )
        if key in q
    }


def _counts() -> list[dict[str, Any]]:
    return [{"grade": grade, "subject": subject, "count": len(_specs(grade, subject))}
            for grade in GRADES for subject in SUBJECTS]


def _per_subject(grade: int) -> int:
    """每科最少题数：只按本年级真正有题的科目算，1–2 年级英语无题也不算 0。"""
    playable = _playable_subjects(grade)
    if not playable:
        return 0
    return min(MAX_ROUNDS // len(playable), *(len(_specs(int(grade), subject)) for subject in playable))


def _playable_subjects(grade: Any) -> list[str]:
    """本年级真正能出题的科目：1–2 年级题库里没有英语，只走语文、数学。"""
    try:
        grade_value = int(grade)
    except (TypeError, ValueError):
        return list(SUBJECTS)
    return [subject for subject in SUBJECTS if _specs(grade_value, subject)]


def _mode_seconds(field: str) -> int:
    """该计时字段在所有年级档位里的最大值，用于历史采样与旧对局兼容。"""
    return max(int(getattr(rules.config_for_grade(grade), field)) for grade in (1, 3))


def _history_time_cap() -> int:
    return _mode_seconds("question_time_limit")


def _config_for_match(grade: Any) -> rules.BattleConfig:
    """按学生年级取本场对战的规则配置：1–2 年级低段走 config_for_grade 的缩短用时与固定题量。"""
    try:
        return rules.config_for_grade(int(grade) if grade is not None else None)
    except (TypeError, ValueError):
        return rules.DEFAULT_CONFIG


def _hero_subject(king_subject: Any) -> str:
    """王塔科目：1–2 年级只在语文、数学之间选，其余年级仍可三选一。"""
    subject = str(king_subject or "").strip()
    return subject if subject in SUBJECTS else SUBJECTS[0]


def _match_selection(grade: Any, question_grade: Any, king_subject: Any) -> tuple[dict[str, int], dict[str, int]]:
    """本场各科题量：优先按规则给定题量，否则按双方较低年级的题库容量计算。

    返回 ``(每科题数, 每科预算)``。语文、数学各占 1 道，剩下的按科目轮流分配，英语总是排在末尾，
    所以 1–2 年级没有英语也能开局；整局硬墙由 ``每科预算`` 保证：
    ``sum(每科题数) × (question_time_limit + tower_pick_timeout) <= match_duration``。
    """
    config = _config_for_match(grade)
    playable = _playable_subjects(question_grade)
    if not playable:
        return {}, {}
    per_cap = min(MAX_ROUNDS // len(playable), *(len(_specs(int(question_grade), subject)) for subject in playable))
    # 常规 180s + 加时 120s = 300s，全年级均备足 72 题，绝不因题量耗尽提前结束
    planned = min(per_cap * len(playable), MAX_ROUNDS)
    planned = max(len(playable), planned)
    hero = _hero_subject(king_subject)
    order = [hero] + [subject for subject in SUBJECTS if subject != hero]
    order = [subject for subject in order if subject in playable]
    counts = {subject: 0 for subject in playable}
    for index in range(planned):
        counts[order[index % len(order)]] += 1
    return counts, {subject: per_cap for subject in playable}


def _pick_questions(sampled: list, counts: dict[str, int], caps: dict[str, int]) -> list:
    """按各科题量从抽出的题里截取，实际题量恒等于 ``sum(counts)`` 且不超过各科容量。

    每题最坏占用 ``question_time_limit + tower_pick_timeout``，而 ``counts`` 的总和已由
    ``_match_selection`` 保证装得进整局硬墙，所以这里不能再少发题，否则学生会在结算时被判「超时」。
    """
    chosen = []
    for subject, want in counts.items():
        pool = [item for item in sampled if item.get("subject") == subject][: max(0, min(int(want), int(caps.get(subject, 0))))]
        if pool and pool[0].get("question_type") == "fill_blank":
            for idx, item in enumerate(pool):
                if item.get("question_type") != "fill_blank":
                    pool[0], pool[idx] = pool[idx], pool[0]
                    break
        chosen.extend(pool)
    picked = chosen[:sum(int(value) for value in counts.values())]
    if picked and picked[0].get("question_type") == "fill_blank":
        for idx, item in enumerate(picked):
            if item.get("question_type") != "fill_blank":
                picked[0], picked[idx] = picked[idx], picked[0]
                break
    return picked


def _recent_history(db: Any, matches: Table, rounds: Table, user: Any, opponent: dict, *, school_id: int | None = None) -> dict:
    target_school_id = int(school_id) if school_id is not None else int(user.school_id)
    rows = db.execute(select(rounds.c.question_json, rounds.c.correct, rounds.c.elapsed_seconds)
        .select_from(rounds.join(matches, rounds.c.match_id == matches.c.id))
        .where(matches.c.school_id == target_school_id, matches.c.student_id == opponent["student_id"],
               matches.c.status == "finished", rounds.c.answered_at.is_not(None),
               rounds.c.selected_index.is_not(None), rounds.c.correct.is_not(None),
               rounds.c.elapsed_seconds.between(0, _history_time_cap()))
        .order_by(rounds.c.answered_at.desc()).limit(300)).all()
    history = dict(opponent.get("history_by_subject", {}))
    for subject in SUBJECTS:
        samples = [row for row in rows if _load_json(row.question_json, {}).get("subject") == subject][:50]
        if samples:
            history[subject] = {"accuracy": sum(row.correct for row in samples) / len(samples),
                                "avg_time": sum(row.elapsed_seconds for row in samples) / len(samples)}
    return history


def _tower_subjects(snapshot: dict[str, Any]) -> dict[str, Any]:
    king = snapshot.get("king_subject")
    return {"king": king, "guards": [subject for subject in SUBJECTS if subject != king]} if king else {}


def _get_match_wrong_items(db: Any, rounds: Table, match_id: int) -> list[dict[str, Any]]:
    """收集一场对战中学生答错的题目详情，用于战后复盘与错题修补。"""
    from urllib.parse import quote
    rows = db.execute(
        select(rounds.c.question_json, rounds.c.correct)
        .where(rounds.c.match_id == int(match_id))
        .order_by(rounds.c.round_index.asc())
    ).fetchall()
    wrong_items = []
    for r in rows:
        if r.correct == 0 and r.question_json:
            q = _load_json(r.question_json, {})
            subj = q.get("subject", "数学")
            grade = int(q.get("grade") or 0)
            node_key = str(q.get("knowledge") or q.get("nodeKey") or q.get("node_key") or "")[:24]
            node_name = str(q.get("nodeName") or q.get("node_name") or q.get("knowledge") or node_key or "基础题")[:120]
            map_base = analytics.SUBJECT_MAP_ROUTES.get(subj, "/v1/math-star-map")
            map_url = f"{map_base}?nodeKey={quote(node_key)}" if node_key else map_base
            wrongbook_url = f"/classic?legacy=1&unified=1&page=wrongbook&subject={quote(subj)}"
            wrong_items.append({
                "subject": subj,
                "grade": grade,
                "nodeKey": node_key,
                "nodeName": node_name,
                "questionText": q.get("text", ""),
                "mapUrl": map_url,
                "wrongbookUrl": wrongbook_url,
                "needsRepair": bool(node_key),
            })
    return wrong_items


def _get_match_repair_nodes(wrong_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """按学科与知识点聚合本局触发 needs_repair=1 的知识点列表，用于结算页直达修补卡片。"""
    grouped: dict[tuple[str, str], dict[str, Any]] = {}
    for item in wrong_items:
        node_key = str(item.get("nodeKey") or "")
        if not node_key:
            continue
        subj = str(item.get("subject") or "数学")
        key = (subj, node_key)
        if key not in grouped:
            grouped[key] = {
                "subject": subj,
                "grade": int(item.get("grade") or 0),
                "nodeKey": node_key,
                "nodeName": str(item.get("nodeName") or node_key),
                "wrongCount": 1,
                "mapUrl": str(item.get("mapUrl") or analytics.SUBJECT_MAP_ROUTES.get(subj, "/v1/math-star-map")),
                "wrongbookUrl": str(item.get("wrongbookUrl") or "/classic?legacy=1&unified=1&page=wrongbook"),
            }
        else:
            grouped[key]["wrongCount"] += 1
    return list(grouped.values())


def _row(db: Any, table: Table, match_id: int, user: Any, lock: bool = False) -> Any:
    query = select(table).where(table.c.id == match_id, table.c.school_id == int(user.school_id), table.c.student_id == int(user.id))
    found = db.execute(query.with_for_update() if lock else query).first()
    if found is None:
        raise HTTPException(404, "没有找到这场知识对战")
    return found


def _round(db: Any, rounds: Table, match_id: int, index: int, lock: bool = False) -> Any:
    query = select(rounds).where(rounds.c.match_id == match_id, rounds.c.round_index == index)
    return db.execute(query.with_for_update() if lock else query).first()


def _normalize_board_shields(board: dict[str, Any]) -> dict[str, Any]:
    out = dict(board or {})
    guards = list(out.get("guards_hp") or [])
    out["guards_hp"] = guards
    out["king_hp"] = int(out.get("king_hp", 0))
    out["king_shield"] = bool(out.get("king_shield", False))
    raw_shields = list(out.get("guards_shield") or [])
    if len(raw_shields) < len(guards):
        raw_shields.extend([False] * (len(guards) - len(raw_shields)))
    out["guards_shield"] = [bool(s) for s in raw_shields[: len(guards)]]
    return out


def _get_or_create_profile(
    db: Any, profiles: Table, school_id: int, student_id: int, now: datetime | None = None, lock: bool = False
) -> Any:
    query = select(profiles).where(profiles.c.school_id == int(school_id), profiles.c.student_id == int(student_id))
    row = db.execute(query.with_for_update() if lock else query).first()
    if row is not None:
        return row
    ts = now or datetime.utcnow()
    try:
        db.execute(
            insert(profiles).values(
                school_id=int(school_id),
                student_id=int(student_id),
                trophies=0,
                selected_map_id=bmaps.DEFAULT_MAP_ID,
                updated_at=ts,
            )
        )
        db.flush()
    except IntegrityError:
        db.rollback()
    return db.execute(query.with_for_update() if lock else query).first()


def _ghost_decision(
    ghost_board: dict[str, Any],
    ghost_max_board: dict[str, Any],
    ghost_raw: dict[str, Any],
    match_id: int,
    round_index: int,
    seed: str,
) -> tuple[str, str | None]:
    """Deterministically choose ghost action: ~35% defend when a ghost tower is <50% HP and unshielded."""
    gb = _normalize_board_shields(ghost_board)
    gmax = ghost_max_board or gb
    vulnerable: list[str] = []
    max_guards = gmax.get("guards_hp") or gb["guards_hp"]
    for idx, hp in enumerate(gb["guards_hp"]):
        mhp = int(max_guards[idx]) if idx < len(max_guards) else max(1, int(hp))
        if int(hp) > 0 and mhp > 0 and (int(hp) / float(mhp)) < 0.5 and not gb["guards_shield"][idx]:
            vulnerable.append(f"guard:{idx}")
    king_max = int(gmax.get("king_hp", gb["king_hp"]) or 1)
    if gb["king_hp"] > 0 and king_max > 0 and (gb["king_hp"] / float(king_max)) < 0.5 and not gb["king_shield"]:
        vulnerable.append("king")
    if vulnerable:
        digest = hashlib.sha256(f"{seed}:{match_id}:{round_index}:ghost-ai".encode("utf-8")).digest()
        roll = int.from_bytes(digest[:4], "big") / float(2**32)
        if roll < 0.35:
            return "defend", vulnerable[0]
    return "attack", ghost_raw.get("target")


def _summary(row: Any) -> dict[str, Any]:
    opponent = _load_json(row.opponent_json, {})
    snapshot = _load_json(row.player_snapshot_json, {})
    ext = _load_json(row.ext_json, {})
    p1_board = _load_json(row.player_board_json, {})
    p2_board = _load_json(row.opponent_board_json, {})
    crowns = ext.get("crowns") or {
        "p1": rules.count_crowns(p2_board),
        "p2": rules.count_crowns(p1_board),
    }
    data: dict[str, Any] = {
        "matchID": int(row.id), "grade": int(row.grade), "status": row.status,
        "opponent": {"nickname": opponent.get("nickname", "系统幽灵"), "power": int(opponent.get("power", 0))},
        "result": row.result, "reason": row.result_reason, "pointsAwarded": int(row.points_awarded or 0),
        "roundCount": int(snapshot.get("round_count", LEGACY_ROUNDS)),
        "currentRound": int(row.current_round), "startedAt": row.started_at.isoformat() + "Z",
        "finishedAt": row.finished_at.isoformat() + "Z" if row.finished_at else None,
        "crowns": crowns,
    }
    if "trophyDelta" in ext:
        data["trophyDelta"] = ext["trophyDelta"]
    if "newTrophies" in ext:
        data["newTrophies"] = ext["newTrophies"]
    if "tier" in ext:
        data["tier"] = ext["tier"]
    if "newlyUnlockedMap" in ext:
        data["newlyUnlockedMap"] = ext["newlyUnlockedMap"]
    return data


def _match_payload(db: Any, matches: Table, rounds: Table, row: Any, now: datetime | None = None) -> dict[str, Any]:
    payload = _summary(row)
    p1_board = _normalize_board_shields(_load_json(row.player_board_json, {}))
    p2_board = _normalize_board_shields(_load_json(row.opponent_board_json, {}))
    payload["boards"] = {"p1": p1_board, "p2": p2_board}
    payload["crowns"] = {"p1": rules.count_crowns(p2_board), "p2": rules.count_crowns(p1_board)}
    ext = _load_json(row.ext_json, {})
    map_id = ext.get("mapId") or bmaps.DEFAULT_MAP_ID
    payload["map"] = bmaps.get_map_by_id(map_id) or bmaps.get_map_by_id(bmaps.DEFAULT_MAP_ID)
    player_snapshot = _load_json(row.player_snapshot_json, {})
    opponent = _load_json(row.opponent_json, {})
    payload["towerSubjects"] = {"p1": _tower_subjects(player_snapshot), "p2": _tower_subjects(opponent)}
    payload["maxBoards"] = {
        "p1": player_snapshot.get("towers") or payload["boards"]["p1"],
        "p2": opponent.get("towers") or payload["boards"]["p2"],
    }
    current_time = now or datetime.utcnow()
    config = _config_for_match(row.grade)
    payload["matchSeconds"] = max(0, ceil(config.match_duration - (current_time - row.started_at).total_seconds()))
    payload["questionSeconds"] = config.question_time_limit
    payload["pickSeconds"] = config.tower_pick_timeout
    payload["towerTargets"] = ["king"] + [f"guard:{index}" for index in range(config.default_guard_count)]
    if row.status == "finished":
        wrong_items = _get_match_wrong_items(db, rounds, int(row.id))
        payload["wrongItems"] = wrong_items
        payload["repairNodes"] = _get_match_repair_nodes(wrong_items)
    current = _round(db, rounds, int(row.id), int(row.current_round)) if row.status == "active" else None
    if current is not None:
        payload.update(_round_payload(current, current_time, config))
        if current.correct == 1 and current.target_started_at is not None and current.answered_at is None:
            remaining = max(0, config.tower_pick_timeout - int((current_time - current.target_started_at).total_seconds()))
            payload["needsTarget"] = True
            payload["targetSeconds"] = remaining
            payload["answerKey"] = current.answer_idempotency_key
    return payload


def _round_payload(r: Any, now: datetime, config: rules.BattleConfig | None = None) -> dict[str, Any]:
    config = config or rules.DEFAULT_CONFIG
    q = _load_json(r.question_json, {})
    remaining = max(0, config.question_time_limit - int(max(0, (now - r.issued_at).total_seconds())))
    return {"roundIndex": int(r.round_index), "secondsRemaining": remaining, "question": _public_question(q)}


def _finish(
    implementation: Any, db: Any, matches: Table, profiles: Table, row: Any, user: Any, result: str, reason: str, now: datetime
) -> dict[str, Any]:
    locked = db.execute(select(matches).where(matches.c.id == int(row.id)).with_for_update()).first()
    if locked.status == "finished":
        return _summary(locked)
    db.execute(select(implementation.User.id).where(implementation.User.id == user.id).with_for_update()).first()
    points = {"win": 10, "draw": 5, "loss": 3}[result]
    awarded = pcore.award_once(POINTS_CONFIG, implementation, db, user, source="battle", raw_points=points,
                               reason=f"知识对战{ {'win':'获胜','draw':'平局','loss':'完成'}[result] }",
                               note=f"对局 #{int(row.id)} 结算奖励", idempotency_key=f"battle:{int(row.id)}:{int(user.id)}",
                               related_id=int(row.id), now_utc=now)
    profile = _get_or_create_profile(db, profiles, int(user.school_id), int(user.id), now=now, lock=True)
    old_trophies = int(profile.trophies or 0) if profile is not None else 0
    new_trophies, trophy_delta = bmaps.apply_trophy_delta(old_trophies, result)
    tier_info = bmaps.tier_for_trophies(new_trophies)
    unlocked_map = bmaps.newly_unlocked_map(old_trophies, new_trophies)
    if profile is not None:
        db.execute(
            update(profiles)
            .where(profiles.c.id == int(profile.id))
            .values(trophies=new_trophies, updated_at=now)
        )
    p1_board = _load_json(locked.player_board_json, {})
    p2_board = _load_json(locked.opponent_board_json, {})
    crowns = {"p1": rules.count_crowns(p2_board), "p2": rules.count_crowns(p1_board)}
    ext = _load_json(locked.ext_json, {})
    ext.update({
        "trophyDelta": trophy_delta,
        "newTrophies": new_trophies,
        "tier": tier_info,
        "crowns": crowns,
        "newlyUnlockedMap": unlocked_map,
    })
    db.execute(update(matches).where(matches.c.id == int(row.id)).values(
        status="finished", result=result, result_reason=reason, finished_at=now,
        points_awarded=int(awarded.get("awarded", 0)),
        ext_json=json.dumps(ext, ensure_ascii=False)))
    db.flush()
    return _summary(db.execute(select(matches).where(matches.c.id == int(row.id))).first())


def install_battle_views(implementation: Any) -> Any:
    """Install the student game page and authenticated API routes once per app."""
    app = implementation.app
    if getattr(app.state, "battle_views_installed", False):
        return app.state.battle_router
    matches, rounds = register_battle_tables(implementation)
    profiles = register_battle_profile_table(implementation)
    wrongbook = register_arena_wrongbook_table(implementation)
    arena_tables = {"数学": register_math_arena_tables(implementation),
                    "语文": register_chinese_arena_tables(implementation),
                    "英语": register_english_arena_tables(implementation)}
    current_user, get_db, need = implementation.current_user, implementation.get_db, implementation.need
    router = APIRouter()
    bmaps.install_battle_map_routes(router)

    def check_student(user: Any) -> None:
        need(user, "student")
        if not user.grade:
            raise HTTPException(409, "请先让老师为你的账号设置年级")

    def ensure(db: Any) -> None:
        arc.ensure_tables_on_session(db, matches, rounds, wrongbook, profiles)
        ensure_battle_columns(db)

    def prepare_battle_tables() -> None:
        with implementation.SessionLocal() as db:
            ensure(db)
            db.commit()

    app.router.on_startup.append(prepare_battle_tables)

    @router.get("/v1/knowledge-battle", response_class=HTMLResponse, include_in_schema=False)
    def battle_page():
        from changying.web.battle_pages import battle_page_html
        return HTMLResponse(battle_page_html(), headers={"Cache-Control": "no-store"})

    @router.get("/student/battle/status")
    def status(user: Any = Depends(current_user), db: Any = Depends(get_db)):
        check_student(user)
        ensure(db)
        profile = _get_or_create_profile(db, profiles, int(user.school_id), int(user.id))
        trophies = int(profile.trophies or 0) if profile is not None else 0
        selected_map_id = str(profile.selected_map_id or bmaps.DEFAULT_MAP_ID) if profile is not None else bmaps.DEFAULT_MAP_ID
        tier_info = bmaps.tier_for_trophies(trophies)
        maps = bmaps.maps_for_trophies(trophies)
        db.commit()

        _, _, day = pcore.school_day_bounds_utc()
        used = int(db.scalar(select(func.count()).select_from(matches).where(
            matches.c.school_id == int(user.school_id), matches.c.student_id == int(user.id), matches.c.local_day == day)) or 0)
        active = db.execute(select(matches).where(matches.c.school_id == int(user.school_id),
            matches.c.student_id == int(user.id), matches.c.status == "active").order_by(matches.c.started_at.desc())).first()
        current = _match_payload(db, matches, rounds, active) if active is not None else None
        counts = _counts()

        # 三科塔战力预览 + 技能/法宝解锁
        student_grade = int(user.grade)
        power_preview = {}
        hero_skills, hero_relics, power_score = {}, {}, 0
        for s in SUBJECTS:
            if s == "英语" and student_grade < 3:
                continue
            sn = power.arena_snapshot(db, user, student_grade, arena_tables, s)
            power_preview[s] = {
                "kingHp": sn.get("towers", {}).get("king_hp", 2000),
                "guardHp": (sn.get("towers", {}).get("guards_hp") or [1000])[0],
                "completion": sn.get("overall_completion", 0.0),
                "mapPct": round(sn.get("completion_by_subject", {}).get(s, 0.0) * 100),
                "sprintPct": round(sn.get("sprint_by_subject", {}).get(s, 0.0) * 100),
            }
            if not hero_skills:
                hero_skills = sn.get("hero_skills") or {}
                hero_relics = sn.get("hero_relics") or {}
                power_score = int(sn.get("power_score") or 0)

        learning_summary = analytics.summarize_student_battle_learning(
            db, (matches, rounds), int(user.school_id), int(user.id), days=30
        )
        status_summary = {
            "usedToday": used,
            "remainingToday": max(0, DAILY_MATCH_LIMIT - used),
            "totalMatches": learning_summary.get("totalMatches", 0),
            "wins": learning_summary.get("wins", 0),
            "winRatePct": learning_summary.get("winRatePct", 0.0),
            "recentMatches": learning_summary.get("recentMatches", []),
            "powerPreview": power_preview,
            "powerScore": power_score,
            "heroSkills": hero_skills,
            "heroRelics": hero_relics,
            "trophies": trophies,
            "tier": tier_info,
        }

        from changying.services.minor_protection import battle_curfew_state

        return {"grade": student_grade, "dailyLimit": DAILY_MATCH_LIMIT, "usedToday": used,
                "remainingToday": max(0, DAILY_MATCH_LIMIT - used), "questionCounts": counts,
                "supported": _per_subject(student_grade) >= MIN_PER_SUBJECT, "activeMatch": current,
                "trophies": trophies, "tier": tier_info,
                "nextTierTrophies": tier_info.get("nextTierTrophies"),
                "maps": maps, "selectedMapId": selected_map_id,
                "powerScore": power_score, "heroSkills": hero_skills, "heroRelics": hero_relics,
                "curfew": battle_curfew_state(),
                "summary": status_summary}

    @router.post("/student/battle/start")
    def start(body: StartBody, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        check_student(user)
        from changying.services.minor_protection import enforce_student_battle_curfew
        enforce_student_battle_curfew(user)
        ensure(db)
        db.execute(select(implementation.User.id).where(implementation.User.id == user.id).with_for_update()).first()
        existing = db.execute(select(matches).where(matches.c.school_id == int(user.school_id),
            matches.c.student_id == int(user.id), matches.c.idempotency_key == body.idempotency_key)).first()
        if existing is not None:
            return _match_payload(db, matches, rounds, existing)
        _, _, day = pcore.school_day_bounds_utc()
        used = int(db.scalar(select(func.count()).select_from(matches).where(
            matches.c.school_id == int(user.school_id), matches.c.student_id == int(user.id), matches.c.local_day == day)) or 0)
        if used >= DAILY_MATCH_LIMIT:
            raise HTTPException(429, "今天的 5 场知识对战已用完，明天再来挑战")
        grade = int(user.grade)
        if _per_subject(grade) < MIN_PER_SUBJECT:
            raise HTTPException(409, f"{grade}年级公共题库题量不足，暂时不能开始对战")
        now = datetime.utcnow()
        profile = _get_or_create_profile(db, profiles, int(user.school_id), int(user.id), now=now, lock=True)
        trophies = int(profile.trophies or 0) if profile is not None else 0
        chosen_map_id = (body.map_id or (profile.selected_map_id if profile is not None else None) or bmaps.DEFAULT_MAP_ID).strip()
        map_entry = bmaps.get_map_by_id(chosen_map_id, trophies=trophies)
        if map_entry is None:
            raise HTTPException(400, "未知的竞技场地图")
        if not map_entry["unlocked"]:
            need_more = max(1, int(map_entry["minTrophies"]) - trophies)
            raise HTTPException(400, f"该地图尚未解锁，还差 {need_more} 奖杯解锁")
        if profile is not None:
            db.execute(
                update(profiles)
                .where(profiles.c.id == int(profile.id))
                .values(selected_map_id=chosen_map_id, updated_at=now)
            )
        snapshot = power.build_snapshot(db, {"id": int(user.id), "grade": grade,
            "class_id": pcore.student_class_id(implementation, db, user), "school_id": int(user.school_id)},
            [], implementation=implementation)
        config = _config_for_match(grade)
        snapshot.update(power.arena_snapshot(db, user, grade, arena_tables, body.king_subject))
        snapshot["power"] += round(snapshot["overall_completion"] * power.COMPLETION_POWER_WEIGHT)
        snapshot["seed"] = secrets.token_hex(16)
        snapshot["rules_version"] = 2
        seed = snapshot["seed"]
        users = implementation.User
        prior_rows = db.execute(select(matches.c.student_id, matches.c.school_id, matches.c.player_snapshot_json, users.grade)
            .join(users, users.id == matches.c.student_id)
            .where(matches.c.school_id == user.school_id, matches.c.status == "finished",
                   users.school_id == user.school_id, users.id != user.id, users.active.is_(True),
                   users.role == "student", users.grade.in_(GRADES))
            .order_by(matches.c.started_at.desc(), matches.c.id.desc()).limit(100)).all()
        candidates = {}
        for row in prior_rows:
            candidate = _load_json(row.player_snapshot_json, {})
            if candidate.get("king_subject") and candidate.get("grade") == row.grade and _per_subject(min(grade, row.grade)) >= MIN_PER_SUBJECT:
                candidate.setdefault("school_id", int(row.school_id))
                candidates.setdefault(row.student_id, candidate)
        picked = matchmaking.match_student(snapshot, list(candidates.values()), seed=seed)
        if picked["source"] == "system":
            # 同校无满足战力窗口的候选时，回退至全站同年级脱敏快照池（仅暴露随机昵称与战力，不泄露校名/真名）
            cross_rows = db.execute(select(matches.c.student_id, matches.c.school_id, matches.c.player_snapshot_json, users.grade)
                .join(users, users.id == matches.c.student_id)
                .where(matches.c.school_id != user.school_id, matches.c.status == "finished",
                       users.school_id != user.school_id, users.id != user.id, users.active.is_(True),
                       users.role == "student", users.grade == grade)
                .order_by(matches.c.started_at.desc(), matches.c.id.desc()).limit(100)).all()
            for row in cross_rows:
                candidate = _load_json(row.player_snapshot_json, {})
                if candidate.get("king_subject") and candidate.get("grade") == row.grade and _per_subject(min(grade, row.grade)) >= MIN_PER_SUBJECT:
                    candidate.setdefault("school_id", int(row.school_id))
                    candidates.setdefault(row.student_id, candidate)
            if candidates:
                picked = matchmaking.match_student(snapshot, list(candidates.values()), seed=seed)
        if picked["source"] == "peer":
            opponent_id = picked["opponent"]["student_id"]
            peer = db.get(users, opponent_id)
            opponent = dict(candidates[opponent_id])
            opponent.update(power.arena_snapshot(db, peer, int(peer.grade), arena_tables, opponent["king_subject"]))
            opponent["history_by_subject"] = _recent_history(db, matches, rounds, user, opponent, school_id=int(peer.school_id))
            opponent["match_scope"] = picked.get("scope", "same_school")
        else:
            opponent = matchmaking.system_ghost_opponent(snapshot, seed=seed)
            opponent["match_scope"] = "system"
        question_grade = min(grade, int(opponent.get("grade") or grade))
        counts, caps = _match_selection(grade, question_grade, body.king_subject)
        rng = random.Random(seed)
        math_seed = int(hashlib.sha256(seed.encode("utf-8")).hexdigest()[:8], 16)
        recent_ids, recent_stems = _recent_battle_question_keys(
            db, matches, rounds, int(user.school_id), int(user.id), recent_matches=5
        )
        sampled = []
        for subject, want in counts.items():
            if want <= 0:
                continue
            pool = _specs(question_grade, subject, seed=math_seed if subject == "数学" else 0)
            sampled.extend(_sample_with_cooldown(pool, want, rng, recent_ids, recent_stems))
        rng.shuffle(sampled)
        selected = _pick_questions(sampled, counts, caps)
        snapshot["round_count"] = len(selected)
        snapshot["config"] = {"question_time_limit": config.question_time_limit,
                              "tower_pick_timeout": config.tower_pick_timeout,
                              "round_count": config.round_count}
        script = matchmaking.ghost_script(opponent, len(selected), seed=seed, subjects=[item["subject"] for item in selected])
        player_board = _normalize_board_shields(snapshot["towers"])
        ghost_board = _normalize_board_shields(opponent["towers"])
        ext_payload = {"mapId": chosen_map_id}
        try:
            created = db.execute(insert(matches).values(school_id=int(user.school_id), student_id=int(user.id),
                local_day=day, daily_slot=used + 1, idempotency_key=body.idempotency_key, grade=grade,
                status="active", started_at=now, current_round=0, player_board_json=json.dumps(player_board),
                opponent_board_json=json.dumps(ghost_board), opponent_json=json.dumps(opponent),
                player_snapshot_json=json.dumps(snapshot), ghost_script_json=json.dumps(script),
                result=None, result_reason=None, points_awarded=0,
                mode="ghost", season_id=None, rules_version="v1", ext_json=json.dumps(ext_payload)))
            match_id = int(created.inserted_primary_key[0])
            for idx, spec in enumerate(selected):
                db.execute(insert(rounds).values(match_id=match_id, round_index=idx,
                    question_json=json.dumps(_question(spec, idx), ensure_ascii=False),
                    ghost_answer_json=json.dumps(script[idx]), issued_at=now))
            db.commit()
        except IntegrityError:
            db.rollback()
            existing = db.execute(select(matches).where(matches.c.school_id == int(user.school_id),
                matches.c.student_id == int(user.id), matches.c.idempotency_key == body.idempotency_key)).first()
            if existing is None:
                raise HTTPException(429, "对战场次刚刚更新，请刷新后重试")
            match_id = int(existing.id)
        created = _row(db, matches, match_id, user)
        payload = _match_payload(db, matches, rounds, created, now)
        payload["usedToday"] = used + 1
        payload["dailyLimit"] = DAILY_MATCH_LIMIT
        return payload

    @router.post("/student/battle/{match_id}/answer")
    def answer(match_id: int, body: AnswerBody, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        check_student(user)
        from changying.services.minor_protection import enforce_student_battle_curfew
        enforce_student_battle_curfew(user)
        ensure(db)
        match = _row(db, matches, match_id, user, lock=True)
        r = _round(db, rounds, match_id, body.round_index, lock=True)
        if r is None:
            raise HTTPException(404, "没有找到这道对战题")
        if r.answered_at is not None:
            if r.answer_idempotency_key == body.idempotency_key:
                return {**_load_json(r.outcome_json, {}), "idempotentReplay": True}
            raise HTTPException(409, "这道题已经提交过了")
        if match.status != "active":
            raise HTTPException(409, "这场对战已经结束")
        if int(body.round_index) != int(match.current_round):
            raise HTTPException(409, "题目顺序已变化，请刷新当前对战")
        now = datetime.utcnow()
        match_elapsed = max(0.0, (now - match.started_at).total_seconds())
        config = _config_for_match(match.grade)
        pre_ext = _load_json(match.ext_json, {})
        pre_in_overtime = bool(pre_ext.get("inOvertime"))
        pre_ot_start = pre_ext.get("overtimeStartedAt")
        pre_ot_elapsed = (now - datetime.fromisoformat(pre_ot_start)).total_seconds() if (pre_in_overtime and pre_ot_start) else 0.0
        pre_boards = None
        should_force_timeout = False
        if pre_in_overtime:
            should_force_timeout = pre_ot_elapsed >= rules.OVERTIME_SECONDS
        elif match_elapsed >= config.match_duration:
            pre_boards = {
                "p1": _normalize_board_shields(_load_json(match.player_board_json, {})),
                "p2": _normalize_board_shields(_load_json(match.opponent_board_json, {})),
            }
            if not rules.should_enter_overtime(pre_boards, match_elapsed, in_overtime=False, config=config):
                should_force_timeout = True
        if should_force_timeout:
            boards = pre_boards or {
                "p1": _normalize_board_shields(_load_json(match.player_board_json, {})),
                "p2": _normalize_board_shields(_load_json(match.opponent_board_json, {})),
            }
            if pre_in_overtime:
                ot_crowns = pre_ext.get("overtimeStartCrowns") or {"p1": 0, "p2": 0}
                judgment = rules.judge_overtime_sudden_death(boards, ot_crowns, rules.OVERTIME_SECONDS)
            else:
                judgment = rules.judge_winner(boards, match_elapsed)
            result = judgment["result"] if judgment["winner"] == "p1" else ("draw" if judgment["winner"] is None else "loss")
            summary = _finish(implementation, db, matches, profiles, match, user, result, judgment["reason"], now)
            wrong_items = _get_match_wrong_items(db, rounds, match_id)
            summary["wrongItems"] = wrong_items
            summary["repairNodes"] = _get_match_repair_nodes(wrong_items)
            crowns = {"p1": rules.count_crowns(boards["p2"]), "p2": rules.count_crowns(boards["p1"])}
            outcome = {"roundIndex": int(body.round_index), "correct": False, "timedOut": True,
                       "crowns": crowns, "boards": boards, "match": summary}
            db.execute(update(rounds).where(rounds.c.id == r.id).values(
                answered_at=now, answer_idempotency_key=body.idempotency_key,
                outcome_json=json.dumps(outcome, ensure_ascii=False)))
            db.commit()
            return outcome
        question = _load_json(r.question_json, {})
        ghost = _load_json(r.ghost_answer_json, {})
        snapshot = _load_json(match.player_snapshot_json, {})
        opponent = _load_json(match.opponent_json, {})
        round_count = snapshot.get("round_count", LEGACY_ROUNDS)
        target_options = ["king"] + [f"guard:{index}" for index in range(config.default_guard_count)]
        target_choices = set(target_options)
        pending_target = bool(r.correct == 1 and r.target_started_at is not None and r.answered_at is None)
        if pending_target:
            if r.answer_idempotency_key != body.idempotency_key:
                raise HTTPException(409, "答题已收到，请刷新后继续选择攻击目标")
            answer_elapsed = (r.target_started_at - r.issued_at).total_seconds() if snapshot.get("rules_version") == 2 else float(r.elapsed_seconds or 0)
            target_elapsed = max(0.0, (now - r.target_started_at).total_seconds())
            if target_elapsed <= config.tower_pick_timeout and body.target is None:
                return {"roundIndex": int(body.round_index), "correct": True, "needsTarget": True,
                        "targetSeconds": max(0, config.tower_pick_timeout - int(target_elapsed)),
                        "targetOptions": target_options, "idempotentReplay": True}
            if target_elapsed <= config.tower_pick_timeout and body.target not in target_choices:
                raise HTTPException(422, f"答对了，请在 {config.tower_pick_timeout} 秒内选择攻击目标")
            elapsed = answer_elapsed
            timed_out = False
            correct = True
            selected_index = int(r.selected_index) if r.selected_index is not None else None
            target = body.target if target_elapsed <= config.tower_pick_timeout and body.target in target_choices else None
        else:
            elapsed = max(0.0, (now - r.issued_at).total_seconds())
            timed_out = elapsed > config.question_time_limit
            correct = bool(not timed_out and _is_answer_correct(question, body.selected_index, body.answer_text))
            selected_index = body.selected_index
            target = None
            wins_race = not ghost.get("correct") or elapsed <= float(ghost.get("elapsed", 10))
            if correct and (wins_race or not snapshot.get("rules_version")):
                db.execute(update(rounds).where(rounds.c.id == r.id).values(
                    selected_index=selected_index, correct=1, elapsed_seconds=int(elapsed), target_started_at=now,
                    answer_idempotency_key=body.idempotency_key))
                db.commit()
                return {"roundIndex": int(body.round_index), "correct": True, "needsTarget": True,
                        "targetSeconds": config.tower_pick_timeout,
                        "targetOptions": target_options}
        boards = {
            "p1": _normalize_board_shields(_load_json(match.player_board_json, {})),
            "p2": _normalize_board_shields(_load_json(match.opponent_board_json, {})),
        }
        max_boards = {
            "p1": snapshot.get("towers") or boards["p1"],
            "p2": opponent.get("towers") or boards["p2"],
        }
        ghost_action, ghost_target = _ghost_decision(
            boards["p2"], max_boards["p2"], ghost, int(match.id), int(body.round_index), str(snapshot.get("seed") or "")
        )
        p1_action = body.action if body.action in ("attack", "defend", "skill") else "attack"
        match_ext = _load_json(match.ext_json, {})
        used_skills = list(match_ext.get("usedSkills") or [])
        p1_skills = snapshot.get("hero_skills") or {}
        p1_relics_map = {k: bool((v or {}).get("unlocked")) for k, v in (snapshot.get("hero_relics") or {}).items()}
        skill_subj = str(body.skill_subject or question["subject"])
        skill_awakened = False
        if p1_action == "skill":
            sk_info = p1_skills.get(skill_subj) or {}
            if not sk_info.get("unlocked"):
                raise HTTPException(400, f"{skill_subj}人物技能尚未解锁（需完成本年级{skill_subj}知识地图 100%）")
            if skill_subj in used_skills:
                raise HTTPException(400, f"本局已释放过{skill_subj}人物技能")
            skill_awakened = bool(sk_info.get("awakened"))
        q_subj = question["subject"]
        p1_sprint = float(snapshot.get("sprint_by_subject", {}).get(q_subj, 0))
        p1_map_comp = float(snapshot.get("completion_by_subject", {}).get(q_subj, 0))
        crit_rng = random.Random(f"crit:{snapshot.get('seed')}:{match.id}:{body.round_index}")
        p1_crit = bool(correct and p1_sprint > 0 and crit_rng.random() < (p1_sprint * 0.30))
        elapsed_now = (now - match.started_at).total_seconds()
        in_ot_now = bool(match_ext.get("inOvertime"))
        dmg_mult = rules.DOUBLE_DAMAGE_MULTIPLIER if rules.is_double_damage_phase(elapsed_now, in_overtime=in_ot_now, config=config) else 1.0
        event = rules.resolve_round({
            "p1": {"correct": correct, "elapsed": min(elapsed, config.question_time_limit) if timed_out else elapsed,
                   "target": target, "action": p1_action, "skill_subject": skill_subj, "awakened": skill_awakened,
                   "sprint_completion": p1_sprint, "map_completion": p1_map_comp,
                   "relics": p1_relics_map, "crit": p1_crit, "damage_multiplier": dmg_mult},
            "p2": {"correct": bool(ghost.get("correct")), "elapsed": ghost.get("elapsed", 10),
                   "target": ghost_target, "action": ghost_action,
                   "sprint_completion": opponent.get("sprint_by_subject", {}).get(q_subj, 0),
                   "map_completion": opponent.get("completion_by_subject", {}).get(q_subj, 0),
                   "damage_multiplier": dmg_mult},
        }, boards, max_boards=max_boards)
        if event.get("attacker") == "p1" and event.get("action") == "skill" and skill_subj not in used_skills:
            used_skills.append(skill_subj)
            match_ext["usedSkills"] = used_skills
            db.execute(update(matches).where(matches.c.id == match.id).values(ext_json=json.dumps(match_ext, ensure_ascii=False)))
        crowns = {"p1": rules.count_crowns(event["boards"]["p2"]), "p2": rules.count_crowns(event["boards"]["p1"])}
        outcome = {"roundIndex": int(body.round_index), "correct": correct, "timedOut": timed_out,
            "selectedIndex": selected_index, "correctIndex": int(question["correctIndex"]),
            "answer": question.get("answer", ""), "explanation": question.get("explanation", ""),
            "effects": event.get("effects") or [], "crowns": crowns, "usedSkills": used_skills,
            "event": {key: val for key, val in event.items() if key != "boards"}, "boards": event["boards"]}
        next_index = int(body.round_index) + 1
        db.execute(update(rounds).where(rounds.c.id == r.id).values(answered_at=now,
            answer_idempotency_key=body.idempotency_key, selected_index=selected_index,
            correct=1 if correct else 0, elapsed_seconds=int(elapsed), target=target))
        db.execute(update(matches).where(matches.c.id == match.id).values(
            player_board_json=json.dumps(event["boards"]["p1"]), opponent_board_json=json.dumps(event["boards"]["p2"]), current_round=next_index))
        if not correct:
            q_node_key = str(question.get("knowledge") or question.get("nodeKey") or "")[:24]
            q_node_name = str(question.get("knowledge") or question.get("nodeName") or "")[:120]
            record_arena_outcomes(implementation, db, school_id=int(user.school_id), student_id=int(user.id),
                subject=question["subject"], source_kind="map", details=[{
                    "id": question["id"], "correct": False, "nodeKey": q_node_key,
                    "nodeName": q_node_name, "questionType": question.get("questionType", "single_choice"),
                    "typeLabel": (
                        "判断题" if question.get("questionType") == "true_false"
                        else ("填空题" if question.get("questionType") == "fill_blank" else "选择题")
                    ),
                    "text": question.get("text", ""), "answer": question.get("answer", ""), "explanation": question.get("explanation", "")}],
                default_node_key=q_node_key, default_node_name=q_node_name)
            if q_node_key:
                analytics.mark_battle_wrong_node_for_repair(
                    implementation, db, school_id=int(user.school_id), student_id=int(user.id),
                    subject=question["subject"], node_key=q_node_key,
                )
        elapsed_match = (now - match.started_at).total_seconds()
        in_overtime = bool(match_ext.get("inOvertime"))
        if in_overtime:
            ot_start_raw = match_ext.get("overtimeStartedAt")
            ot_elapsed = (now - datetime.fromisoformat(ot_start_raw)).total_seconds() if ot_start_raw else 0.0
            ot_crowns = match_ext.get("overtimeStartCrowns") or {"p1": 0, "p2": 0}
            judgment = rules.judge_overtime_sudden_death(event["boards"], ot_crowns, ot_elapsed)
            if judgment["result"] == "ongoing" and next_index >= round_count:
                if ot_elapsed < rules.OVERTIME_SECONDS and round_count > 0:
                    src_round = _round(db, rounds, match_id, next_index % round_count)
                    db.execute(insert(rounds).values(
                        match_id=match_id, round_index=next_index,
                        question_json=src_round.question_json,
                        ghost_answer_json=src_round.ghost_answer_json,
                        issued_at=now,
                    ))
                    round_count = next_index + 1
                else:
                    judgment = rules.judge_overtime_sudden_death(event["boards"], ot_crowns, rules.OVERTIME_SECONDS)
        else:
            if rules.should_enter_overtime(event["boards"], elapsed_match, in_overtime=False, config=config) and next_index < round_count:
                in_overtime = True
                match_ext["inOvertime"] = True
                match_ext["overtimeStartedAt"] = now.isoformat()
                match_ext["overtimeStartCrowns"] = crowns
                db.execute(update(matches).where(matches.c.id == match.id).values(ext_json=json.dumps(match_ext, ensure_ascii=False)))
                judgment = {"result": "ongoing", "winner": None, "reason": "overtime_started", "crowns": crowns}
            else:
                judgment = rules.judge_winner(event["boards"], max(elapsed_match,
                    config.match_duration if next_index >= round_count else 0))
        if judgment["result"] == "ongoing" and next_index < round_count:
            db.execute(update(rounds).where(rounds.c.match_id == match_id, rounds.c.round_index == next_index).values(issued_at=now))
            next_round = _round(db, rounds, match_id, next_index)
            fresh = _row(db, matches, match_id, user)
            next_q_payload = _round_payload(next_round, now, config)
            if in_overtime:
                next_q_payload["inOvertime"] = True
                next_q_payload["overtimeSeconds"] = rules.OVERTIME_SECONDS
                if next_q_payload["question"].get("subject") == "英语" or next_q_payload["question"].get("questionType") in ("fill_blank", "listening"):
                    next_q_payload["secondsRemaining"] = max(30, int(next_q_payload.get("secondsRemaining", 20)))
                    next_q_payload["autoSpeak"] = True
            outcome["inOvertime"] = in_overtime
            outcome["nextQuestion"] = next_q_payload
            outcome["match"] = _summary(fresh)
            db.execute(update(rounds).where(rounds.c.id == r.id).values(outcome_json=json.dumps(outcome, ensure_ascii=False)))
            db.commit()
            return outcome
        if judgment["result"] == "ongoing":
            judgment = rules.judge_winner(event["boards"], config.match_duration)
        result = judgment["result"] if judgment["winner"] == "p1" else ("draw" if judgment["winner"] is None else "loss")
        fresh = _row(db, matches, match_id, user)
        summary = _finish(implementation, db, matches, profiles, fresh, user, result, judgment["reason"], now)
        wrong_items = _get_match_wrong_items(db, rounds, match_id)
        summary["wrongItems"] = wrong_items
        summary["repairNodes"] = _get_match_repair_nodes(wrong_items)
        outcome["match"] = summary
        db.execute(update(rounds).where(rounds.c.id == r.id).values(outcome_json=json.dumps(outcome, ensure_ascii=False)))
        db.commit()
        return outcome

    @router.post("/student/battle/{match_id}/finish")
    def finish(match_id: int, body: FinishBody, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        check_student(user)
        ensure(db)
        match = _row(db, matches, match_id, user, lock=True)
        if match.status == "finished":
            payload = _summary(match)
            wrong_items = _get_match_wrong_items(db, rounds, match_id)
            payload["wrongItems"] = wrong_items
            payload["repairNodes"] = _get_match_repair_nodes(wrong_items)
            return payload
        now = datetime.utcnow()
        boards = {"p1": _load_json(match.player_board_json, {}), "p2": _load_json(match.opponent_board_json, {})}
        elapsed = (now - match.started_at).total_seconds()
        config = _config_for_match(match.grade)
        match_ext = _load_json(match.ext_json, {})
        in_overtime = bool(match_ext.get("inOvertime"))
        total_rounds = int(_summary(match).get("roundCount") or 0)
        if not body.forfeit and not in_overtime and int(match.current_round or 0) < total_rounds and rules.should_enter_overtime(boards, elapsed + 2.0, in_overtime=False, config=config):
            crowns = {"p1": rules.count_crowns(boards["p2"]), "p2": rules.count_crowns(boards["p1"])}
            match_ext["inOvertime"] = True
            match_ext["overtimeStartedAt"] = now.isoformat()
            match_ext["overtimeStartCrowns"] = crowns
            db.execute(update(matches).where(matches.c.id == match.id).values(ext_json=json.dumps(match_ext, ensure_ascii=False)))
            db.commit()
            return {"status": "active", "inOvertime": True, "overtimeSeconds": rules.OVERTIME_SECONDS, "crowns": crowns}
        if body.forfeit and elapsed < config.match_duration:
            result, reason = "loss", "forfeit"
        elif in_overtime:
            ot_start_raw = match_ext.get("overtimeStartedAt")
            ot_elapsed = (now - datetime.fromisoformat(ot_start_raw)).total_seconds() if ot_start_raw else 0.0
            if ot_elapsed + 2.0 < rules.OVERTIME_SECONDS and int(match.current_round or 0) < total_rounds:
                rem_ot = max(1, int(rules.OVERTIME_SECONDS - ot_elapsed))
                return {"status": "active", "inOvertime": True, "overtimeSeconds": rem_ot}
            ot_crowns = match_ext.get("overtimeStartCrowns") or {"p1": 0, "p2": 0}
            judgment = rules.judge_overtime_sudden_death(boards, ot_crowns, max(ot_elapsed, rules.OVERTIME_SECONDS))
            result = judgment["result"] if judgment["winner"] == "p1" else ("draw" if judgment["winner"] is None else "loss")
            reason = judgment["reason"]
        else:
            judgment = rules.judge_winner(boards, max(elapsed, config.match_duration if match.current_round >= total_rounds else elapsed))
            if judgment["result"] == "ongoing":
                raise HTTPException(409, "对战尚未结束；若要退出，请选择认输")
            result = judgment["result"] if judgment["winner"] == "p1" else ("draw" if judgment["winner"] is None else "loss")
            reason = judgment["reason"]
        payload = _finish(implementation, db, matches, profiles, match, user, result, reason, now)
        wrong_items = _get_match_wrong_items(db, rounds, match_id)
        payload["wrongItems"] = wrong_items
        payload["repairNodes"] = _get_match_repair_nodes(wrong_items)
        db.commit()
        return payload

    @router.get("/student/battle/history")
    def history(limit: int = 30, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        check_student(user)
        rows = db.execute(select(matches).where(matches.c.school_id == int(user.school_id),
            matches.c.student_id == int(user.id)).order_by(matches.c.started_at.desc(), matches.c.id.desc()).limit(max(1, min(limit, 100)))).all()
        return {"items": [_summary(row) for row in rows]}

    @router.get("/student/learning/unified-summary")
    def unified_learning_summary(user: Any = Depends(current_user), db: Any = Depends(get_db)):
        check_student(user)
        from changying.services import unified_learning_sync as uls
        data = uls.collect_student_weak_nodes(
            db, implementation, arena_tables,
            school_id=int(user.school_id), student_id=int(user.id), grade=int(getattr(user, "grade", 5) or 5),
        )
        return {
            "weakNodes": data["weakNodes"],
            "recommendedSprints": data["recommendedSprints"],
        }

    @router.post("/student/battle/claim-chest")
    def claim_daily_chest(user: Any = Depends(current_user), db: Any = Depends(get_db)):
        check_student(user)
        from changying.services.minor_protection import enforce_student_battle_curfew
        enforce_student_battle_curfew(user)
        ensure(db)
        now = datetime.utcnow()
        _, _, day = pcore.school_day_bounds_utc()
        used = int(db.scalar(select(func.count()).select_from(matches).where(
            matches.c.school_id == int(user.school_id), matches.c.student_id == int(user.id), matches.c.local_day == day)) or 0)
        if used < 3:
            raise HTTPException(400, f"今日还需完成 {3 - used} 场对战即可开启每日皇冠宝箱")
        awarded = pcore.award_once(
            POINTS_CONFIG, implementation, db, user,
            source="battle_chest", raw_points=15,
            reason="知识对战每日皇冠宝箱奖励",
            note=f"{day} 每日皇冠宝箱",
            idempotency_key=f"battle-chest:{int(user.id)}:{day}",
            related_id=0, now_utc=now,
        )
        db.commit()
        return {"ok": True, "pointsAwarded": int(awarded.get("awarded", 0)), "alreadyClaimed": int(awarded.get("awarded", 0)) == 0}

    @router.get("/student/battle/analytics")
    def student_analytics(days: int = 30, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        check_student(user)
        return analytics.summarize_student_battle_learning(
            db, (matches, rounds), int(user.school_id), int(user.id), days=days
        )

    @router.get("/teacher/battle/overview")
    def teacher_overview(days: int = 30, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        need(user, "teacher", "admin")
        from changying.services import arena_scope as ascope
        students = ascope.teacher_visible_students(implementation, db, user, limit=100)
        items = []
        for stu in students:
            summary = analytics.summarize_student_battle_learning(
                db, (matches, rounds), int(stu.school_id), int(stu.id), days=days
            )
            # 严格脱敏：严禁出现其他学生真实姓名，仅展示 studentId 与统计指标
            items.append({
                "studentId": int(stu.id),
                "grade": getattr(stu, "grade", None),
                "totalMatches": summary.get("totalMatches", 0),
                "wins": summary.get("wins", 0),
                "winRatePct": summary.get("winRatePct", 0.0),
                "bySubject": summary.get("bySubject", {}),
                "weakNodes": summary.get("weakNodes", [])[:5],
            })
        return {
            "role": user.role,
            "days": days,
            "totalStudents": len(items),
            "items": items,
        }

    @router.get("/parent/battle/children")
    def parent_children(days: int = 30, user: Any = Depends(current_user), db: Any = Depends(get_db)):
        need(user, "parent")
        User = implementation.User
        ParentStudent = getattr(implementation, "ParentStudent", None)
        children: list[Any] = []
        if ParentStudent is not None:
            sids = list(
                db.scalars(
                    select(ParentStudent.student_id).where(
                        ParentStudent.parent_id == user.id,
                    )
                ).all()
            )
            if sids:
                children = db.scalars(select(User).where(User.school_id == user.school_id, User.id.in_(sids))).all()
        items = []
        for c in children:
            summary = analytics.summarize_student_battle_learning(
                db, (matches, rounds), int(c.school_id), int(c.id), days=days
            )
            items.append({
                "studentId": int(c.id),
                "grade": getattr(c, "grade", None),
                "totalMatches": summary.get("totalMatches", 0),
                "wins": summary.get("wins", 0),
                "winRatePct": summary.get("winRatePct", 0.0),
                "bySubject": summary.get("bySubject", {}),
                "weakNodes": summary.get("weakNodes", []),
            })
        return {
            "role": "parent",
            "days": days,
            "items": items,
        }

    from changying.web.battle_pvp_views import install_battle_pvp_routes

    def _sample_pvp_questions(q_grade: int, king_subject: str) -> list[dict[str, Any]]:
        counts, caps = _match_selection(q_grade, q_grade, king_subject)
        pvp_seed = secrets.token_hex(8)
        rng = random.Random(pvp_seed)
        math_seed = int(hashlib.sha256(pvp_seed.encode("utf-8")).hexdigest()[:8], 16)
        sampled = []
        for subject, want in counts.items():
            if want <= 0:
                continue
            pool = _specs(q_grade, subject, seed=math_seed if subject == "数学" else 0)
            sampled.extend(rng.sample(pool, min(want, len(pool))))
        rng.shuffle(sampled)
        picked = _pick_questions(sampled, counts, caps)
        return [_question(spec, idx) for idx, spec in enumerate(picked)]

    install_battle_pvp_routes(
        router,
        implementation,
        profiles=profiles,
        arena_tables=arena_tables,
        check_student=check_student,
        ensure_fn=ensure,
        get_profile_fn=_get_or_create_profile,
        sample_questions_fn=_sample_pvp_questions,
        is_answer_correct_fn=_is_answer_correct,
    )

    app.include_router(router)
    app.state.battle_views_installed = True
    app.state.battle_router = router
    return router


__all__ = ["DAILY_MATCH_LIMIT", "install_battle_views", "register_battle_tables"]
