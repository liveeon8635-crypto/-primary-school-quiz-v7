# -*- coding: utf-8 -*-
"""changying/services/arena_self_study_ai.py

超本级自学机制 - AI 辅导服务
提供 ask_self_study_tutor(...)
prompt_kind: life_example | why_step | common_pitfall | free
直接复用 guardian_consent.require_student_ai_authorized 与 homework_limits.student_daily_limit；
未授权/无Key/超额 -> 返回 {"available": False, "reason": .., "fallbackHint": ..}，不抛 500。
"""

from __future__ import annotations

import json
import logging
import os
import re
import urllib.error
import urllib.request
from datetime import datetime
from typing import Any

from changying.services import guardian_consent
from changying.services import homework_limits

logger = logging.getLogger(__name__)

VALID_PROMPT_KINDS = ("life_example", "why_step", "common_pitfall", "free")

# 确定性高质量备用提示 (fallback hints)
FALLBACK_HINTS: dict[str, dict[str, str]] = {
    "life_example": {
        "title": "生活中的类比",
        "text": "比如在分披萨或买东西找零钱时，我们常常需要把整体切成均等部分或逐位对齐，这与本知识点的核心数学/语言逻辑是一脉相承的。尝试从实际身边的事物出发去感受它！",
    },
    "why_step": {
        "title": "为什么要这一步？",
        "text": "解题过程中的每一个关键步骤，都是为了化繁为简、消除未知。先建立对应联系，再规范转化，每一步都要有明确的依据，绝不要盲目跳步。",
    },
    "common_pitfall": {
        "title": "易错点与避坑指南",
        "text": "最常见的错误是审题时遗漏细节约束（例如隐藏的单位、运算顺序或标点符号），务必牢记：先慢一步读清已知条件，再动笔计算与核对。",
    },
    "free": {
        "title": "自学锦囊",
        "text": "遇到不懂的概念，先回到概念的基本定义，看懂例题中的前两步推导。熟能生巧，一步一个脚印，你一定能掌握它！",
    },
}


def _resolve_ai_config(implementation: Any | None, db: Any | None, school_id: int | None) -> tuple[str, str, str] | None:
    """按 implementation.ai_config_for -> 环境变量解析 (base_url, api_key, model)."""
    if implementation is not None and db is not None and school_id is not None:
        cfg_fn = getattr(implementation, "ai_config_for", None)
        if callable(cfg_fn):
            try:
                cfg = cfg_fn(db, int(school_id), False)
                if isinstance(cfg, dict) and cfg.get("api_key"):
                    base = str(cfg.get("base_url") or "https://api.deepseek.com/v1").rstrip("/")
                    return (
                        base,
                        str(cfg["api_key"]).strip(),
                        str(cfg.get("model") or "deepseek-chat").strip(),
                    )
            except Exception:
                pass

    api_key = (
        os.environ.get("SELF_STUDY_AI_API_KEY")
        or os.environ.get("DEEPSEEK_API_KEY")
        or os.environ.get("OPENAI_API_KEY")
        or ""
    ).strip()
    if not api_key:
        return None

    base_url = (
        os.environ.get("SELF_STUDY_AI_BASE_URL")
        or os.environ.get("DEEPSEEK_BASE_URL")
        or os.environ.get("OPENAI_BASE_URL")
        or "https://api.deepseek.com/v1"
    ).rstrip("/")
    model = (
        os.environ.get("SELF_STUDY_AI_MODEL")
        or os.environ.get("DEEPSEEK_MODEL")
        or "deepseek-chat"
    ).strip()
    return base_url, api_key, model


