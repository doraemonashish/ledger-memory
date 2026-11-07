"""Download the cleaned LongMemEval files (Sep 2025 release) and pin their hashes.

First run records each file's SHA-256 in data/manifest.json (commit it).
Later runs verify the files against the manifest and refuse a mismatch.

    uv run python scripts/download_data.py            # S + oracle
    uv run python scripts/download_data.py --with-m   # also the 1.5M-token M file
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from memeval.data import file_sha256  # noqa: E402

BASE = "https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned/resolve/main/"
FILES = {"longmemeval_s": "longmemeval_s_cleaned.json",
         "longmemeval_oracle": "longmemeval_oracle.json",
         "longmemeval_m": "longmemeval_m_cleaned.json"}

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
MANIFEST = ROOT / "data" / "manifest.json"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--with-m", action="store_true")
    args = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {
        "source": BASE, "files": {}}
    keys = ["longmemeval_s", "longmemeval_oracle"] + (["longmemeval_m"] if args.with_m else [])
    for key in keys:
        fname = FILES[key]
        dest = RAW / fname
        if not dest.exists():
            print(f"downloading {fname} ...", flush=True)
            urllib.request.urlretrieve(BASE + fname, dest)
        sha = file_sha256(dest)
        pinned = manifest["files"].get(key, {}).get("sha256")
        if pinned and pinned != sha:
            sys.exit(f"{fname}: sha256 mismatch (got {sha[:12]}, manifest {pinned[:12]})")
        manifest["files"][key] = {"file": f"data/raw/{fname}", "sha256": sha,
                                  "bytes": dest.stat().st_size}
        print(f"ok  {fname}  sha256={sha[:16]}...  {'(pinned)' if pinned else '(recorded)'}")
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"manifest: {MANIFEST.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
