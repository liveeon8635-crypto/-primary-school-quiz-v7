"""Zero-trust shelf gate check for Changying courseware packs."""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
import sys
from pathlib import Path
from typing import Any

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import scripts.validate_courseware_pack as validator


def _iter_data_images(obj: Any, path: str = "") -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            found.extend(_iter_data_images(v, f"{path}.{k}" if path else k))
    elif isinstance(obj, list):
        for idx, v in enumerate(obj):
            found.extend(_iter_data_images(v, f"{path}[{idx}]"))
    elif isinstance(obj, str) and obj.startswith("data:image/"):
        found.append((path, obj))
    return found


def decode_pack_images(pack_dir: Path) -> list[str]:
    """Decode every embedded data:image/* payload in manifest.json and all manifest-listed files."""
    errs: list[str] = []
    targets: list[Path] = []
    manifest_path = pack_dir / "manifest.json"
    if manifest_path.is_file():
        targets.append(manifest_path)
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            for rel in manifest.get("lessons") or []:
                if isinstance(rel, str):
                    p = (pack_dir / rel).resolve()
                    if p.is_file() and p not in targets:
                        targets.append(p)
        except Exception:
            pass
    for jf in sorted((pack_dir / "lessons").glob("*.json")):
        if jf.resolve() not in [t.resolve() for t in targets]:
            targets.append(jf)
    for jf in targets:
        data = json.loads(jf.read_text(encoding="utf-8"))
        for loc, uri in _iter_data_images(data):
            if "," not in uri:
                errs.append(f"{jf.name}:{loc}: malformed data URI")
                continue
            try:
                raw = base64.b64decode(uri.split(",", 1)[1], validate=True)
                with Image.open(io.BytesIO(raw)) as im:
                    im.verify()
            except Exception as exc:
                errs.append(f"{jf.name}:{loc}: invalid image ({type(exc).__name__})")
    return errs


def run_static_gates(pack_codes: list[str]) -> dict[str, list[str]]:
    """Run validate_courseware_pack.py + Pillow image decode gates on all specified packs."""
    failures: dict[str, list[str]] = {}
    root = validator.resolve_packs_root() if hasattr(validator, "resolve_packs_root") else Path(os.getenv("COURSEWARE_PACKS_DIR") or (ROOT / "changying" / "courseware_packs"))
    for code in pack_codes:
        errs = validator.validate_pack(code)
        pdir = root / code
        if pdir.is_dir():
            errs.extend(decode_pack_images(pdir))
        if errs:
            failures[code] = errs
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description="Run zero-trust shelf gates on courseware packs.")
    parser.add_argument("packs", nargs="+", help="Pack codes under COURSEWARE_PACKS_DIR")
    args = parser.parse_args()

    packs_dir = os.getenv("COURSEWARE_PACKS_DIR", "").strip()
    print(f"[shelf-gate] COURSEWARE_PACKS_DIR={packs_dir or '(default)'}")
    failures = run_static_gates(args.packs)
    if failures:
        for code, errs in failures.items():
            print(f"[FAIL] {code}: {len(errs)} errors")
            for e in errs[:10]:
                print(f"  - {e}")
        return 1
    for code in args.packs:
        print(f"[PASS] {code}: static + Pillow decode gates OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
