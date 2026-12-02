"""长缨辅学内容安全与违禁词毫秒级过滤服务（本地 DFA / 关键词审核 + 广告法违禁词库）。"""
from __future__ import annotations

from typing import Any

# 教育/广告法/高危内容本地词库（可扩展对接国内云内容安全 API）
SEVERE_PROHIBITED_TERMS: tuple[str, ...] = (
    "暴力血腥", "自残", "自杀", "色情", "赌博", "毒品", "邪教", "反动", "恐怖主义",
)

EDU_AND_AD_PROHIBITED_TERMS: tuple[str, ...] = (
    "永久免费", "全免费", "百分百提分", "100%提分", "保分", "押题", "包过",
    "国家级", "最高级", "第一品牌", "全网第一", "周末补课", "小升初冲刺", "应试提分",
)


def check_text_safety(text: str | None, *, check_ad_law: bool = False) -> dict[str, Any]:
    """Millisecond local content safety scan.

    Returns ``{"safe": bool, "severity": "ok"|"ad_warning"|"blocked", "hits": list[str]}``.
    """
    raw = str(text or "").strip()
    if not raw:
        return {"safe": True, "severity": "ok", "hits": []}
    lower = raw.lower()
    severe_hits = [term for term in SEVERE_PROHIBITED_TERMS if term in lower]
    if severe_hits:
        return {"safe": False, "severity": "blocked", "hits": severe_hits}
    if check_ad_law:
        ad_hits = [term for term in EDU_AND_AD_PROHIBITED_TERMS if term in lower]
        if ad_hits:
            return {"safe": False, "severity": "ad_warning", "hits": ad_hits}
    return {"safe": True, "severity": "ok", "hits": []}


def assert_safe_text(text: str | None, *, field_label: str = "内容", check_ad_law: bool = False) -> str:
    """Validate text and raise ValueError with human-friendly reason if prohibited terms are hit."""
    res = check_text_safety(text, check_ad_law=check_ad_law)
    if not res["safe"]:
        raise ValueError(f"{field_label}包含违规或不合规用语（{', '.join(res['hits'])}），请修改后再提交")
    return str(text or "").strip()


__all__ = [
    "EDU_AND_AD_PROHIBITED_TERMS",
    "SEVERE_PROHIBITED_TERMS",
    "assert_safe_text",
    "check_text_safety",
]
