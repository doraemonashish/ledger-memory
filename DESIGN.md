# Ledger Sleeps and Ledger: design

Ledger is a memory layer for a conversational agent. It keeps every past session, answers
questions about them later, and backs each claim with the exact turns it rests on, checked
before the answer goes out. Ledger Sleeps, the main contribution, works on that memory
between conversations with no model call: a temporal belief graph, belief maintenance, an
audit against the raw turns, and a certificate for when the graph may answer alone
(section 4). Measured results are in EVAL.md.

## 1. Requirements and how they shape the design

| Requirement | Design consequence |
|---|---|
| Memory persists across restarts | One SQLite database, each user in its own namespace (WAL mode); every session commits in one transaction; ingestion is idempotent and resumable |
| Claim-level provenance | The raw turn log is the source of truth and every derived item points back to turn ids (`s3:t2`). Answers are claims citing turns; citations are verified, not trusted |
| Know what is still true | Facts carry validity windows; between conversations the sleep settles which value of each attribute held when, and certifies when it may answer alone |
| Measured gains, reproducibly | Nine baselines and an oracle on one reader; pinned data hashes, seeded splits, a response cache keyed by the full request, configs frozen by git tag before every test |

## 2. Architecture

```text
 write path (after each session)                read path (per question)
 ───────────────────────────────                ───────────────────────────────────────
 turns ─► append-only log (turns, rounds)        question ─► [Ledger Sleeps: a certified
   │                                                         belief answers alone, §4]
   ├─► extract facts + digest (1 LLM call)           │
   │     └─ align each fact to its source turns       ▼
   ├─► resolve dates in code ("last Sunday")     hybrid retrieval: BM25 + dense (e5)
   ├─► link to older facts: SAME / UPDATES       over rounds and facts, fused by RRF
   │     (validity windows, supersession)             │
   ├─► origin per fact: user | assistant |            ▼
   │     quoted (pasted content)                 pack within 8k: memories (30%) + dated
   └─► index (FTS5 + vectors), commit atomically excerpts ─► Chain-of-Note reader
                                                      ─► claims + cites ─► verifier
```

**Storage.** `sessions`, `turns` and `rounds` (a user turn with its reply) form the
immutable log. `facts` carry `kind`, `mentioned_at`, `event_date`, `valid_from`/`valid_to`,
`superseded_by`, `source_turn_ids` and `origin`. FTS5 and cached embeddings index rounds,
facts and turns. Every query filters on the user's namespace (a canary test checks that
another user's secret is never retrievable). Sleep state lives in `sleeps` and
`sleep_blobs`, per user and embedding model; `forget` deletes everything.

## 3. Key decisions in Ledger

**The raw log is the source of truth.** Extract-and-overwrite memory (Mem0-style) is
compact but lossy: a wrong extraction cannot be undone and an answer can only cite a
paraphrase. Keeping turns lets every derived layer be rebuilt or audited; baseline B6
measures what the log buys.

**Validity windows, not overwrite.** An old fact is closed (`valid_to`, `superseded_by`),
not deleted, so history stays queryable (`mem ask --as-of 2026-09-01`). One small LLM call
per session labels candidate pairs SAME or UPDATES, and UPDATES requires that the old fact
stops being true ("bought a monstera" does not replace "bought a fern"). After the harder
evaluations (EVAL section 13), a date named in the question marks each version as in force,
replaced or not yet stated, in code, and another person's fact cannot replace the user's.

**Hybrid retrieval within a fixed budget.** BM25 catches names and numbers, e5 catches
paraphrase, and reciprocal rank fusion needs no score calibration. Facts expand back to
their source turns, so the reader always sees the original words. Every budgeted system
gets 8k tokens; Ledger spends 30% on ranked memories with status and dates.

**Claims with citations, verified from cheap to expensive.** The reader returns claims,
each citing turn ids. Claims resting only on pasted text are dropped; every name in a claim
must appear in a cited turn; near-verbatim claims pass in code; only then does a model
check run, with per-turn repair. Names the answer states outside every claim are reported
(`uncited`), so an unchecked detail never passes as cited.

**Dates in code, provenance against injection.** Extraction copies "last Sunday" and code
resolves it (a 7B model had stored it seven days back). Each fact has an origin (user,
assistant or quoted); quoted facts are labelled, ranked lower and cannot supersede the
user's own, which stops MINJA-style injections from pasted text (3/3 with it, 0/3 without).

## 4. Ledger Sleeps

**Why a sleep.** Ledger's misses were rarely retrieval: 31 of its 32 wrong LongMemEval
answers had the evidence in context, and on the stress tests all 24. The reader picked the
wrong version, followed a chain wrongly or miscounted. Rather than patch the read path once
per failure type, the sleep settles what is true, and since when, before the question
arrives. The model is the scarce resource (locally a minute or more per call), so the
sleep uses none and must earn the right to answer alone.

```text
 sleep, between conversations (no model call)     answer, per question
 ────────────────────────────────────────────     ──────────────────────────────────────
 stored facts + the user's raw turns              question ─► the belief it asks about
   ─► cloze slots with dated versions (graph)        ├─ certified, uncontested ─► answer
   ─► raw turns re-read for missed values            │    alone, with citation (or a count)
   ─► belief maintenance: endings                    ├─ a draft ─► reader accepts/rejects
   ─► dreaming audit: contested beliefs              └─ otherwise ─► full read + timelines
 certificate: Learn-then-Test on the build sets fixes the thresholds once, before any test
```

