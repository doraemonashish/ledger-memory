"""Sleep: between conversations, with no model call (EVAL.md section 15).

    1. graph  - a temporal graph of entities, slots, versions and conflict states, from the
                stored facts and a re-read of the user's raw turns (graph.build_graph), with
                belief maintenance closing slots whose support ended (graph._maintain)
    2. audit  - each current belief is checked against the raw turns; a contested one no
                longer answers alone (graph.audit)
    3. exam   - every slot version becomes a retrieval test
    4. study  - a per-user retriever adapter is trained on the study tests, with counterfactual
                near-misses from the graph as negatives (and inverse-cloze pairs)
    5. gate   - the new adapter is kept only if the held-out exam improves and almost nothing
                that passed before now fails

Steps 3 to 5 are secondary: the adapter did not measurably help (EVAL.md 15.1); the graph
and its read path carry the gains. Every sleep is recorded (report, graph, exam, and the
adapter if kept) per projection, so two systems that sleep differently never share state.
Answering reads the latest graph and the latest kept adapter.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from dataclasses import asdict, dataclass, field

import numpy as np

from . import graph as G
from .adapter import Adapter, AdapterConfig, train_adapter
from .exam import RoundIndex, as_dicts, ict_pairs, make_tests, run_exam, summarize
from .store import Store


@dataclass
class SleepSpec:
    proj: str = "sleep"
    adapter: bool = True             # False: graph and exam only
    negatives: str = "graph"         # graph: fact tests + graph counterfactuals + hard + ICT
                                     # hard:  fact tests + retrieval hard negatives + ICT
                                     # ict:   inverse-cloze pairs only (no fact tests)
    gate: bool = True                # False: keep every adapter (ablation)
    ict: int = 150                   # inverse-cloze pairs per sleep (0: none)
    hard_negatives: int = 3          # best-ranked wrong rounds per test
    max_tests: int = 400
    min_gain: float = 0.005          # held-out MRR must rise by at least this much
    max_regress: float = 0.01        # share of previously passing tests allowed to fail
    min_held_out: int = 10           # fewer held-out tests than this: the gate cannot judge,
                                     # so it rejects
    raw: bool = True                 # also re-read the user's turns (graph.raw_statements)
    audit: bool = True               # check each belief against the conversation (graph.audit)
    min_rounds: int = 50             # a shorter history fits the context almost whole:
                                     # no adapter is trained
    tau: float | None = None         # None: the embedding model's default (graph.TAUS)
    veto_tau: float | None = None
    adapter_cfg: dict = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict | None) -> SleepSpec:
        d = dict(d or {})
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in d.items() if k in known})


def _seed(ns: str, proj: str) -> int:
    return int(hashlib.sha256(f"{ns}|{proj}".encode()).hexdigest()[:8], 16)


def _fact_dicts(store: Store, ns: str) -> tuple[list[dict], dict[str, str]]:
    rows = []
    srcs: list[str] = []
    for r in store.facts(ns):
        src = json.loads(r["source_turn_ids"] or "[]")
        srcs += src
        rows.append({"fid": r["fid"], "text": r["text"], "kind": r["kind"],
                     "origin": r["origin"] or r["speaker"], "speaker": r["speaker"],
                     "mentioned_at": r["mentioned_at"], "source_turn_ids": src,
                     "superseded_by": r["superseded_by"]})
    turns = store.turns_by_id(ns, srcs)
    return rows, {t: row["content"] for t, row in turns.items()}


def _raw_rows(store: Store, ns: str) -> tuple[list[dict], dict[str, str]]:
    """The user's turns, re-read for one-value statements (graph.raw_statements)."""
    q = ("SELECT t.tid, t.content, COALESCE(t.ts, s.started_at) AS ts FROM turns t "
         "JOIN sessions s ON s.ns = t.ns AND s.sid = t.sid WHERE t.ns = ? AND t.role = 'user' "
         "ORDER BY ts, t.idx")
    turns = [{"tid": r["tid"], "text": r["content"], "date": r["ts"]}
             for r in store.db.execute(q, (ns,))]
    return G.raw_statements(turns), {t["tid"]: t["text"] for t in turns}


