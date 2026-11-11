"""Build the stratified dev/test split and the M slice.

    uv run python scripts/make_subset.py                 # writes data/subset_ids.json
    uv run python scripts/make_subset.py --check         # verify the committed file is reproduced

Deterministic: same dataset file + same seed -> byte-identical output.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from memeval.data import file_sha256, load_longmemeval, make_subset  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data/raw/longmemeval_s_cleaned.json"))
    ap.add_argument("--out", default=str(ROOT / "data/subset_ids.json"))
    ap.add_argument("--dev", type=int, default=50)
    ap.add_argument("--test", type=int, default=150)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    qs = load_longmemeval(args.data)
    sub = make_subset(qs, args.dev, args.test, args.seed)
    sub = {"source_file": Path(args.data).name, "source_sha256": file_sha256(args.data), **sub}
    text = json.dumps(sub, indent=1) + "\n"
    out = Path(args.out)
    if args.check:
        same = out.exists() and out.read_text(encoding="utf-8") == text
        print("subset reproduced exactly" if same else "MISMATCH: subset differs")
        sys.exit(0 if same else 1)
    out.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {out}: dev={len(sub['dev'])} test={len(sub['test'])} m_slice={len(sub['m_slice'])}")
    print("test counts:", sub["counts"]["test"])


if __name__ == "__main__":
    main()
