"""Convert the downloaded benchmark files into the harness's format and choose the subsets.

    uv run python scripts/prepare_hard.py            # every downloaded file
    uv run python scripts/prepare_hard.py --check    # confirm the committed subsets are reproduced

Writes data/hard/<name>.json (not committed: rebuilt from the pinned downloads) and
data/hard_subsets.json (committed: which questions form the build, test and pool sets).
The sha256 of each converted file is pinned in data/manifest.json, so a run refuses a
file that differs from the one the subsets were chosen on.

Needs pyarrow: uv sync --extra dev --extra local --extra hard
"""

from __future__ import annotations

import argparse
import json
import sys

from ledger.config import repo_root
from memeval import adapters as A
from memeval.data import file_sha256

SEED = 2028
ROOT = repo_root()
SOURCES = json.loads((ROOT / "data" / "hard_sources.json").read_text(encoding="utf-8"))["files"]
SUBSETS = ROOT / "data" / "hard_subsets.json"
MANIFEST = ROOT / "data" / "manifest.json"
# output name -> (source files, converter)
JOBS = {
    "fc": (["mab_cr"], "fc"),
    "beam_100k": (["beam_100k"], "beam"),
    "beam_500k": (["beam_500k"], "beam"),
    "beam_1m": (["beam_1m"], "beam"),
    "beam_10m": (["beam_10m_0", "beam_10m_1"], "beam10m"),
}


def read_rows(names: list[str]) -> list[dict]:
    try:
        import pyarrow.parquet as pq
    except ImportError:
        sys.exit("pyarrow is missing: run `uv sync --extra dev --extra local --extra hard`")
    rows: list[dict] = []
    for n in names:
        rows += pq.read_table(ROOT / SOURCES[n]["file"]).to_pylist()
    return rows


def read_10m(names: list[str], keep: int = 1) -> list[dict]:
    """The 10M conversations are large, so only the ones that will be used are converted:
    `keep` conversations drawn with the fixed seed from the sorted conversation ids."""
    import numpy as np
    import pyarrow.parquet as pq

    files = [pq.ParquetFile(ROOT / SOURCES[n]["file"]) for n in names]
    ids = sorted(str(i) for f in files
                 for i in f.read(columns=["conversation_id"]).column(0).to_pylist())
    rng = np.random.default_rng(SEED)
    chosen = {ids[i] for i in rng.permutation(len(ids))[:keep]}
    rows = []
    for f in files:
        for batch in f.iter_batches(batch_size=1):
            row = batch.to_pylist()[0]
            if str(row["conversation_id"]) in chosen:
                rows.append(row)
    return rows


def convert(name: str) -> dict:
    sources, kind = JOBS[name]
    if kind == "fc":
        return A.fc_convert(read_rows(sources))
    if kind == "beam10m":
        return A.beam_convert(read_10m(sources), "10m")
    return A.beam_convert(read_rows(sources), name.split("_", 1)[1])


def split(name: str, data: dict) -> dict:
    if name == "fc":
        return A.fc_split(data, SEED)
    size = name.split("_", 1)[1]
    if size == "100k":
        return A.beam_split(data, size, SEED)
    if size == "10m":         # already cut down to the chosen conversation(s)
        return {"beam_10m_test": sorted(q["question_id"] for q in data["questions"])}
    return A.beam_split(data, size, SEED, with_build=False)


def dumps(d: dict) -> str:
    return json.dumps(d, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*", help=f"any of: {', '.join(JOBS)}")
    ap.add_argument("--check", action="store_true",
                    help="rebuild from the downloads and compare with the committed subsets "
                         "and pinned hashes; writes nothing")
    ap.add_argument("--repin", action="store_true",
                    help="accept a converted file whose hash differs from the pinned one")
    args = ap.parse_args()
    have = [n for n, (src, _) in JOBS.items()
            if all((ROOT / SOURCES[s]["file"]).exists() for s in src)]
    names = args.names or have
    missing = [n for n in names if n not in have]
    if missing:
        sys.exit(f"not downloaded yet: {', '.join(missing)} (scripts/download_hard.py)")
    if not names:
        sys.exit("nothing downloaded yet: run scripts/download_hard.py first")
    subsets = json.loads(SUBSETS.read_text(encoding="utf-8")) if SUBSETS.exists() else {}
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    problems = []
    for name in names:
        data = convert(name)
        text = json.dumps(data, ensure_ascii=False) + "\n"
        rel = f"data/hard/{name}.json"
        out = ROOT / rel
        new = split(name, data)
        differs = [k for k, v in new.items() if k in subsets and subsets[k] != v]
        if differs:
            problems.append(f"{name}: the subsets {', '.join(differs)} come out differently "
                            "from data/hard_subsets.json")
        if args.check:
            unknown = [k for k in new if k not in subsets]
            if unknown:
                problems.append(f"{name}: data/hard_subsets.json has no {', '.join(unknown)}")
        else:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(text, encoding="utf-8", newline="\n")
        import hashlib
        sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
        key = f"hard_{name}"
        pinned = manifest["files"].get(key, {}).get("sha256")
        if pinned and pinned != sha and not args.repin:
            problems.append(f"{name}: the converted file has sha256 {sha[:12]}..., the pinned "
                            f"one is {pinned[:12]}... (if the adapter was changed on purpose, "
                            "run again with --repin)")
        elif not args.check:
            manifest["files"][key] = {"file": rel, "sha256": sha,
                                      "bytes": len(text.encode("utf-8"))}
            assert file_sha256(out) == sha
        if not differs and not args.check:
            subsets.update(new)
        n_h, n_q = len(data["histories"]), len(data["questions"])
        tokens = sum(A.history_tokens(h) for h in data["histories"].values())
        print(f"{'checked' if args.check else 'wrote  '} {rel}: {n_h} histories, {n_q} questions, "
              f"{tokens:,} tokens, sha256={sha[:16]}... "
              f"{'(pinned)' if pinned == sha else '(recorded)' if not pinned else '(DIFFERS)'}")
    if problems:
        sys.exit("\n".join(problems))
    if args.check:
        print("subsets and pinned hashes are reproduced exactly")
        return
    subsets = {"seed": SEED, **{k: v for k, v in subsets.items() if k != "seed"}}
    SUBSETS.write_text(dumps(subsets), encoding="utf-8", newline="\n")
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    for k in sorted(subsets):
        if isinstance(subsets[k], list):
            print(f"  {k}: {len(subsets[k])} questions")
        elif isinstance(subsets[k], dict):
            print(f"  {k}: " + ", ".join(f"{a} {len(b)}" for a, b in subsets[k].items()))


if __name__ == "__main__":
    main()
