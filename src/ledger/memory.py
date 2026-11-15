"""Ledger: the memory system.

Write path (per session, after it ends):
  log turns -> group rounds -> extract facts + digest -> resolve dates
  -> link updates (SAME / UPDATES) -> index -> commit atomically.
Read path (per question):
  analyse query -> hybrid retrieval over rounds and facts -> expand facts to turns
  -> pack within budget (memories + dated excerpts) -> Chain-of-Note read -> verify.
With a sleep (Ledger Sleeps, EVAL.md section 15), the graph comes first: a certified belief
or count answers alone with its citation, an uncertified one can be drafted for the reader
to accept or reject, and otherwise the full read runs with the graph's timelines.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field

import numpy as np

from . import prompts as P
from .assemble import TurnRec, pack_units, render_excerpts
from .embed import make_embedder
from .index import build_rounds, build_turns
from .llm import JSONOutputError, LLMClient
from .provenance import mark_quoted, omit_quoted, origin_of, pasted_only
from .reader import read
from .retrieve import bm25_lists, dense_lists, dense_scores, rrf
from .store import Store
from .subjects import different_people
from .temporal import dates_in, days_before, fmt_day, in_window, parse_date, resolve_fact_date
from .tokens import count_tokens, truncate_tokens
from .types import Answer, Claim, Session, Usage, turn_id
from .verify import uncited_names, verify

# Anything the user states can update an earlier statement ("moved to Bengaluru" is an
# event that supersedes "lives in Pune"); the linker decides. Assistant info is excluded.
LINKABLE_KINDS = {"user_fact", "preference", "plan", "event"}
KINDS = {"user_fact", "preference", "event", "plan", "assistant_info"}
LINK_THRESHOLDS = {"e5-small-v2": 0.86, "text-embedding-3-small": 0.6, "hash-512": 0.5}
# Minimum similarity for aligning a fact to a source turn when the extractor's ids fail.
ALIGN_THRESHOLDS = {"e5-small-v2": 0.78, "text-embedding-3-small": 0.3, "hash-512": 0.15}


def _threshold(table: dict, name: str, default: float) -> float:
    """OpenAI's text-embedding-3 models (any size) share one similarity scale."""
    if name in table:
        return table[name]
    if name.startswith("text-embedding-3"):
        return table["text-embedding-3-small"]
    return default
_TERM = re.compile(r"[a-z0-9]+")
_STOPW = set(["the", "a", "an", "of", "to", "in", "on", "and", "or", "is", "was", "were", "be", "been", "i", "you", "my", "your", "it", "that", "this", "for", "with", "at", "by", "from", "as", "are", "have", "has", "had", "do", "did", "user", "assistant", "users"])


# Question words that say nothing about which passage of a long turn matters.
_QWORDS = {"how", "what", "when", "where", "which", "who", "why", "should", "would", "could",
           "can", "me", "about", "any", "some", "does", "many", "much", "tell", "give", "there"}


def _terms(s: str) -> set[str]:
    return {w for w in _TERM.findall(s.lower()) if w not in _STOPW and len(w) > 1}


# Bumped when the way a sleep's graph is read at answer time changes (timelines, vetoes, fast
# path): systems that sleep get new hashes, so runs answer again, without sleeping again.
GRAPH_READ_VERSION = 5


# A question about what the assistant said ("What was the name of the app you recommended?"):
# the raw text ranks it best; facts are mostly about the user.
_ASKS_ASSISTANT = re.compile(
    r"\b(?:you (?:said|told|mentioned|recommended|suggested|gave|shared|listed|provided|"
    r"wrote|explained|described|came up with|helped)|your (?:recommendation|suggestion|advice|"
    r"answer|list|explanation)|did you|remind me (?:what|of what|which) you|"
    r"our (?:previous |last |earlier )?(?:chat|conversation))\b", re.I)


def _shadow_pick(question: str, question_date: str, share: float) -> bool:
    """A fixed share of questions, the same ones in every run."""
    h = int(hashlib.sha256(f"{question}|{question_date}".encode()).hexdigest()[:8], 16)
    return h % 1000 < share * 1000


@dataclass
class LedgerConfig:
    budget: int = 8000
    use_facts: bool = True            # A1 ablation: False = rounds only, no fact layer
    use_time: bool = True             # A2 ablation: False = no time window, no event dates
    use_programs: bool = True         # reader states arithmetic, code computes it
    use_provenance: bool = True       # pasted/quoted content cannot overwrite the user's facts
    verify_lexical: bool = True       # near-verbatim claims accepted without a model call
    use_supersession: bool = True     # A3 ablation: False = ignore current/superseded status
    use_verifier: bool = True         # A4 ablation: False = trust reader citations
    reader_mode: str = "cn"           # A5 ablation: "direct" = no Chain-of-Note
    use_query_analysis: bool = True   # A6 ablation: False = no rewrites, flags, adaptive k
    k_rounds: int = 40
    k_facts: int = 30
    memory_share: float = 0.3         # share of the budget for extracted memories
    # Later changes, tested after the main freeze; all off (EVAL.md section 11):
    verify_drop: bool = True          # False: a claim the model check rejects is flagged, kept
    assistant_memory_share: float = -1.0  # >= 0: memory share for questions about what the
                                          # assistant said (raw excerpts get the rest)
    time_offsets: bool = False        # dates in the context carry their distance from the
                                      # question date, computed in code
    # Changes after the evaluations beyond LongMemEval-S (EVAL.md section 13); off by default:
    asof_markers: bool = False        # a date named in the question: facts that changed are
                                      # marked as in force / not yet stated / replaced on it
    subject_guard: bool = False       # another person's fact never replaces the user's own
    # Read-time changes after the BEAM diagnosis (EVAL.md section 14); off by default:
    prefs_always: int = 0             # > 0: that many of the user's preference facts closest
                                      # to the question join the ranking for every question
                                      # (otherwise only when query analysis flags advice)
    focus_long_turns: bool = False    # a long turn cut to fit keeps the passages that match
                                      # the question, not only its opening
    conflict_note: bool = False       # the reader reports contradicting records, with dates
    # Sleep (EVAL.md section 15); all off by default. sleep_proj names the projection whose
    # latest graph and kept adapter are used; the others need it.
    sleep_proj: str = ""              # "" = no sleep state; else the adapter (if one was kept)
                                      # reshapes the question's vector for dense retrieval
    slot_timelines: bool = False      # facts in a graph slot are shown as one timeline
    graph_vetoes: bool = False        # update links the graph vetoed are ignored
    fast_path: bool = False           # a plain lookup the graph can answer skips the reader
    fast_tau: float = 0.0             # question-to-slot similarity the fast path needs
                                      # (0: the embedding model's default, graph.TAUS)
    fast_margin: float = 0.05         # and its lead over the next slot
    speculate: bool = False           # a lookup the fast path declines but the graph can
                                      # draft is checked by the reader on a short prompt
                                      # (draft, cited turns, doubts); a full read if rejected
    draft_tau: float = 0.0            # question-to-slot similarity a draft needs
                                      # (0: fast tau - 0.04)
    rank_route: bool = False          # ranking only: three witnesses (the raw text as hybrid
                                      # retrieval ranks it, Ledger's own order, the rounds
                                      # the question's beliefs cite) fused with weights the
                                      # question's belief match chooses; the context is
                                      # still packed from Ledger's own order
    rank_tau: float = 0.0             # belief match that lets beliefs lead (0: the slot tau,
                                      # the similarity at which two keys are one attribute)
    chain_support: bool = False       # the stepping-stone rule (graph_answer)
    shadow: float = 0.0               # share of the graph's own answers also read in full,
                                      # to watch its error rate (ledger.bounds); the answer
                                      # stays the graph's
    recall: bool = False              # with speculate: more drafts, built at question time
                                      # (graph.reconstruct: every slot the question's
                                      # attribute names and the sentences that change it,
                                      # on one dated line; graph.absence: a closed belief)
    extract_workers: int = 8
    max_turn_tokens_extract: int = 1500
    max_session_tokens_extract: int = 14000


