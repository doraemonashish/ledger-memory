"""Every memory system behind one interface.

All systems share: the same reader prompt (Chain-of-Note + JSON claims), the same
context format (dated sessions, turns tagged with ids), the same token budget, and
for retrieval systems, the same store (turns, rounds, embeddings) built once per
question. Only *which records fill the budget* differs.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, replace

from ledger.assemble import TurnRec, pack_recent_tokens, pack_units, render_excerpts
from ledger.llm import LLMClient
from ledger.memory import Ledger
from ledger.reader import read
from ledger.retrieve import bm25_lists, dense_lists, rrf
from ledger.store import Store
from ledger.temporal import fmt_day
from ledger.tokens import count_tokens
from ledger.types import Answer, Session, Usage, session_ids, turn_id

from .data import Question


@dataclass
class Ctx:
    q: Question
    sessions: list[tuple[str, Session]]   # labels stripped, short ids assigned
    llm: LLMClient
    store: Store | None
    ledger: Ledger | None
    context_only: bool = False            # build the context, skip the reader (no model call)

    @property
    def ns(self) -> str:
        """Namespace of this question's history inside the store."""
        return self.q.namespace

    @property
    def note(self) -> str:
        """Task instructions a benchmark gives with its questions (empty for LongMemEval)."""
        return str(self.q.meta.get("reader_note") or "")


def _all_turns(sessions: list[tuple[str, Session]]) -> list[TurnRec]:
    out = []
    for sid, s in sorted(sessions, key=lambda x: (x[1].date, int(x[0][1:]))):
        for i, t in enumerate(s.turns):
            out.append(TurnRec(turn_id(sid, i), sid, i, t.role, t.content, s.date))
    return out


def _answer_from_context(system, ctx: Ctx, context: str, context_ids: set[str], t0: float,
                         usage: Usage | None = None, excerpts: list | None = None,
                         debug: dict | None = None) -> Answer:
    usage = usage or Usage()
    if ctx.context_only:
        return Answer(text="", claims=[], abstain=False, context_ids=sorted(context_ids),
                      context_tokens=count_tokens(context), usage=usage,
                      latency_ms=(time.time() - t0) * 1000,
                      debug={"context_only": True, **(debug or {})})
    rr = read(ctx.llm, ctx.q.question, ctx.q.question_date, context, context_ids,
              programs=bool(system.params.get("programs", False)),
              extra_instructions=ctx.note,
              stub_input={"excerpts": excerpts or []})
    usage.add(rr.usage)
    if rr.calc:
        debug = {**(debug or {}), "calc": rr.calc}
    return Answer(text=rr.text, claims=rr.claims, abstain=rr.abstain,
                  context_ids=sorted(context_ids), context_tokens=count_tokens(context),
                  usage=usage, latency_ms=(time.time() - t0) * 1000, notes=rr.notes,
                  invalid_cites=rr.invalid_cites, debug=debug or {})


def _rounds_units(ctx: Ctx, rids: list[str]) -> list[list[TurnRec]]:
    st, ns = ctx.store, ctx.ns
    rounds = st.rounds_by_id(ns, rids)
    smap = st.session_map(ns)
    units = []
    for rid in rids:
        r = rounds.get(rid)
        if r is None:
            continue
        tids = json.loads(r["turn_ids"])
        rows = st.turns_by_id(ns, tids)
        units.append([TurnRec(t, rows[t]["sid"], rows[t]["idx"], rows[t]["role"],
                              rows[t]["content"], smap[rows[t]["sid"]]["started_at"])
                      for t in tids if t in rows])
    return units


class System:
    name: str = "base"
    needs_store = False
    needs_facts = False

    def __init__(self, name: str, **params) -> None:
        self.name = name
        self.params = params

    def answer(self, ctx: Ctx, budget: int | None) -> Answer:  # pragma: no cover
        raise NotImplementedError


class NoMemory(System):
    def answer(self, ctx, budget):
        t0 = time.time()
        return _answer_from_context(self, ctx, "## Conversation excerpts\n(none)", set(), t0)


