"""长缨辅学上线前强制合规门禁自检脚本（CY-BOARD-2026-001 Gate 1）。

用法：
  python scripts/prelaunch_compliance_gate.py
退出码 0 表示全部静态红线扫描通过；非 0 表示存在阻断项。
"""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent

# 1. 公开展示层与注册层禁止出现无边界“永久免费”等广告法绝对化词
PUBLIC_COPY_FILES = [
    ROOT / "changying" / "web" / "public_landing.py",
    ROOT / "app_v924.py",
]
FORBIDDEN_PUBLIC_COPY = ("永久免费", "全免费", "Shanghai-Animation-style", "皇室战争")

# 2. 著作权保护期内素材禁止残留（“神笔马良”保护期至 2051-12-31）
MYTHOLOGY_FILES = [
    ROOT / "changying" / "web" / "mythology_companions.py",
    ROOT / "changying" / "web" / "battle_maps.py",
]
FORBIDDEN_IP_TERMS = ("神笔马良", "Shanghai-Animation-style", "皇室战争")


def main() -> int:
    blockers: list[str] = []

    for path in PUBLIC_COPY_FILES:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for term in FORBIDDEN_PUBLIC_COPY:
            if term in text:
                blockers.append(f"[PUBLIC_COPY] {path.relative_to(ROOT)} 包含违禁词: {term}")

    for path in MYTHOLOGY_FILES:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for term in FORBIDDEN_IP_TERMS:
            if term in text:
                blockers.append(f"[IP_RISK] {path.relative_to(ROOT)} 包含侵权/高危词: {term}")

    # 3. 核验 AI 门禁安装顺序（install_billed_ai_router 必须在 install_guardian_consent_views 之前）
    legacy_path = ROOT / "changying" / "compat" / "legacy.py"
    if legacy_path.exists():
        ltxt = legacy_path.read_text(encoding="utf-8", errors="ignore")
        pos_bill = ltxt.find("install_billed_ai_router(")
        pos_guard = ltxt.find("install_guardian_consent_views(")
        if pos_bill != -1 and pos_guard != -1 and pos_bill > pos_guard:
            blockers.append("[AI_GUARD_ORDER] legacy.py 中 install_billed_ai_router 位于 install_guardian_consent_views 之后，会绕过监护人授权门禁")

    if blockers:
        print("PRELAUNCH COMPLIANCE GATE FAILED:")
        for item in blockers:
            print("  -", item)
        return 1
    print("PRELAUNCH COMPLIANCE GATE PASSED (0 blockers)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