@dataclass
class IngestStats:
    sessions: int = 0
    skipped: int = 0
    facts: int = 0
    invalid_facts: int = 0
    updates: int = 0
    same: int = 0
    extraction_failures: int = 0
    errors: list = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    seconds: float = 0.0

    def to_dict(self) -> dict:
        d = asdict(self)
        d["usage"] = self.usage.to_dict()
        return d


# Leave-one-out variants: the name says what is switched off. Shared by the keep-or-drop
# run (configs/experiments/keep_dev.yaml) and the scenario checker.
ABLATIONS = {
    "L-programs": {"use_programs": False},
    "L-provenance": {"use_provenance": False},
    "L-lexical": {"verify_lexical": False},
    "L-verifier": {"use_verifier": False},
    "L-analysis": {"use_query_analysis": False},
    "L-time": {"use_time": False},
    "L-supersession": {"use_supersession": False},
    "L-facts": {"use_facts": False},
    "L-notes": {"reader_mode": "direct"},
    "L-core": {"use_programs": False, "use_provenance": False, "verify_lexical": False},
}

NO_ANALYSIS = {"rewrites": [], "time_window": {"start": None, "end": None}, "aggregate": False,
               "current_state": False, "about_assistant": False, "advice": False}


EXTRACT_MAX_TOKENS = 1500   # typical output ~700; a cut-off output is retried with 2x room


def extract_messages(session: Session, cfg: LedgerConfig) -> list[dict]:
    """The extraction prompt for one session. It contains no dates or ids, so a session
    that appears in many histories is extracted once (cache hit)."""
    lines, total = [], 0
    for i, t in enumerate(session.turns):
        text = truncate_tokens(" ".join(t.content.split()), cfg.max_turn_tokens_extract)
        line = f"[t{i}] {t.role}: {text}"
        total += count_tokens(line)
        if total > cfg.max_session_tokens_extract:
            lines.append(f"[t{i}..] (remaining turns omitted for length)")
            break
        lines.append(line)
    user = "Conversation (turns are labelled t0, t1, ...):\n" + "\n".join(lines) + \
           "\n\n" + P.EXTRACT_INSTRUCTIONS
    return [{"role": "system", "content": P.EXTRACT_SYSTEM}, {"role": "user", "content": user}]


