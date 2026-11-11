"""Loading benchmark data and building the reproducible dev/test subsets.

Three file formats, told apart by their content:
- LongMemEval's own (a JSON list, one history per question);
- "shared-histories": histories stored once, many questions pointing at each (BEAM,
  FactConsolidation; written by scripts/prepare_hard.py);
- "stress-tests": a LongMemEval history plus appended sessions per item: written ones and
  real ones copied from other histories (written by scripts/make_stress.py).
"""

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
    # Used by the shared-history and stress formats; empty for plain LongMemEval.
    ns: str = ""                # namespace inside the store ("" = the question id)
    store_key: str = ""         # store file name ("" = the question id)
    seed_store: str = ""        # an existing store to copy before the first ingest
    evidence: list[tuple[str, int]] = field(default_factory=list)  # (source session id, turn)
    meta: dict = field(default_factory=dict)   # scoring inputs and report groups

    @property
    def namespace(self) -> str:
        return self.ns or self.qid

    @property
    def store(self) -> str:
        return self.store_key or self.qid

    @property
    def is_abstention(self) -> bool:
        return self.qid.endswith("_abs") or bool(self.meta.get("abstention"))

    @property
    def stratum(self) -> str:
        if self.meta.get("stratum"):
            return str(self.meta["stratum"])
        return "abstention" if self.is_abstention else self.qtype

    def id_maps(self) -> tuple[dict[str, str], set[str]]:
        """short sid -> source session id, and the set of gold evidence turn ids."""
        sid2src, gold_turns = {}, set()
        want = set(self.evidence)
        for sid, s in session_ids(self.sessions):
            sid2src[sid] = s.source_id
            for i, t in enumerate(s.turns):
                if t.has_answer or (s.source_id, i) in want:
                    gold_turns.add(turn_id(sid, i))
        return sid2src, gold_turns


def file_sha256(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _check_sha(path: Path, expect_sha256: str | None) -> None:
    if expect_sha256:
        got = file_sha256(path)
        if got != expect_sha256:
            raise ValueError(f"{path.name}: sha256 {got[:12]}... does not match manifest "
                             f"{expect_sha256[:12]}...; re-download or update data/manifest.json")


def load_dataset(path: str | Path, expect_sha256: str | None = None) -> list[Question]:
    """Load any of the three formats (see the module docstring)."""
    path = Path(path)
    with path.open("r", encoding="utf-8") as f:
        head = f.read(64).lstrip()
    if head.startswith("["):
        return load_longmemeval(path, expect_sha256)
    _check_sha(path, expect_sha256)
    raw = json.loads(path.read_text(encoding="utf-8"))
    fmt = raw.get("format")
    if fmt == "shared-histories":
        return _load_shared(raw)
    if fmt == "stress-tests":
        return _load_stress(raw)
    raise ValueError(f"{path.name}: unknown dataset format {fmt!r}")


def _sessions(ids, dates, sessions) -> list[Session]:
    return [Session(source_id=str(sid), date=parse_date(date),
                    turns=[Turn(t["role"], t["content"], bool(t.get("has_answer", False)))
                           for t in turns])
            for sid, date, turns in zip(ids, dates, sessions)]


def _load_shared(raw: dict) -> list[Question]:
    """Histories are stored once; every question on a history shares its sessions, its
    store and its namespace, so the history is ingested once."""
    hist = {hid: _sessions(h["session_ids"], h["dates"], h["sessions"])
            for hid, h in raw["histories"].items()}
    out = []
    for item in raw["questions"]:
        hid = item["history_id"]
        out.append(Question(
            qid=str(item["question_id"]), qtype=item["question_type"],
            question=item["question"], answer=str(item["answer"]),
            question_date=parse_date(item["question_date"]), sessions=hist[hid],
            answer_session_ids=[str(x) for x in item.get("answer_session_ids", [])],
            ns=hid, store_key=hid,
            evidence=[(str(s), int(i)) for s, i in item.get("evidence", [])],
            meta=dict(item.get("meta") or {})))
    return out


def _load_stress(raw: dict) -> list[Question]:
    """Each item is a LongMemEval history with a few sessions appended. The item gets its
    own store, started as a copy of the base history's store when that exists, so only the
    appended sessions are ingested."""
    from ledger.config import repo_root

    copies = [s[k] for it in raw["items"] for s in it["appended"]
              for k in ("copy_of", "continues") if k in s]
    need = {it["base_qid"] for it in raw["items"]} | {c["question"] for c in copies}
    base = {q.qid: q for q in load_longmemeval(repo_root() / raw["base"]) if q.qid in need}
    missing = sorted(need - set(base))
    if missing:
        raise ValueError(f"stress file refers to unknown base questions: {missing[:5]}")
    real = {(q.qid, s.source_id): s for q in base.values() for s in q.sessions}
    out = []
    for it in raw["items"]:
        b = base[it["base_qid"]]
        extra = []
        for s in it["appended"]:
            if "copy_of" in s:       # a real session from another history, re-dated
                src = real[(s["copy_of"]["question"], s["copy_of"]["session"])]
                extra.append(Session(str(s["session_id"]), parse_date(s["date"]),
                                     [Turn(t.role, t.content) for t in src.turns]))
            else:
                (w,) = _sessions([s["session_id"]], [s["date"]], [s["turns"]])
                if "continues" in s:  # the written exchange, then a real conversation
                    src = real[(s["continues"]["question"], s["continues"]["session"])]
                    w = Session(w.source_id, w.date,
                                w.turns + [Turn(t.role, t.content) for t in src.turns])
                extra.append(w)
        gold = [s.source_id for s in extra if any(t.has_answer for t in s.turns)]
        # Evidence labels of the base question do not apply to the new question.
        plain = [Session(s.source_id, s.date, [Turn(t.role, t.content) for t in s.turns])
                 for s in b.sessions]
        out.append(Question(
            qid=str(it["question_id"]), qtype=it["family"], question=it["question"],
            answer=str(it["answer"]), question_date=parse_date(it["question_date"]),
            sessions=plain + extra, answer_session_ids=gold,
            ns=b.qid, store_key=str(it.get("store") or it["question_id"]), seed_store=b.qid,
            meta=dict(it.get("meta") or {})))
    return out


def load_longmemeval(path: str | Path, expect_sha256: str | None = None) -> list[Question]:
    path = Path(path)
    _check_sha(path, expect_sha256)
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
