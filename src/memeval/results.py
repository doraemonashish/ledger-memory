"""Read a run's answers and judgements, keeping only rows made with the run's current
system configurations (a resumed run can hold rows from older configs)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .run import read_jsonl


@dataclass
class Judged:
    qid: str
    system: str
    budget: int | None
    correct: bool
    answer: dict          # the Answer record (text, claims, usage, debug, ...)


def load_judged(run_dir: Path) -> dict[tuple[str, int | None], dict[str, Judged]]:
    """{(system, budget): {qid: Judged}} for answers that have a judgement."""
    run_dir = Path(run_dir)
    meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    hashes = meta.get("system_hashes", {})
    answers = {}
    for r in read_jsonl(run_dir / "answers.jsonl"):
        if hashes.get(r["system"]) in (None, r["config_hash"]):
            answers[(r["qid"], r["system"], r["budget"])] = r
    out: dict[tuple[str, int | None], dict[str, Judged]] = {}
    for j in read_jsonl(run_dir / "judge.jsonl"):
        a = answers.get((j["qid"], j["system"], j["budget"]))
        if a is None or a["config_hash"] != j["config_hash"]:
            continue
        out.setdefault((j["system"], j["budget"]), {})[j["qid"]] = Judged(
            j["qid"], j["system"], j["budget"], bool(j["correct"]), a["answer"])
    return out


def run_meta(run_dir: Path) -> dict:
    return json.loads((Path(run_dir) / "run.json").read_text(encoding="utf-8"))