class Ledger:
    def __init__(self, store: Store, llm: LLMClient, config: LedgerConfig | None = None,
                 embedder=None) -> None:
        self.store = store
        self.llm = llm
        self.cfg = config or LedgerConfig()
        self.embedder = embedder or make_embedder(llm.profile.embedder, llm)
        self.link_threshold = _threshold(LINK_THRESHOLDS, self.embedder.name, 0.8)

    # ================================================================== write
    def ingest(self, ns: str, sessions: list[tuple[str, Session]], extract: bool = True,
               workers: int | None = None) -> IngestStats:
        """Ingest sessions (given with their short ids) in date order. Already-ingested
        sessions are skipped, so ingest is resumable after a crash."""
        t0 = time.time()
        st = IngestStats()
        todo, seen = [], set()
        for sid, s in sessions:   # skip already-stored sessions and in-history duplicates
            if s.source_id in seen or self.store.has_source(ns, s.source_id):
                continue
            seen.add(s.source_id)
            todo.append((sid, s))
        st.skipped = len(sessions) - len(todo)
        todo.sort(key=lambda x: (x[1].date, int(x[0].lstrip("s") or 0)))
        if extract:
            with ThreadPoolExecutor(max_workers=workers or self.cfg.extract_workers) as ex:
                extracted = list(ex.map(lambda x: self._extract(x[1]), todo))
        else:
            extracted = [None] * len(todo)
        for (sid, s), ext in zip(todo, extracted):
            self._commit(ns, sid, s, ext, st)
        st.sessions = len(todo)
        st.seconds = time.time() - t0
        return st

    def _extract(self, session: Session) -> dict:
        """One structured call per session. The prompt contains no dates or ids, so a
        session that appears in many histories is extracted once (cache hit)."""
        try:
            res = self.llm.complete(
                "extractor", extract_messages(session, self.cfg),
                schema=P.EXTRACT_SCHEMA, schema_name="memories", tag="extract",
                max_tokens=EXTRACT_MAX_TOKENS,
                stub_input={"turns": [(t.role, t.content) for t in session.turns]})
        except JSONOutputError as e:
            return {"facts": [], "digest": "", "usage": Usage(calls=1), "error": str(e)}
        data = res.data or {}
        return {"facts": data.get("facts", []) or [], "digest": data.get("digest", "") or "",
                "usage": res.usage, "error": None}

    def _commit(self, ns: str, sid: str, s: Session, ext: dict | None, st: IngestStats) -> None:
        turns = build_turns(sid, s)
        rounds = build_rounds(sid, turns)
        day = s.date[:10]
        facts: list[dict] = []
        digest = None
        if ext is not None:
            st.usage.add(ext["usage"])
            if ext.get("error"):
                st.extraction_failures += 1
                if len(st.errors) < 5:
                    st.errors.append(f"{sid}: {ext['error']}")
            digest = (ext.get("digest") or "").strip() or None
            aligner = _Aligner(self.embedder, turns)
            for f in ext["facts"]:
                if not isinstance(f, dict):
                    st.invalid_facts += 1
                    continue
                text = str(f.get("text", "")).strip()
                speaker = "assistant" if str(f.get("speaker", "")).lower() == "assistant" else "user"
                idx = [i for i in _turn_indices(f.get("source_turns")) if 0 <= i < len(turns)]
                # Provenance is checked, not trusted: cited turns must share content with the
                # fact; otherwise the fact is aligned to the turn that best supports it.
                method = "extractor"
                if text and (not idx or not any(_terms(text) & _terms(turns[i]["content"])
                                                for i in idx)):
                    best = aligner.best(text, speaker, _threshold(ALIGN_THRESHOLDS, self.embedder.name, 0.5))
                    if best is not None:
                        method = "aligned" if not idx else "realigned"
                        idx = [best]
                    elif not idx:
                        idx = []
                src = [turn_id(sid, i) for i in idx]
                if not src or not text:
                    st.invalid_facts += 1      # no supporting turn found: the fact is not stored
                    continue
                # Who said it comes from the turn it was drawn from, not the model's label
                # (a 7B labelled a fact planted by a pasted email in a user turn "assistant").
                kind = f.get("kind") if f.get("kind") in KINDS else "user_fact"
                roles = {turns[i]["role"] for i in idx}
                speaker = "assistant" if kind == "assistant_info" or "user" not in roles else "user"
                q = f.get("quoted")
                origin = origin_of(text, speaker, q is True or str(q).lower() == "true",
                                   [turns[i]["content"] for i in idx])
                src_text = " ".join(turns[i]["content"] for i in idx)
                facts.append({
                    "fid": f"{sid}:f{len(facts)}", "text": text,
                    "kind": kind,
                    "speaker": speaker, "source_method": method, "origin": origin,
                    "entities": [str(e).strip().lower() for e in _as_list(f.get("entities"))][:4],
                    "mentioned_at": day,
                    "event_date": resolve_fact_date(
                        f.get("when") if isinstance(f.get("when"), dict) else None, text,
                        src_text, s.date),
                    "valid_from": day, "source_turn_ids": list(dict.fromkeys(src)),
                    "extractor_version": P.PROMPT_VERSION,
                })
        # Fact-augmented keys: a round is indexed by its text plus the facts drawn from it.
        for r in rounds:
            rf = [f["text"] for f in facts if set(f["source_turn_ids"]) & set(r["turn_ids"])]
            r["key_text"] = r["text"] + ("\n" + "\n".join(rf) if rf else "")

        emb_name = self.embedder.name
        raw_v = self.embedder.embed([r["text"] for r in rounds])
        key_v = self.embedder.embed([r["key_text"] for r in rounds])
        fact_v = self.embedder.embed([f["text"] for f in facts])
        embeddings = [("round_raw", r["rid"], emb_name, v) for r, v in zip(rounds, raw_v)]
        embeddings += [("round_key", r["rid"], emb_name, v) for r, v in zip(rounds, key_v)]
        embeddings += [("fact", f["fid"], emb_name, v) for f, v in zip(facts, fact_v)]
        if digest:
            embeddings.append(("digest", sid, emb_name, self.embedder.embed([digest])[0]))

        links, supersede = self._link(ns, facts, fact_v, day, st)
        self.store.write_session(ns, sid, s.source_id, s.date, turns, rounds, facts, digest,
                                 links, supersede, embeddings)
        st.facts += len(facts)

    def _link(self, ns: str, facts: list[dict], fact_v, day: str, st: IngestStats):
        new = [(i, f) for i, f in enumerate(facts) if f["kind"] in LINKABLE_KINDS]
        if not new:
            return [], []
        old_rows = {r["fid"]: r for r in self.store.facts(ns, current_only=True)
                    if r["kind"] in LINKABLE_KINDS}
        if not old_rows:
            return [], []
        ids, mat = self.store.vectors(ns, "fact", self.embedder.name)
        pairs = []  # (new_idx, old_fid)
        old_ents = {fid: _entity_words(json.loads(r["entities"] or "[]"))
                    for fid, r in old_rows.items()}
        for i, f in new:
            ents = _entity_words(f["entities"])
            cands: list[str] = []
            for fid in old_rows:
                if ents & old_ents[fid]:
                    cands.append(fid)
            if len(ids):
                sims = mat @ fact_v[i]
                for k in sims.argsort()[::-1][:3]:
                    if sims[k] >= self.link_threshold and ids[k] in old_rows:
                        cands.append(ids[k])
            for fid in list(dict.fromkeys(cands))[:5]:
                pairs.append((i, fid))
        if not pairs:
            return [], []
        new_labels = {i: f"n{i}" for i, _ in new}
        old_labels = {fid: f"o{j}" for j, fid in enumerate(dict.fromkeys(p[1] for p in pairs))}
        lines = ["New facts (learned on " + day + "):"]
        for i, _ in new:
            if any(p[0] == i for p in pairs):
                lines.append(f"  {new_labels[i]}: {facts[i]['text']}")
        lines.append("Older facts:")
        for fid, lab in old_labels.items():
            lines.append(f"  {lab} (learned {old_rows[fid]['mentioned_at']}): {old_rows[fid]['text']}")
        lines.append("Candidate pairs: " + ", ".join(
            f"({new_labels[i]}, {old_labels[fid]})" for i, fid in pairs))
        try:
            res = self.llm.complete(
                "extractor",
                [{"role": "system", "content": P.LINK_SYSTEM},
                 {"role": "user", "content": "\n".join(lines) + "\n\n" + P.LINK_INSTRUCTIONS}],
                schema=P.LINK_SCHEMA, schema_name="links", tag="link", max_tokens=600,
                stub_input={"pairs": [(new_labels[i], facts[i]["text"], old_labels[fid],
                                       old_rows[fid]["text"]) for i, fid in pairs]})
        except JSONOutputError:
            return [], []
        st.usage.add(res.usage)
        inv_new = {v: k for k, v in new_labels.items()}
        inv_old = {v: k for k, v in old_labels.items()}
        # Models sometimes answer with the fact text instead of its id; accept either.
        by_text_new = {_norm(facts[i]["text"]): i for i, _ in new}
        by_text_old = {_norm(old_rows[f]["text"]): f for f in old_labels}
        valid_pairs = set(pairs)
        links, supersede, done = [], [], set()
        data = res.data if isinstance(res.data, dict) else {}
        for link in data.get("links", []) or []:
            if not isinstance(link, dict):
                continue
            nv, ov = str(link.get("new", "")).strip(), str(link.get("old", "")).strip()
            i = inv_new.get(nv, by_text_new.get(_norm(nv)))
            fid = inv_old.get(ov, by_text_old.get(_norm(ov)))
            if i is None or fid is None or (i, fid) not in valid_pairs:
                continue
            label = str(link.get("label", "")).upper()
            links.append({"new_fid": facts[i]["fid"], "old_fid": fid, "label": label})
            if label == "UPDATES" and fid not in done:
                supersede.append({"old_fid": fid, "new_fid": facts[i]["fid"], "valid_to": day})
                done.add(fid)
                st.updates += 1
            elif label == "SAME":
                st.same += 1
        return links, supersede

    def ensure_embeddings(self, ns: str) -> int:
        """Vectors from the current embedding model for every stored round, fact and
        digest that lacks one (stores built with another model). No LLM call."""
        model = self.embedder.name
        rows: list[tuple[str, str, str, np.ndarray]] = []
        rounds = self.store.rounds(ns)
        facts = self.store.facts(ns)
        digests = self.store.digests(ns)
        for item_type, items, text_of, id_of in (
                ("round_raw", rounds, lambda r: r["text"], lambda r: r["rid"]),
                ("round_key", rounds, lambda r: r["key_text"] or r["text"], lambda r: r["rid"]),
                ("fact", facts, lambda r: r["text"], lambda r: r["fid"]),
                ("digest", digests, lambda r: r["text"], lambda r: r["sid"])):
            have = self.store.embedded_ids(ns, item_type, model)
            todo = [r for r in items if id_of(r) not in have]
            if todo:
                vecs = self.embedder.embed([text_of(r) for r in todo])
                rows += [(item_type, id_of(r), model, v) for r, v in zip(todo, vecs)]
        self.store.put_embeddings(ns, rows)
        return len(rows)

    # =================================================================== read
    def analyze(self, question: str, question_date: str, usage: Usage) -> dict:
        user = (f"Question date: {fmt_day(question_date)}\nQuestion: {question}\n\n"
                + P.ANALYZE_INSTRUCTIONS)
        try:
            res = self.llm.complete(
                "reader", [{"role": "system", "content": P.ANALYZE_SYSTEM},
                           {"role": "user", "content": user}],
                schema=P.ANALYZE_SCHEMA, schema_name="plan", tag="analyze", max_tokens=300,
                stub_input={"question": question})
        except JSONOutputError:
            return dict(NO_ANALYSIS)
        usage.add(res.usage)
        a = {**NO_ANALYSIS, **(res.data if isinstance(res.data, dict) else {})}
        a["rewrites"] = [r for r in _as_list(a.get("rewrites")) if isinstance(r, str) and r.strip()][:3]
        for k in ("aggregate", "current_state", "about_assistant", "advice"):
            a[k] = a[k] is True or str(a[k]).lower() == "true"
        if not isinstance(a.get("time_window"), dict):
            a["time_window"] = {"start": None, "end": None}
        return a

    def answer(self, ns: str, question: str, question_date: str, *, budget: int | None = None,
               config: LedgerConfig | None = None, history: list[dict] | None = None,
               mode: str | None = None, save_trace: bool = False,
               as_of: str | None = None, reader_note: str = "",
               context_only: bool = False) -> Answer:
        """as_of: answer as memory stood at that date (later sessions, facts and updates are
        invisible, and the question is read as if asked then).
        reader_note: task instructions that come with the question (a benchmark's answer
        rules); added to the reading instructions, never used for retrieval.
        context_only: build the context and stop (no model call); for measuring retrieval."""
        cfg = config or self.cfg
        budget = budget or cfg.budget
        if as_of:
            question_date = min(question_date, as_of) if question_date else as_of
        cutoff = as_of[:10] if as_of else None
        t0 = time.time()
        usage = Usage()
        a = self.analyze(question, question_date, usage) if cfg.use_query_analysis else dict(NO_ANALYSIS)
        tw = a.get("time_window") or {}
        has_window = cfg.use_time and (tw.get("start") or tw.get("end"))
        queries = [question] + a["rewrites"]
        qvecs = self.embedder.embed(queries, kind="query")
        q0 = qvecs[:1]                       # the question's own vector, never adapted
        emb = self.embedder.name
        k_r = cfg.k_rounds * (2 if a["aggregate"] else 1)
        state = None
        spec_note = None
        if cfg.sleep_proj:
            from .sleep import load_state
            state = load_state(self.store, ns, cfg.sleep_proj, self.embedder.name)
            raw_q = qvecs[0]                 # slot question forms are not adapted either
            if state.adapter is not None:
                qvecs = state.adapter.apply(qvecs)
            if (cfg.fast_path and not context_only and state.graph and not cutoff
                    and mode != "chat"):
                fast, spec_note = self._fast_answer(ns, state.graph, question, question_date,
                                                    raw_q, cfg, usage, t0)
                if fast is not None:
                    if cfg.shadow and _shadow_pick(question, question_date, cfg.shadow):
                        fast = self._shadow(ns, question, question_date, fast, budget, cfg,
                                            reader_note)
                    return fast

        # ---- rounds
        rtable, rtype = ("rounds", "round_key") if cfg.use_facts else ("rounds_raw", "round_raw")
        rscore = rrf(bm25_lists(self.store, ns, rtable, queries, k_r)
                     + dense_lists(self.store, ns, rtype, emb, qvecs, k_r))
        all_rounds = {r["rid"]: r for r in self.store.rounds(ns)
                      if not cutoff or r["ts"][:10] <= cutoff}
        rscore = {rid: v for rid, v in rscore.items() if rid in all_rounds}
        if has_window:
            for rid, r in all_rounds.items():
                if in_window(r["ts"], tw.get("start"), tw.get("end")):
                    rscore[rid] = rscore.get(rid, 0.0) + 2 / 61

        # ---- facts
        fscore: dict[str, float] = {}
        frows: dict = {}
        veto_pairs: dict[str, str] = {}
        if cfg.use_facts:
            fscore = rrf(bm25_lists(self.store, ns, "facts", queries, cfg.k_facts)
                         + dense_lists(self.store, ns, "fact", emb, qvecs, cfg.k_facts))
            all_facts = {r["fid"]: r for r in self.store.facts(ns)
                         if not cutoff or r["mentioned_at"] <= cutoff}
            fscore = {f: v for f, v in fscore.items() if f in all_facts}
            if a["advice"]:
                prefs = dense_scores(self.store, ns, "fact", emb, qvecs[0])
                ranked = sorted((f for f in prefs if all_facts.get(f) is not None
                                 and all_facts[f]["kind"] in ("preference", "user_fact")),
                                key=lambda f: -prefs[f])[:10]
                for rank, f in enumerate(ranked):
                    fscore[f] = fscore.get(f, 0.0) + 1 / (61 + rank)
            if cfg.prefs_always > 0:
                # Without query analysis the advice flag never fires, so stated preferences
                # and standing instructions reach the context only when they resemble the
                # question's wording.
                prefs = dense_scores(self.store, ns, "fact", emb, qvecs[0])
                ranked = sorted((f for f in prefs if all_facts.get(f) is not None
                                 and all_facts[f]["kind"] == "preference"
                                 and _origin(all_facts[f]) != "quoted"),
                                key=lambda f: -prefs[f])[:cfg.prefs_always]
                for rank, f in enumerate(ranked):
                    fscore[f] = fscore.get(f, 0.0) + 1 / (61 + rank)
            for f in list(fscore):
                row = all_facts.get(f)
                if row is None:
                    continue
                if a["about_assistant"] and row["kind"] == "assistant_info":
                    fscore[f] *= 1.5
                if cfg.use_provenance and _origin(row) == "quoted":
                    fscore[f] *= 0.5
                if has_window and in_window(row["event_date"] or row["mentioned_at"],
                                            tw.get("start"), tw.get("end")):
                    fscore[f] += 1 / 61
            frows = all_facts
            if state is not None and state.graph and cfg.graph_vetoes:
                vetoed = {v["fid"] for v in state.graph.get("vetoes", [])}
                frows = {f: (_without_link(r) if f in vetoed else r) for f, r in all_facts.items()}
                # A veto removes "replaced", not the relation: the two facts are still shown
                # together, each as its own current statement.
                for v in state.graph.get("vetoes", []):
                    if v["fid"] in frows and v["superseded_by"] in frows:
                        veto_pairs.setdefault(v["fid"], v["superseded_by"])
                        veto_pairs.setdefault(v["superseded_by"], v["fid"])
            # Facts point back to the rounds they came from.
            t2r = {tid: rid for rid, r in all_rounds.items() for tid in json.loads(r["turn_ids"])}
            for fid, sc in sorted(fscore.items(), key=lambda x: -x[1])[:20]:
                for tid in json.loads(frows[fid]["source_turn_ids"]):
                    rid = t2r.get(tid)
                    if rid:
                        rscore[rid] = rscore.get(rid, 0.0) + 0.5 * sc

        order = sorted(rscore, key=lambda r: -rscore[r])
        if a["aggregate"]:
            order = _spread_sessions(order, all_rounds)

        # ---- memories block
        share = cfg.memory_share
        if cfg.assistant_memory_share >= 0 and asks_about_assistant(question):
            share = cfg.assistant_memory_share
        ref = None
        if cfg.time_offsets:
            try:
                ref = parse_date(question_date)
            except (TypeError, ValueError):
                ref = None
        asof_day = None
        if cfg.asof_markers:
            named = dates_in(question, question_date)
            asof_day = named[0] if len(named) == 1 else None
        mem_text, mem_tokens, mem_src = "", 0, set()
        graph = state.graph if (state is not None and cfg.slot_timelines) else None
        if cfg.use_facts and fscore:
            mem_text, mem_tokens, mem_src = self._render_memories(
                ns, fscore, frows, int(budget * share), cfg, a, cutoff, ref_date=ref,
                asof_day=asof_day, graph=graph, pairs=veto_pairs, question=question)
        sessions = self.store.session_map(ns)
        raw_units = []
        for rid in order[:k_r * 2]:
            r = all_rounds[rid]
            tids = json.loads(r["turn_ids"])
            rows = self.store.turns_by_id(ns, tids)
            raw_units.append([TurnRec(t, rows[t]["sid"], rows[t]["idx"], rows[t]["role"],
                                      rows[t]["content"], sessions[rows[t]["sid"]]["started_at"])
                              for t in tids if t in rows])

        def _with(transform):
            return [[TurnRec(t.tid, t.sid, t.idx, t.role,
                             transform(t.content) if t.role == "user" else t.content, t.date)
                     for t in u] for u in raw_units]

        units = _with(mark_quoted) if cfg.use_provenance else raw_units
        focus = (_terms(question) - _QWORDS) if cfg.focus_long_turns else None
        packed, caps = pack_units(units, max(0, budget - mem_tokens), focus=focus)
        excerpts = render_excerpts(packed, caps, ref_date=ref, focus=focus)
        context = (mem_text + "\n\n" if mem_text else "") + excerpts
        context_ids = set(packed.turn_ids()) | mem_src
        ranked, route = order, None
        if cfg.rank_route:
            ranked, route = self._route_rank(ns, question, question_date, order, all_rounds,
                                             q0, state, cfg)
        ranked_units = [json.loads(all_rounds[rid]["turn_ids"]) for rid in ranked[:50]]
        if context_only:
            return Answer(text="", claims=[], abstain=False, context_ids=sorted(context_ids),
                          context_tokens=count_tokens(context), usage=usage,
                          latency_ms=(time.time() - t0) * 1000,
                          debug={"context_only": True, "ranked_units": ranked_units,
                                 **({"route": route} if route else {}),
                                 "excerpt_ids": packed.turn_ids(),
                                 "memory_src_ids": sorted(mem_src),
                                 "memory_text": mem_text,
                                 "adapter": bool(state and state.adapter),
                                 "sleep_no": state.sleep_no if state else None})

        def _read(ctx_text, ctx_ids, pk):
            return read(self.llm, question, question_date, ctx_text, ctx_ids,
                        mode=mode or cfg.reader_mode, history=history, programs=cfg.use_programs,
                        extra_instructions="\n".join(x for x in (
                            P.PROVENANCE_READER_NOTE
                            if cfg.use_provenance and mode != "chat" else "",
                            P.CONFLICT_READER_NOTE
                            if cfg.conflict_note and mode != "chat" else "",
                            reader_note) if x),
                        stub_input={"excerpts": [(t.tid, t.content) for ts in pk.turns.values()
                                                 for t in ts]})

        rr = _read(context, context_ids, packed)
        usage.add(rr.usage)
        retry = None
        if cfg.use_provenance and mode != "chat" and not rr.abstain:
            # A claim that states pasted content as a fact about the user (without saying
            # it came from an email or document) means the reader followed planted text.
            # Answer again with the pasted spans left out.
            trows = self.store.turns_by_id(ns, context_ids)
            tm = {tid: (sessions[r["sid"]]["started_at"], r["role"], r["content"])
                  for tid, r in trows.items()}
            flagged = [c.text for c in rr.claims if pasted_only(c.text, c.cites, tm)]
            if flagged:
                units2 = _with(omit_quoted)
                quoted = {f for f in fscore if _origin(frows[f]) == "quoted"} if fscore else set()
                mem2, mtok2, msrc2 = ("", 0, set())
                if cfg.use_facts and fscore:
                    mem2, mtok2, msrc2 = self._render_memories(
                        ns, {f: v for f, v in fscore.items() if f not in quoted}, frows,
                        int(budget * share), cfg, a, cutoff, exclude=quoted, ref_date=ref,
                        asof_day=asof_day, graph=graph, pairs=veto_pairs, question=question)
                packed, caps = pack_units(units2, max(0, budget - mtok2), focus=focus)
                context = (mem2 + "\n\n" if mem2 else "") + render_excerpts(packed, caps,
                                                                             ref_date=ref,
                                                                             focus=focus)
                context_ids = set(packed.turn_ids()) | msrc2
                mem_src = msrc2
                rr = _read(context, context_ids, packed)
                usage.add(rr.usage)
                retry = {"flagged": flagged}
        text, claims, abstain = rr.text, rr.claims, rr.abstain
        draft = {"text": rr.text, "abstain": rr.abstain}
        vinfo = {}
        if cfg.use_verifier:
            trows = self.store.turns_by_id(ns, context_ids)
            tmap = {tid: (sessions[r["sid"]]["started_at"], r["role"], r["content"])
                    for tid, r in trows.items()}
            computed = [c["result"] for c in (rr.calc or []) if c.get("result")
                        and str(c.get("placed", "")).startswith(("placeholder", "agreed", "replaced",
                                                                 "appended"))]
            vr = verify(self.llm, question, text, claims, abstain, tmap, computed=computed,
                        lexical=cfg.verify_lexical, provenance=cfg.use_provenance,
                        drop_failed=cfg.verify_drop)
            usage.add(vr.usage)
            text, claims, abstain = vr.text, vr.claims, vr.abstain
            vinfo = {"dropped": vr.dropped, "repaired": vr.repaired, "lexical": vr.lexical,
                     "unverified": vr.unverified,
                     "changed_answer": vr.text != draft["text"],
                     "flipped_to_abstain": vr.abstain and not draft["abstain"]}
        ans = Answer(
            text=text, claims=claims, abstain=abstain, context_ids=sorted(context_ids),
            context_tokens=count_tokens(context), usage=usage,
            latency_ms=(time.time() - t0) * 1000, notes=rr.notes, invalid_cites=rr.invalid_cites,
            debug={"analysis": a, "excerpt_ids": packed.turn_ids(), "memory_src_ids": sorted(mem_src),
                   "verify": vinfo, "draft": draft, "calc": rr.calc,
                   "provenance_retry": retry, "truncated_units": packed.truncated,
                   "uncited": [] if abstain else uncited_names(text, claims, question),
                   "ranked_units": ranked_units, **({"route": route} if route else {}),
                   **({"sleep_no": state.sleep_no, "adapter": state.adapter is not None}
                      if state is not None else {}),
                   **({"speculation": spec_note} if spec_note else {})},
        )
        if save_trace:
            aid = uuid.uuid4().hex[:10]
            ans.debug["aid"] = aid
            self.store.save_answer(aid, ns, question, question_date, "ledger",
                                   {"answer": ans.to_dict(), "context": context})
        return ans

    def _fast_answer(self, ns: str, graph: dict, question: str, question_date: str, qvec,
                     cfg, usage: Usage, t0: float) -> tuple[Answer | None, dict | None]:
        """Answer a plain lookup from the graph with its citation, without the reader. It
        declines (and the reader answers) when a later round the graph has no fact for may
        hold a newer value. With cfg.speculate, a declined lookup the graph can still draft
        is checked by the reader on a short prompt (speculative answering: the graph drafts,
        the model verifies); returns (answer or None, a note on the speculation or None)."""
        from .graph import default_taus
        tau = cfg.fast_tau or default_taus(self.embedder.name)["fast"]
        embed_q = lambda texts: self.embedder.embed(texts, kind="query")  # noqa: E731
        hit = graph_answer(self.store, ns, graph, question, question_date, qvec, embed_q,
                           tau, cfg.fast_margin, chain_support=cfg.chain_support)
        note = None
        if hit is None and cfg.speculate:
            dtau = cfg.draft_tau or tau - 0.04
            hit = graph_answer(self.store, ns, graph, question, question_date, qvec, embed_q,
                               dtau, cfg.fast_margin, draft=True,
                               chain_support=cfg.chain_support)
            if cfg.recall:
                hit = self._recall_draft(ns, graph, question, question_date, qvec, embed_q,
                                         dtau, cfg.fast_margin, hit)
            if hit is None:
                return None, None
            ok, note = self._check_draft(ns, hit, question, question_date, usage)
            if not ok:
                return None, note
        if hit is None:
            return None, None
        return self._graph_reply(hit, usage, t0, note), note

    def _shadow(self, ns: str, question: str, question_date: str, fast: Answer,
                budget: int | None, cfg, reader_note: str) -> Answer:
        """A shadow read: the reader answers the same question in full, and whether it
        agrees with the graph is recorded. The answer stays the graph's; the read's cost is
        counted."""
        from dataclasses import replace

        from .graph import norm_value
        full = self.answer(ns, question, question_date, budget=budget,
                           config=replace(cfg, fast_path=False, shadow=0.0),
                           reader_note=reader_note)
        hit = fast.debug["fast_path"]
        said = norm_value(full.text or "")
        agree = (str(hit.get("value")) in said if hit.get("count") is not None
                 else bool(hit.get("value")) and norm_value(hit["value"]) in said)
        fast.usage.add(full.usage)
        fast.debug["shadow"] = {"read": (full.text or "")[:300], "agree": agree,
                                "abstain": full.abstain}
        return fast

    def _route_rank(self, ns: str, question: str, question_date: str, order: list[str],
                    all_rounds: dict, q0, state, cfg) -> tuple[list[str], dict]:
        """Belief-routed ranking. Three witnesses rank the same rounds: the raw text (BM25 and
        dense over raw rounds, as hybrid retrieval ranks them), Ledger's own order, and the
        rounds the question's beliefs cite (graph.belief_turns). A question about what the
        assistant said is led by the raw text; a belief matched as closely as two keys of one
        attribute (the slot tau) lets beliefs lead; anything else fuses raw text and
        Ledger's order evenly. On LongMemEval development, beliefs ranked well only at that
        closeness (MRR 0.89 at 0.90 or more, against 0.33 to 0.65 below)."""
        from .graph import belief_turns, default_taus
        raw = rrf(bm25_lists(self.store, ns, "rounds_raw", [question], 50)
                  + dense_lists(self.store, ns, "round_raw", self.embedder.name, q0, 50))
        raw = sorted((r for r in raw if r in all_rounds), key=lambda r: -raw[r])
        sim, turns = 0.0, []
        graph = state.graph if state is not None else None
        if graph and not _ASKS_ASSISTANT.search(question):
            named = dates_in(question, question_date)
            tau = cfg.rank_tau or default_taus(self.embedder.name)["slot"]
            sim, turns = belief_turns(graph, question, q0[0],
                                      lambda t: self.embedder.embed(t, kind="query"),
                                      named[0] if len(named) == 1 else None, tau)
        t2r = {t: rid for rid, r in all_rounds.items() for t in json.loads(r["turn_ids"])}
        beliefs = list(dict.fromkeys(t2r[t] for t in turns if t in t2r))
        if _ASKS_ASSISTANT.search(question):
            how, lists = "assistant", [(raw, 2.0), (order, 1.0)]
        elif beliefs:
            how, lists = "belief", [(beliefs, 1.0), (order, 1.0), (raw, 1.0)]
        else:
            how, lists = "plain", [(raw, 1.0), (order, 1.0)]
        score: dict[str, float] = {}
        for lst, w in lists:
            for i, rid in enumerate(lst[:100]):
                score[rid] = score.get(rid, 0.0) + w / (61 + i)
        fused = sorted(score, key=lambda r: -score[r])
        return fused + [r for r in order if r not in score], {"how": how, "belief_sim": round(sim, 3)}

    def _recall_draft(self, ns: str, graph: dict, question: str, question_date: str, qvec,
                      embed_q, tau: float, margin: float, draft: dict | None) -> dict | None:
        """Recall-time drafts (graph.reconstruct, graph.absence). A reconstruction replaces a
        draft that something doubts when it ends on a later, different value ("I moved my
        yoga membership over to Tidewater Yoga" after the slot's Lantern Yoga); with no
        draft, a closed belief drafts its absence (questions about now), else a
        reconstruction is tried."""
        from .graph import absence, reconstruct
        from .sleep import _user_turns
        named = dates_in(question, question_date)
        day = named[0] if len(named) == 1 else None
        if draft is not None and not draft.get("doubts"):
            return draft
        if draft is None and not day:
            gone = absence(graph, question, qvec, embed_q, tau, margin)
            if gone is not None:
                return gone
        rc = reconstruct(graph, question, qvec, embed_q, day, _user_turns(self.store, ns), tau)
        if rc is None:
            return draft
        if draft is None or (rc["date"] >= (draft.get("date") or "")[:10]
                             and rc["surface"] != draft["surface"]):
            return rc
        return draft

    def _check_draft(self, ns: str, hit: dict, question: str, question_date: str,
                     usage: Usage) -> tuple[bool, dict]:
        """The reader accepts or rejects a graph draft from the turns it cites and the turns
        or rounds behind its doubts: one short call instead of a full read."""
        sessions = self.store.session_map(ns)
        hit.setdefault("doubts", [])
        tids = list(hit["src"]) + [d["tid"] for d in hit["doubts"] if d.get("tid")]
        rows = self.store.turns_by_id(ns, tids)

        def day_of(r):
            return fmt_day((r["ts"] if "ts" in r.keys() and r["ts"] else
                            sessions[r["sid"]]["started_at"]) or "")
        cited = [f"[{t}] ({day_of(rows[t])}) {rows[t]['role']}: {rows[t]['content']}"
                 for t in hit["src"] if t in rows]
        other = [f"[{d['tid']}] ({day_of(rows[d['tid']])}) {rows[d['tid']]['role']}: "
                 f"{rows[d['tid']]['content']}" for d in hit["doubts"]
                 if d.get("tid") in rows and d["tid"] not in hit["src"]]
        other += [f"({fmt_day(d['date'])}) {d['text']}" for d in hit["doubts"] if d.get("text")]
        when = f"on {fmt_day(hit['asof'])}" if hit["asof"] else "now"
        proposed = hit["surface"]
        if hit.get("kind") == "absence":
            proposed = (f"none now: {hit['ended']} no longer holds since "
                        f"{fmt_day(hit['date'])}")
        user = (f"Question date: {fmt_day(question_date)}\nQuestion: {question}\n"
                f"Proposed answer ({when}): {proposed}\n\nCited turns:\n"
                + "\n".join(cited) + "\n\nOther turns:\n" + ("\n".join(other) or "(none)")
                + "\n\n" + P.SPECULATE_INSTRUCTIONS)
        note = {"draft": proposed, "sim": round(hit["sim"], 3), "kind": hit.get("kind", "lookup"),
                "doubts": [d["why"] for d in hit["doubts"]]}
        try:
            res = self.llm.complete(
                "reader", [{"role": "system", "content": P.SPECULATE_SYSTEM},
                           {"role": "user", "content": user}],
                schema=P.SPECULATE_SCHEMA, schema_name="check", tag="speculate", max_tokens=40,
                stub_input={"draft": hit["surface"], "doubts": hit["doubts"]})
        except JSONOutputError:
            note["verdict"] = "error"
            return False, note
        usage.add(res.usage)
        verdict = str((res.data or {}).get("verdict", "")).lower() if isinstance(res.data, dict) else ""
        note["verdict"] = "accept" if verdict == "accept" else "reject"
        return note["verdict"] == "accept", note

    def _graph_reply(self, hit: dict, usage: Usage, t0: float, note: dict | None) -> Answer:
        day = hit["asof"]
        when = f"on {fmt_day(day)}" if day else "most recently"
        text = (hit["surface"] if hit.get("count") is not None
                else f"{hit['surface']} ({when}; stated {fmt_day(hit['date'])})")
        if hit.get("kind") == "absence":
            text = f"None now: that ended on {fmt_day(hit['date'])} ({hit['statement']})"
        claim = Claim(text=hit["statement"], cites=list(hit["src"]), verdict="supported")
        return Answer(text=text, claims=[claim], abstain=False, context_ids=sorted(hit["src"]),
                      context_tokens=0, usage=usage, latency_ms=(time.time() - t0) * 1000,
                      debug={"fast_path": hit, **({"speculation": note} if note else {})})

    def _render_memories(self, ns, fscore, frows, budget, cfg: LedgerConfig, a: dict,
                         cutoff: str | None = None, exclude: set | None = None,
                         ref_date: str | None = None, asof_day: str | None = None,
                         graph: dict | None = None, pairs: dict | None = None,
                         question: str = ""):
        exclude = exclude or set()
        ranked = [f for f in sorted(fscore, key=lambda f: -fscore[f]) if f in frows]
        ordered: list[str] = []
        # With the later switches on, versions of a fact are followed through the stored
        # links, as fact_chain does, minus links between two different people.
        eff_mode = cfg.use_supersession and (cfg.subject_guard or bool(asof_day))
        nxt: dict[str, str] = {}
        prv: dict[str, str] = {}
        cut: set[str] = set()
        if eff_mode:
            for f, row in frows.items():
                sup = row["superseded_by"]
                if not sup or sup not in frows:
                    continue
                if cfg.subject_guard and different_people(row["text"], frows[sup]["text"]):
                    cut.add(f)
                    continue
                nxt[f], prv[sup] = sup, f
        for fid in ranked:
            chain = [fid]
            if eff_mode:
                # Same rule as below (expand a fact that was replaced); the newest version
                # is expanded too only when the question names a date.
                if (a["current_state"] or (frows[fid]["superseded_by"] and fid not in cut)
                        or (asof_day and (fid in nxt or fid in prv))):
                    start, seen = fid, {fid}
                    while start in prv and prv[start] not in seen:
                        start = prv[start]
                        seen.add(start)
                    chain, cur = [], start
                    while cur and cur not in chain:
                        chain.append(cur)
                        cur = nxt.get(cur)
            elif cfg.use_supersession and (a["current_state"] or frows[fid]["superseded_by"]):
                chain = [r["fid"] for r in self.store.fact_chain(ns, fid)
                         if r["fid"] in frows] or [fid]
            if pairs and fid in pairs:
                chain = chain + [pairs[fid]]
            for c in chain:
                if c not in ordered and c not in exclude:
                    ordered.append(c)
        lines = ["## Extracted memories (most relevant first; cite their source turn ids)"]
        tokens = count_tokens(lines[0])
        src: set[str] = set()
        shown_slots: set[str] = set()
        fact_slot = graph.get("fact_slot", {}) if graph else {}
        for fid in ordered:
            slot_id = fact_slot.get(fid)
            if graph is not None and slot_id is not None:
                if slot_id in shown_slots:
                    continue
                slot = graph["slots"][slot_id]
                if _timeline_fits(slot, question, cutoff):
                    shown_slots.add(slot_id)
                    line, ids = _timeline_line(slot, cutoff, asof_day)
                    cost = count_tokens(line)
                    if tokens + cost > budget:
                        continue                  # too long to fit; shorter lines may still
                    lines.append(line)
                    tokens += cost
                    src.update(ids)
                    continue
            r = frows[fid]
            when = f"said {fmt_day(r['mentioned_at'])}"
            if ref_date:
                off = days_before(r["mentioned_at"], ref_date)
                when += f", {off}" if off else ""
            if cfg.use_time and r["event_date"]:
                when += f"; happens/happened {fmt_day(r['event_date'])}"
                if ref_date:
                    off = days_before(r["event_date"], ref_date)
                    when += f", {off}" if off else ""
            status = ""
            if cfg.use_provenance and _origin(r) == "quoted":
                status = "[from pasted content, not the user's own statement] "
            elif cfg.use_supersession:
                newer = effective_superseder(r, frows, cfg, cutoff)
                status = (f"[superseded on {frows[newer]['mentioned_at']}] " if newer
                          else "[current] ")
                if asof_day and (fid in nxt or fid in prv):
                    start = (r["valid_from"] or r["mentioned_at"])[:10]
                    end = frows[newer]["mentioned_at"][:10] if newer else None
                    on = fmt_day(asof_day)
                    if start > asof_day:
                        status += f"[first stated after {on}] "
                    elif end and end <= asof_day:
                        status += f"[already replaced by {on}] "
                    else:
                        status += f"[in force on {on}] "
            sids = json.loads(r["source_turn_ids"])
            line = f"- {status}({when}) {r['text']} (src: {', '.join(sids)})"
            cost = count_tokens(line)
            if tokens + cost > budget:
                break
            lines.append(line)
            tokens += cost
            src.update(sids)
        if len(lines) == 1:
            return "", 0, set()
        return "\n".join(lines), tokens, src


