"""M3: 任务式引导（AI 教练）与 H2 确定性输出护栏，直接复用零依赖核心拆件。"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

# 直接 import 复用零内部依赖的 5 组核心拆件
from changying.services import (
    answer_semantics,
    homework_math_check,
    weekend_courseware,
    weekend_photo,
    weekend_question_gen,
    weekend_scoring,
)
from changying.services.tool_billing import (
    consume_usage_session,
    register_tool_billing_tables,
)

REUSABLE_COMPONENTS = {
    "weekend_question_gen": weekend_question_gen,
    "weekend_scoring": weekend_scoring,
    "answer_semantics": answer_semantics,
    "homework_math_check": homework_math_check,
    "weekend_photo": weekend_photo,
    "weekend_courseware": weekend_courseware,
}

# H2 确定性拦截模式：任何直接暴露最终数值答案、完整等式计算结果或完整分步解答的文本均拦截
_H2_ANSWER_LEAK_RE = re.compile(
    r"(?:答案(?:是|为|[:：])|最终(?:答案|结果)(?:是|为|[:：])|等于\s*[-+]?\d+(?:\.\d+)?(?:/\d+)?|"
    r"解得\s*[a-zA-Z]?\s*=\s*[-+]?\d+|答[:：]\s*[^。\n]{0,40}\d+|"
    r"\d+(?:\.\d+)?\s*[+\-×÷*/]\s*\d+(?:\.\d+)?\s*=\s*\d+(?:\.\d+)?|"
    r"1\s*÷\s*\([^)]+\)\s*=)",
    re.IGNORECASE,
)

SAFE_NEXT_STEP_HINT = (
    "先别急着看结果：请先找出题干里的两个关键已知条件，写出你认为第一步应该列出的关系式或思路方向。"
)


def contains_full_solution_or_answer(text: str) -> bool:
    """Detect whether text leaks a final numeric answer, equation result, or full step-by-step derivation."""
    if not text:
        return False
    if _H2_ANSWER_LEAK_RE.search(text):
        return True
    # 检测多步推导编号（①...②...③... 且含等号）
    step_markers = len(re.findall(r"(?:第[一二三四五]步|[①②③④⑤]|步骤\s*\d)", text))
    if step_markers >= 3 and "=" in text:
        return True
    return False


def sanitize_coach_text(text: str, *, fallback: str = SAFE_NEXT_STEP_HINT) -> tuple[str, bool]:
    """Deterministically strip or replace any text that violates H2 (returns (safe_text, guarded))."""
    raw = (text or "").strip()
    if not raw or contains_full_solution_or_answer(raw):
        return fallback, True
    return raw, False


def sanitize_help_payload_for_h2(payload: dict[str, Any]) -> dict[str, Any]:
    """Convert any legacy homework_help solve payload into H2-compliant multi-turn guidance."""
    out = dict(payload)
    # 彻底移除直接暴露答案与最终校验数值的字段
    for banned_key in ("answer", "finalCheck", "expression", "modelAnswer", "referenceAnswer", "solution"):
        out.pop(banned_key, None)

    ai_obj = out.get("ai")
    if isinstance(ai_obj, dict):
        ai_clean = dict(ai_obj)
        for banned_key in ("answer", "finalCheck", "expression", "modelAnswer", "referenceAnswer", "solution"):
            ai_clean.pop(banned_key, None)
        steps = ai_clean.get("steps")
        if isinstance(steps, list) and steps:
            first = dict(steps[0]) if isinstance(steps[0], dict) else {}
            first.pop("answer", None)
            first.pop("expression", None)
            first.pop("check", None)
            ask_txt, _ = sanitize_coach_text(str(first.get("ask") or first.get("text") or ""))
            ai_clean["steps"] = [{"kind": "prompt", "ask": ask_txt}]
            ai_clean["nextAction"] = "请根据第 1 步提示作答后再继续下一步"
        else:
            ai_clean["steps"] = [{"kind": "prompt", "ask": SAFE_NEXT_STEP_HINT}]
            ai_clean["nextAction"] = "请先写出你的思路或第一步列式"
        out["ai"] = ai_clean

    out["mode"] = "guided_step"
    out["h2Guarded"] = True
    out["nextPrompt"] = SAFE_NEXT_STEP_HINT
    out["nextAction"] = "请先独立思考并提交你的第一步尝试"
    return out


def run_coach_guidance(
    db: Any,
    implementation: Any,
    *,
    actor: Any,
    learner_user_id: int | None,
    question_text: str,
    attempt_text: str = "",
    subject: str = "数学",
) -> dict[str, Any]:
    """M3 task-based AI coach: consumes 1 M2 unit and returns H2-safe next-step guidance only."""
    tables = register_tool_billing_tables(implementation)
    usage = consume_usage_session(
        db,
        tables,
        actor=actor,
        learner_user_id=learner_user_id,
        units=1,
        session_kind="ai_coach",
    )

    q_clean = (question_text or "").strip()
    a_clean = (attempt_text or "").strip()
    if not a_clean:
        raw_hint = f"围绕这道{subject}题，先圈出已知条件和要求的目标，说说你打算先算哪一步？"
    else:
        raw_hint = f"看到你尝试了“{a_clean[:40]}”，请检查这一步的单位和数量关系是否对齐，接下来你准备怎么转化？"

    safe_hint, guarded = sanitize_coach_text(raw_hint)
    return {
        "ok": True,
        "mode": "task_coach",
        "h2Guarded": guarded,
        "nextPrompt": safe_hint,
        "guidingQuestions": [
            "题干里已经给了哪些可以直接用的条件？",
            "下一步动作你准备先求哪个中间量？",
        ],
        "nextAction": "提交你的下一步思考或列式，不直接展示答案",
        "usageSessionId": usage["usageSessionId"],
        "remainingUnits": usage["timePack"]["remainingUnits"],
        "generatedAt": datetime.now(timezone.utc).isoformat(),
    }


def check_practice_attempt(
    db: Any,
    implementation: Any,
    *,
    actor: Any,
    learner_user_id: int | None,
    expected_answer: str,
    user_answer: str,
    subject: str = "数学",
) -> dict[str, Any]:
    """M3 self-check using answer_semantics + M2 usage metering, without leaking full solution."""
    tables = register_tool_billing_tables(implementation)
    usage = consume_usage_session(
        db,
        tables,
        actor=actor,
        learner_user_id=learner_user_id,
        units=1,
        session_kind="self_check",
    )

    if subject == "数学":
        matched = bool(answer_semantics.answer_matches("", user_answer, expected_answer))
    else:
        matched = (user_answer or "").strip() == (expected_answer or "").strip()

    return {
        "ok": True,
        "correct": matched,
        "feedback": "核对通过，继续下一项任务！" if matched else "结果暂未对齐，请回看关键条件与单位，再尝试一次。",
        "nextAction": "继续下一个练习" if matched else "根据提示自查并重新输入",
        "h2Guarded": True,
        "usageSessionId": usage["usageSessionId"],
        "remainingUnits": usage["timePack"]["remainingUnits"],
    }


__all__ = [
    "REUSABLE_COMPONENTS",
    "SAFE_NEXT_STEP_HINT",
    "check_practice_attempt",
    "contains_full_solution_or_answer",
    "run_coach_guidance",
    "sanitize_coach_text",
    "sanitize_help_payload_for_h2",
]
