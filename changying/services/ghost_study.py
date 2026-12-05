"""Five-grade ghost pilot: curated short answers and deterministic type mix."""
from __future__ import annotations

import hashlib
import re
from collections import Counter
from types import SimpleNamespace

from changying.services.answer_semantics import answer_matches, normalize_text

SHORT = "fill_blank"
JUDGE = "true_false"
CHOICE = "single_choice"
MIN_SECONDS = {SHORT: 5, JUDGE: 2, CHOICE: 3}
SHORT_TIME_LIMIT = 30

# Only unambiguous, short responses. Do not promote "type the selected option"
# or open reading prompts from the broader fill-blank bank.
_EXTRA = {
    "语文": (
        ("按语意补全成语：依依不____（形容舍不得离开）。", "舍"),
        ("按语意补全成语：聚精会____（形容注意力高度集中）。", "神"),
        ("按语意补全成语：雪中送____（比喻在困难时给予帮助）。", "炭"),
        ("按语意补全成语：画龙点____（比喻在关键处加上一笔）。", "睛"),
        ("按语意补全成语：守株待____（比喻不主动努力，只想侥幸成功）。", "兔"),
        ("按语意补全成语：完璧归____（比喻把原物完整还给本人）。", "赵"),
        ("按语意补全成语：同心协____（形容想法一致，共同出力）。", "力"),
        ("按语意补全成语：全神贯____（形容注意力集中）。", "注"),
        ("按语意补全成语：心旷神____（形容心境开阔、精神愉快）。", "怡"),
        ("按语意补全成语：胸有成____（比喻做事之前已有通盘考虑）。", "竹"),
    ),
    "英语": (
        ("Fill in the missing letter: k_nd (友善的)。请输入整个单词。", "kind"),
        ("Fill in the missing letter: h_ppy (开心的)。请输入整个单词。", "happy"),
        ("Fill in the missing letter: sh_rt (矮的)。请输入整个单词。", "short"),
        ("Fill in the missing letter: t_ll (高的)。请输入整个单词。", "tall"),
        ("Fill in the missing letter: r_ce (米饭)。请输入整个单词。", "rice"),
        ("Fill in the missing letter: br_ad (面包)。请输入整个单词。", "bread"),
        ("Fill in the missing letter: f_rest (森林)。请输入整个单词。", "forest"),
        ("Fill in the missing letter: l_ke (湖泊)。请输入整个单词。", "lake"),
        ("Fill in the missing letter: v_llage (村庄)。请输入整个单词。", "village"),
        ("Fill in the missing letter: cl_an (打扫)。请输入整个单词。", "clean"),
    ),
}


def short_specs(subject, built_ins):
    source = [
        (t, a, t.replace("____", a) if "____" in t else f"完整单词：{a}。", "短答专项", ())
        for t, a in _EXTRA.get(subject, ())
    ]
    if subject == "数学":
        for item in built_ins:
            if item.get("question_type") not in {SHORT, "calculation"} or item.get("figure_json"):
                continue
            data = item.get("answer_json") or {}
            answer = str(data.get("answer") or "").strip()
            if not re.fullmatch(r"-?\d+(?:\.\d+|/\d+)?", answer):
                continue
            source.append((item["text"], answer, item.get("explanation", ""),
                           item.get("knowledge", "计算"), tuple(data.get("accepted") or ())))
    unique = {}
    for stem, answer, explanation, knowledge, accepted in source:
        key = " ".join(stem.split())
        unique.setdefault(key, {
            "id": hashlib.sha256(f"ghost-study|5|{subject}|{key}".encode()).hexdigest()[:24],
            "grade": 5, "subject": subject, "text": stem, "knowledge": knowledge,
            "options": [], "correct_index": -1, "question_type": SHORT,
            "answer_json": {"answer": answer, "accepted": accepted},
            "explanation": explanation,
        })
    return list(unique.values())


def mixed_rounds(rng, pools, total):
    """Emit complete 3/1/1 blocks, balancing each type across available subjects."""
    buckets = {(kind, sub): list(items) for (kind, sub), items in pools.items()}
    used = Counter()
    for items in buckets.values():
        rng.shuffle(items)
    result = []
    for _ in range(total // 5):
        types = [SHORT, SHORT, SHORT, JUDGE, CHOICE]
        rng.shuffle(types)
        block = []
        for kind in types:
            candidates = [key for key, items in buckets.items() if key[0] == kind and items]
            if not candidates:
                return result
            rng.shuffle(candidates)
            key = min(candidates, key=lambda k: (used[k], sum(n for (_, sub), n in used.items() if sub == k[1])))
            block.append(buckets[key].pop())
            used[key] += 1
        result.extend(block)
    return result


def correct_short(question, value):
    if question["subject"] == "数学":
        return answer_matches(SimpleNamespace(text=question["text"], subject="数学", question_type=SHORT),
                              value, question["answer"], question.get("accepted"))
    submitted = normalize_text(value)
    return bool(submitted) and any(submitted == normalize_text(candidate)
        for candidate in [question["answer"], *question.get("accepted", [])])