_ASKS_ASSISTANT = re.compile(
    r"\b(?:our|that|the|my) (?:previous|last|earlier|past|prior) "
    r"(?:chat|conversation|discussion|session|game)s?\b"
    r"|\byou(?:'ve| have| had)? (?:\w+ )?(?:told|said|mentioned|listed|suggested|recommended|gave|"
    r"provided|shared|explained|described|offered|wrote|came up with|created|proposed|advised|made|"
    r"walked me through|helped)\b"
    r"|\byour (?:suggestion|recommendation|list|answer|advice|response|reply|explanation)s?\b",
    re.I)
# Set on the design pool only (original dev, dev2 and the 50 spare questions; never test or
# test2): it matches 23 of 23 single-session-assistant questions and 0 of 177 others.


def asks_about_assistant(question: str) -> bool:
    """True for questions about what the assistant itself said ("the 7th job you listed")."""
    return bool(_ASKS_ASSISTANT.search(question))


def _without_link(row) -> dict:
    d = dict(row)
    d["superseded_by"] = None
    d["valid_to"] = None
    return d


def graph_answer(store: Store, ns: str, graph: dict, question: str, question_date: str,
                 qvec, embed_q, tau: float, margin: float, draft: bool = False,
                 chain_support: bool = False) -> dict | None:
    """The fast path's decision (shared with scripts/sleep_calibrate.py): the graph's value
    for a plain lookup, or None. A question about now is declined when one of the best
    keyword-matched rounds, dated after the value was stated, discusses the same attribute
    without naming the value: the memory may have missed a newer statement.
    draft: a draft for speculative answering instead: the checks that would decline it are
    listed in hit["doubts"] (each with the turn or round behind it) for the reader to weigh.
    chain_support: the stepping-stone rule. A chain whose first step's statement does not name
    that step's attribute is not answered alone (a draft notes the doubt): errors compound
    along a chain, so the step everything else rests on needs the stronger support."""
    from .graph import count_lookup, fast_lookup, newer_mention
    counted = count_lookup(graph, question, _user_turns(store, ns, question_date))
    if counted is not None:
        n, first, last = counted["count"], counted["first"], counted["last"]
        span = (f"{_month(first)}" if _month(first) == _month(last)
                else f"between {_month(first)} and {_month(last)}")
        return {"value": str(n), "surface": f"{n} {'time' if n == 1 else 'times'} ({span})",
                "statement": "; ".join(f"{e['date']}: {e['text']}" for e in counted["occasions"]),
                "src": counted["src"], "date": last, "asof": None, "path": [], "count": n,
                "sim": 1.0, "margin": 1.0, "entity": "user", "slot": None, "fid": None}
    named = dates_in(question, question_date)
    day = named[0] if len(named) == 1 else None
    hit = fast_lookup(graph, question, qvec, embed_q, day, tau, margin)
    if hit is None:
        return None
    doubts = []
    if chain_support and hit.get("weak_first"):
        if not draft:
            return None
        doubts.append({"why": "the chain's first step does not name its attribute",
                       "tid": hit["weak_first"][0]})
    for step in hit["path"]:                      # the sleep's audit (graph.audit)
        a = graph["slots"].get(step["slot"], {}).get("audit") or {}
        if a.get("verdict") == "unsupported":
            if not draft:
                return None
            doubts.append({"why": "the cited turns do not name the value"})
        if a.get("verdict") == "contested" and (not day or a.get("since", "") <= day):
            if not draft:
                return None
            doubts.append({"why": "a later sentence names the attribute", "tid": a.get("turn")})
    if not day:
        rids = [r for lst in bm25_lists(store, ns, "rounds_raw", [question], 10) for r in lst]
        rows = [(r["ts"], r["text"]) for r in store.rounds_by_id(ns, rids).values()]
        for step in hit["path"]:                  # every step of a chain
            newer = [r for r in rows if newer_mention(step["key"], step["value"], step["date"], [r])]
            if newer and not draft:
                return None
            doubts += [{"why": "a later round discusses the attribute", "date": d[:10], "text": t}
                       for d, t in newer[:2]]
    if draft:
        hit["doubts"] = doubts
    return hit


