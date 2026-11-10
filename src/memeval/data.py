"""Loading LongMemEval and building the reproducible dev/test subset."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from ledger.temporal import parse_date
from ledger.types import Session, Turn, session_ids, turn_id

TYPES = ["single-session-user", "single-session-assistant", "single-session-preference",
         "multi-session", "knowledge-update", "temporal-reasoning"]


@dataclass
class Question:
    qid: str
    qtype: str
    question: str
    answer: str
    question_date: str                      # ISO
    sessions: list[Session]                 # with has_answer labels (never shown to systems)
    answer_session_ids: list[str] = field(default_factory=list)

    @property
    def is_abstention(self) -> bool:
        return self.qid.endswith("_abs")

    @property
    def stratum(self) -> str:
        return "abstention" if self.is_abstention else self.qtype

    def id_maps(self) -> tuple[dict[str, str], set[str]]:
        """short sid -> source session id, and the set of gold evidence turn ids."""
        sid2src, gold_turns = {}, set()
        for sid, s in session_ids(self.sessions):
            sid2src[sid] = s.source_id
            for i, t in enumerate(s.turns):
                if t.has_answer:
                    gold_turns.add(turn_id(sid, i))
        return sid2src, gold_turns


def file_sha256(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_longmemeval(path: str | Path, expect_sha256: str | None = None) -> list[Question]:
    path = Path(path)
    if expect_sha256:
        got = file_sha256(path)
        if got != expect_sha256:
            raise ValueError(f"{path.name}: sha256 {got[:12]}... does not match manifest "
                             f"{expect_sha256[:12]}...; re-download or update data/manifest.json")
    raw = json.loads(path.read_text(encoding="utf-8"))
    out = []
    for item in raw:
        sessions = []
        for sid, date, turns in zip(item["haystack_session_ids"], item["haystack_dates"],
                                    item["haystack_sessions"]):
            sessions.append(Session(
                source_id=str(sid), date=parse_date(date),
                turns=[Turn(t["role"], t["content"], bool(t.get("has_answer", False)))
                       for t in turns]))
        out.append(Question(
            qid=str(item["question_id"]), qtype=item["question_type"],
            question=item["question"], answer=str(item["answer"]),
            question_date=parse_date(item["question_date"]), sessions=sessions,
            answer_session_ids=[str(x) for x in item.get("answer_session_ids", [])]))
    return out


def _largest_remainder(sizes: dict[str, int], total: int) -> dict[str, int]:
    n = sum(sizes.values())
    quotas = {k: total * v / n for k, v in sizes.items()}
    alloc = {k: int(q) for k, q in quotas.items()}
    left = total - sum(alloc.values())
    for k in sorted(quotas, key=lambda k: (-(quotas[k] - alloc[k]), k))[:left]:
        alloc[k] += 1
    return alloc


def make_subset(questions: list[Question], n_dev: int = 50, n_test: int = 150,
                seed: int = 2026, m_per_type: int = 5) -> dict:
    """Stratified, disjoint dev/test split. Abstention questions form their own stratum.
    Deterministic for a given dataset file and seed."""
    strata: dict[str, list[str]] = {}
    for q in sorted(questions, key=lambda q: q.qid):
        strata.setdefault(q.stratum, []).append(q.qid)
    sizes = {k: len(v) for k, v in strata.items()}
    dev_alloc = _largest_remainder(sizes, n_dev)
    test_alloc = _largest_remainder(sizes, n_test)
    rng = np.random.default_rng(seed)
    dev, test = [], []
    for k in sorted(strata):
        ids = list(strata[k])
        rng.shuffle(ids)
        dev += ids[:dev_alloc[k]]
        test += ids[dev_alloc[k]:dev_alloc[k] + test_alloc[k]]
    by_id = {q.qid: q for q in questions}
    m_slice = []
    for t in TYPES:
        m_slice += [i for i in test if by_id[i].stratum == t][:m_per_type]
    return {
        "seed": seed,
        "counts": {"dev": {k: dev_alloc[k] for k in sorted(dev_alloc)},
                   "test": {k: test_alloc[k] for k in sorted(test_alloc)}},
        "dev": sorted(dev), "test": sorted(test), "m_slice": sorted(m_slice),
    }


def make_fresh_subset(questions: list[Question], used: set[str], n_dev: int = 100,
                      n_test: int = 150, seed: int = 2027) -> dict:
    """Second split (dev2 / test2) drawn only from questions outside `used` (the first
    split's dev and test). Same allocation rule as make_subset; the rest of the pool is
    kept as spare. Deterministic for a given dataset file, used set and seed."""
    strata: dict[str, list[str]] = {}
    for q in sorted(questions, key=lambda q: q.qid):
        if q.qid not in used:
            strata.setdefault(q.stratum, []).append(q.qid)
    sizes = {k: len(v) for k, v in strata.items()}
    dev_alloc = _largest_remainder(sizes, n_dev)
    test_alloc = _largest_remainder(sizes, n_test)
    rng = np.random.default_rng(seed)
    dev, test, spare = [], [], []
    for k in sorted(strata):
        ids = list(strata[k])
        rng.shuffle(ids)
        dev += ids[:dev_alloc[k]]
        test += ids[dev_alloc[k]:dev_alloc[k] + test_alloc[k]]
        spare += ids[dev_alloc[k] + test_alloc[k]:]
    return {
        "seed": seed,
        "counts": {"dev2": {k: dev_alloc[k] for k in sorted(dev_alloc)},
                   "test2": {k: test_alloc[k] for k in sorted(test_alloc)}},
        "dev2": sorted(dev), "test2": sorted(test), "spare": sorted(spare),
    }


def cap_haystack(q: Question, fillers: int, seed: int = 2026) -> Question:
    """A smaller haystack for local runs: every evidence session plus `fillers` other
    sessions drawn at random (seeded per question), in the original date order. The
    question, answer and evidence are unchanged; only the distractors are fewer."""
    from dataclasses import replace

    gold = set(q.answer_session_ids)
    is_ev = [s.source_id in gold or any(t.has_answer for t in s.turns) for s in q.sessions]
    others = [i for i, e in enumerate(is_ev) if not e]
    rng = np.random.default_rng([seed, int(hashlib.sha256(q.qid.encode()).hexdigest()[:8], 16)])
    pick = set(rng.choice(others, size=min(fillers, len(others)), replace=False).tolist()
               if others and fillers > 0 else [])
    keep = [s for i, s in enumerate(q.sessions) if is_ev[i] or i in pick]
    return replace(q, sessions=keep)


def select(questions: list[Question], subset: dict | None, split: str,
           limit: int | None = None) -> list[Question]:
    if split == "all" or subset is None:
        chosen = sorted(questions, key=lambda q: q.qid)
    else:
        ids = set(subset[split])
        chosen = sorted((q for q in questions if q.qid in ids), key=lambda q: q.qid)
    if limit:
        # Keep strata balanced when limiting: round-robin across strata.
        by: dict[str, list[Question]] = {}
        for q in chosen:
            by.setdefault(q.stratum, []).append(q)
        rr, i = [], 0
        while len(rr) < min(limit, len(chosen)):
            for k in sorted(by):
                if i < len(by[k]) and len(rr) < limit:
                    rr.append(by[k][i])
            i += 1
        chosen = sorted(rr, key=lambda q: q.qid)
    return chosen
