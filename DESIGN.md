# Ledger Sleeps and Ledger: design

Ledger is a memory layer for a conversational agent. It keeps every past session, answers
questions about them days later, and backs each claim in an answer with the exact
conversation turns it rests on. Those citations are checked before the answer is returned.
Ledger Sleeps, the main contribution, works on that memory between conversations with no
model call: a temporal belief graph, belief maintenance, an audit against the raw turns,
and a certificate for when the graph may answer alone (section 7). Sections 1 to 6
describe Ledger, which it builds on. Measured results are in EVAL.md.

## 1. Requirements and how they shape the design

| Requirement | Design consequence |
|---|---|
| Memory persists across restarts | One SQLite database, each user in its own namespace (WAL mode); every session commits in a single transaction; ingestion is idempotent and resumable |
| Claim-level provenance | The raw turn log is the source of truth and every derived item points back to turn ids (`s3:t2`). Answers are lists of claims, each citing turns; citations are verified, not trusted |
| Open benchmark, measured gains over baselines | LongMemEval-S (cleaned), nine baselines plus an oracle, all sharing one reader, so differences come from memory |
| One-command reproducible evaluation | Pinned data hashes, seeded split, an LLM response cache keyed by the full request, configs frozen by git tag before test runs |

## 2. Architecture

```text
 write path (after each session)                read path (per question)
 ───────────────────────────────                ───────────────────────────────────────
 turns ─► append-only log (turns, rounds)        question ─► [query analysis: rewrites,
   │                                                         time window; off, see §5]
   ├─► extract facts + digest (1 LLM call)           │
   │     └─ align each fact to its source turns       ▼
   │        (checked, re-aligned if needed)      hybrid retrieval: BM25 + dense (e5)
   ├─► resolve dates in code ("last Sunday")     over rounds and facts, fused by RRF
   ├─► link to older facts: SAME / UPDATES            │
   │     (validity windows, supersession)             ▼
   ├─► origin per fact: user | assistant |       facts ─► expand to their source turns
   │     quoted (pasted content)                      │
   └─► index (FTS5 + vectors), commit atomically      ▼
                                                 pack within token budget:
                                                 memories (30%) + dated excerpts
                                                      │
                                                      ▼
                                                 Chain-of-Note reader ─► claims + cites
                                                 [+ answer programs; off, see §5]
                                                      │
                                                      ▼
                                                 verifier: provenance drop, name guard,
                                                 lexical check, model check, repair, rewrite
```

Bracketed steps exist in the code but are switched off: the keep-or-drop rule (section 5)
dropped them, and the evaluation and the `mem` CLI both run without them.