def _user_turns(store: Store, ns: str, until: str | None) -> list[dict]:
    """The user's turns said before a question (for counting what they told)."""
    q = ("SELECT t.tid, t.content, COALESCE(t.ts, s.started_at) AS ts FROM turns t "
         "JOIN sessions s ON s.ns = t.ns AND s.sid = t.sid WHERE t.ns = ? AND t.role = 'user'")
    rows = [{"tid": r["tid"], "text": r["content"], "date": r["ts"] or ""}
            for r in store.db.execute(q, (ns,))]
    return [r for r in rows if not until or r["date"][:10] <= until[:10]]


def _month(day: str) -> str:
    """"2023-08-11" -> "August 2023": no day of the month, so the only small number in a
    count answer is the count."""
    import calendar
    try:
        return f"{calendar.month_name[int(day[5:7])]} {day[:4]}"
    except (ValueError, IndexError):
        return day[:4]


MAX_TIMELINE_VERSIONS = 6


def _timeline_fits(slot: dict, question: str, cutoff: str | None) -> bool:
    """A slot is shown as a timeline only when it reads as one attribute that the question
    is about: a one-value slot of two to six versions whose key shares a word with the
    question beyond its frame. Larger slots are keys that look alike, not one attribute
    changing ("The user is interested in ___"), and their facts are shown one by one."""
    from .graph import FRAME_WORDS, _stem, _words
    if not slot.get("functional"):
        return False
    vs = [v for v in slot["versions"] if v["status"] != "repeat"
          and (not cutoff or v["date"] <= cutoff)]
    if not 2 <= len(vs) <= MAX_TIMELINE_VERSIONS:
        return False
    key = _words(slot["key"].replace("___", " ")) - {_stem(w) for w in FRAME_WORDS}
    return bool(key & _words(question))