def build(store: Store, ns: str, embedder, spec: SleepSpec) -> dict:
    rows, turn_text = _fact_dicts(store, ns)
    if spec.raw:
        raw, raw_text = _raw_rows(store, ns)
        rows += raw
        turn_text = {**raw_text, **turn_text}
    cfg = G.GraphConfig.for_embedder(embedder.name, spec.tau, spec.veto_tau)
    graph = G.build_graph(rows, turn_text, lambda keys: embedder.embed(keys),
                          cfg, embedder_name=embedder.name)
    if spec.audit:
        G.audit(graph, _user_turns(store, ns))
    return graph


def _user_turns(store: Store, ns: str) -> list[dict]:
    q = ("SELECT t.tid, t.content, COALESCE(t.ts, s.started_at) AS ts FROM turns t "
         "JOIN sessions s ON s.ns = t.ns AND s.sid = t.sid WHERE t.ns = ? AND t.role = 'user'")
    return [{"tid": r["tid"], "text": r["content"], "date": r["ts"] or ""}
            for r in store.db.execute(q, (ns,))]


def proj_key(proj: str, embedder_name: str) -> str:
    """Sleep state is kept per projection and embedding model: an adapter only means
    something for the model it was trained on, and slot thresholds follow its scale."""
    return f"{proj}@{embedder_name}"


# Bumped whenever a change to the graph, the exam or the training changes what a sleep
# produces: a store that slept under an older version sleeps again, and systems that sleep
# get a new config hash (memeval.run), so their answers are not reused.
SLEEP_VERSION = 6


def needs_sleep(store: Store, ns: str, proj: str, embedder_name: str) -> bool:
    rows = store.sleeps(ns, proj_key(proj, embedder_name))
    if not rows or rows[-1]["sessions"] != store.session_count(ns):
        return True
    return json.loads(rows[-1]["report"]).get("version", 1) != SLEEP_VERSION


