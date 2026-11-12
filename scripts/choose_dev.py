"""Choose development questions from results already recorded, as the validation-set study
recommends (results/valset/README.md, section 4): the questions on which earlier systems
disagree carry the information about which system is better, so a small set of them shows
the direction of a change for little money. A seeded sample of questions every system got
the same keeps watch for regressions. Only sets already used and reported are drawn from;
raw scores on a chosen set are biased upwards in disagreement, so read paired differences
on it, never its accuracy, and decide on a fresh test.

    uv run python scripts/choose_dev.py          # writes data/dev_chosen.json
    uv run python scripts/choose_dev.py --check  # the file matches what the runs give
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "dev_chosen.json"
SEED = 2030

# split name -> (sources, number chosen by spread, number of agreed anchors). Spread is
# measured among strong systems only, as in the study (weak baselines disagree with
# everyone and would fill the set with questions every good system gets right).
# A source is ("csv", results dir, systems) or ("runs", run dir, systems, budget).
PLAN = {
    "beam_dev_chosen": ([("csv", "beam_test", ["B4", "L"]),
                         ("csv", "beam_build", ["B4", "L"])], 50, 10),
    "stress_dev_chosen": ([("csv", "stress_test", ["B4", "L", "O"])], 40, 10),
    "lme_dev_chosen": ([("runs", "changes_dev2",
                         ["B4", "L", "L+flag", "L+assist", "L+dates", "L+all3"], 8000),
                        ("runs", "lme_dev2_plus", ["L+"], 8000)], 30, 10),
}


def from_csv(name: str, systems: list[str]) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = defaultdict(dict)
    with open(ROOT / "results" / name / "per_question.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["system"] in systems and r.get("budget", "8000") in ("8000", ""):
                out[r["qid"]][r["system"]] = float(r["score"]) if "score" in r else float(
                    r["correct"] == "True")
    return out


def from_runs(name: str, systems: list[str], budget: int) -> dict[str, dict[str, float]]:
    d = ROOT / "runs" / name
    answers = [json.loads(x) for x in (d / "answers.jsonl").read_text(encoding="utf-8").splitlines()
               if x.strip()]
    latest = {a["system"]: a["config_hash"] for a in answers}
    out: dict[str, dict[str, float]] = defaultdict(dict)
    for line in (d / "judge.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        j = json.loads(line)
        if (j["system"] in systems and j["budget"] == budget
                and j["config_hash"] == latest.get(j["system"])):
            out[j["qid"]][j["system"]] = float(bool(j["correct"]))
    return out


def choose(sources, k: int, anchors: int) -> dict:
    scores: dict[str, dict[str, float]] = defaultdict(dict)
    for src in sources:
        part = from_csv(src[1], src[2]) if src[0] == "csv" else from_runs(*src[1:])
        for q, s in part.items():
            scores[q].update(s)
    spread = {q: statistics.pstdev(s.values()) for q, s in scores.items() if len(s) >= 2}
    split = sorted((q for q in spread if spread[q] > 0), key=lambda q: (-spread[q], q))
    agreed = sorted(q for q in spread if spread[q] == 0)
    rng = np.random.default_rng(SEED)
    anchor = sorted(rng.choice(agreed, size=min(anchors, len(agreed)), replace=False).tolist())
    return {"chosen": sorted(split[:k]), "anchors": anchor,
            "pool": len(spread), "disagreed": len(split)}


def build() -> dict:
    out = {"about": "Development questions chosen from recorded results by "
                    "scripts/choose_dev.py; paired differences only, never accuracy."}
    for name, (sources, k, anchors) in PLAN.items():
        c = choose(sources, k, anchors)
        out[name] = c["chosen"] + c["anchors"]
        out[f"{name}_info"] = {k2: c[k2] for k2 in ("pool", "disagreed")} | {
            "chosen": len(c["chosen"]), "anchors": len(c["anchors"])}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    data = build()
    text = json.dumps(data, indent=1, sort_keys=True) + "\n"
    if args.check:
        same = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("data/dev_chosen.json matches the recorded runs" if same else "MISMATCH")
        sys.exit(0 if same else 1)
    OUT.write_text(text, encoding="utf-8")
    for name in PLAN:
        print(name, data[f"{name}_info"])


if __name__ == "__main__":
    main()