class FullContext(System):
    """B1. budget=None -> the whole history, up to the reader's context window (param
    `window`, in tokens; the oldest turns are dropped first if the history is longer);
    otherwise the most recent turns that fit the budget."""
    def answer(self, ctx, budget):
        t0 = time.time()
        turns = _all_turns(ctx.sessions)
        window = self.params.get("window")
        if budget is None and window:
            p, caps = pack_recent_tokens(turns, window)
        elif budget is None:
            from ledger.assemble import Packed
            p = Packed()
            for t in turns:
                p.turns.setdefault(t.sid, []).append(t)
                p.session_dates[t.sid] = t.date
            caps = {}
        else:
            p, caps = pack_recent_tokens(turns, budget)
        ctxt = render_excerpts(p, caps)
        return _answer_from_context(self, ctx, ctxt, set(p.turn_ids()), t0,
                                    excerpts=[(t.tid, t.content) for t in turns])


class Recency(System):
    """B2. Most recent whole sessions that fit in the budget."""
    def answer(self, ctx, budget):
        t0 = time.time()
        by_sid: dict[str, list[TurnRec]] = {}
        for t in _all_turns(ctx.sessions):
            by_sid.setdefault(t.sid, []).append(t)
        units = list(reversed(list(by_sid.values())))
        p, caps = pack_units(units, budget or 10**9, default_turn_cap=10**6,
                             top_turn_cap=10**6)
        return _answer_from_context(self, ctx, render_excerpts(p, caps), set(p.turn_ids()), t0,
                                    excerpts=[(t.tid, t.content) for ts in p.turns.values()
                                              for t in ts])


class DenseRAG(System):
    """B3. e5 top-k rounds by cosine similarity to the question."""
    needs_store = True

    def answer(self, ctx, budget):
        t0 = time.time()
        k = self.params.get("k", 50)
        emb = ctx.ledger.embedder
        qv = emb.embed([ctx.q.question], kind="query")
        rids = dense_lists(ctx.store, ctx.ns, "round_raw", emb.name, qv, k)[0]
        p, caps = pack_units(_rounds_units(ctx, rids), budget or 10**9)
        return _answer_from_context(self, ctx, render_excerpts(p, caps), set(p.turn_ids()), t0,
                                    excerpts=[(t.tid, t.content) for ts in p.turns.values()
                                              for t in ts])


class HybridRAG(System):
    """B4. BM25 + dense over rounds, fused with reciprocal rank fusion. With a `sleep` spec
    the question's vector goes through the adapter that projection's sleep kept."""
    needs_store = True

    def answer(self, ctx, budget):
        t0 = time.time()
        k = self.params.get("k", 50)
        emb = ctx.ledger.embedder
        qv = emb.embed([ctx.q.question], kind="query")
        debug = {}
        spec = self.params.get("sleep")
        if spec:
            from ledger.sleep import load_state
            state = load_state(ctx.store, ctx.ns, spec["proj"], emb.name)
            if state.adapter is not None:
                qv = state.adapter.apply(qv)
            debug = {"sleep_no": state.sleep_no, "adapter": state.adapter is not None}
        scores = rrf(bm25_lists(ctx.store, ctx.ns, "rounds_raw", [ctx.q.question], k)
                     + dense_lists(ctx.store, ctx.ns, "round_raw", emb.name, qv, k))
        rids = sorted(scores, key=lambda r: -scores[r])
        units = _rounds_units(ctx, rids)
        debug["ranked_units"] = [[t.tid for t in u] for u in units[:50]]
        p, caps = pack_units(units, budget or 10**9)
        return _answer_from_context(self, ctx, render_excerpts(p, caps), set(p.turn_ids()), t0,
                                    excerpts=[(t.tid, t.content) for ts in p.turns.values()
                                              for t in ts], debug=debug)


class Summaries(System):
    """B5. One summary per session (Ledger's digests), newest kept when over budget.
    Summaries carry no turn ids, so this system cannot cite: a measured weakness."""
    needs_store = True
    needs_facts = True

    def answer(self, ctx, budget):
        t0 = time.time()
        rows = ctx.store.digests(ctx.ns)
        lines, tokens = [], 0
        for r in reversed(rows):
            line = f"- Session {r['sid']} · {fmt_day(r['ts'])}: {r['text']}"
            c = count_tokens(line)
            if budget and tokens + c > budget:
                break
            lines.append(line)
            tokens += c
        ctxt = "## Session summaries\n" + ("\n".join(reversed(lines)) or "(none)")
        return _answer_from_context(self, ctx, ctxt, set(), t0)


