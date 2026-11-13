"""Sleep, step 2: the memory examines itself, with no model call.

Every version of every slot in the graph becomes a test: its question form is the query and
the turns the fact was drawn from are the evidence. A test runs the retrieval the system
answers with (BM25 and dense over the raw conversation rounds, fused by reciprocal rank) and
records where the first round holding the evidence lands. Raw rounds are used, not
Ledger's fact-augmented round keys: those contain the fact's own wording, which would make
the exam trivial.

Tests are split by slot into study (80%) and held-out (20%) parts. The adapter trains on the
study part; the gate judges it on the held-out part and on regressions over all tests.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field

import numpy as np

from .retrieve import rrf
from .store import Store

HIT_AT = 10


@dataclass
class Test:
    tid: str
    query: str
    pos_turns: list[str]
    slot: str | None = None
    entity: str | None = None
    status: str = "current"          # current | past
    neg_turns: list[str] = field(default_factory=list)
    neg_axes: list[str] = field(default_factory=list)

    @property
    def held_out(self) -> bool:
        return int(hashlib.sha256(self.tid.encode()).hexdigest(), 16) % 5 == 0


def make_tests(graph: dict, key_vecs: dict[str, np.ndarray] | None = None,
               max_tests: int = 400, neg_sim: float = 0.8) -> list[Test]:
    """One test per slot: the slot's question, with the turns of every version the user
    holds as evidence. (One test per version would ask the same question with different
    answers, and teach the adapter to push each version's turns away from its own question.)
    The test is named after the slot's first version, so it keeps its name, and its side of
    the study/held-out split, from one sleep to the next. Counterfactual negatives from the
    graph:
      entity: the same attribute held by another person (a look-alike),
      source: a value for the same attribute claimed by pasted content or the assistant,
      modality: for a plan, the reported event; for a state, a plan about the same thing.
    key_vecs (slot id -> key vector) finds look-alike slots; without it, only source
    negatives are used. The sleep's audit (graph.audit) cleans the tests: a slot whose cited
    turns do not name its value has no test, and the turn that contests a slot's value is
    evidence for its question too."""
    slots = graph["slots"]
    sids = sorted(slots)
    tests: list[Test] = []
    vec_ids = [s for s in sids if key_vecs is not None and s in key_vecs]
    mat = np.vstack([key_vecs[s] for s in vec_ids]) if vec_ids else None
    for sid in sids:
        s = slots[sid]
        look = []
        if mat is not None and sid in key_vecs:
            sims = mat @ key_vecs[sid]
            for j in np.argsort(-sims)[:8]:
                o = slots[vec_ids[j]]
                if vec_ids[j] != sid and sims[j] >= neg_sim:
                    axis = "entity" if o["entity"] != s["entity"] else (
                        "modality" if o["family"] != s["family"] else None)
                    if axis:
                        look.append((axis, [t for v in o["versions"] for t in v["src"]]))
        outside = [t for v in s["versions"] if v["status"] in ("outside-claim", "other-person")
                   for t in v["src"]]
        live = [v for v in s["versions"]
                if v["status"] not in ("outside-claim", "other-person", "repeat")]
        audit = s.get("audit") or {}
        if not live or audit.get("verdict") == "unsupported":
            continue
        neg, axes = [], []
        for axis, turns in look:
            neg += turns
            axes += [axis] * len(turns)
        if outside:
            neg += outside
            axes += ["source"] * len(outside)
        pos = list(dict.fromkeys([t for v in live for t in v["src"]]
                                 + ([audit["turn"]] if audit.get("turn") else [])))
        keep = [(t, a) for t, a in zip(neg, axes) if t not in set(pos)]
        tests.append(Test(tid=live[0]["fid"], query=s["question"], pos_turns=pos, slot=sid,
                          entity=s["entity"], status="current",
                          neg_turns=[t for t, _ in keep], neg_axes=[a for _, a in keep]))
    tests.sort(key=lambda t: t.tid)
    return tests[:max_tests]


class RoundIndex:
    """The raw rounds of one namespace, for exam retrieval."""

    def __init__(self, store: Store, ns: str, model: str) -> None:
        self.store, self.ns, self.model = store, ns, model
        self.ids, self.mat = store.vectors(ns, "round_raw", model)
        self.pos = {rid: i for i, rid in enumerate(self.ids)}
        self.turn_round: dict[str, str] = {}
        self.text: dict[str, str] = {}
        for r in store.rounds(ns):
            self.text[r["rid"]] = r["text"]
            for t in json.loads(r["turn_ids"]):
                self.turn_round[t] = r["rid"]

    def rounds_of(self, turns: list[str]) -> list[str]:
        return list(dict.fromkeys(self.turn_round[t] for t in turns if t in self.turn_round))

    def vecs(self, rids: list[str]) -> np.ndarray:
        idx = [self.pos[r] for r in rids if r in self.pos]
        if not idx:
            return np.zeros((0, self.mat.shape[1] if self.mat.size else 1), dtype=np.float32)
        return self.mat[idx]

    def ranking(self, query: str, qvec: np.ndarray, k: int = 100) -> list[str]:
        dense = []
        if self.ids:
            sims = self.mat @ qvec
            dense = [self.ids[i] for i in np.argsort(-sims)[:k]]
        bm = [i for i, _ in self.store.fts(self.ns, "rounds_raw", query, k)]
        scores = rrf([bm, dense])
        return sorted(scores, key=lambda r: -scores[r])


@dataclass
class ExamResult:
    ranks: dict[str, int | None]

    def rr(self, tids) -> float:
        v = [1.0 / self.ranks[t] if self.ranks.get(t) else 0.0 for t in tids]
        return float(np.mean(v)) if v else 0.0

    def hits(self, tids) -> float:
        v = [1.0 if (self.ranks.get(t) or 10**9) <= HIT_AT else 0.0 for t in tids]
        return float(np.mean(v)) if v else 0.0

    def passed(self) -> set[str]:
        return {t for t, r in self.ranks.items() if r and r <= HIT_AT}


def run_exam(index: RoundIndex, tests: list[Test], qvecs: np.ndarray) -> ExamResult:
    """qvecs: the (already adapted) query vector of each test, in order."""
    ranks: dict[str, int | None] = {}
    for t, qv in zip(tests, qvecs):
        pos = set(index.rounds_of(t.pos_turns))
        order = index.ranking(t.query, qv)
        ranks[t.tid] = next((i + 1 for i, r in enumerate(order) if r in pos), None)
    return ExamResult(ranks)


def summarize(res: ExamResult, tests: list[Test]) -> dict:
    study = [t.tid for t in tests if not t.held_out]
    held = [t.tid for t in tests if t.held_out]
    def r4(f, part):
        return round(f(part), 4) if part else None      # no tests in this part: no score

    return {"tests": len(tests), "study": len(study), "held_out": len(held),
            "mrr_study": r4(res.rr, study), "mrr_held_out": r4(res.rr, held),
            "hit10_study": r4(res.hits, study), "hit10_held_out": r4(res.hits, held)}


# ------------------------------------------------------------------ inverse cloze
_SENT = re.compile(r"(?<=[.!?])\s+")


def ict_pairs(index: RoundIndex, store: Store, ns: str, n: int, seed: int) -> list[dict]:
    """Inverse-cloze pairs from the user's own turns: a sentence is the query and the rest
    of its round (the sentence removed) the positive text. Teaches the adapter the user's
    own phrasing, not only fact templates."""
    if n <= 0:
        return []
    rng = np.random.default_rng(seed)
    cands = []
    for r in store.rounds(ns):
        tids = json.loads(r["turn_ids"])
        rows = store.turns_by_id(ns, tids)
        for t in tids:
            row = rows.get(t)
            if row is None or row["role"] != "user":
                continue
            sents = [s.strip() for s in _SENT.split(" ".join(row["content"].split()))
                     if 6 <= len(s.split()) <= 40]
            if sents and len(" ".join(row["content"].split()).split()) >= 12:
                cands.append((r["rid"], max(sents, key=len)))
    if not cands:
        return []
    pick = rng.choice(len(cands), size=min(n, len(cands)), replace=False)
    out = []
    for i in sorted(pick.tolist()):
        rid, sent = cands[i]
        rest = index.text.get(rid, "").replace(sent, " ")
        if len(rest.split()) >= 8:
            out.append({"rid": rid, "query": sent, "positive_text": " ".join(rest.split())})
    return out


def as_dicts(tests: list[Test]) -> list[dict]:
    return [asdict(t) | {"held_out": t.held_out} for t in tests]
