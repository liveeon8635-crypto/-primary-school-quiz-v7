#!/usr/bin/env python3
"""Offline validator for GPT-produced or hand-authored Changying courseware packs."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PACKS_ROOT = Path(__file__).resolve().parents[1] / "changying" / "courseware_packs"
FORBIDDEN_WORDS = ("应试专项", "强应试", "冲刺提分", "真题密卷", "押题", "保分")
REQUIRED_LESSON_FIELDS = ("subject", "lessonNo", "title", "coreTarget", "coursewarePages")


def validate_pack(pack_code: str) -> list[str]:
    errors: list[str] = []
    pack_dir = PACKS_ROOT / pack_code
    manifest_path = pack_dir / "manifest.json"
    if not manifest_path.is_file():
        return [f"Missing manifest.json at {manifest_path}"]

    try:
        raw_text = manifest_path.read_text(encoding="utf-8")
        manifest = json.loads(raw_text)
    except Exception as exc:
        return [f"Invalid JSON in manifest.json: {exc}"]

    if manifest.get("packCode") != pack_code:
        errors.append(f"manifest.packCode ({manifest.get('packCode')}) != folder name ({pack_code})")
    if not manifest.get("title"):
        errors.append("manifest.title is required")

    for w in FORBIDDEN_WORDS:
        if w in raw_text:
            errors.append(f"Forbidden compliance phrase '{w}' found in manifest.json")

    lessons_raw = manifest.get("lessons") or []
    if not isinstance(lessons_raw, list) or not lessons_raw:
        errors.append("manifest.lessons must be a non-empty list")
        return errors

    seen_keys: set[tuple[str, int]] = set()
    for idx, entry in enumerate(lessons_raw, 1):
        label = f"lesson[{idx}]"
        if isinstance(entry, str):
            sub_path = pack_dir / entry
            if not sub_path.is_file():
                errors.append(f"{label}: referenced file not found: {entry}")
                continue
            txt = sub_path.read_text(encoding="utf-8")
            for w in FORBIDDEN_WORDS:
                if w in txt:
                    errors.append(f"{entry}: forbidden compliance phrase '{w}'")
            try:
                lesson = json.loads(txt)
            except Exception as exc:
                errors.append(f"{entry}: invalid JSON ({exc})")
                continue
            label = entry
        elif isinstance(entry, dict):
            lesson = entry
        else:
            errors.append(f"{label}: must be object or relative path string")
            continue

        for field in REQUIRED_LESSON_FIELDS:
            if not lesson.get(field):
                errors.append(f"{label}: missing required field '{field}'")

        key = (str(lesson.get("subject") or ""), int(lesson.get("lessonNo") or 0))
        if key in seen_keys:
            errors.append(f"{label}: duplicate (subject, lessonNo) = {key}")
        seen_keys.add(key)

        pages = lesson.get("coursewarePages") or []
        if not isinstance(pages, list) or not pages:
            errors.append(f"{label}: coursewarePages must be a non-empty list")
        else:
            for p_idx, page in enumerate(pages, 1):
                if not isinstance(page, dict):
                    errors.append(f"{label}.coursewarePages[{p_idx}]: must be object")
                    continue
                if "stageNo" not in page or not page.get("title"):
                    errors.append(f"{label}.coursewarePages[{p_idx}]: requires stageNo and title")
                steps = page.get("steps") or []
                if not isinstance(steps, list) or len(steps) < 1:
                    errors.append(f"{label}.coursewarePages[{p_idx}]: requires at least 1 step")

    return errors


def main(argv: list[str]) -> int:
    targets = argv[1:] or [p.name for p in sorted(PACKS_ROOT.iterdir()) if p.is_dir() and (p / "manifest.json").is_file()]
    if not targets:
        print("No courseware packs found.")
        return 1
    failed = 0
    for code in targets:
        errs = validate_pack(code)
        if errs:
            failed += 1
            print(f"[FAIL] {code}:")
            for e in errs:
                print(f"  - {e}")
        else:
            print(f"[OK] {code}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