def sleep(store: Store, ns: str, embedder, spec: SleepSpec) -> dict:
    t0 = time.time()
    key = proj_key(spec.proj, embedder.name)
    seed = _seed(ns, spec.proj)
    graph = build(store, ns, embedder, spec)
    index = RoundIndex(store, ns, embedder.name)
    key_vecs = {}
    if graph["slots"]:
        sids = sorted(graph["slots"])
        kv = embedder.embed([graph["slots"][s]["key"] for s in sids])
        key_vecs = dict(zip(sids, kv))
    tests = make_tests(graph, key_vecs, spec.max_tests)
    tests = [t for t in tests if index.rounds_of(t.pos_turns)]
    qbase = embedder.embed([t.query for t in tests], kind="query") if tests else \
        np.zeros((0, 1), np.float32)

    old = load_state(store, ns, spec.proj, embedder.name).adapter
    q_before = old.apply(qbase) if old is not None and len(tests) else qbase
    before = run_exam(index, tests, q_before)
    report: dict = {"ns": ns, "proj": spec.proj, "embedder": embedder.name,
                    "version": SLEEP_VERSION,
                    "spec": asdict(spec), "taus": {"slot": graph["tau"], "veto": graph["veto_tau"]},
                    "graph": graph["stats"], "exam_before": summarize(before, tests),
                    "had_adapter": old is not None}
    committed, blob, after = False, None, None
    n_rounds = store.db.execute("SELECT COUNT(*) FROM rounds WHERE ns=?", (ns,)).fetchone()[0]
    report["rounds"] = n_rounds
    if spec.adapter and n_rounds < spec.min_rounds:
        report["train"] = {"skipped": f"{n_rounds} rounds, fewer than {spec.min_rounds}: "
                                      "too little to learn from"}
    elif spec.adapter and (tests or spec.ict):
        acfg = AdapterConfig(**spec.adapter_cfg)
        Q, P, N, groups, kinds = [], [], [], [], {"graph": 0, "hard": 0, "ict": 0}
        study = ([] if spec.negatives == "ict"
                 else [(i, t) for i, t in enumerate(tests) if not t.held_out])
        for i, t in study:
            pos = index.rounds_of(t.pos_turns)
            pv = index.vecs(pos)
            if not len(pv):
                continue
            neg_rounds = []
            if spec.negatives == "graph":
                neg_rounds = [r for r in index.rounds_of(t.neg_turns) if r not in pos][:6]
                kinds["graph"] += len(neg_rounds)
            hard = [r for r in index.ranking(t.query, qbase[i])[:20]
                    if r not in pos and r not in neg_rounds][:spec.hard_negatives]
            kinds["hard"] += len(hard)
            Q.append(qbase[i])
            P.append(_unit(pv.mean(0)))
            N.append(index.vecs(neg_rounds + hard))
            groups.append(frozenset(pos))
        pairs = ict_pairs(index, store, ns, spec.ict, seed)
        if pairs:
            qv = embedder.embed([p["query"] for p in pairs], kind="query")
            pv = embedder.embed([p["positive_text"] for p in pairs])
            for p, q, v in zip(pairs, qv, pv):
                hard = [r for r in index.ranking(p["query"], q)[:20]
                        if r != p["rid"]][:spec.hard_negatives]
                Q.append(q)
                P.append(v)
                N.append(index.vecs(hard))
                groups.append(frozenset([p["rid"]]))
                kinds["ict"] += 1
        if Q:
            new, stats = train_adapter(np.vstack(Q), np.vstack(P), N, acfg, seed=seed,
                                       groups=groups)
            new.meta.update({"embedder": embedder.name, "ns": ns, "proj": spec.proj})
            after = run_exam(index, tests, new.apply(qbase)) if tests else None
            report["train"] = {**stats, "negatives": kinds}
            if after is not None:
                report["exam_after"] = summarize(after, tests)
                ok, report["gate"], lost = gate_decision(before, after, tests, spec)
                report["regressions"] = len(lost)
                report["regressed_tests"] = lost[:20]
            else:
                ok = True
                report["gate"] = {"held_out_gain": None, "passed": None, "applied": False,
                                  "note": "no exam (no facts); adapter kept ungated"}
            committed = ok or not spec.gate
            blob = new.dumps() if committed else None
    report["committed"] = committed
    report["seconds"] = round(time.time() - t0, 2)
    blobs = {"graph": G.dumps(graph),
             "exam": json.dumps({"tests": as_dicts(tests), "before": before.ranks,
                                 "after": after.ranks if after is not None else None,
                                 "committed": committed}, default=str).encode()}
    if blob is not None:
        blobs["adapter"] = blob
    report["sleep_no"] = store.write_sleep(ns, key, report, committed, blobs,
                                           store.session_count(ns))
    return report


def gate_decision(before, after, tests, spec: SleepSpec) -> tuple[bool, dict, list[str]]:
    """Keep a sleep's adapter only if the held-out exam improves by at least min_gain and at
    most max_regress of the tests that passed before (at least one) stop passing. With fewer
    than min_held_out held-out tests there is no verdict, and the adapter is not kept.
    Returns (passed, the gate's record, the tests that stopped passing)."""
    sb, sa = summarize(before, tests), summarize(after, tests)
    prev_pass = before.passed()
    lost = sorted(prev_pass - after.passed())
    allowed = max(1, int(spec.max_regress * max(1, len(prev_pass))))
    gate = {"applied": spec.gate, "regressions_allowed": allowed}
    if sb["held_out"] < spec.min_held_out:
        gate.update(held_out_gain=None, passed=False,
                    note=f"{sb['held_out']} held-out tests, fewer than {spec.min_held_out}: "
                         "no verdict")
        return False, gate, lost
    gain = sa["mrr_held_out"] - sb["mrr_held_out"]
    ok = gain >= spec.min_gain and len(lost) <= allowed
    gate.update(held_out_gain=round(gain, 4), passed=ok)
    if len(lost) > allowed:
        gate["note"] = f"{len(lost)} tests that passed before would fail"
    elif gain < spec.min_gain:
        gate["note"] = f"held-out MRR gain {gain:+.4f} below {spec.min_gain}"
    return ok, gate, lost


