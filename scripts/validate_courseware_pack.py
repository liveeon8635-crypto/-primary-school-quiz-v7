#!/usr/bin/env python3
"""Strict offline validator for Changying courseware packs & native schemaVersion:1 bundles.

Enforces 5 hard quality & compliance gates:
1. Forbidden compliance phrases (0 hits).
2. Embedded image format & size gate (JPEG/PNG only; rejects WebP/SVG data URLs; <= 250KB each).
3. Answer leakage check in initial problem prompts (rejects 【答案】/【参考答案】/【解析】/【解答】).
4. Guided example steps count (2-5 steps whenever a `steps` list is present).
5. Schema integrity for both native `schemaVersion: 1` envelopes and lightweight pack manifests.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

PACKS_ROOT = Path(__file__).resolve().parents[1] / "changying" / "courseware_packs"
FORBIDDEN_WORDS = ("应试专项", "强应试", "冲刺提分", "真题密卷", "押题", "保分")
PLACEHOLDER_WORDS = ("待教师补充", "待站点隔离")
ALLOWED_IMAGE_MIMES = {"jpeg", "jpg", "png"}
ALLOWED_ASSET_IMAGE_EXTS = {".jpg", ".jpeg", ".png"}
FORBIDDEN_ASSET_IMAGE_EXTS = {".webp", ".svg"}
MAX_IMAGE_BYTES = 250 * 1024  # 250 KB per image for Safari 12 mobile performance


def resolve_packs_root(root: Path | None = None) -> Path:
    if root is not None:
        return root
    custom = (os.getenv("COURSEWARE_PACKS_DIR") or "").strip()
    return Path(custom) if custom else PACKS_ROOT
DATA_IMG_RE = re.compile(r"^data:image/([a-zA-Z0-9.+-]+);base64,(.*)$", re.DOTALL)
ANSWER_LEAK_RE = re.compile(r"【\s*(?:答案|参考答案|解析|解答)\s*】")
REQUIRED_LIGHT_LESSON_FIELDS = ("subject", "lessonNo", "title", "coreTarget", "coursewarePages")


def _scan_json_gates(obj: Any, path: str, errors: list[str], stats: dict[str, Any]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            sub_path = f"{path}.{k}" if path else k
            if k in ("problem", "sourceProblem") and isinstance(v, str):
                if ANSWER_LEAK_RE.search(v):
                    errors.append(f"{sub_path}: initial prompt leaks answer/explanation marker")
            elif k == "steps" and isinstance(v, list):
                if not (2 <= len(v) <= 5):
                    errors.append(f"{sub_path}: guided steps must contain 2-5 items (found {len(v)})")
            _scan_json_gates(v, sub_path, errors, stats)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _scan_json_gates(item, f"{path}[{idx}]", errors, stats)
    elif isinstance(obj, str):
        for w in FORBIDDEN_WORDS:
            if w in obj:
                errors.append(f"{path}: forbidden compliance phrase '{w}'")
        if not obj.startswith("data:"):
            for pw in PLACEHOLDER_WORDS:
                if pw in obj:
                    errors.append(f"{path}: internal placeholder text '{pw}' must be removed")
        if obj.startswith("data:image/"):
            m = DATA_IMG_RE.match(obj)
            if not m:
                errors.append(f"{path}: malformed image data URL")
                return
            mime = m.group(1).lower()
            b64_payload = m.group(2).strip()
            if mime not in ALLOWED_IMAGE_MIMES:
                errors.append(
                    f"{path}: unsupported image format 'image/{mime}' (Safari 12 gate requires JPEG/PNG only)"
                )
                return
            try:
                raw_bytes = base64.b64decode(b64_payload, validate=False)
            except Exception as exc:
                errors.append(f"{path}: invalid base64 image ({exc})")
                return
            size = len(raw_bytes)
            stats["imageCount"] += 1
            if size > stats["maxImageBytes"]:
                stats["maxImageBytes"] = size
            img_hashes = stats.get("imageHashes")
            if isinstance(img_hashes, set):
                img_hashes.add(hashlib.sha256(raw_bytes).hexdigest())
            if size > MAX_IMAGE_BYTES:
                errors.append(
                    f"{path}: image size {size / 1024:.1f}KB exceeds 250KB limit"
                )


def validate_native_envelope(
    data: dict[str, Any], label: str, *, strict_full: bool = False
) -> tuple[list[str], dict[str, Any]]:
    errors: list[str] = []
    stats = {"schemaVersion": 1, "imageCount": 0, "maxImageBytes": 0, "lessonCount": 0, "imageHashes": set()}
    if data.get("schemaVersion") != 1:
        errors.append(f"{label}: schemaVersion must be 1")
    subj = str(data.get("subject") or "").strip()
    if subj not in {"数学", "语文", "英语"}:
        errors.append(f"{label}: subject must be one of 数学/语文/英语 (got '{subj}')")
    items = data.get("items")
    if not isinstance(items, list) or not items:
        errors.append(f"{label}: items must be a non-empty list")
    else:
        stats["lessonCount"] = len(items)
        for idx, it in enumerate(items, 1):
            if not isinstance(it, dict):
                errors.append(f"{label}.items[{idx}]: must be an object")
                continue
            if not it.get("lessonNo") or not it.get("title"):
                errors.append(f"{label}.items[{idx}]: requires lessonNo and title")
            if strict_full:
                ctype = str(data.get("courseType") or it.get("courseType") or "").strip()
                if ctype == "writing" and not it.get("writingPackage"):
                    errors.append(f"{label}: writing lesson missing items[0].writingPackage (blocks canStart)")
                if not it.get("unit"):
                    errors.append(f"{label}: missing items[0].unit")
    if strict_full:
        pages = (data.get("courseware") or {}).get("pages") or []
        present_stages = {int(pg["stageNo"]) for pg in pages if isinstance(pg, dict) and pg.get("stageNo") is not None}
        req_stages = (2, 3) if subj == "数学" else (1, 2, 3, 4, 5, 6)
        missing_stages = [s for s in req_stages if s not in present_stages]
        if missing_stages:
            errors.append(f"{label}: missing required stages {missing_stages}")
        if subj in {"语文", "英语"}:
            no_audio = 0
            for pg in pages:
                for sl in ((pg.get("params") or {}).get("slides") or []):
                    if not (
                        sl.get("audioUrl")
                        or sl.get("audioDataUrl")
                        or any(
                            isinstance(sc, dict) and (sc.get("audioUrl") or sc.get("audioDataUrl"))
                            for sc in (sl.get("audioScenes") or [])
                        )
                    ):
                        no_audio += 1
            if no_audio:
                errors.append(f"{label}: {no_audio} slide(s) missing audio")
    _scan_json_gates(data, label, errors, stats)
    return errors, stats


def validate_file(json_path: Path) -> tuple[list[str], dict[str, Any]]:
    if not json_path.is_file():
        return [f"File not found: {json_path}"], {}
    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"Invalid JSON in {json_path.name}: {exc}"], {}
    if isinstance(data, dict) and data.get("schemaVersion") == 1:
        return validate_native_envelope(data, json_path.name)
    return [f"{json_path.name}: unrecognized JSON envelope (expected schemaVersion: 1)"], {}


def validate_pack(pack_code: str, root: Path | None = None, *, strict_full: bool = False) -> list[str]:
    base_root = resolve_packs_root(root)
    pack_dir = base_root / pack_code
    manifest_path = pack_dir / "manifest.json"
    if not manifest_path.is_file():
        return [f"Missing manifest.json at {manifest_path}"]

    errors: list[str] = []
    stats = {"imageCount": 0, "maxImageBytes": 0}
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
    seen_img_hashes: dict[str, str] = {}
    for idx, entry in enumerate(lessons_raw, 1):
        label = f"lesson[{idx}]"
        if isinstance(entry, str):
            sub_path = pack_dir / entry
            if not sub_path.is_file():
                errors.append(f"{label}: referenced file not found: {entry}")
                continue
            try:
                lesson = json.loads(sub_path.read_text(encoding="utf-8"))
            except Exception as exc:
                errors.append(f"{entry}: invalid JSON ({exc})")
                continue
            label = entry
        elif isinstance(entry, dict):
            lesson = entry
        else:
            errors.append(f"{label}: must be object or relative path string")
            continue

        # Native schemaVersion: 1 lesson bundle inside a store pack
        if isinstance(lesson, dict) and lesson.get("schemaVersion") == 1:
            sub_errs, _sub_stats = validate_native_envelope(lesson, label, strict_full=strict_full)
            errors.extend(sub_errs)
            for digest in _sub_stats.get("imageHashes") or ():
                prev = seen_img_hashes.get(digest)
                if prev and prev != label:
                    errors.append(
                        f"{label}: cross-lesson duplicate image detected (sha256={digest[:12]} also in {prev})"
                    )
                else:
                    seen_img_hashes[digest] = label
            subj = str(lesson.get("subject") or "")
            for it in lesson.get("items") or []:
                if isinstance(it, dict):
                    key = (subj, int(it.get("lessonNo") or 0))
                    if key in seen_keys:
                        errors.append(f"{label}: duplicate (subject, lessonNo) = {key}")
                    seen_keys.add(key)
            continue

        # Lightweight demo lesson format
        for field in REQUIRED_LIGHT_LESSON_FIELDS:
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
            present_demo_stages: set[int] = set()
            for p_idx, page in enumerate(pages, 1):
                if not isinstance(page, dict):
                    errors.append(f"{label}.coursewarePages[{p_idx}]: must be object")
                    continue
                if "stageNo" not in page or not page.get("title"):
                    errors.append(f"{label}.coursewarePages[{p_idx}]: requires stageNo and title")
                else:
                    present_demo_stages.add(int(page["stageNo"]))
            if strict_full:
                missing_demo_stages = [s for s in (1, 2, 3, 4, 5, 6) if s not in present_demo_stages]
                if missing_demo_stages:
                    errors.append(f"{label}: demo lesson missing required stages {missing_demo_stages}")
        _scan_json_gates(lesson, label, errors, stats)

    assets_dir = pack_dir / "assets"
    if assets_dir.is_dir():
        for asset_file in sorted(assets_dir.rglob("*")):
            if not asset_file.is_file():
                continue
            ext = asset_file.suffix.lower()
            rel = asset_file.relative_to(pack_dir)
            if ext in FORBIDDEN_ASSET_IMAGE_EXTS:
                errors.append(
                    f"{rel}: unsupported asset image format '{ext}' (Safari 12 gate requires JPEG/PNG only)"
                )
            elif ext in ALLOWED_ASSET_IMAGE_EXTS:
                size = asset_file.stat().st_size
                if size > MAX_IMAGE_BYTES:
                    errors.append(
                        f"{rel}: asset image size {size / 1024:.1f}KB exceeds 250KB limit"
                    )

    return errors


def main(argv: list[str]) -> int:
    root_dir = resolve_packs_root()
    strict_full = "--strict" in argv[1:]
    raw_targets = [a for a in argv[1:] if a != "--strict"]
    targets = raw_targets or (
        [p.name for p in sorted(root_dir.iterdir()) if p.is_dir() and (p / "manifest.json").is_file()]
        if root_dir.is_dir()
        else []
    )
    if not targets:
        print("No courseware packs found.")
        return 1
    failed = 0
    for target in targets:
        p = Path(target)
        if p.is_file() and p.suffix.lower() == ".json":
            errs, st = validate_file(p)
            if errs:
                failed += 1
                print(f"[FAIL] {p.name}:")
                for e in errs:
                    print(f"  - {e}")
            else:
                max_kb = st.get("maxImageBytes", 0) / 1024
                print(f"[OK] {p.name} (lessons={st.get('lessonCount', 0)}, images={st.get('imageCount', 0)}, maxImg={max_kb:.1f}KB)")
        else:
            errs = validate_pack(target, strict_full=strict_full)
            if errs:
                failed += 1
                print(f"[FAIL] {target}:")
                for e in errs:
                    print(f"  - {e}")
            else:
                print(f"[OK] {target}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
