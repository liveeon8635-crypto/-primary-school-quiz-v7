"""Public compliance copy softening, filing metadata & AI synthesis marking."""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from typing import Any

from changying.utils.datetime_tools import SCHOOL_TZ

# Ordered from longest phrase to shortest to avoid partial shadowing.
PUBLIC_SAFE_COPY_PAIRS: tuple[tuple[str, str], ...] = (
    ("强应试全真模考", "单元综合限时挑战"),
    ("应试专项冲刺", "素养阶段自测"),
    ("应试专项", "素养阶段自测"),
    ("强应试", "限时达标"),
    ("冲刺提分", "薄弱点巩固"),
    ("真题密卷", "精选同步练习"),
    ("押题", "精选同步练习"),
    ("提分", "掌握度提升"),
)

_TAG_OR_SCRIPT_RE = re.compile(
    r"(<script\b[^>]*>.*?</script>|<style\b[^>]*>.*?</style>|<[^>]+>)",
    re.IGNORECASE | re.DOTALL,
)


def public_compliance_copy_enabled() -> bool:
    raw = os.getenv("PUBLIC_COMPLIANCE_COPY_MODE", "1")
    return raw.strip().lower() not in {"0", "false", "no", "off"}


def soften_text_segment(text: str) -> str:
    """Replace sensitive public-facing exam/score phrases in plain text only."""
    if not text or not public_compliance_copy_enabled():
        return text
    out = text
    for src, dst in PUBLIC_SAFE_COPY_PAIRS:
        if src in out:
            out = out.replace(src, dst)
    return out


def soften_public_html(html: str) -> str:
    """Soften visible HTML text nodes without mutating tags, attributes or scripts."""
    if not html or not public_compliance_copy_enabled():
        return html
    parts = _TAG_OR_SCRIPT_RE.split(html)
    for idx in range(0, len(parts), 2):
        if parts[idx]:
            parts[idx] = soften_text_segment(parts[idx])
    return "".join(parts)


def ai_synthesis_mark(
    provider: str = "domestic_compliant_llm",
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Implicit & explicit metadata per China's AI synthesis labeling measures (2025-09-01)."""
    dt = (now_utc or datetime.now(timezone.utc)).astimezone(SCHOOL_TZ)
    return {
        "generatedByAI": True,
        "label": "本内容由人工智能生成合成，仅供教学参考，请教师或监护人核验后使用",
        "shortBadge": "AI 生成合成 · 需人工核验",
        "modelProvider": provider or "domestic_compliant_llm",
        "generatedAt": dt.isoformat(timespec="seconds"),
    }


def compliance_meta() -> dict[str, Any]:
    """Environment-driven filing numbers & compliance toggles for footer/UI."""
    icp = (os.getenv("ICP_FILING_NO") or "").strip()
    icp_url = (os.getenv("ICP_FILING_URL") or "https://beian.miit.gov.cn/").strip()
    psb = (os.getenv("PSB_FILING_NO") or "").strip()
    edu_app = (os.getenv("EDU_APP_FILING_NO") or "").strip()
    ai_algo = (os.getenv("AI_ALGORITHM_FILING_NO") or "").strip()
    operator_name = (os.getenv("LEGAL_OPERATOR_NAME") or "").strip()
    support_contact = (os.getenv("LEGAL_CONTACT") or "").strip()
    license_url = (os.getenv("BUSINESS_LICENSE_URL") or "").strip()
    return {
        "productRole": "AI 教学督学与自主练习数字工具",
        "operatorName": operator_name,
        "supportContact": support_contact,
        "businessLicenseUrl": license_url,
        "icpFilingNo": icp,
        "icpFilingUrl": icp_url,
        "psbFilingNo": psb,
        "eduAppFilingNo": edu_app,
        "aiAlgorithmFilingNo": ai_algo,
        "publicComplianceCopyMode": public_compliance_copy_enabled(),
        "copyPairs": [[s, d] for s, d in PUBLIC_SAFE_COPY_PAIRS],
        "aiLabel": "AI 生成合成内容 · 需人工核验",
        "copyrightSafeHarbor": "上传教案与作业图片仅限本校/本班内部教学与批改自用，请勿公开传播第三方出版物",
        "legalLinks": {
            "terms": "/legal/terms",
            "privacy": "/legal/privacy",
            "childrenPrivacy": "/legal/children-privacy",
        },
    }


__all__ = [
    "PUBLIC_SAFE_COPY_PAIRS",
    "ai_synthesis_mark",
    "compliance_meta",
    "public_compliance_copy_enabled",
    "soften_public_html",
    "soften_text_segment",
]
