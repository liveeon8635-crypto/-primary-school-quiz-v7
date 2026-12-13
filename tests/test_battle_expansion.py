"""知识对战题库扩容、动态数学出题、跨局去重与多题型判题单元测试。"""
from __future__ import annotations

import random

from changying.web import battle_views as bv


def test_expanded_battle_question_counts_meet_targets():
    for grade in range(1, 7):
        zh = bv._specs(grade, "语文")
        ma = bv._specs(grade, "数学")
        en = bv._specs(grade, "英语")
        assert len(zh) >= 100, f"G{grade} 语文题量不足: {len(zh)}"
        assert len(ma) >= 90, f"G{grade} 数学题量不足: {len(ma)}"
        if grade >= 3:
            assert len(en) >= 100, f"G{grade} 英语题量不足: {len(en)}"
        else:
            assert len(en) == 0
        # 确认题干+媒体去重键无重复
        for subj, pool in (("语文", zh), ("数学", ma), ("英语", en)):
            keys = [
                (
                    " ".join(q["text"].split()),
                    " ".join(str(q.get("audioText") or "").split()),
                    " ".join(str(q.get("passage") or "").split())[:80],
                )
                for q in pool
            ]
            assert len(keys) == len(set(keys)), f"G{grade} {subj} 存在重复题"


def test_math_dynamic_seed_produces_varied_and_deterministic_pools():
    for grade in range(1, 7):
        pool_a1 = bv._specs(grade, "数学", seed=101)
        pool_a2 = bv._specs(grade, "数学", seed=101)
        pool_b = bv._specs(grade, "数学", seed=202)
        assert [q["text"] for q in pool_a1] == [q["text"] for q in pool_a2]
        assert {q["text"] for q in pool_a1} != {q["text"] for q in pool_b}
        qtypes = {q["question_type"] for q in pool_a1}
        assert {"single_choice", "true_false", "fill_blank"}.issubset(qtypes)
        assert any(q.get("figure") for q in pool_a1)


def test_sample_with_cooldown_prefers_fresh_and_backfills_oldest():
    pool = [{"id": f"q{i}", "text": f"题目 {i}"} for i in range(10)]
    rng = random.Random(42)
    # q0..q6 最近做过：q0,q1 在最近第 0 局；q2,q3 在第 1 局；q4,q5,q6 在第 4 局（最久）
    recent_ids = {"q0": 0, "q1": 0, "q2": 1, "q3": 1, "q4": 4, "q5": 4, "q6": 4}
    picked = bv._sample_with_cooldown(pool, want=5, rng=rng, recent_ids=recent_ids, recent_stems={})
    picked_ids = {q["id"] for q in picked}
    assert len(picked) == 5
    # 未做过的 q7, q8, q9 必须全部被优先抽中
    assert {"q7", "q8", "q9"}.issubset(picked_ids)
    # 回填的 2 道必须来自最久未做的 rank=4 (q4, q5, q6)
    backfilled = picked_ids - {"q7", "q8", "q9"}
    assert backfilled.issubset({"q4", "q5", "q6"})


def test_multi_type_grading_fill_blank_true_false_and_choice():
    fill_q = {"questionType": "fill_blank", "answer": "Tuesday", "acceptableAnswers": ["tuesday"]}
    assert bv._is_answer_correct(fill_q, None, "  tuesday ")
    assert bv._is_answer_correct(fill_q, None, "Ｔｕｅｓｄａｙ。")
    assert not bv._is_answer_correct(fill_q, None, "")
    assert not bv._is_answer_correct(fill_q, None, "Monday")

    tf_q = {"questionType": "true_false", "correctIndex": 0, "options": ["对", "错"]}
    assert bv._is_answer_correct(tf_q, 0, None)
    assert not bv._is_answer_correct(tf_q, 1, None)
    assert not bv._is_answer_correct(tf_q, None, "对")

    sc_q = {"questionType": "single_choice", "correctIndex": 2, "options": ["A", "B", "C", "D"]}
    assert bv._is_answer_correct(sc_q, 2, None)
    assert not bv._is_answer_correct(sc_q, 0, None)


def test_public_question_exposes_media_fields_without_leaking_answer():
    spec = {
        "id": "demo-1",
        "grade": 4,
        "subject": "英语",
        "knowledge": "微阅读",
        "text": "What colour is it?",
        "options": ["Red", "Blue"],
        "question_type": "single_choice",
        "correct_index": 0,
        "answer": "Red",
        "acceptableAnswers": ["red"],
        "passage": "The apple is red.",
        "audioText": "The apple is red.",
        "figure": "<svg></svg>",
        "explanation": "原文提到 red",
    }
    full_q = bv._question(spec, 0)
    pub_q = bv._public_question(full_q)
    assert pub_q["passage"] == "The apple is red."
    assert pub_q["audioText"] == "The apple is red."
    assert pub_q["figure"] == "<svg></svg>"
    assert pub_q["questionType"] == "single_choice"
    assert "answer" not in pub_q
    assert "correctIndex" not in pub_q
    assert "acceptableAnswers" not in pub_q