1. **Graph.** Every fact becomes a cloze key ("The user's Spanish tutor is ___") with an
   entity and dated versions, ordered down to the sentence. Only one-value keys get update
   semantics. A key joins a slot only if it is close to the slot's mean key and shares its
   attribute words (otherwise frames like "The user is interested in ___" chained dozens of
   facts into one slot). A value the source turn says of someone else is marked as theirs.
2. **Belief maintenance.** A belief ends with what it rests on: the property manager of a
   flat the user moved out of, the tutor once the lessons stop. Only a statement whose own
   verb ends something closes a slot, and a slot restated afterwards stays open.
3. **Dreaming audit.** A belief's cited turns must name its value, and no later user
   sentence may name its attribute with another name; a contested belief no longer answers
   alone from that date.
4. **Certificate.** Learn-then-Test tests each setting's hypothesis "error above 10%" on
   the build sets, in an order fixed in advance: 38 build answers, none wrong.

The graph also counts occasions as the sessions in which the user said one happened, which
a reader shown linked "updates" cannot. A per-user retrieval adapter trained on the graph's
own exam is kept only if it passes a gate; it did not measurably help (EVAL.md 15.1). Every
part is a switch, so the frozen system can be rebuilt exactly.

**LS-recall**, the plan going ahead (EVAL.md section 16), adds four switches: drafts built
at question time (a chain split across two slots, a belief that ended), a stepping-stone
rule for chains, belief-routed ranking (raw text, Ledger's order and the beliefs' turns
fused; the context is still packed from Ledger's order), and shadow reads with an
anytime-valid Clopper-Pearson bound. Its own rule failed by one question.

## 5. Persistence and deciding what to keep

Each session is written in one `BEGIN IMMEDIATE` transaction, so a process killed mid-ingest
leaves complete sessions or nothing (tested by killing a subprocess). Answers are keyed by
question, system, budget and a configuration hash, so resumed runs never mix settings;
model calls are cached by request, and `LEDGER_OFFLINE=1` rebuilds every table from stored
outputs.

Nothing is kept on faith. A leave-one-out run on 50 dev questions switched each component
off, and a rule committed before any paid run decided (`scripts/keep_plan.py`): query
analysis cost 3 questions and answer programs gained none, so both are off. On the test
split the fact layer carries the gain (78.7% to 67.3% without it); provenance,
supersession and the model verifier buy no accuracy on LongMemEval and stay for what it
does not test: injection defence, history and checked citations.

## 6. Failure modes, limitations and next steps

- **Where Ledger Sleeps' gain is.** All of it is on questions the graph answers alone; its
  full reads are no better than Ledger's, and only a 7B reader was tried end to end. Its
  rules are hand-written English, developed on stress sets from one generator.
- **Whose fact is it.** The extractor sometimes writes another person's fact as the user's
  ("The user is consulting for Osprey Textiles" when the flatmate is); no later check can
  tell. Next: extract the subject as its own field, checked against the turn.
- **Heuristics.** A wrong UPDATES link can hide a true fact (auditable with `mem history`);
  pasted text with no visible marker counts as the user's words; adaptive injection is
  not covered.
- **Standing instructions.** Retrieval misses an instruction the question does not mention
  (BEAM instruction following: 35.9%, retrieval 39.1%). Always including them (LS-orders)
  helped instruction evidence but cost other abilities, so it is opt-in.
- **Scale.** Ingestion extracts every session; extracting only retrieved sessions would
  make cost follow questions instead of history.
- **Next.** A premise check before answering (gpt-4o-mini answered 4 of 9 unanswerable
  questions), then LS-recall's plan: fix the one stale draft it accepted, and test once more
  on fresh questions with a stronger reader. Then System One decision models (Laya, Jev)
  for the typed decisions that rules or the 7B reader make today; the README costs the
  system per user and lists further directions.

## Related systems and sources

Ledger is closest to Zep/Graphiti (Rasmussen et al., 2025), which keeps raw episodes and
invalidates graph edges instead of deleting them, and to Eywa (2026), which stores evidence
before deriving facts. Mem0 (Chhikara et al., 2025) lets an LLM overwrite extracted
memories (baseline B6); MemGPT (Packer et al., 2023) pages context under the agent's
control; Agent Zero Memory (2026) lets an answer cite only evidence its reader opened.
Ledger adds verified claim-level citations, origin types against pasted-content injection,
dates resolved in code, and an audit of whether citations are the evidence used. Ledger
Sleeps draws on truth maintenance (Doyle, 1979), the event calculus (Kowalski and Sergot,
1986) and Learn-then-Test (Angelopoulos et al., 2021) with Clopper-Pearson bounds (1934).
Sleep-time compute (Lin et al., 2025) also works between interactions, but spends model
calls to anticipate questions; Ledger Sleeps makes none and answers alone only where a test
allows it. Also used: LongMemEval (Wu et al., ICLR 2025), Chain-of-Note (Yu et al., 2023),
reciprocal rank fusion (Cormack et al., 2009), MINJA (Dong et al., NeurIPS 2025), Wallat et
al. (2024) on citation faithfulness.
