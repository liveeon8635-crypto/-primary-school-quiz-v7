"""Automated courseware pack gate, checksum, zip, and shelf sync pipeline."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import scripts.shelf_gate_check as gate


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_sha256_manifest(pack_dir: Path) -> dict[str, str]:
    sums: dict[str, str] = {}
    for p in sorted(pack_dir.rglob("*")):
        if p.is_file() and p.name != "SHA256SUMS.json":
            rel = p.relative_to(pack_dir).as_posix()
            sums[rel] = sha256_file(p)
    (pack_dir / "SHA256SUMS.json").write_text(
        json.dumps(sums, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return sums


def zip_pack(pack_dir: Path, out_zip: Path) -> Path:
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(pack_dir.rglob("*")):
            if p.is_file():
                arc = f"{pack_dir.name}/{p.relative_to(pack_dir).as_posix()}"
                zf.write(p, arcname=arc)
    return out_zip


def main() -> int:
    parser = argparse.ArgumentParser(description="Gate, checksum, zip, and sync courseware packs.")
    parser.add_argument("--source-dir", required=True, help="Directory containing pack folders")
    parser.add_argument("--dest-dir", required=True, help="Target shelf directory")
    parser.add_argument("--zip-dir", default="", help="Optional output directory for release ZIPs")
    parser.add_argument("packs", nargs="+", help="Pack codes to process")
    args = parser.parse_args()

    src_root = Path(args.source_dir).resolve()
    dst_root = Path(args.dest_dir).resolve()
    os.environ["COURSEWARE_PACKS_DIR"] = str(src_root)

    failures = gate.run_static_gates(args.packs)
    if failures:
        for code, errs in failures.items():
            print(f"[FAIL] {code}: {len(errs)} gate errors")
            for e in errs[:5]:
                print(f"  - {e}")
        return 1

    dst_root.mkdir(parents=True, exist_ok=True)
    for code in args.packs:
        src_pack = src_root / code
        sums = build_sha256_manifest(src_pack)
        dst_pack = dst_root / code
        if dst_pack.exists():
            shutil.rmtree(dst_pack)
        shutil.copytree(src_pack, dst_pack)
        msg = f"[SYNCED] {code}: {len(sums)} files -> {dst_pack}"
        if args.zip_dir:
            zpath = zip_pack(src_pack, Path(args.zip_dir).resolve() / f"{code}.zip")
            msg += f" | zip={zpath} ({sha256_file(zpath)[:16]})"
        print(msg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