def test_pvp_answer_body_and_viewer_state_support_fill_blank_and_media():
    from datetime import datetime
    import json
    from types import SimpleNamespace
    from changying.web import battle_pvp_views as bpv

    body = bpv.PvpAnswerBody(round_index=0, selected_index=None, answer_text="  Apple ")
    assert body.answer_text == "  Apple "

    state = {
        "startedAt": datetime.utcnow().isoformat(),
        "roundStartedAt": datetime.utcnow().isoformat(),
        "currentRound": 0,
        "boards": {"host": {"king_hp": 2000, "guards_hp": [1000]}, "guest": {"king_hp": 2000, "guards_hp": [1000]}},
        "maxBoards": {"host": {"king_hp": 2000, "guards_hp": [1000]}, "guest": {"king_hp": 2000, "guards_hp": [1000]}},
        "questions": [
            {
                "id": "pvp-q1",
                "index": 0,
                "grade": 5,
                "subject": "数学",
                "knowledge": "面积",
                "text": "求图形面积",
                "options": [],
                "questionType": "fill_blank",
                "correctIndex": -1,
                "answer": "12",
                "passage": "已知每格 1 平方厘米",
                "audioText": "求图形面积",
                "figure": {"type": "gridshape", "width": 6, "height": 4, "shapes": []},
            }
        ],
    }
    room = SimpleNamespace(
        id=1,
        room_code="1234",
        room_type="friend",
        status="active",
        host_student_id=10,
        guest_student_id=20,
        map_id="meadow_keep",
        match_state_json=json.dumps(state, ensure_ascii=False),
    )
    view = bpv._viewer_state(room, 10, datetime.utcnow())
    q = view["question"]
    assert q["questionType"] == "fill_blank"
    assert q["passage"] == "已知每格 1 平方厘米"
    assert q["audioText"] == "求图形面积"
    assert q["figure"]["type"] == "gridshape"
    assert "answer" not in q
    assert "correctIndex" not in q


def test_battle_page_html_includes_cube_figure_renderer():
    from changying.web.battle_pages import battle_page_html

    html = battle_page_html()
    assert "changying_cube_figures_v1" in html
    assert "cyIsDrawnFigure" in html
    assert "cyCubeSvgNode" in html


def test_same_stem_different_audio_not_deduplicated():
    specs_g5_en = bv._specs(5, "英语")
    phonics_items = [s for s in specs_g5_en if s.get("text") == "选出划线部分发音不同的一项："]
    assert len(phonics_items) >= 2
    assert len({s.get("audioText") for s in phonics_items}) >= 2


def test_max_rounds_at_least_72_and_pvp_accepts_round_71():
    from changying.web import battle_pvp_views as bpv

    assert bv.MAX_ROUNDS >= 72
    assert bpv.PVP_MAX_ROUNDS >= 72
    body = bpv.PvpAnswerBody(round_index=71, selected_index=0)
    assert body.round_index == 71
    ans_body = bv.AnswerBody(round_index=71, selected_index=0, idempotency_key="round71-test-key")
    assert ans_body.round_index == 71
    # 全年级（含 1-2 年级低段）均应备足 72 题，避免加时赛题量耗尽提前结算
    for g in range(1, 7):
        counts, _ = bv._match_selection(g, g, "数学")
        assert sum(counts.values()) == bv.MAX_ROUNDS, f"G{g} planned rounds={sum(counts.values())}"


def test_no_pinyin_fill_blank_in_battle_pool():
    import re

    pinyin_pat = re.compile(
        r"看拼音|根据拼音|拼音写|读拼音|[āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜĀÁǍÀĒÉĚÈĪÍǏÌŌÓǑÒŪÚǓÙǕǗǙǛ]"
    )
    for grade in range(1, 7):
        for subject in ("语文", "数学", "英语"):
            if subject == "英语" and grade < 3:
                continue
            specs = bv._build_specs(grade, subject)
            offenders = [
                s["text"]
                for s in specs
                if s.get("question_type") == "fill_blank" and pinyin_pat.search(str(s.get("text") or ""))
            ]
            assert not offenders, f"G{grade} {subject} 存在拼音拼字填空题: {offenders[:3]}"


def test_expanded_chinese_and_english_pool_volumes():
    for grade in range(1, 7):
        assert len(bv._build_specs(grade, "语文")) >= 165
    for grade in range(3, 7):
        assert len(bv._build_specs(grade, "英语")) >= 165
    for grade in range(1, 7):
        assert len(bv._build_specs(grade, "数学")) >= 120


def test_battle_page_mobile_topbar_and_result_side_guide_avoidance():
    from changying.web.battle_pages import battle_page_html

    html = battle_page_html()
    assert "white-space:nowrap;flex-shrink:0" in html
    assert "@media (max-width:420px)" in html
    assert 'id="sideGuide"' in html
    assert "show('resultbox',true);show('sideGuide',false)" in html