def _build_prompts(
    subject: str,
    target_name: str,
    grade: int,
    prompt_kind: str,
    user_query: str,
) -> tuple[str, str]:
    """生成系统提示与用户提示."""
    sys_prompt = (
        f"你是一名温暖、专业的小学{grade}年级{subject}自主练习引导教练。请用亲切耐心的语气，"
        f"围绕知识点【{target_name}】启发使用者自主思考。严禁直接给出最终答案、完整算式或完整解题步骤，"
        f"只允许提供思路提示、追问和下一步动作建议，字数在120-200字之间。"
    )

    kind_desc = {
        "life_example": f"请为小学{grade}年级学生举一个生动贴近日常生活的例子，帮助理解【{target_name}】的核心含义。",
        "why_step": f"请详细解释为什么在学习【{target_name}】时要按规范步骤来解题，这一步背后的道理是什么？",
        "common_pitfall": f"请给小学{grade}年级学生列举在【{target_name}】中最容易踩的1-2个坑，并说明如何轻松避开。",
        "free": user_query or f"请向我通俗介绍一下【{target_name}】的学习重点与方法。",
    }.get(prompt_kind, user_query or f"请介绍【{target_name}】。")

    user_prompt = f"学科：{subject}，年级：{grade}年级，知识点：{target_name}。\n问题：{kind_desc}"
    if prompt_kind == "free" and user_query:
        user_prompt += f"\n学生补充提问：{user_query}"

    return sys_prompt, user_prompt


def _request_ai(base_url: str, api_key: str, model: str, sys_prompt: str, user_prompt: str, timeout: float = 12.0) -> str:
    """发送 HTTP 请求给模型接口."""
    url = f"{base_url}/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.5,
        "max_tokens": 500,
    }
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = json.loads(resp.read().decode("utf-8"))
        choices = body.get("choices") or []
        if choices:
            return str(choices[0].get("message", {}).get("content", "")).strip()
    return ""


def _get_target_fallback_hint(subject: str, target_name: str, grade: int, prompt_kind: str) -> str:
    """根据学科和知识点生成定制化的确定性导学锦囊."""
    t_name = target_name or "当前知识点"
    if "位置与方向" in t_name or "偏角" in t_name or "方向" in t_name:
        hints = {
            "life_example": f"【生活中的类比】好比用手机给朋友发实时共享位置：先说你在‘万达广场’（观测点），再看指南针在‘北偏东30度’（方向偏角），最后看距离‘800米’（距离）。三要素缺一不可！",
            "why_step": f"【为什么要规范步骤】画图与描述时，必须‘先找观测中心建立十字方向标，再用量角器量偏角，最后按比例尺画线段’。若跳过找观测点，整个方向和距离就全弄反了。",
            "common_pitfall": f"【避坑法宝】最容易混淆‘谁在谁的什么方向’。记住‘在’字后面的是观测中心！例如‘小明在小红的东偏北’是以小红为中心；两人物体对调时，方向完全相反，角度和距离保持不变。",
            "free": f"【学习锦囊】学习《{t_name}》，关键三要素：观测点、偏角、距离。返程时方向相反，角度不变。",
        }
        return hints.get(prompt_kind, hints["free"])

    if "工程" in t_name or "效率" in t_name or "合修" in t_name or "合作" in t_name:
        hints = {
            "life_example": f"【生活中的类比】好比两个人一起打扫卫生：一个人单干需要20分钟，两个人合干肯定比20分钟更快！绝不能把时间直接加成50分钟。把整个打扫任务当成‘1’，每个人每分钟干几分之几，合起来就是合作总效率。",
            "why_step": f"【为什么要拆解步骤】先想一想可以把总任务看成什么，再分别找出每队每天完成总量的几分之几，最后把两部分合起来想。",
            "common_pitfall": f"【避坑提示】最容易把合作天数误当成两队天数的和或平均数！先比较一下：两个人一起做，时间应该比单人更长还是更短？",
            "free": f"【思路引导】遇到工程问题，先别急着套公式：第一步试着设总量为‘1’，分别写出各队的效率，再想合做效率怎么表示。",
        }
        return hints.get(prompt_kind, hints["free"])

    if "乘法" in t_name or "除法" in t_name or "小数" in t_name or "分数" in t_name:
        hints = {
            "life_example": f"【生活中的类比】比如买零食找零或切蛋糕分块：按整数算好总金额再点上小数点，就像先拿整块再按份额切片一样自然清晰。",
            "why_step": f"【为什么要规范步骤】数位对齐和确定小数点位置是算理核心。每一步规范书写，能把复杂的高年级混合运算拆解为最稳妥的整数运算法则。",
            "common_pitfall": f"【避坑法宝】乘积末尾有0时，必须‘先点上小数点，再划去末尾多余的0’，绝对不能先去0再点小数点！",
            "free": f"【学习锦囊】扎实掌握《{t_name}》的基本算理：规范对齐、细致验算、先点小数点再去末尾0。",
        }
        return hints.get(prompt_kind, hints["free"])

    fb = FALLBACK_HINTS.get(prompt_kind, FALLBACK_HINTS["free"])
    return f"{fb['title']}：围绕《{t_name}》，{fb['text']}"