**Storage.** `sessions`, `turns` and `rounds` (a user turn with its reply) form the
immutable log. `facts` carry `kind`, `mentioned_at`, `event_date`, `valid_from`/`valid_to`,
`superseded_by`, `source_turn_ids` and `origin`; `digests` summarise sessions. FTS5 and
cached embeddings index rounds, facts and turns. Each user is a namespace filtering every
query (a canary test checks another user's secret is never retrievable).

## 3. Key decisions

**Keep the raw log as the source of truth; derive everything else.** Extract-and-overwrite
memories (Mem0-style) are compact but lossy: a wrong extraction is unrecoverable, and an
answer can only cite a paraphrase. Keeping turns costs cheap storage and lets every derived
layer be rebuilt, re-extracted or audited. Baseline B6 implements extract-and-overwrite to
measure what the log buys.

**Facts with validity windows instead of overwrite.** When the user moves city, the old fact
is closed (`valid_to`, `superseded_by`), not deleted. Current-state questions see
`[current]`/`[superseded on …]` markers, the old value stays findable, and `mem ask --as-of
2026-09-01` replays memory as it stood on a date. One small LLM call per session labels
candidate pairs (shared entity words or close embeddings) SAME or UPDATES. UPDATES requires
that the old fact stops being true: a local test showed the linker treating "bought a
monstera" as replacing "bought a fern". Two rules were added after the harder evaluations
(EVAL section 13): when the question names a date, code marks every version of a changing fact as in force,
already replaced or not yet stated on that day, so the reader does not have to work out the
windows; and a link where a relative's or another named person's fact would replace the
user's own is kept in the store but ignored when answering.

**Hybrid retrieval, fused by rank.** BM25 catches names, numbers and rare words; dense
retrieval (e5-small-v2, local) catches paraphrase; reciprocal rank fusion needs no score
calibration. Rounds are indexed raw and augmented with their facts, so a round about "the
dog" is found by a question about "Bruno". Facts expand back to their source turns, so the
reader always sees the original words.

**A fixed token budget.** 30% holds ranked memories with status and dates; the rest holds
dated excerpts in session order. Every budgeted system gets the same context size.

**Claims with citations, verified from cheap to expensive.** The Chain-of-Note reader
(notes per excerpt, then an answer) returns claims, each citing turn ids. Then:

1. claims resting only on pasted text are dropped (provenance, below);
2. a proper-noun guard: every name in a claim must appear in a cited turn (names are words
   the conversation writes capitalised mid-sentence, so "Suggested ..." or the "(Mon)" in
   our own date headers do not count);
3. a lexical check: near-verbatim claims (85% of content words, every number and date) are
   accepted without a model call;
4. a model check, then per-turn repair (another context turn that supports the claim), and
   a rewrite if claims are dropped. The share of claims that survive is a free confidence.

Names the answer text states outside every surviving claim are reported with the answer
(`uncited`), so a new suggestion or unchecked detail never passes as cited. Chat runs the
same checks.

**Dates are resolved in code.** Extraction copies the literal time words ("last Sunday",
"two weeks ago") and code resolves them against the session date; an absolute date from the
model is kept only if the conversation states it. Both rules come from local failures:
"last Sunday" said on a Wednesday was stored seven days back, and "today" became 2023-04-15.

**Answer programs (built, then switched off).** The reader can fill a `calc` field with typed
operations (days between, count, sum, earliest) that code evaluates. It fixed a 7B model's
arithmetic ("13 days" for 44), but gpt-4o-mini does not need it (section 5). Baseline B4P
gives the plain reader the same calculator, separating memory gains from arithmetic gains.

**Provenance types against memory injection.** A user turn can contain someone else's text
(an email to summarise) with planted instructions, a known attack on agent memory (MINJA).
Each fact gets an origin: the speaker from its source turn's role, and `quoted` if the
extractor says so or a detector finds its words only inside pasted spans (email headers,
`---` blocks, `>` quotes). Quoted facts are labelled, ranked lower and cannot supersede the
user's own; origins apply at read time, so the feature is measured on and off over one store.

## 4. Persistence and failure behaviour

Each session is written in one `BEGIN IMMEDIATE` transaction, so a process killed
mid-ingest leaves complete sessions or nothing (tested by killing a subprocess, and on a
laptop by closing the terminal: the rerun skipped stored sessions and reused answers).
Answers are keyed by question, system, budget and a hash of the configuration, so resumed
runs never mix settings. Model calls are cached by a hash of the full request: reruns are
free, and `LEDGER_OFFLINE=1` rebuilds every table from stored outputs.

## 5. Deciding what to keep

Every component can be switched off, and nothing new is kept on faith. A leave-one-out run on
the 50 dev questions switches each off in turn; `scripts/keep_plan.py` counts the questions
it wins and loses and applies a rule committed before any paid run: a new feature must gain
at least one question net; a safety feature may cost at most one; a cost-saving feature must
not lose any; a core component stays unless removing it gains two or more. The decision goes
to `configs/experiments/keep.yaml`, which every test experiment of EVAL.md sections 4 to 12
reads; the `mem` CLI reads `configs/ledger.yaml`, the same file plus the two switches of
EVAL.md section 13.

On dev with gpt-4o-mini the rule dropped two components. **Query analysis** (rewrites, a time
window, question-type flags) cost 3 questions net: without it Ledger went from 74% to 80%.
**Answer programs** changed nothing for Ledger and cost the baseline reader 3 questions.
Provenance was kept: it gained 2 dev questions and is the only defence in the injection
scenarios (3/3 with it, 0/3 without).

**What the test split showed** (measured after the freeze, not acted on; EVAL.md section 5).
The fact layer is the core contribution: without it Ledger falls from 78.7% to 67.3%, about
hybrid retrieval's level. Provenance, supersession and the model verifier buy no accuracy on
LongMemEval (each 2 points higher when off; not significant); they stay for what it does not
test: injection defence, `as_of` history, checked citations. The verifier's hard drop is too
blunt for a strong reader; its confidence should flag, not delete.

## 6. Limitations and next steps

- **Reading is now the bottleneck, not memory.** Evidence recall is 99.8%, and 31 of 32 wrong
  answers had the evidence in context; most are counting across sessions or anchoring
  relative times. Next: aggregation in code over extracted facts (list distinct items with
  dates, then count; Ledger Sleeps now counts occasions this way, section 7), and a premise
  check before abstaining (gpt-4o-mini answered 4 of 9
  unanswerable questions; gpt-4o none). Showing each date's distance from the question,
  computed in code, won 9 temporal and multi-session questions but lost every abstention it
  touched (EVAL section 11), so it waits for that premise check.
- **Scale.** Ingest extracts every session (one call each, cached by content); for thousands
  of sessions, extracting only retrieved sessions would make cost scale with questions.
- **Heuristics.** Wrong UPDATES links can hide true facts (auditable with `mem history`, not
  auto-corrected). Pasted text with no visible marker counts as the user's words; adaptive
  injection attacks are not covered. Safeguards built for a 7B model (grounded dates,
  lexical acceptance) cost nothing with gpt-4o-mini; lexical acceptance never fired.

- **Whose fact is it.** Of Ledger's 24 misses on the stress tests, 13 were questions about
  an earlier date and 4 counting; most of the rest were attribution: another person's value
  (someone the user mentioned who goes to a different yoga studio) or a value from a message
  the user pasted for someone else. The date markers and the rule against cross-person
  replacement (EVAL section 13) took date questions from 33% to 83% on fresh questions. What
  remains is upstream: the extractor sometimes writes another person's fact as the user's
  ("The user is consulting for Osprey Textiles" when the flatmate is), and then no check on
  the sentence can tell. Next: extract the subject as its own field, checked against the
  turn, and filter on it before the reader sees the fact.
- **A budget that follows the question.** On BEAM, detail questions about long code and
  drafts lose most when the evidence does not fit in 8k, and the fixed 30% share for facts
  may be taking room the excerpts need. The share could follow the question type.
- **Standing instructions.** Retrieval brings back what is similar to the question, so an
  instruction like "always show code with syntax highlighting" is missed when a later
  question asks for code without mentioning it. BEAM tests exactly this, and Ledger scored
  35.9% on instruction following there (retrieval 39.1%; EVAL section 12). Putting the
  user's standing instructions and preferences in every context (LS-orders, EVAL section
  16) raised instruction evidence in context on BEAM development from 53.6% to 64.6% but
  cost other abilities, so it is opt-in. A small profile kept outside the budget given to
  retrieval is the next thing to try.