class Overwrite(System):
    """B6. Mem0-classic style: facts only, and an update deletes the old fact (here:
    superseded facts are hidden; SAME duplicates keep only the newest)."""
    needs_store = True
    needs_facts = True

    def answer(self, ctx, budget):
        t0 = time.time()
        st, ns = ctx.store, ctx.ns
        current = {r["fid"]: r for r in st.facts(ns, current_only=True)}
        dup_old = {r["old_fid"] for r in st.db.execute(
            "SELECT old_fid FROM fact_links WHERE ns=? AND label='SAME'", (ns,))}
        live = {f: r for f, r in current.items() if f not in dup_old}
        emb = ctx.ledger.embedder
        qv = emb.embed([ctx.q.question], kind="query")
        k = self.params.get("k", 60)
        scores = rrf(bm25_lists(st, ns, "facts", [ctx.q.question], k)
                     + dense_lists(st, ns, "fact", emb.name, qv, k))
        lines, tokens, src = ["## Memories"], 0, set()
        for f in sorted((f for f in scores if f in live), key=lambda f: -scores[f]):
            r = live[f]
            ids = json.loads(r["source_turn_ids"])
            line = f"- ({fmt_day(r['mentioned_at'])}) {r['text']} (src: {', '.join(ids)})"
            c = count_tokens(line)
            if budget and tokens + c > budget:
                break
            lines.append(line)
            tokens += c
            src.update(ids)
        return _answer_from_context(self, ctx, "\n".join(lines), src, t0)


class Oracle(System):
    """Upper reference: only the gold evidence sessions, in full. A stress-test item lists
    its own reference sessions instead: every session written for it, the answer and the
    distractors, so this system shows what the reader does when retrieval is perfect."""
    def answer(self, ctx, budget):
        t0 = time.time()
        gold = set(ctx.q.meta.get("oracle_sessions") or ctx.q.answer_session_ids)
        turns = [t for t in _all_turns(ctx.sessions)
                 if dict((sid, s.source_id) for sid, s in ctx.sessions)[t.sid] in gold]
        from ledger.assemble import Packed
        p = Packed()
        for t in turns:
            p.turns.setdefault(t.sid, []).append(t)
            p.session_dates[t.sid] = t.date
        return _answer_from_context(self, ctx, render_excerpts(p), set(p.turn_ids()), t0,
                                    excerpts=[(t.tid, t.content) for t in turns])


class LedgerSystem(System):
    """Ledger. A `sleep` spec ({proj: ..., ...}) makes the run put this projection to sleep
    before the history's first question, and answering then uses its state."""
    needs_store = True
    needs_facts = True

    def answer(self, ctx, budget):
        over = dict(self.params.get("overrides", {}))
        if self.params.get("sleep"):
            over.setdefault("sleep_proj", self.params["sleep"]["proj"])
        cfg = replace(ctx.ledger.cfg, **over)
        return ctx.ledger.answer(ctx.ns, ctx.q.question, ctx.q.question_date,
                                 budget=budget or cfg.budget, config=cfg,
                                 reader_note=ctx.note, context_only=ctx.context_only)


REGISTRY = {
    "no_memory": NoMemory, "full_context": FullContext, "recency": Recency,
    "dense_rag": DenseRAG, "hybrid_rag": HybridRAG, "summaries": Summaries,
    "overwrite": Overwrite, "oracle": Oracle, "ledger": LedgerSystem,
}


def make_system(spec: dict) -> System:
    spec = dict(spec)
    cls = REGISTRY[spec.pop("type")]
    name = spec.pop("name")
    return cls(name, **spec)


def strip_question_sessions(q: Question) -> list[tuple[str, Session]]:
    from ledger.types import strip_labels
    return session_ids(strip_labels(q.sessions))