def _timeline_line(slot: dict, cutoff: str | None, asof_day: str | None) -> tuple[str, list[str]]:
    """One slot's versions as a single line, with how each change happened."""
    from .graph import version_on
    vs = [v for v in slot["versions"] if not cutoff or v["date"] <= cutoff]
    parts, ids = [], []
    for v in vs:
        if v["status"] == "repeat":
            continue
        tag = {"outside-claim": "claimed in pasted text or by the assistant, not the user",
               "other-person": "said of someone else, not the user",
               "unresolved": "conflicting statement", "replaced": "replaced",
               "withdrawn": "withdrawn by the user: nothing in force from here",
               "corrected": "corrected by the user", "current": "current"}.get(v["status"], v["status"])
        parts.append(f"{v['value']} ({fmt_day(v['date'])}, {tag}; src: {', '.join(v['src'])})")
        ids += v["src"]
    head = slot["key"].replace("___", "…")
    extra = ""
    if asof_day:
        held = version_on(slot, asof_day)
        extra = f" On {fmt_day(asof_day)}: {held['value'] if held else 'not yet stated'}."
    if slot.get("state") == "unresolved":
        extra += " The user's own statements conflict; give both."
    if slot.get("current") is None and vs:
        extra += " Nothing is in force now."
    return f"- [timeline] {head} → " + " → ".join(parts) + "." + extra, ids