## 7. Ledger Sleeps (EVAL.md sections 15 and 16)

**Why a sleep.** Ledger's misses were rarely retrieval: the evidence was in the context, and
the reader picked the wrong version, followed a chain wrongly or miscounted (section 6;
EVAL.md sections 8 and 12). The fixes of EVAL.md section 13 patched two of those failures
at question time. Rather than add a patch per failure type, the sleep settles what is true,
and since when, between conversations, so that many answers are known, with their
citations, before the question arrives.

Between conversations, `ledger.sleep` reads what the day wrote and changes nothing in it. It
builds a temporal graph (`graph.py`): cloze keys from the stored facts, entities, slots
joined by key similarity and by the linker's own unvetoed links, versions with how each
change happened, and a check of each value against the sentence of the turn it came from
(a value the turn says of a relative is not the user's). As a secondary step it also turns
every version into a retrieval test (`exam.py`) and trains a query-side adapter for this
user (`adapter.py`, numpy), kept only if the held-out tests improve and almost nothing that
passed breaks; it did not measurably help (EVAL.md 15.1). State is stored per user,
projection and embedding model (`sleeps`, `sleep_blobs`); `forget` deletes it.

```text
 sleep, between conversations (no model call)     answer, per question
 ────────────────────────────────────────────     ──────────────────────────────────────────
 stored facts + the user's raw turns              question ─► the belief it asks about
   ─► cloze slots with dated versions (graph)        │
   ─► raw turns re-read for missed values            ├─ certified, uncontested ─► answer alone,
   ─► belief maintenance: endings                    │                           with citation
   ─► dreaming audit: contested beliefs              ├─ a draft (looser match or a doubt)
   ─► exam, adapter, gate (secondary)                │     ─► the reader accepts or rejects it
                                                     └─ otherwise ─► full read, with timelines
 certificate: Learn-then-Test on the build sets fixes the thresholds once, before any test
```

The sleep also re-reads the user's raw turns for statements of one value that the extractor
missed, and orders every version by when it was said, down to the sentence. A key joins a
slot only if it is close to the slot's mean key and names the same attribute in its words,
and a stored update link joins two slots only when one value replaces another; otherwise
frames like "The user is interested in ___" chain dozens of unrelated facts into one slot.

Three passes then work on the beliefs, still without a model:

- **Belief maintenance** (truth maintenance with event-calculus style endings). A belief
  ends when what it rests on ends, without being contradicted: the Spanish tutor when the
  Spanish lessons stop, the property manager of a flat the user moved out of. Only a
  statement whose own main verb ends something closes a slot, and a slot restated
  afterwards stays open.
- **The dreaming audit.** Each current belief of the user is checked against the raw turns:
  its cited turns must name its value, and no later user sentence may name its attribute
  with a different name ("I moved my yoga membership over to Tidewater Yoga"). A belief
  that fails is contested from that date and never answers alone.
- **The certificate.** Which settings the graph may answer under is decided once, on the
  build sets, by Learn-then-Test: each setting is the hypothesis "its error rate is above
  10%", tested in an order fixed in advance; the frozen setting has 38 build answers, none
  wrong (error under 10% with 95% confidence).

At answer time the adapter changes only the query vector; the graph adds timelines, link
vetoes and a fast path for plain lookups and short chains ("my advisor's office") that
declines whenever it could be wrong (an unclear match, a word of the question no step
explains, a value the user did not state of themself or withdrew, a later sentence about
the same attribute). It also counts occasions ("how many classes at Mudlark have I told you
about") as the sessions in which the user said one happened, which a reader shown linked
"updates" cannot. With speculative answering, a lookup the certificate does not cover is
drafted by the graph and accepted or rejected by the reader on a few hundred tokens, with
the turns behind any doubt; rejected, the full read runs. The design choice behind all of
it: the language model is the scarce resource (locally a minute or two per call),
embeddings and CPU are not, so self-improvement has to work without the model, and has to
prove itself on its own exam and certificate before it is used.

**LS-recall** (section 16) adds four switches, all off in the frozen system. Drafts are also
built at question time: every slot the question's attribute names and the later sentences
that change it go on one dated line, so a chain the sleep split into two slots is rebuilt
for that question, and a belief maintenance closed is drafted as an absence. The
stepping-stone rule keeps a chain from answering alone when its first step does not name
its attribute, because errors compound along a chain. Belief-routed ranking ranks the
rounds with three witnesses (the raw text as hybrid retrieval ranks it, Ledger's own
order, the rounds the question's beliefs cite) and lets the graph's match decide which
leads; the context is still packed from Ledger's order, so evidence in context cannot
change. Shadow reads re-answer a fixed tenth of the graph's own answers with the reader and
keep an anytime-valid bound on disagreement (`bounds.py`, a Clopper-Pearson bound at level
δ/(n(n+1))); measured, disagreement with a 7B reader turned out to be the reader's error,
so this needs a stronger judge before it can move a threshold. LS-recall is the plan going
ahead rather than the reported system: its own rule failed by one question (EVAL.md 16.2).

## Related systems and sources

Ledger is closest to Zep/Graphiti (Rasmussen et al., 2025), which keeps raw episodes and
invalidates graph edges instead of deleting them, and to Eywa (2026), which stores immutable
evidence before deriving facts. Mem0 (Chhikara et al., 2025) lets an LLM add, update or
delete extracted memories (baseline B6); MemGPT (Packer et al., 2023) pages context between
the prompt and external stores under the agent's control; Agent Zero Memory (2026) lets an
answer cite only evidence its reader opened. Ledger's additions: claim-level citations
verified after generation (with repair and an uncited-name report), origin types against
pasted-content injection, dates resolved in code, and an evaluation that audits whether
citations are the evidence actually used. Also drawn on: LongMemEval (Wu et al., ICLR 2025;
cleaned Sep 2025), Chain-of-Note (Yu et al., 2023), reciprocal rank fusion (Cormack et al.,
2009), MINJA (Dong et al., NeurIPS 2025), Wallat et al. (2024) on citation faithfulness,
TReMu (ACL Findings 2025) and MemR3 (2025).

The sleep draws on older ideas: truth maintenance (Doyle, 1979) for beliefs that end with
their support, the event calculus (Kowalski and Sergot, 1986) for what holds when, and
Learn-then-Test (Angelopoulos et al., 2021) with Clopper-Pearson bounds (1934) for the
certificate. Sleep-time compute (Lin et al., 2025) also works between interactions, but
spends language-model calls there to anticipate questions; Ledger Sleeps makes none, and
answers alone only where a statistical test allows it.