def _unit(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v)) or 1.0
    return (v / n).astype(np.float32)


# ------------------------------------------------------------------- read time
@dataclass
class SleepState:
    graph: dict | None = None
    adapter: Adapter | None = None
    sleep_no: int = 0


_STATE: dict[tuple, SleepState] = {}
_STATE_LOCK = threading.Lock()


def load_state(store: Store, ns: str, proj: str, embedder_name: str) -> SleepState:
    """The latest graph and the latest kept adapter of a projection for one embedding model
    (cached per sleep). An adapter kept by older sleep code (SLEEP_VERSION) is not used."""
    pk = proj_key(proj, embedder_name)
    rows = store.sleeps(ns, pk)
    if not rows:
        return SleepState()
    key = (str(store.path), ns, pk, rows[-1]["sleep_no"])
    with _STATE_LOCK:
        if key in _STATE:
            return _STATE[key]
    g = store.sleep_blob(ns, pk, "graph", committed_only=False)
    a = None
    for row in reversed(rows):           # the latest adapter kept under this sleep code
        if row["committed"] and json.loads(row["report"]).get("version", 1) == SLEEP_VERSION:
            a = store.sleep_blob(ns, pk, "adapter", sleep_no=row["sleep_no"])
            break
    st = SleepState(G.loads(g) if g else None, Adapter.loads(a) if a else None,
                    rows[-1]["sleep_no"])
    with _STATE_LOCK:
        _STATE[key] = st
    return st


def format_report(r: dict) -> str:
    g = r.get("graph", {})
    lines = [f"sleep {r['ns']} #{r.get('sleep_no')} ({r['proj']}): {g.get('slots', 0)} slots "
             f"({g.get('update', 0)} updates, {g.get('correction', 0)} corrections, "
             f"{g.get('outside-claim', 0)} outside claims, {g.get('other-person', 0)} said of "
             f"someone else, {g.get('unresolved', 0)} unresolved), "
             f"{g.get('events', 0)} events, {g.get('vetoes', 0)} vetoed links"]
    eb = r.get("exam_before", {})
    lines.append(f"  exam: {eb.get('tests', 0)} tests, held-out MRR {eb.get('mrr_held_out')}, "
                 f"hit@10 {eb.get('hit10_held_out')}")
    if "train" in r:
        t = r["train"]
        if t.get("skipped"):
            lines.append(f"  study: skipped, {t['skipped']}")
        else:
            lines.append(f"  study: {t['examples']} pairs ({t['negatives']}), loss "
                         f"{t['loss_first']} -> {t['loss_last']}")
    if "exam_after" in r:
        ea, gt = r["exam_after"], r["gate"]
        gain = "" if gt["held_out_gain"] is None else f" ({gt['held_out_gain']:+.4f})"
        lines.append(f"  after: held-out MRR {ea['mrr_held_out']}{gain}, "
                     f"regressions {r['regressions']} -> "
                     f"{'kept' if r['committed'] else 'rejected'}"
                     f"{'' if gt['applied'] else ' (gate off)'}"
                     f"{'; ' + gt['note'] if gt.get('note') else ''}")
    elif r.get("gate"):
        lines.append(f"  {r['gate'].get('note', '')}")
    return "\n".join(lines)
