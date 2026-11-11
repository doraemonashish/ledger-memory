"""Build the second split (dev2 / test2) from the questions the first split never used.

    uv run python scripts/make_subset_fresh.py         # writes data/subset_fresh_ids.json
    uv run python scripts/make_subset_fresh.py --check # verify the committed file is reproduced

The original data/subset_ids.json is read, never written. Deterministic: same dataset file,
same original split and same seed give a byte-identical file.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from memeval.data import file_sha256, load_longmemeval, make_fresh_subset  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data/raw/longmemeval_s_cleaned.json"))
    ap.add_argument("--first", default=str(ROOT / "data/subset_ids.json"))
    ap.add_argument("--out", default=str(ROOT / "data/subset_fresh_ids.json"))
    ap.add_argument("--dev", type=int, default=100)
    ap.add_argument("--test", type=int, default=150)
    ap.add_argument("--seed", type=int, default=2027)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    first = json.loads(Path(args.first).read_text(encoding="utf-8"))
    used = set(first["dev"]) | set(first["test"])
    qs = load_longmemeval(args.data)
    sub = make_fresh_subset(qs, used, args.dev, args.test, args.seed)
    assert not (set(sub["dev2"]) | set(sub["test2"])) & used
    sub = {"source_file": Path(args.data).name, "source_sha256": file_sha256(args.data),
           "excludes": Path(args.first).name, **sub}
    text = json.dumps(sub, indent=1) + "\n"
    out = Path(args.out)
    if args.check:
        same = out.exists() and out.read_text(encoding="utf-8") == text
        print("subset reproduced exactly" if same else "MISMATCH: subset differs")
        sys.exit(0 if same else 1)
    out.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {out}: dev2={len(sub['dev2'])} test2={len(sub['test2'])} spare={len(sub['spare'])}")
    print("dev2 counts:", sub["counts"]["dev2"])
    print("test2 counts:", sub["counts"]["test2"])


if __name__ == "__main__":
    main()