def ask_self_study_tutor(
    *,
    db: Any,
    implementation: Any,
    user: Any,
    subject: str,
    target_kind: str,
    target_key: str,
    target_name: str,
    grade: int,
    prompt_kind: str = "life_example",
    query: str = "",
) -> dict[str, Any]:
    """超本级自学 AI 导师问答.

    返回结构：
    成功：{"available": True, "answer": ..., "promptKind": ...}
    降级：{"available": False, "reason": ..., "fallbackHint": ..., "promptKind": ...}
    保证不抛 500。
    """
    kind = prompt_kind if prompt_kind in VALID_PROMPT_KINDS else "free"
    fallback_hint = _get_target_fallback_hint(subject, target_name, grade, kind)

    # 0. 先对 fallback_hint 过 H2 护栏
    from changying.services.tool_coach import sanitize_coach_text

    safe_fallback, _ = sanitize_coach_text(fallback_hint)

    # 1. 检查家长 AI 授权
    try:
        school_id = int(getattr(user, "school_id", 0) or 0)
        user_id = int(getattr(user, "id", 0) or 0)
        guardian_consent.require_student_ai_authorized(
            db,
            implementation,
            school_id=school_id,
            feature="homework_help",
            student_ids=[user_id] if user_id else None,
            actor_user_id=user_id,
        )
    except Exception as exc:
        logger.info("Self study AI not authorized: %s", exc)
        return {
            "available": False,
            "reason": "家长未开启 AI 学习辅导授权或当前未被许可",
            "fallbackHint": safe_fallback,
            "h2Guarded": True,
            "promptKind": kind,
        }

    # 2. 检查学生今日使用限额
    try:
        daily_limit = homework_limits.student_daily_limit()
        # 统计学生今日已调用的 AI 次数（自学记录或全局统计）
        # 这里进行软保护，若实现层或 DB 有超出判断则降级
        # 也可调用 homework_limits.check_student_call(implementation, db, user)
        # 为避免抛 HTTPException 导致不必要截断，直接捕获
        homework_limits.check_student_call(implementation, db, user)
    except Exception as exc:
        logger.info("Self study AI daily limit reached or throttled: %s", exc)
        return {
            "available": False,
            "reason": "今日 AI 辅导次数已达上限或操作过于频繁，请稍后再试",
            "fallbackHint": safe_fallback,
            "h2Guarded": True,
            "promptKind": kind,
        }

    # 3. 解析模型配置 (base_url, api_key, model)
    try:
        cfg = _resolve_ai_config(implementation, db, school_id)
        if not cfg:
            return {
                "available": False,
                "reason": "系统暂未配置 AI 接口密钥",
                "fallbackHint": safe_fallback,
                "h2Guarded": True,
                "promptKind": kind,
            }
        base_url, api_key, model = cfg
    except Exception as exc:
        logger.warning("Failed to resolve AI config: %s", exc)
        return {
            "available": False,
            "reason": "AI 配置读取异常",
            "fallbackHint": safe_fallback,
            "h2Guarded": True,
            "promptKind": kind,
        }

    # 4. 发起 AI 调用（强制过 H2 确定性输出护栏）
    try:
        sys_prompt, user_prompt = _build_prompts(subject, target_name, grade, kind, query)
        answer = _request_ai(base_url, api_key, model, sys_prompt, user_prompt)
        if answer:
            safe_answer, guarded = sanitize_coach_text(answer, fallback=safe_fallback)
            return {
                "available": True,
                "answer": safe_answer,
                "h2Guarded": guarded,
                "promptKind": kind,
            }
        else:
            return {
                "available": False,
                "reason": "模型服务未返回有效提示",
                "fallbackHint": safe_fallback,
                "h2Guarded": True,
                "promptKind": kind,
            }
    except Exception as exc:
        logger.warning("AI request failed with error: %s", exc)
        return {
            "available": False,
            "reason": "网络请求超时或模型响应异常",
            "fallbackHint": safe_fallback,
            "h2Guarded": True,
            "promptKind": kind,
        }