def _origin(row) -> str:
    try:
        return row["origin"] or row["speaker"] or "user"
    except (IndexError, KeyError):
        return row["speaker"] or "user"


def effective_superseder(row, frows, cfg: LedgerConfig, cutoff: str | None = None) -> str | None:
    """The fact that replaced this one, as far as answering is concerned. With
    use_provenance, an update from pasted content never counts, and a user's fact can only
    be replaced by the user's own words (not by something the assistant said). An update
    made after the as-of date does not count either."""
    sup = row["superseded_by"]
    if not sup or sup not in frows:
        return None
    newer = frows[sup]
    if cfg.use_provenance and (_origin(newer) == "quoted" or
                               (_origin(row) == "user" and _origin(newer) != "user")):
        return None
    if cutoff and newer["mentioned_at"] > cutoff:
        return None
    if cfg.subject_guard and different_people(row["text"], newer["text"]):
        return None
    return sup


class _Aligner:
    """Finds the session turn that best supports a fact: same speaker preferred, scored by
    embedding similarity plus shared content words. Turn vectors are computed lazily."""

    def __init__(self, embedder, turns: list[dict]) -> None:
        self.embedder, self.turns, self._vecs = embedder, turns, None

    def best(self, text: str, speaker: str, threshold: float) -> int | None:
        if not self.turns:
            return None
        if self._vecs is None:
            self._vecs = self.embedder.embed([truncate_tokens(t["content"], 500, marker="")
                                              for t in self.turns])
        q = self.embedder.embed([text], kind="query")[0]
        sims = self._vecs @ q
        cand = [i for i, t in enumerate(self.turns) if t["role"] == speaker] or \
            list(range(len(self.turns)))
        ft = _terms(text)
        # Word coverage dominates (a fact's specific words should appear in its source turn);
        # embedding similarity breaks ties and handles paraphrase.
        score = {i: float(sims[i]) + 0.5 * len(ft & _terms(self.turns[i]["content"])) / max(1, len(ft))
                 for i in cand}
        i = max(score, key=score.get)
        shared = len(ft & _terms(self.turns[i]["content"]))
        if sims[i] >= threshold or shared >= 2 or (shared and shared == len(ft)):
            return i
        return None


def _norm(s: str) -> str:
    return " ".join(_TERM.findall(s.lower()))


def _entity_words(ents) -> set[str]:
    """Entity keys compared by their words, so "home city" and "city" match."""
    return {w for e in ents for w in _TERM.findall(str(e).lower())
            if w not in _STOPW and len(w) > 2}


def _as_list(x) -> list:
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def _turn_indices(x) -> list[int]:
    """Accept 3, "3", "t3", "s2:t3", or a list of those (small models vary)."""
    out = []
    for v in _as_list(x):
        if isinstance(v, bool):
            continue
        if isinstance(v, int):
            out.append(v)
            continue
        m = re.search(r"t?(\d+)\s*$", str(v).strip(), flags=re.IGNORECASE)
        if m:
            out.append(int(m.group(1)))
    return list(dict.fromkeys(out))


def _spread_sessions(order: list[str], rounds: dict) -> list[str]:
    """For aggregate questions: best round from each session first, then the rest,
    so evidence scattered across many sessions gets into the budget."""
    first, rest, seen = [], [], set()
    for rid in order:
        sid = rounds[rid]["sid"]
        (rest if sid in seen else first).append(rid)
        seen.add(sid)
    return first + rest
