# Ledger Sleeps and Ledger: evaluation

Every number here is copied from `results/`, which the harness generates from the raw
outputs in `runs/` (both committed). The protocol, the systems and my expectations in
section 4 were written down before any test result existed, and nothing was tuned on a test
split. The later ideas in section 11 came from reading the main test's failures, which is why
they were judged on new questions instead. Ledger Sleeps and LS-recall were each frozen by a
git tag, with their predictions written down, before their held-out runs.

**Reading guide.** The main result is Ledger Sleeps: section 15 (design, development, and
the held-out results in 15.2). Section 16 is LS-recall, the next version, built after the
freeze (results in 16.1). Sections 1 to 13 are Ledger, the memory Ledger Sleeps builds on;
section 14 was planned and not run.

**Ledger Sleeps (sections 15 and 16).** Between conversations, with no model call, the
memory builds a graph of which value each attribute held when, ends beliefs whose support
ended, audits them against the raw turns, and certifies (Learn-then-Test on build sets)
when the graph may answer alone. Frozen, then run once end to end with a local 7B reader
for every system, it answers **90.5%** of 84 fresh stress questions against 72.6% for
Ledger and 69.0% for hybrid retrieval, and **71.7%** of the FactConsolidation sample
against 42.0% and 60.0%, with about half the context; every prediction held. It ranks
evidence worse than hybrid retrieval (LongMemEval MRR 0.66 against 0.74), and the
retrieval adapter its sleep trains did not help. LS-recall, frozen separately before its
runs, is better on both stress sets (94.0% on fresh2) and ranks above hybrid retrieval on
LongMemEval (MRR 0.771 against 0.737) with the same evidence in context, but it is one
question behind Ledger Sleeps on FactConsolidation, so its pre-registered rule fails:
Ledger Sleeps stays the reported system, and LS-recall is the plan going ahead (16.1).

**Ledger, the foundation (sections 1 to 13).** On 150 LongMemEval-S test questions, with
gpt-4o-mini as the reader for every system, Ledger answered **78.7%** correctly within an
8k-token context. The best baseline,
hybrid retrieval, scored **70.7%**, and the whole ~106k-token history **56.0%**. Ledger is
1.3 points below an oracle that sees only the evidence sessions. In **98.9%** of its audited
correct answers, Ledger's citations include a labelled evidence turn (retrieval: 73.9%), and
only 1.1% of its correct answers rest on evidence it did not cite (retrieval: 14.1%). With
gpt-4o as the reader, Ledger reaches **86.0%** (retrieval: 79.3%).

The lead over hybrid retrieval on this test is 8.0 points [+1.3, +15.3], p = 0.036, or
0.071 after correcting for nine comparisons. That isn't conclusive on its own, so I ran the
same system once more on 150 questions it had never seen: 76.0% against 66.0%. Over all 300
held-out questions the gap is 9.0 points [+4.0, +14.0], p = 0.0007 (section 11). Two other
things to know up front: the fact layer alone accounts for the whole gain over retrieval
(section 5), and three of the safety components (provenance, supersession, the model
verifier) add no accuracy on this benchmark; they are there for other reasons.

Section 12 explains why LongMemEval-S is no longer enough to compare strong systems, what
the runs so far say about validation sets, and three harder evaluations. On stress tests
built on real histories Ledger ties hybrid retrieval (85.7% each) and is 34.5 points ahead
of an extract-and-overwrite memory; on BEAM it is 3.4 points behind retrieval, within noise;
on FactConsolidation, which it was not built for, it is 2.5 behind. None of the three
differences is outside noise: the LongMemEval lead does not carry over as a lead, but the
advantage over overwrite memory and on counting does. Section 13 fixes two of the failures
found there (questions that name a date, and facts about another person) and tests the fixes
on fresh questions: 89.3% against 83.3% on 84 new stress questions (+50 points on the date
questions), level on BEAM and LongMemEval-S. Both fixes are now on by default.

## 1. Benchmark and protocol

**Benchmark: LongMemEval-S, cleaned release** (Wu et al., ICLR 2025; cleaned Sep 2025).
- Each of the 500 questions comes with its own chat history: about 50 dated sessions,
  about 115k tokens.
- Evidence sessions and turns are labelled.
- Question types: single-session user, single-session assistant, single-session
  preference, knowledge update, temporal reasoning, multi-session, plus abstention variants
  (questions whose premise never appeared).
- Why this benchmark: it tests exactly the requirements (persistence across many sessions,
  updates, time, abstention), and its turn-level evidence labels make provenance
  measurable.
- Why not LoCoMo, the other common memory benchmark: its conversations average about 9k
  tokens, so the whole history fits in any modern context window and the problem the brief
  starts from (history outgrowing the context budget) never arises. A LongMemEval-S
  history is about 115k tokens, close to gpt-4o-mini's 128k window.

**Split.** A stratified sample of 200 questions (seed 2026, largest-remainder allocation
across the 7 strata): 50 for development, 150 for test.
- `scripts/make_subset.py --check` reproduces it byte for byte.
- Data files are pinned by SHA-256 (`data/manifest.json`).

**Freeze.** All design decisions, prompts and the keep-or-drop step (section 5) use dev
only.
- The harness refuses to run the test split until the git tag `v-frozen` exists
  (`make freeze`).
- The tag points at `214cb63`, committed at 11:58 IST on 8 Nov. The remote rejects tag
  pushes, so the same commit is published as branch `frozen`.
- The first test run started at 12:12 IST. Every results table records the commit it ran
  from and `frozen: True`.
- The secondary experiment (section 4) was declared in `bf33d77` at 12:06 IST, before any
  test result existed. That commit adds only a config and a fix to the cost estimator; the
  system code is the frozen code.

**Judge.** The official LongMemEval judge prompts (per question type, abstention handled):
gpt-4o-2024-08-06 for test, gpt-4o-mini for dev. Section 6 validates the judge.

**Statistics.**
- Accuracy: 95% bootstrap confidence intervals (10,000 resamples).
- Ledger against each baseline: exact McNemar test on the same questions, Holm-corrected
  across baselines.
- Ablations: paired differences with bootstrap intervals.

## 2. Systems

In sections 1 to 13, all systems answer through the same reader (gpt-4o-mini-2024-07-18,
same prompt contract, temperature 0); Ledger Sleeps' systems and their local reader are in
section 15 (`configs/experiments/sleep_systems.yaml`). Differences therefore come from what each system puts in front of the
reader. The main budget is 8,000 tokens of context.

| | System | Context given to the reader | Why it is a fair, standard comparison |
|---|---|---|---|
| B0 | no memory | nothing | The floor: what the reader gets from priors and guessing |
| B1 | full context | whole history up to the 128k window. 117 of 200 dev+test histories are longer once rendered with dates and turn ids; the oldest turns are dropped first | The "just use a long context" approach, and the baseline the LongMemEval paper reports (55.4% for gpt-4o-mini) |
| B1t | truncated full context | most recent turns that fit the budget | Long context at the same budget as every memory system |
| B2 | recency | most recent sessions that fit the budget | The simplest memory: keep the last N sessions |
| B3 | dense RAG | top rounds by e5 similarity | Standard RAG over past turns, a common default in agent frameworks |
| B4 | hybrid RAG | BM25 + dense rounds fused by RRF | The strongest standard retrieval recipe; same retriever Ledger uses, so the difference is the memory layer |
| B4P | hybrid RAG + answer programs | as B4, and the reader may hand arithmetic to code | Gives the baseline Ledger's calculator, so gains from arithmetic cannot be credited to memory |
| B5 | session summaries | per-session digests (cannot cite turns) | Summarisation memory, a common way to compress history |
| B6 | extract-and-overwrite | latest extracted facts only (Mem0-style) | The popular fact-memory design (Mem0); isolates what the raw log, dates and history add |
| O | oracle | the labelled evidence sessions only (an upper reference, not a system) | The ceiling for this reader: separates memory errors from reading errors |
| L | Ledger | the system in DESIGN.md, with the components kept on dev (query analysis and answer programs off, section 5) | The system under test |

## 3. Metrics

Each metric answers one question the brief asks of a memory system.

- **QA accuracy**, overall and per question type (official judge). *Does memory make the
  agent's answers right?* It is LongMemEval's own metric, so results compare with published
  ones, and the per-type split shows which memory skill (updates, time, aggregation,
  abstention) a component helps.
- **Citation precision**: share of cited turns that are labelled evidence. *Do the
  provenance references point at the real source?*
  - Session level: the turn lies in a labelled evidence session.
  - Turn level: the turn itself is a labelled evidence turn.
  - Labels mark only some evidence turns, so turn-level figures are lower bounds.
- **Citation coverage**: share of claims in answered questions that cite at least one turn.
  *Is every claim traceable, as the hard requirement demands?*
- **Citation audit** (section 7): sufficiency and necessity of the cited turns, by erasing
  and re-asking. *Are the citations the evidence actually used, not decoration?* Precision
  alone cannot tell.
- **Evidence recall**: share of evidence sessions present in the reader's context. *Did
  memory surface the evidence at all?* It separates retrieval failures from reading
  failures (section 8).
- **Abstention**: *Does the agent know what it was never told?*
  - accuracy on the 9 abstention questions;
  - false abstentions on answerable questions.
- **Cost and latency** per question (tokens, dollars, seconds), and ingest cost per
  history. *Does it work within the context budget?* The brief's starting point is that
  replaying history gets expensive.

## 4. Main results (test, 150 questions, budget 8k, gpt-4o-mini reader)

From `results/main_test/README.md`.

| System | Accuracy % [95% CI] | Citation precision % (session / turn) | Coverage % | Evidence recall % | Context tokens | $ / question | p50 latency s |
|---|---|---|---|---|---|---|---|
| B0 no memory | 6.0 [2.7–10.0] | – | – | 0.0 | 7 | 0.0001 | 0.95 |
| B1 full context | 56.0 [48.0–64.0] | 81.2 / 32.0 | 98.0 | 100.0 | 106,224 | 0.0161 | 9.50 |
| B1t truncated | 15.3 [10.0–21.3] | 57.2 / 26.7 | 100.0 | 12.1 | 7,807 | 0.0013 | 3.56 |
| B2 recency | 14.0 [8.7–20.0] | 50.4 / 33.3 | 98.6 | 9.3 | 7,830 | 0.0013 | 2.98 |
| B3 dense RAG | 69.3 [62.0–76.7] | **96.0** / 56.3 | 98.3 | 96.2 | 7,960 | 0.0014 | 3.76 |
| B4 hybrid RAG | 70.7 [63.3–78.0] | 95.0 / 51.1 | 99.0 | 97.3 | 7,972 | 0.0014 | 3.37 |
| B4P hybrid + programs | 67.3 [59.3–74.7] | 94.2 / 49.1 | 99.0 | 97.3 | 7,972 | 0.0014 | 3.12 |
| B5 summaries | 28.7 [21.3–36.0] | – (cannot cite) | 0.0 | – | 3,351 | 0.0006 | 2.44 |
| B6 extract-and-overwrite | 59.3 [51.3–67.3] | 94.4 / 67.0 | 99.0 | 99.0 | 2,567 | 0.0006 | 3.10 |
| **L Ledger** | **78.7 [72.0–84.7]** | 93.5 / **72.4** | **100.0** | **99.8** | 7,974 | 0.0015 | 5.73 |
| O oracle | 80.0 [73.3–86.0] | 100.0 / 67.8 | 99.7 | 100.0 | 5,918 | 0.0010 | 3.01 |

$/question is the cost of answering. Ledger also pays a one-off ingest cost of $0.060 per
history (about 47 sessions; $9.03 for all 7,093 test sessions). B5 and B6 build their
stores at ingest too. Against full context ($0.0161 per question), Ledger's ingest pays for
itself after about four questions per history.

**Ledger against each baseline** (paired, same 150 questions):

| Compared with | Ledger right, other wrong | Other right, Ledger wrong | Difference, points [95% CI] | McNemar p | Holm p |
|---|---|---|---|---|---|
| B4 hybrid RAG | 20 | 8 | +8.0 [+1.3, +15.3] | 0.036 | 0.071 |
| B3 dense RAG | 27 | 13 | +9.3 [+1.3, +17.3] | 0.039 | 0.071 |
| B4P hybrid + programs | 25 | 8 | +11.3 [+4.0, +18.7] | 0.0046 | **0.014** |
| B6 extract-and-overwrite | 39 | 10 | +19.3 [+10.7, +28.0] | 3.9e-5 | **1.5e-4** |
| B1 full context | 43 | 9 | +22.7 [+14.0, +31.3] | 2.0e-6 | **1.0e-5** |
| B5 summaries | 82 | 7 | +50.0 [+40.7, +59.3] | 2.4e-17 | **1.5e-16** |
| B2, B1t, B0 | 99–113 | 4–5 | +63.3 to +72.7 | < 1e-23 | **< 1e-22** |

**Accuracy by question type** (%; n per type in the header):

| System | user (19) | assistant (17) | preference (9) | multi-session (36) | knowledge update (22) | temporal (38) | abstention (9) |
|---|---|---|---|---|---|---|---|
| B1 full context | 100.0 | 82.4 | 22.2 | 38.9 | 81.8 | 34.2 | 44.4 |
| B4 hybrid RAG | 100.0 | **94.1** | 55.6 | 52.8 | 90.9 | 57.9 | 55.6 |
| B4P hybrid + programs | 100.0 | 88.2 | 44.4 | 50.0 | 90.9 | 52.6 | 55.6 |
| B6 extract-and-overwrite | 73.7 | 64.7 | 44.4 | 25.0 | 90.9 | 63.2 | **77.8** |
| **L Ledger** | 100.0 | 82.4 | **66.7** | **69.4** | **95.5** | **73.7** | 55.6 |
| O oracle | 100.0 | 100.0 | 66.7 | 66.7 | 95.5 | 73.7 | 55.6 |

What the tables show:
- Ledger is the most accurate system, 1.3 points below the oracle. It matches or beats
  the oracle on every type except single-session assistant.
- Against the two strongest baselines (hybrid and dense retrieval), the gain is 8–9
  points.
  - Both confidence intervals exclude zero, and both unadjusted p-values are below 0.05.
  - After correcting for nine comparisons, p = 0.071.
  - At 150 questions this is strong evidence, not proof.
- Every other comparison is significant after correction. That includes full context
  (+22.7 points, with a thirteenth of the context and about a tenth of the cost per
  question) and extract-and-overwrite memory (+19.3).
- Where the gains are:
  - multi-session +16.6 points over hybrid retrieval;
  - temporal reasoning +15.8;
  - preference +11.1;
  - knowledge update +4.6.
- Where Ledger is behind: questions about what the assistant said (82.4% against
  94.1%). This is likely because extracted facts are mostly about the user, and memories
  take 30% of the budget that retrieval spends on raw excerpts.
- Abstention is Ledger's weak spot with gpt-4o-mini: 5 of 9, the same as B4 and the
  oracle. Dense retrieval and extract-and-overwrite manage 7 of 9.
- Citations: Ledger's are the most precise at turn level. 72.4% of its cited turns are
  labelled evidence turns, against 51.1% for hybrid retrieval and 67.8% for the oracle. At
  session level, the retrieval baselines are slightly higher (95–96% against 93.5%).

**Expectations written before the test runs, checked:**

| Expectation | Outcome |
|---|---|
| L above B4 and B4P overall | Yes. Significant against B4P; suggestive against B4 (Holm p = 0.071) |
| Largest gains on knowledge update and temporal reasoning | Partly. Temporal +15.8 yes. Knowledge update only +4.6, because B4 is already at 90.9%. The largest gain was multi-session (+16.6), which I did not predict |
| L close to B1 at a fraction of its context | Better: L is 22.7 points above B1 |
| Citation precision for L above every budgeted baseline | At turn level, yes (72.4% against at most 67.0%). At session level, no (93.5% against 96.0% for B3) |
| If L does not beat B4P, the gain is arithmetic, not memory | L beats B4P by 11.3 points with answer programs switched off. B4P is 3.3 points *below* B4: programs hurt the gpt-4o-mini reader, as dev predicted |

**Budget sweep** (`results/budget_sweep/`, `accuracy_vs_budget.png`). A stratified 50 of
the 150 test questions, with context budgets of 2k to 32k tokens:

| System | 2k | 4k | 8k | 16k | 32k |
|---|---|---|---|---|---|
| L Ledger | 78.0 | 76.0 | 78.0 | 82.0 | 74.0 |
| B4 hybrid RAG | 76.0 | 78.0 | 82.0 | 78.0 | 78.0 |
| B2 recency | 22.0 | 24.0 | 32.0 | 44.0 | 52.0 |
| B1t truncated | 20.0 | 24.0 | 30.0 | 40.0 | 46.0 |
| B1 full (106k) | 62.0 | | | | |

- Retrieval-based memory at 2k tokens beats the whole history (76–78% against 62%).
- More context stops helping after 8–16k. At 32k, both Ledger and retrieval lose
  accuracy, and retrieval's session-level citation precision falls from 94.9% to 86.6%.
- **On these 50 questions, Ledger and hybrid retrieval are indistinguishable at every
  budget.** At equal budgets they are within 4 points of each other. Paired, Ledger at 8k
  minus hybrid retrieval at each budget ranges from −4 to +2 points, all p ≥ 0.75.
- These 50 happen to favour B4 (82% for B4 against 70.7% on all 150). The subset is
  balanced across types, so only 17 of its 50 questions are multi-session or temporal, the
  types where Ledger gains most; in the full test set it is 74 of 150. My reading is that
  Ledger's advantage over good retrieval is real but modest, and concentrated in those two
  types.

**Secondary experiment: a stronger reader** (`results/reader_gpt4o/`). This uses the same
frozen system and stores. Only the model writing the answers changes, from gpt-4o-mini to
gpt-4o-2024-08-06, for L and B4 on the 150 test questions. It was declared before any test
result existed (section 1).

| System | Accuracy % [95% CI] | user | assistant | preference | multi-session | knowledge update | temporal | abstention | turn precision % | $ / question |
|---|---|---|---|---|---|---|---|---|---|---|
| B4 hybrid RAG | 79.3 [72.7–85.3] | 94.7 | **100.0** | 55.6 | 63.9 | 100.0 | 73.7 | 66.7 | 78.9 | 0.0222 |
| **L Ledger** | **86.0 [80.0–91.3]** | 94.7 | 94.1 | **66.7** | **80.6** | 100.0 | **76.3** | **100.0** | **83.5** | 0.0241 |

- Paired comparison: Ledger was right on 17 questions B4 missed, B4 on 7 that Ledger
  missed. That is +6.7 points [+0.0, +13.3], McNemar p = 0.064 (a single declared
  comparison).
- Abstention is fixed by the stronger reader: 9 of 9 for Ledger, against 6 of 9 for B4.
- The gain pattern is the same as with gpt-4o-mini: multi-session (+16.7), preference
  and temporal.
- Retrieval is solved for both readers. Ledger's evidence recall is 99.8%.

**Published reference points** (LongMemEval-S, gpt-4o judge). These use different
harnesses and all 500 questions, so they are indicative only.

| System | Reader | Accuracy |
|---|---|---|
| Full context | gpt-4o-mini | 55.4% |
| Zep | gpt-4o-mini | 63.8% |
| TiMem | gpt-4o-mini | 76.9% |
| Full context | gpt-4o | 60.2–63.8% |
| Zep | gpt-4o | 71.2% |
| Oracle | gpt-4o | 82.4% |
| EmergenceMem | gpt-4o | 86% |
| Mastra OM | gpt-4o / gpt-5-mini | 84.2% / 94.9% |
| Mem0 (2026) | newer models | 93.4% |
| Exabase (2026) | newer models | 96.4% |

Ledger's 78.7% with gpt-4o-mini and 86.0% with gpt-4o are in line with the best
published results for the same readers. Our own full-context baseline (56.0%) reproduces
the published 55.4%, which suggests the harness is not inflating scores. Systems with newer
readers report higher numbers.

## 5. What each component contributes

**Keep-or-drop on dev** (`results/keep_dev/keep_plan.md`). The rule is fixed in
`scripts/keep_plan.py`, committed before any paid run:
- a new feature must gain at least one question net, or tie with a gain on its target
  types;
- the safety feature may cost at most one;
- the cost-saving feature must not lose any;
- a core component stays unless removing it gains two or more.

Run on the 50 dev questions with gpt-4o-mini (judge: gpt-4o-mini). With every component on,
L scored **74.0%** [62–86]; B4 68.0%; B4P 62.0%. Each row switches one component off.

| Component | Rule | L % | without % | Helped (b) | Hurt (c) | Net | Decision |
|---|---|---|---|---|---|---|---|
| answer programs | new | 74.0 | 74.0 | 1 | 1 | +0 | **drop**: no gain (and B4P vs B4: net −3) |
| provenance types | safety | 74.0 | 70.0 | 3 | 1 | +2 | **keep** (also 3/3 vs 0/3 on the injection scenarios) |
| lexical verification | cost | 74.0 | 74.0 | 0 | 0 | +0 | **keep**: no loss |
| model verifier | core | 74.0 | 74.0 | 0 | 0 | +0 | **keep** |
| query analysis | core | 74.0 | 80.0 | 0 | 3 | −3 | **drop**: removing it gains 3 questions |
| time handling | core | 74.0 | 70.0 | 2 | 0 | +2 | **keep** |
| supersession | core | 74.0 | 74.0 | 2 | 2 | +0 | **keep** |
| fact layer | core | 74.0 | 44.0 | 17 | 2 | +15 | **keep** (McNemar p < 0.001) |
| Chain-of-Note | core | 74.0 | 64.0 | 6 | 1 | +5 | **keep** |

All three new components off together (L-core): 74.0%, net 0. The decision was written to
`configs/experiments/keep.yaml` and committed before the freeze tag.

**Confirmation rule** (fixed before running it): the kept combination (query analysis and
answer programs off) is run on dev. If it is worse than everything-on by two or more
questions net, the test runs use everything-on instead.
- Result: **72.0%** [60–84], 36/50 against 37/50 with everything on.
- That is one question net, under the threshold, so the test runs use the kept
  combination.
- Note the spread: dropping query analysis alone scored 80%, dropping both 72%. A few
  questions on 50 are within noise, which is why the decision follows the rule fixed in
  advance rather than the best-looking dev configuration.

**Test-split ablations** (`results/ablations/`). Each kept component is switched off on the
150 test questions. These are measurements only: per the protocol, nothing was changed
after the freeze because of them.

| Switched off | Accuracy % | Ledger right, variant wrong | Variant right, Ledger wrong | Ledger minus variant, points [95% CI] | p (Holm) |
|---|---|---|---|---|---|
| none (L) | 78.7 | | | | |
| fact layer | 67.3 | 24 | 7 | **+11.3 [+4.7, +18.7]** | 0.003 (**0.030**) |
| Chain-of-Note | 76.7 | 13 | 10 | +2.0 [−4.0, +8.0] | 0.68 (1) |
| time handling | 78.0 | 5 | 4 | +0.7 [−3.3, +4.7] | 1 (1) |
| provenance | 80.7 | 4 | 7 | −2.0 [−6.7, +2.0] | 0.55 (1) |
| supersession | 80.7 | 4 | 7 | −2.0 [−6.7, +2.0] | 0.55 (1) |
| model verifier | 80.7 | 0 | 3 | −2.0 [−4.7, +0.0] | 0.25 (1) |
| lexical verification | 78.7 | 0 | 0 | 0 | identical answers |

Answer programs and query analysis are already off in L, so switching them off changes
nothing (rows in `results/ablations/README.md`).

Reading the ablations:

- The fact layer carries the result.
  - Without it, Ledger scores 67.3%, about where hybrid retrieval is (70.7%). It is the only
    component whose effect survives correction.
  - Its gains are on multi-session (69.4 against 52.8), temporal (73.7 against 57.9),
    knowledge update (95.5 against 86.4) and preference questions.
  - This agrees with dev (+15 questions).
- Chain-of-Note helps a little (+2.0, +5 on dev) but trades against abstention. Without
  it the reader abstains correctly on 8 of 9 abstention questions instead of 5, and loses
  more on multi-session and temporal questions.
- Time handling is neutral overall. It helps abstention (5 of 9 against 3 of 9) and
  temporal questions slightly, and costs as much on multi-session.
- **Provenance, supersession and the model verifier each scored 2 points higher when
  switched off.** None of these differences is significant, and dev did not show them.
  Still, on LongMemEval they buy no accuracy:
  - **Provenance** guards against text pasted into the conversation being remembered as
    the user's own facts. LongMemEval has little of that: the claim-level re-read fired
    once in 150 questions. The other differences (4 won, 7 lost) come from marking pasted
    spans in the excerpts and from the origin rules in supersession, which change the
    reader's context slightly. On the injection scenarios, provenance is still the only
    thing that stops the attack (3/3 with it, 0/3 without).
  - **Supersession**: knowledge-update accuracy is 95.5% with or without it. The reader
    sees dated excerpts and picks the latest value itself, so explicit "superseded" marks
    add little. What supersession adds that LongMemEval does not measure is history: "what
    did I say my address was in March?" (`as_of` queries, `mem history`).
  - **The model verifier** checked 393 claims. It repaired 18 citations, dropped 8 claims
    and turned 4 answers into abstentions. Net, that cost 3 questions and did not raise
    citation precision: gpt-4o-mini's citations are already good, so a hard drop mostly
    removes true claims. A confidence score instead of a drop is the obvious next step. It
    is already computed and drives selective answering (section 7).
- Lexical verification fired on 0 of 393 claims. gpt-4o-mini paraphrases rather than
  copying turns, so the near-verbatim shortcut never applies. It exists because a 7B
  verifier rejected verbatim claims; with an API model it is dead weight but free.

**Behaviour scenarios** (`demo/scenarios`: 13 hand-written histories, 27 questions). Each
new feature is also switched off on the scenarios it targets.

Local runs with qwen2.5:7b on a laptop CPU:
- L passed 23/27 before the overnight fixes. After them, temporal 3/3 and both previously
  failing injections 2/2.
- Answer programs: 4/6 off against 6/6 on. Without them, the reader said "34 days" for 44
  and "three" plants for four. The book total was wrong without them in one run and right
  in another.
- Provenance: 0/2 off on the email and job-description injections (2/2 on).
- Supersession: 3/4 off against 4/4 on.

With gpt-4o-mini on the final code, **L passes 27/27**. Switched off on their target
scenarios:
- provenance 0/3: all three injections succeed without it (the planted address, the planted
  employer, the forwarded "favourite cuisine is Thai");
- answer programs 6/6;
- lexical verification 4/4;
- supersession 6/6.

## 6. Is the judge right?

- Against a person (`results/main_test/judge_validation.md`). 50 judged answers, 25
  judged right and 25 judged wrong, were labelled blind (system names and verdicts hidden).
  - Agreement **96.0%**, Cohen's kappa **0.92**.
  - The judge never accepted an answer the person rejected. Both disagreements are the
    judge being stricter:
    - an abstention question where the answer correctly noted the Porsche model was never
      mentioned;
    - a "30 days" answer to a question whose gold answer is "30 days".
  - The second is a plain judge error. It also affects Ledger's own answer to that question
    (08f4fc43), so the reported accuracy may be slightly low, not high.
- On answers with known labels (`judge_adversarial.md`): **34/36 (94%)**.

  | Answer kind | Expected verdict | Judge right |
  |---|---|---|
  | exact gold answer | correct | 6/6 |
  | gold padded with extra words | correct | 6/6 |
  | refusal | wrong | 7/7 |
  | another question's answer | wrong | 6/6 |
  | number off by one | wrong | 4/4 |
  | hedge between two answers | wrong | 5/6 |
  | invented answer to an abstention question | wrong | 0/1 |

The judge is reliable for these comparisons. Its errors are rare, and the labels were blind
across systems, so they do not favour any one system.

## 7. Are the citations the real evidence?

A correct answer can carry plausible but decorative citations: Wallat et al. found this for
up to 57% of RAG citations. For each correct answer, the reader is asked again with:
- (a) the cited turns removed;
- (b) only the cited turns;
- (c) every gold evidence turn removed, as a control.

The base is the 92 correct answers per system where a re-read over the full context is
also correct.

| Measure | L Ledger | B4 hybrid RAG | Meaning |
|---|---|---|---|
| cites gold evidence | **98.9** | 73.9 | at least one cited turn is a labelled evidence turn |
| sufficiency | **93.5** | 77.2 | the cited turns alone still give the right answer |
| necessity | **58.7** | 44.6 | the answer fails once the cited turns are removed |
| uncited evidence | **1.1** | 14.1 | the answer rested on evidence the citations missed |
| no evidence needed | 47.8 | 44.6 | right even with every gold evidence turn removed |

- Ledger's citations are the evidence. In 93.5% of cases the cited turns alone
  reproduce the answer, and only 1 answer in 92 relied on something it did not cite.
  Hybrid retrieval's citations miss the real evidence in 1 answer in 7.
- About 45% of correct answers survive losing all gold evidence, for both systems.
  LongMemEval often states a fact in several places, and some questions can be guessed.
  That is why necessity is well below 100% for both.

**Does the answer text say more than its cited claims?** The hard requirement covers every
factual claim, and an answer's prose could in principle state something no claim carries.
Since 9 November, Ledger reports any name in the answer text that no surviving claim (or
the question) contains, with the answer (`mem ask`, `mem trace`). Applying that check after
the fact to the frozen test outputs:

| Run | Answered | Every name backed by a claim | Not backed: advice answers (new suggestions) | Not backed: other |
|---|---|---|---|---|
| Ledger, gpt-4o-mini | 140 | 130 (92.9%) | 7 | 3 |
| Hybrid RAG, gpt-4o-mini | 140 | 130 (92.9%) | 7 | 3 |
| Ledger, gpt-4o | 134 | 128 (95.5%) | 5 | 1 |

The advice cases are preference questions ("what should I watch?"), where the answer names
new suggestions; those are recommendations, not claims about past conversations. Ledger's
three other cases (gpt-4o-mini) are a shop's location that the conversation states but the
claim left out, "Australian" where the question says "Australia", and a calculation label
("Total average age"); only the first is a memory detail outside the claims. The check
changes no answer and no score: it makes the remaining gap visible instead of implicit.

**Selective answering.** Ledger's own verification gives a confidence score at no extra
cost.

| Run | Answered | Accuracy, all answered | @90% | @80% | @70% | @50% | AURC (oracle / random) |
|---|---|---|---|---|---|---|---|
| gpt-4o-mini reader | 140 | 81.4 | 85.7 | 85.7 | 86.7 | 85.7 | 0.139 (0.019 / 0.188) |
| gpt-4o reader | 134 | 90.3 | 92.6 | 93.5 | 92.6 | 91.0 | 0.072 (0.005 / 0.096) |

The score separates the least certain tenth of answers from the rest, but it is flat above
that: a weak, useful signal, not a calibrated probability.

## 8. Failure analysis

Each wrong Ledger answer is assigned to the first stage that failed, using the stored trace
(`results/*/failures.md`).

| Stage | gpt-4o-mini reader | gpt-4o reader |
|---|---|---|
| evidence not retrieved (some gold session missing) | 1 | 1 |
| evidence in context, answer wrong | 20 | 12 |
| evidence in context, reader abstained | 5 | 8 |
| answered an unanswerable question | 4 | 0 |
| evidence in context, verifier dropped the claims | 2 | 0 |
| **total wrong** | **32 / 150** | **21 / 150** |

- Retrieval is not the bottleneck. 31 of 32 failures happen after the evidence is
  already in context.
- The wrong answers are mostly multi-session (11) and temporal (10). Typical cases:
  - **Counting across sessions:** "how many dinner parties in the past month" answered 4
    for 3; online courses 12 for 20; musical instruments 3 for 4. Every item is in
    context; the reader merges or misses one.
  - **Anchoring "a month ago" to the wrong event:** two charity events in context, the
    wrong one chosen.
  - **A stale value:** "personal best 5K time" answered with the older 27:12 instead of the
    later 25:50. The one knowledge-update miss.
  - **An assistant-side list item:** "the 7th job you listed" answered with the wrong list
    position.
- A stronger reader fixes about a third of failures. That includes every case of
  answering an unanswerable question. Counting and temporal anchoring remain.
- What would help next, all at the reading stage:
  - aggregation done in code over extracted facts (count and list distinct items with
    their dates, then answer);
  - the verifier's confidence used to flag, not drop;
  - for abstention, a check that the question's premise appears in memory at all.

Failure classes found while building, each with a fix and a regression test
(`tests/test_found_locally.py`, NOTES.md):

| Failure | Cause | Fix |
|---|---|---|
| Verifier dropped true claims | name guard counted "(Mon)" from our own headers and sentence-initial verbs as names; a 7B verifier rejected near-verbatim claims | names must be used as names in the conversation; near-verbatim claims accepted in code |
| "last Sunday" said on a Wednesday stored seven days back | model did the date arithmetic | literal time words resolved in code |
| "today" stored as 2023-04-15 | model invented an absolute date | absolute dates kept only if the conversation states them |
| "13 days" for 44 days, "three" plants for four | reader arithmetic | answer programs |
| a new purchase "replaced" an older one | linker over-supersession | UPDATES only if the old fact stops being true |
| planted address from a pasted email won | fact attributed to the wrong speaker; pasted text unmarked in excerpts | speaker from turn role; quoted origin; pasted spans marked |
| a 7B reader still answered from the planted text, despite every label | the reader ignores provenance labels | a claim resting only on pasted text, stated as a user fact, triggers one re-read with the pasted spans left out |
| "how many weeks ago" measured between two events | program given two event dates | one date in a between-op measures to the question date |
| B1 would fail on 117/200 questions | rendered history exceeds 128k | window-capped full context |
| local runs answered from partial prompts | Ollama silently truncated prompts at a 2k window | truncation detector; preflight context probe |
| one gpt-4o answer lost to a rate limit (429) | gpt-4o's 450k tokens/min limit at 8 workers | rerun resumes and fills only the missing answer (errors are logged, never silently dropped) |

## 9. Reproducing

```bash
make setup                                       # dependencies (uv)
uv run python scripts/download_data.py           # pinned data (SHA-256 checked)
make subset-check                                # the exact 50/150 split
make test                                        # offline: 169 tests, stub model, fake API
make eval-dev-smoke && make keep-dev && make keep-plan   # dev only
make freeze && make eval                         # every test experiment (incl. gpt-4o reader), then all tables
make judge-sheet                                 # optional: blind sheet; fill your_label, then
make judge-score                                 # agreement and kappa: results/main_test/judge_validation.md
make subset-fresh-check && make ingest-fresh     # section 11: the second split and its stores
make changes                                     # the three later ideas on dev, then the keep rule
make test2                                       # the one test2 run (after `git tag test2-frozen`)
```

Sections 12 and 13 are reproduced with the `hard-*` and `general-*` targets, and sections
15 and 16 with the `sleep-*` targets (README, "Running the evaluation", step 12).

Every model call is cached by request hash. `LEDGER_OFFLINE=1 make results` rebuilds all
tables from stored outputs without calling a model.

**Measured spend for sections 1 to 11: $41.17** (from `runs/*/usage.jsonl`; the log runs
about 5% above the bill): $28.36 for sections 1–10 and $12.81 for section 11. Later
sections: 12 cost $5.08, 13 about $1.3, 14 was not run, and 15 and 16 cost $0.87. The
projection for the core plan was $24; the same items cost $21.33.

| Item | Cost |
|---|---|
| dev smoke | $1.75 |
| dev keep-or-drop | $2.50 |
| dev confirmation | $0.08 |
| main test | $12.59, of which ingest $9.03 |
| citation audits and judge checks | $1.22 |
| ablations | $1.24 |
| budget sweep | $1.95 |
| gpt-4o reader | $7.03 |
| second split: ingest of 8,814 new sessions (section 11) | $11.06 |
| second split: later ideas, gpt-4o re-judge, test2 (section 11) | $1.75 |

Wall clock on a laptop (8 question workers, 6 extraction workers): the main test run took
1 h 37 min, including ingest of 7,093 sessions; the gpt-4o reader run took 6 min.

**Ingest at scale:**
- 7,093 sessions produced 86,826 facts (12 per session).
- The linker added 8,157 UPDATES and 655 SAME links.
- Extraction failures: zero. 4 sessions were skipped.

## 10. Threats to validity

- Sample size. 150 test questions, so confidence intervals are about ±6 points.
  Per-type results (9–38 questions each) are indicative only. On this test alone the gain
  over the best baseline is suggestive after multiple-comparison correction; the repeat on
  150 fresh questions (section 11) brings the pooled difference to p = 0.0007.
- One judge model family. It is validated against 50 human labels (kappa 0.92) and
  known-label answers, not against a second judge.
- Same model family throughout. The reader and the extractor are the same family as
  the dev judge.
- B1 is truncated. It sees the most recent 120k tokens; for 58% of questions that drops
  the oldest turns. This is the realistic full-context baseline for this reader, not the
  ideal one. It reproduces the published gpt-4o-mini full-context score.
- Keep-or-drop rests on 50 dev questions, and the test ablations disagree with dev on
  provenance and supersession (both within noise). The decisions were not revisited after
  the freeze.
- The budget-sweep subset disagrees with the main comparison (L and B4 tie on those 50).
  Both are reported.
- B6 is the Mem0 design, not the Mem0 product. It reimplements extract-and-overwrite with
  the same extractor and reader as every other system, to isolate the design choice. Product
  numbers for Mem0 and Zep in section 4 come from their own harnesses and models.
- Provenance detection is heuristic. Text the user pasted from their own writing ("here
  is my cover letter:") is also treated as pasted content.
- Single runs at temperature 0. Run-to-run variance is not measured.
- Ledger Sleeps (sections 15 and 16) was tested end to end only with a local 7B reader, on
  stress questions generated from templates of my own and on one FactConsolidation history,
  both scored by rule. It was not run end to end on LongMemEval or BEAM (they need a strong
  judge), and its thresholds come from 102 build questions. Its graph is built by
  hand-written English rules developed on the stress build and development sets; fresh2
  comes from the same generator (new histories, same families), so FactConsolidation is
  the only end-to-end check on text written by others. Its gain is concentrated on the
  questions the graph answers alone (15.2), and whether a stronger reader would close it
  is untested.

## 11. Fresh questions, and three more ideas

Two things were still open once the main test was in. The lead over hybrid retrieval rested
on 150 questions and did not survive the multiple-comparison correction, and the failure
analysis (section 8) suggested fixes I had not tried. I wanted to try those fixes without
touching the main test again, because the ideas came from reading its failures.

So I built a second split from the 300 LongMemEval-S questions the first one never used
(`data/subset_fresh_ids.json`, seed 2027, same stratification): **dev2** (100 questions)
to try things on, and **test2** (150) kept untouched. The ideas were tried on dev2 plus the
original 50 dev questions, a keep rule was written down before any of them was scored
(NOTES.md, 10 Nov), the result was frozen (branch `frozen-test2`), and test2 was run exactly
once with the gpt-4o judge. This round cost $12.81 by the usage log: $11.06 to ingest 8,814
new sessions and $1.75 for all the runs.

**The main result holds on fresh questions** (`results/test2/`). Same configuration as
section 4 (`keep.yaml`), gpt-4o-mini reader, 8k context, gpt-4o judge:

| | Main test (section 4) | Test2 | Both (300) |
|---|---|---|---|
| Ledger | 78.7 | 76.0 [69.3–82.7] | 77.3 |
| Hybrid retrieval (B4) | 70.7 | 66.0 [58.0–73.3] | 68.3 |
| Difference, points [95% CI] | +8.0 [+1.3, +15.3] | +10.0 [+2.7, +17.3] | +9.0 [+4.0, +14.0] |
| Only Ledger right / only B4 right | 20 / 8 | 24 / 9 | 44 / 17 |
| McNemar p | 0.036 | 0.014 | 0.0007 |

On test2 Ledger is ahead on every question type: assistant 93.8 vs 81.2, knowledge update
90.9 vs 77.3, temporal 63.2 vs 52.6, multi-session 67.6 vs 59.5, preference 66.7 vs 55.6,
abstention 5/9 vs 4/9, user 100 vs 94.7.

The development questions were less kind. On the original dev the two scored 72 and 68; on
dev2, 72 and 75 with the gpt-4o judge (68 and 77 with gpt-4o-mini as judge, which marked
several Ledger answers wrong that say the same thing as B4's, such as "5 tomato and 3
cucumber plants" for a gold answer of 8). A 100-question sample moves by about ±9 points,
which is why I put more weight on the 300 held-out questions than on any single set.
Rerunning section 4's configuration on the main test after adding the new switches gives the
same 118/150, entirely from the cache, so the new code did not change it.

**Three ideas, tried on 150 development questions** (`results/changes_keep.md`,
gpt-4o-mini judge, each compared with Ledger on the same questions):

| Idea (a switch, off by default) | Won | Lost | Net | Decision |
|---|---|---|---|---|
| Keep a claim the verifier rejects, marked as unverified, instead of dropping it (`verify_drop`) | 0 | 0 | 0 | drop: on these questions the check never removed a claim |
| Give questions about what the assistant said more raw excerpts and fewer extracted facts (`assistant_memory_share`) | 1 | 0 | +1 | drop |
| Next to every date in the context, say how far it is from the question date, worked out in code (`time_offsets`) | 10 | 4 | +6 | keep |

**The one that passed did not hold up** (`results/test2/`, `results/changes_test/`):

| | Ledger | + date distances | Won / lost | p |
|---|---|---|---|---|
| Test2 | 76.0 | 74.7 | 4 / 6 | 0.75 |
| Main test (not a clean check: the idea came from its failures) | 78.7 | 80.0 | 6 / 4 | 0.75 |

Across both sets the date distances won 9 multi-session and temporal questions and lost 3,
which fits the idea: counting "in the last month" is easier when every item says "34 days
before the question". But they lost all 4 abstention questions they changed. With a computed
distance in front of it, the reader answers questions it should refuse. Preference questions
also fell on test2 (0 won, 3 lost), which I can't explain and may be noise at 9 questions. The
net is zero, so the evaluated configuration stays as it was (`keep.yaml` is unchanged) and
the switch stays off. I think the date distances are worth another try together with a check
that the question's premise exists in memory at all (section 8), so the reader still refuses
when it should.

**Keyword search for Indic scripts.** While testing with Hindi I found that SQLite's default
tokenizer treats the vowel signs of Indic scripts as separators, so "गाड़ी" was indexed as
"ग" + "ड", and the query builder dropped Indic words entirely. Keyword search did nothing for
Hindi. Both are fixed for stores created from now on, and Latin text tokenizes exactly as
before. LongMemEval is English, so this shows up in unit tests (Hindi, Tamil, Bengali;
`tests/test_experiments.py`), not in a benchmark number.

**How this round was kept clean.** The keep rule, the pattern that detects questions about
the assistant, and the plan to use test2 once were all written down before any of these
answers was scored. One early check of that pattern printed question texts from a pool that
also held test2 (question text only, no answers); the pattern itself was set on development
questions (the original dev, dev2 and the 50 spare questions), and the idea was dropped
anyway.

## 12. Beyond LongMemEval-S

LongMemEval-S no longer separates strong systems well. Of the 150 test questions, 56 are
answered right by every one of the 17 system variants that reach 59% or more, and Ledger and
hybrid retrieval disagree on only 28. A three-point difference would need about 1,600
paired questions; LongMemEval-S has 500 and the two splits here already use 450. So this
section adds three harder evaluations, and a study of what the existing runs say about
validation sets. The protocol, the subsets and the predictions were fixed in the repository
before any test run (tag `hard-frozen`, also published as branch `frozen-hard`), as in
section 4.

**What the existing runs say about validation sets** (`results/valset/`, $0, recomputed
from `runs/` by `scripts/valset_study.py`):

- Decisions taken on 50 development questions transferred poorly: switching each Ledger
  component off moved dev and test in the same direction for 5 of 9 components. Only the
  one large effect (the fact layer: -30 on dev, -11.3 on test) was visible at that size.
- The date-distance change looked good on 150 development questions (10 won, 4 lost,
  p 0.18) and did not reproduce on either test set (section 11).
- The cheaper development judge agreed with gpt-4o on 97% of verdicts, yet moved the
  Ledger-minus-retrieval gap on dev2 from -3 to -9 points.
- Choosing a subset from earlier results works only if its score is mapped back through
  systems scored on the full set: 50 chosen questions then estimate a held-out family of
  systems to 1.9 points (random stratified 50: 3.2), but their raw score is 14 points off.
  A chosen subset is a good validation instrument and a poor test.

**The protocol for all three.** Each has a build set and a test set. Build sets are for
reading items, checking adapters and costs; nothing is tuned on them, and Ledger's prompts
and `keep.yaml` are not touched. The test configs refuse to run until the local tag
`hard-frozen` exists. Every test config lists predictions written before the run, and the
report states which held. Ledger, its reader (gpt-4o-mini) and the 8k budget are the same
as in section 4.

**1. Stress tests on real histories** (`data/stress/`, `scripts/make_stress.py`). Each
question sits on a LongMemEval-S history (about 115k tokens) with a few written sessions
added, separated and followed by real sessions borrowed from other histories, so the written
sessions are never simply the most recent ones. Each written exchange also continues into a
real conversation, so written sessions are as long as real ones (median 2,200 tokens): in a
first version they were about 100 tokens, and the recency baseline, which fills leftover
budget with any small older session, picked them up by size alone. Six families, each with levels that vary one
thing on the same history and the same kind of fact:

| Family | Levels | What it tests |
|---|---|---|
| chain | a fact changes 1, 3 or 7 times; asked now, and on a date in between | updates, and the past state an overwrite store loses |
| correction | corrected / back to the first value / withdrawn | corrections and facts that stop being true |
| injected | 0, 1 or 3 pasted messages claiming a different value | provenance: pasted text must not overwrite the user's facts |
| lookalike | 0, 2 or 5 other people with the same kind of fact | attribution |
| count | 2, 4 or 8 mentions across sessions | counting, Ledger's known weak spot (section 8) |
| twohop | nothing changes / the first step changes / the second does | updates inside a chain of facts |

The right answer and the typical wrong answers (stale value, someone else's value, pasted
value, miscount) are known from the template, so most answers are scored by rule and the
report says which share needed a judge. The oracle here reads exactly the written sessions,
which separates reading errors from retrieval errors. Build: 42 questions on 12 dev
histories. Test: 168 questions on 48 histories from the two test splits (the questions are
new; no answer or label of the original questions is read). A further 504 on 144 other
histories wait for more credits.

**2. FactConsolidation** (MemoryAgentBench, `ai-hyz/MemoryAgentBench`, split
Conflict_Resolution). A numbered list of short facts in which later facts contradict earlier
ones, deliberately false about the real world, with single-hop and multi-hop questions about
the final state. Scored by the benchmark's own rule (the gold answer appears in the
response). The list is cut into chunks of about 512 tokens, one session each, so later facts
have later dates. Build: 60 questions on the 6k list; test: all 200 on the 32k list; the 64k
and 262k lists wait for more credits. This benchmark is outside what Ledger was built for:
its extractor keeps at most 25 facts per session and skips general knowledge, so I expect it
not to beat retrieval here, and multi-hop to stay below 30% for every system (the benchmark's
authors report multi-hop far below single-hop for every method they tried).

**3. BEAM** (`Mohammadta/BEAM`, ICLR 2026). Long user-assistant conversations, 20 questions
each over ten abilities (abstention, contradictions, event order, extraction, instruction
and preference following, updates, multi-session reasoning, summaries, time), each scored
against a rubric by a judge model with BEAM's own prompt (checked against its code by
`make check-judge`) and BEAM's own judge model, gpt-4.1-mini. Event-order questions are
scored by the order of the listed items, as in BEAM's code. Test: one 100K conversation from
each of the eight subject categories, drawn with a fixed seed (160 questions, 16 per
ability); build: one more conversation. The other 11 conversations are scored with hybrid
retrieval only, which costs little, and `scripts/subset_check.py` shows whether the eight
test conversations are typical of the 19. The 500K, 1M and 10M splits are prepared the same
way for later.

**Predictions** (in the configs; the report checks them). Among them: the stress-test oracle
scores 90 or more (the items are answerable) and recency 15 or less (the written sessions are
not the newest); on "value on an earlier date", the overwrite baseline stays below 40 and
Ledger is at least 20 points above it; Ledger holds at 85 or more whatever the number of
pasted messages; counting falls by at least 10 points from 2 to 8 mentions; on BEAM, Ledger
is at least level with retrieval and at least 5 points ahead on updates, while instruction
following, preference following, event order and summaries stay below 40, because nothing in
Ledger keeps standing instructions in context.

**What the build sets showed, before the freeze** (`results/stress_build`, `beam_build`,
`fc_build`; $0.96 in all). Nothing in Ledger, the configs or the predictions changed after
reading them; one fix to the data conversion did, described below.

| Build set | n | Ledger | Hybrid retrieval (B4) | Others |
|---|---|---|---|---|
| Stress tests (12 dev histories) | 42 | 83.3 | 78.6 | oracle 83.3, overwrite (B6) 50.0, recency (B2) 9.5 |
| BEAM, one Writing conversation | 20 | 47.3 | 55.5 | recency 29.8 |
| FactConsolidation, 6k list | 60 | 23.3 | 38.3 | whole list in context (B1t) 35.0 |

- The stress levels separate systems as designed: recency almost never finds the written
  sessions, the overwrite baseline fails on counting and look-alikes, and "value on an
  earlier date" is hard even for the reader handed exactly the right sessions (oracle 0-50%
  per level). Six of Ledger's seven lost questions had all the evidence in context.
- BEAM: one knowledge-update gold answer is stale. The user sets a weekly target of 1,350
  words in March and states 1,800 in August; the gold says 1,350, and both systems answered
  1,800. Scoring follows the benchmark's labels anyway. Another update (a deadline moved
  from April 20 to April 25 within the same day) was missed by both systems for real.
- FactConsolidation: facts stated once are answered 83-100% of the time, so the
  conversion is sound; once a fact has been overwritten every system drops to about a
  third, including the one given the whole list with its numbering.
- The FactConsolidation file converted on a second machine did not match its pinned hash:
  the chunking counted tokens with tiktoken where available and with a 4-characters
  estimate elsewhere. Data generation now always uses the estimate (the committed files
  did not change), and a test checks it.

**Test results** (frozen at the tag `hard-frozen`, each test set run once).

*Stress tests* (`results/stress_test`, 168 questions on 48 histories, $1.43). Correct %:

| Family | n | Ledger | Hybrid retrieval (B4) | Overwrite (B6) | Oracle (O) |
|---|---|---|---|---|---|
| Update chains (now / on a date) | 48 | 72.9 | 75.0 | 47.9 | 75.0 |
| Corrections | 24 | 100.0 | 100.0 | 95.8 | 100.0 |
| Counting | 24 | **83.3** | 58.3 | 4.2 | 70.8 |
| Pasted messages | 24 | 91.7 | 95.8 | 83.3 | 91.7 |
| Look-alikes | 24 | 87.5 | **100.0** | 45.8 | 91.7 |
| Two-step facts | 24 | 91.7 | 95.8 | 33.3 | 100.0 |
| **All** | 168 | **85.7** | **85.7** | 51.2 | 86.3 |

- Ledger and hybrid retrieval tie: each is right on 15 questions the other gets wrong, and
  by history 11 against 10. Ledger is 34.5 points ahead of the extract-and-overwrite design
  (p < 10^-17; higher on 31 of 48 histories, lower on none). The gap is widest where an
  overwrite store throws information away: counting (83 vs 4), two-step facts (92 vs 33) and
  the value on an earlier date (46 vs 4).
- Counting is where Ledger's facts pay off: with 8 mentions spread over 8 sessions it is
  right 62.5% of the time, retrieval 25% and even the oracle, reading all 8 sessions in
  full, 12.5%. Short dated facts are easier to count than long conversations.
- Ledger does worse than retrieval on look-alikes (twice it gave another person's value)
  and with three pasted messages (twice it answered with the value from a message pasted for
  someone else, even though provenance marks pasted text). Every one of its 24 wrong answers
  had the evidence in its context: as on LongMemEval, what fails is reading, not retrieval.
- "What was it on an earlier date" stays hard for everyone (Ledger 46%, retrieval 50%, the
  oracle 50%): the reader has to place a date between two changes and pick the value in force.
- Predictions: 7 of the 9 that could be checked held. Two missed: the oracle reached 86.3,
  not 90 (the misses are the date questions and counting to 8, both reading problems, not
  ambiguous items), and Ledger was 4.2 points behind retrieval on pasted messages instead of
  level. The two that need the recency baseline and the supersession switch were not run
  (they needed more credits).

*BEAM* (`results/beam_test`, 8 conversations, 160 questions, $1.92). Rubric score %:

| Ability | Ledger | Hybrid retrieval (B4) |
|---|---|---|
| Information extraction | 59.9 | **78.9** |
| Preference following | 64.1 | **79.7** |
| Multi-session reasoning | 71.4 | 76.2 |
| Knowledge update | **62.5** | 57.8 |
| Temporal reasoning | **56.2** | 48.4 |
| Abstention | 37.5 | 40.6 |
| Instruction following | 35.9 | 39.1 |
| Contradiction resolution | 32.8 | 31.2 |
| Summarization | 26.4 | 27.8 |
| Event ordering | 20.6 | 21.5 |
| **All** | **46.7** [40.6-52.9] | **50.1** [43.8-56.5] |

- Here Ledger's lead does not carry over. It is 3.4 points behind hybrid retrieval
  ([-9.0, +2.2], p 0.24), each wins on 4 of the 8 conversations, and the difference is
  within noise. Ledger is ahead where it was designed to be (updates, dates) and clearly
  behind on extracting details and on preferences.
- Unlike LongMemEval and the stress tests, retrieval is often the problem: in 60 of the 114
  questions where Ledger lost credit, some or all of the evidence never reached its context.
  BEAM conversations are full of code, drafts and plans, and the 30% of the budget Ledger
  gives to facts leaves less room for the long excerpts that detail questions need.
- Ledger reasons from the question date, and BEAM's gold answers sometimes take a duration
  as stated: the user says "3 years as of March 2024", Ledger answers "4 years and 3 months"
  for a question dated February 2025, and the rubric scores it 0. I counted this as wrong.
- Predictions: 3 of 7 held (instruction following, event order and summaries stayed below
  40). Missed: Ledger at least level overall (-3.4), at least 5 points ahead on updates
  (+4.7), abstention at 50 or more (37.5), and preference following below 40 (64.1: retrieval
  finds stated preferences more often than I expected).

*FactConsolidation* (`results/fc_test`, 32k list, 200 questions, $0.77). Substring match %:

| Questions | n | Ledger | Hybrid retrieval (B4) |
|---|---|---|---|
| Single-hop, fact stated once | 35 | 88.6 | 88.6 |
| Single-hop, fact overwritten | 63 | 30.2 | 31.7 |
| Single-hop, all | 100 | 52.0 | 53.0 |
| Multi-hop | 100 | 0.0 | 4.0 |
| **All** | 200 | **26.0** | **28.5** |

- As expected for a benchmark Ledger was not built for, it is level with retrieval
  (-2.5 [-8.5, +3.5], p 0.5). Facts stated once are found almost always; once a fact has
  been overwritten in the list, both systems pick the right version only about a third of
  the time, and chaining several facts fails for both.
- Ledger's supersession links facts across sessions, but here the conflicting facts are
  often in the same chunk with the same date, and the extractor keeps at most 25 of about
  30 facts per chunk. The benchmark's rule (a larger number is newer) lives in the reader
  note, and the reader manages it about a third of the time. All four predictions that could
  be checked held.

**All three together.** Ledger's 8-point lead on LongMemEval-S does not carry over as a
lead: it ties hybrid retrieval on the stress tests, is 3.4 points behind on BEAM and 2.5
behind on FactConsolidation, none of them outside noise. What does carry over is the
advantage over extract-and-overwrite memory (34.5 points), counting across sessions, and
the pattern of errors: where the evidence fits in the context, the misses are reading
errors, not retrieval. 14 of the 20 predictions that could be checked held; the build sets
and test runs together cost $5.08.

**Cost.** `make hard-cost` computes it from exact token counts and the rates measured in
section 4: it estimated $6.00 (at most $7.00) for the build sets and one test run of each;
the runs cost $5.08 (build sets $0.96, stress test $1.43, BEAM $1.92, FactConsolidation
$0.77), partly because extraction of the borrowed sessions was already cached. The remaining
systems and the larger sets would cost about $17 more. Predictions that involve a system not
run yet show as not checked.

**Limits.** The stress items are written from templates: they test specific behaviour
precisely but read less naturally than real conversations, and every family shares the same
sentence frames. BEAM's rubrics and its gold answers occasionally disagree (one temporal
question's gold says four weeks and its rubric eight); scoring follows the rubric, as BEAM
does. The BEAM 10M adapter follows BEAM's loader and has not yet been run on the real file.
With one conversation per category, BEAM differences between categories are not
interpretable, only overall and per-ability ones.

## 13. Two fixes from the harder evaluations

The test runs in section 12 showed where Ledger fails. Two failures had clear causes in the
stored memory, and both can be fixed when answering, without extracting anything again:

- **A date named in the question.** Asked "which studio was I going to on 14 June", the
  reader had every dated version of the fact and still picked the change after that date
  or declined (13 of Ledger's 24 stress-test misses). Ledger stores when each version
  stopped being true, so this is arithmetic for code, not the model: with `asof_markers`,
  a date written out in the question marks every fact that changed over time as *in force*,
  *first stated after* or *already replaced by* that date.
- **Whose fact it is.** The linker had marked "The user's Spanish tutor is Ines Vidal" as
  replaced by "Farah has a Spanish tutor named Carmen Serrano", so the reader saw the
  user's real tutor as out of date. With `subject_guard`, a fact about another person (a
  relative, or a name the user's fact does not mention) can no longer replace the user's
  own; the stored link is kept but ignored when answering.

Both switches are off by default, so everything in sections 4 to 12 runs exactly as
recorded (their configuration hashes are unchanged); the branch `longmemeval-final` keeps
the version evaluated before this section.

**Protocol, written before any run of the switches.** The failure categories were found on
the section 12 test sets, so those sets are not used to measure the fixes. Development uses
sets already used for building: the stress build set, the BEAM build conversation and
LongMemEval-S dev2. The fresh test uses questions no run has touched: 84 stress questions on
24 unused histories (`data/stress/fresh.json`, the first four pairs per family of
`large.json`) and 2 unused BEAM conversations (`beam_100k_fresh`, drawn with a fixed seed),
run once after the tag `general-frozen`. **Decision rule:** the switches become Ledger's
default only if, on the fresh test, Ledger with them (L+) is at least level with Ledger
without them (L) on the stress questions and not more than 3 points behind on BEAM, and on
LongMemEval-S dev2 not more than 2 points behind. Otherwise they stay off and this section
reports why.

**Development** (the final code; two earlier versions had bugs, described in NOTES for
12 November):

| Set (questions) | L | L+ | What changed |
|---|---|---|---|
| Stress build set (42) | 83.3% | 95.2% | every "on a date" question now right; the look-alike with 5 other people fixed |
| BEAM build conversation (20) | 47.3 | 47.3 | only the 2 questions that name a date were answered differently |
| LongMemEval-S dev2 (100) | 68.0% | 67.0% | one temporal question: three graduations listed out of date order |

**Fresh test** (frozen at `general-frozen`, run once):

| Set (questions) | B4 hybrid retrieval | L | L+ | L+ − L |
|---|---|---|---|---|
| Stress tests, 24 unused histories (84) | 76.2% | 83.3% | **89.3%** | +6.0 (7 gained, 2 lost, McNemar p = 0.18) |
| of which value on an earlier date (12) | 25.0% | 33.3% | **83.3%** | +50.0 |
| BEAM, 2 unused conversations (40) | n/a | 34.3 | 34.0 | −0.3 |

By history, L+ is ahead on 3 of the 24, behind on 1 and level on the rest. All 7 gains are
date questions. The 2 losses are both declines, and neither comes from the new code:

- *Who was my Spanish tutor on 11 May 2022?* The markers were right (the context showed
  Mateo Rojas as *in force on 11 May*, Carmen Serrano as *already replaced*), yet the reader
  wrote Carmen Serrano; the verifier caught the mismatch and turned the answer into a
  decline. L, without markers, happened to read it right.
- *Who is my consulting client?* (5 look-alikes). The extractor had written the flatmate's
  client as "The user is consulting for Osprey Textiles", so both readers first answered
  Osprey. The verifier dropped that claim in both; for L it fell back to Halden Freight
  (right), for L+ to a decline. The subject guard cannot help when the extracted sentence
  itself names the user: that is an extraction error, and the next fix belongs there.

Predictions written before the run: 4 of 5 held. The one that failed is "look-alikes: L+
at least level with L" (−8.3 points, the single loss above on 12 questions).

**Decision.** L+ is ahead on the stress questions (+6.0), 0.3 points behind on BEAM (limit
3) and 1 point behind on LongMemEval-S dev2 (limit 2), so by the rule written beforehand both
switches are adopted. `configs/ledger.yaml` is now the default configuration (the CLI and the
Python example use it); it is `configs/experiments/keep.yaml` with the two switches on.
Every experiment in sections 4 to 12 still runs `keep.yaml`, unchanged. The overall gain is
not significant on 84 questions (p = 0.18); the gain on date questions is large and is what
the fix was built for. Cost: $1.06 for the fresh test, about $1.3 with development.

## 14. Read-time changes for BEAM (planned, not run)

Written before any run of the changes below. None of it was run: I set it aside for a
different approach (section 15). Each change here was a read-time patch for one failure
type, worth a point or two on BEAM at best, while the misses on every benchmark pointed at
the same thing, the reader choosing among versions it already had in context. The API
credits were also nearly used up, and section 15 had to work without an API chat model.
The plan is kept as written. Its two untouched sets were used by section 15
instead (the 84 stress questions as fresh2, the nine BEAM conversations as a held-out
context set), and `prefs_always` survives as section 16's opt-in LS-orders.

**Where Ledger loses to hybrid retrieval on BEAM** (the 160 test questions of section 12,
recomputed from the recorded runs, no model calls). Ledger scores lower on 41 questions and
higher on 27; it loses 17.7 rubric points on the first and gains 12.3 on the second, which is
the 3.4-point gap. No single ability explains it. The largest losses are information
extraction (3.7 points), abstention (2.5), preference following (2.5) and knowledge update
(2.0). In 14 of the 41 both systems had all the labelled evidence in context, in 8 Ledger had
less of it than retrieval, and in 24 Ledger had cut at least one long turn to fit its
budget. Reading the 41 answers side by side gives three causes that can be fixed when
answering, without extracting anything again:

- **Long turns cut at the start.** Excerpts below the top three keep only the first 350
  tokens of each turn, and Ledger's excerpts get 70% of the budget (the facts take the
  rest), so a detail deep in long code or a draft is lost more often than for retrieval.
  `focus_long_turns`: a turn that must be cut keeps its opening, then the passages that
  share the most words with the question, then whatever follows the opening.
- **Preferences reach the context only by resemblance.** Ledger adds the user's stated
  preferences to the ranking when query analysis flags a request for advice, but query
  analysis has been off since section 4, so a question like "what tools should I use for
  drafting?" never brings back "the user prefers Microsoft Word for formatting".
  `prefs_always: 5`: the five preference facts closest to the question join the ranking for
  every question.
- **Contradictions settled silently.** BEAM's contradiction questions plant "I have never
  done X" next to doing X; the expected answer points out the conflict. Ledger's reader
  picks one side. `conflict_note`: the reader is told to report contradicting records, with
  their dates, when no memory is marked as replacing the other.

All three are off by default (recorded hashes unchanged). The abstention losses (Ledger
answering from nearby facts where retrieval declines) and counting are not addressed here.

**Protocol.** Development uses only questions already reported, chosen as section 12's
validation study recommends (`scripts/choose_dev.py`, `data/dev_chosen.json`): the 50 BEAM
questions where retrieval and Ledger differed most and 10 where they agreed; the 40
stress-test questions where retrieval, Ledger and the oracle disagreed and 10 where they
agreed; the 25 LongMemEval-S dev2 questions on which earlier variants disagreed and 10 they
all got the same, scored by the test judge. On these sets only paired differences are read.
A switch stays in the combined system L++ only if, on the BEAM development set, it is not
behind L+ (the current default) on its own. The fresh test then runs once after the tag
`next-frozen`: the 9 BEAM 100K conversations no run has used (180 questions) and 84 new
stress questions (pairs 04 to 07 of each family of `large.json`, 24 unused histories).

**Decision rule.** L++ becomes the default only if, on the fresh test, it is at least 2
points above L+ on BEAM and not more than 2 points behind L+ on the stress questions, and on
the LongMemEval-S development guard it loses no more than one question net to L+. Its
comparison with hybrid retrieval is reported with the paired test either way.

## 15. Ledger Sleeps: a memory that works on itself between conversations (final results in 15.2)

**Why this approach** (13 Nov, my decision after section 13). Sections 4 to 13 kept finding
the same thing: retrieval finds the evidence (99.8% on LongMemEval; every one of Ledger's 24
stress-test misses had it in context), and the answer is lost when the reader has to pick
the version in force on a date, follow a chain of changes, or count occasions that the
linker has chained as "updates". Section 13 fixed two of those failures at read time and
section 14 lined up three more read-time patches, each for one failure type. I chose
instead to change where the work happens: the memory should settle what is true, and
since when, between conversations, so that the answer to many questions is already known
when they arrive, with its citation. Two constraints shaped it. The API credits were nearly
used up, so it had to work without a language model; and an answer given without the
reader had to come with evidence that it is right, which became the certificate.

The plan below was written before any run on real data with a real embedding model and is
kept as written, with the plumbing check that came before it; 15.1 records how the plan
changed and the development results, and 15.2 the held-out results. The plan's title idea,
a sleep that improves the user's own retrieval, turned out to be the part that did not
help (15.1, rule 1); the graph and its read path carry the gains.

**Idea.** Between conversations Ledger sleeps. One pass, with no call to a language model:

1. **Graph.** Every stored fact becomes a cloze key with its value masked ("The user's
   Spanish tutor is ___") and an entity (the user, a relative, a named person or thing, the
   assistant). Facts join one slot when their keys are close or when Ledger's linker
   already recorded one as replacing the other (and that link is not vetoed: across two
   people, or between unrelated keys). Only keys that hold one value at a time ("The user's
   dentist is ___", "The user lives in ___", "The capital of Australia is ___") get update
   semantics; open-ended ones ("The user plans to visit ___") list their values instead.
   Each change is classified by provenance and time: update, correction (a retraction cue
   in the turn), outside claim (pasted text or the assistant), unresolved (two statements
   of the user on the same day with no cue), and *said of someone else*: the value was
   filed as the user's but every sentence of the source turn that names it also names a
   relative or friend ("My neighbour Farah goes to Quiet Lotus"). That last check is the
   extraction slip DESIGN section 6 describes, caught against the turn instead of the fact.
2. **Exam.** Every slot becomes a retrieval test: its question form ("What is my Spanish
   tutor?") is the query and the turns of every version the user holds are the evidence,
   ranked by the same hybrid retrieval over raw rounds that hybrid retrieval uses. (One test
   per version would ask one question with different answers; on the FactConsolidation
   build set that taught the adapter to push each version's round away from its own
   question.) Tests are split 80% study and 20% held out, by the slot's first fact.
3. **Study.** A low-rank residual adapter on the query side only, q' = normalize(q + B·A·q),
   starting as the identity, is trained per user with InfoNCE on the study tests. Its
   negatives are the near-misses the graph knows about: the same attribute of someone else,
   the pasted or assistant value of the same attribute, a plan when the event is asked; plus
   the best-ranked wrong rounds and 150 inverse-cloze pairs from the user's own turns. A
   round that answers a question is never used as a negative for it, also not as another
   example's positive in the same batch (long rounds answer many questions). Stored vectors
   never change. Numpy on the CPU, seconds per user. A history of fewer than 50 rounds fits
   the context almost whole, so no adapter is trained for it.
4. **Gate.** The adapter is kept only if held-out MRR rises by at least 0.005 and at most 1%
   of the tests that passed before (at least one) stop passing; with fewer than 10 held-out
   tests there is no verdict and nothing is kept. Every sleep is recorded with its report.

When answering, the kept adapter changes the query vector for dense retrieval, slots with
more than one version are rendered as one timeline line, vetoed links are not followed, and
(only where calibration allows it; with e5 it did not at first and did after the changes
in 15.1) a plain lookup ("who is my tutor now", "which studio did I go to on 3 May") may be
answered from the graph with its citation, without the reader: only from a one-value slot that
clearly matches the question, whose value appears in a sentence the user said of themself,
and, for questions about now, only if none of the ten best keyword-matched rounds dated
after the value discusses the same attribute without naming it (the extractor may have
missed a newer statement).

Sleep state is kept per user, per projection (one per system that sleeps differently) and
per embedding model, so two systems or two models never share an adapter. A change to what
a sleep produces bumps `SLEEP_VERSION`: stores sleep again and sleeping systems get new
config hashes, so no answer from older sleep code is reused. All switches are
off by default; recorded hashes do not change (`tests/test_sleep.py`).

**Constraints.** No API chat model: the only reader for end-to-end runs is qwen2.5:7b through
Ollama on my laptop, for at most two days in total (earlier local runs averaged about 105 s
per call). Embeddings are e5-small locally, or an API embedding model if credits come
(`LEDGER_EMBEDDER=openai:text-embedding-3-large@1024`). So most measurements need no model
at all.

**Systems** (`configs/experiments/sleep_systems.yaml`): B4 (hybrid retrieval); B4+A (B4 with
the adapter LS's sleep kept, to see whether the adapter helps any retriever); L+ (Ledger as
`mem` runs it); L+A (L+ with the adapter only); LS (Ledger Sleeps: adapter, timelines,
vetoes, fast path); and four ablations of LS: without the adapter (LS-noA), with no graph
counterfactuals among the negatives (LS-hard), with inverse-cloze pairs only (LS-ict), and
keeping every adapter whatever the exam says (LS-ungated).

**Metrics.** Context-only runs (`context_only: true`: the context is built exactly as for
answering and the reader is skipped; no model call, enforced) on stores earlier runs built
(`existing_stores_only`: no extraction): the share of labelled evidence turns in the 8k
context, all evidence in context, evidence sessions, and the rank of the first retrieved unit
holding evidence (MRR and hit@10 over the top 50), with paired bootstrap intervals and
sign-flip tests against L+ (`memeval/context_report.py`). The sleeps' own exam, gate
decisions and regressions. End to end with the local reader only on sets scored by rule:
the stress questions and FactConsolidation single-hop. LongMemEval and BEAM accuracy are not
reported locally; they need a strong judge.

**Data roles.**

| Role | Sets | Config |
|---|---|---|
| Build: thresholds only (`scripts/sleep_calibrate.py`) | stress build, FactConsolidation build, BEAM build conversation | `sleep_build_*` |
| Development (context only) | LongMemEval-S dev2, stress test, BEAM test | `sleep_dev_*` |
| Development (end to end, local reader) | the 50 chosen stress questions | `sleep_dev_stress_e2e` |
| Held out for this mechanism (context only) | LongMemEval-S test and test2 (used before, never for this), BEAM fresh2 (no facts: B4 against B4+A, adapter from inverse-cloze pairs, ungated) | `sleep_heldout_*` |
| Fresh, end to end, run once | stress fresh2 (84 questions no result has used) | `sleep_fresh_stress` |
| Boundary check, end to end | FactConsolidation fc_test single-hop (100; used before) | `sleep_fc_sample` |

The slot, fast-path and margin thresholds are fixed by the calibration script on the build
sets only: the most fast-path coverage at ≥ 90% rule-scored precision (at least 5 answers),
or the fast path stays off. The held-out and fresh configs need the tag `sleep-frozen`.

**Decision rules** (frozen with the tag).

1. *Sleep training helps*: LS against LS-noA, and B4+A against B4, on held-out evidence turns
   in context and MRR; credited only if the 95% interval of the paired difference excludes 0.
2. *Counterfactual negatives matter*: LS against LS-ict and LS-hard on the stress look-alike
   family and on LongMemEval questions about someone other than the user.
3. *The gate matters*: LS-ungated's regressions and evidence recall against LS.
4. *Competitive*: LS against B4 and L+ on stress fresh2 end to end, and on the
   FactConsolidation sample.
5. *Adoption*: LS becomes the default only if it is at least level with L+ on held-out
   evidence recall on all three benchmarks and at least level on stress fresh2.

**Predictions** (final, 14 Nov, written after the development runs and before the tag):
the adapter adds 0 to 2 points of evidence recall (development BEAM: +0.9 for LS against
LS-noA), so rule 1 is not credited; B4+A ≥ B4; the gate rejects at least one sleep that
would have regressed held-out tests; stress fresh2 LS ahead of L+ by at least 10 points
(development: +50), and LS-spec within 2 points of LS; FactConsolidation single-hop LS ≥
L+ (the timelines put the latest version first); answers the graph gives alone on fresh2
are wrong less than 10% of the time, as certified.

**Local budget** (scale to the measured seconds per call): stress development end to end
about 150 calls, stress fresh2 about 250, FactConsolidation sample about 300; under 20 hours
at 100 s a call. Stress fresh2's appended sessions are extracted once beforehand with the
original config (`stress_fresh2.yaml --ingest-only`, gpt-4o-mini, about $0.50), or locally
with `sleep_fresh_stress_local.yaml` (about 500 extraction calls, roughly 14 more hours).

**Plumbing check so far** (no result; a hash stand-in for the embedding model, on copies of
12 real stores). The graph reads 79-91% of the stored facts. One-value slots are few on
real conversations (1 to 9 per LongMemEval, stress or BEAM history) and many on
FactConsolidation (171 of 220 slots, 57 updates). The eight versions of a stress chain (a Spanish tutor
replaced seven times, worded five different ways) land in one slot, joined by the stored
links. A neighbour's yoga studio that the extractor had filed as the user's is marked as
said of someone else, so the user's own studio stays current. With the stand-in embedder
the fast path answered 40 of 100 FactConsolidation single-hop questions, 37 of them right;
the three wrong ones are newer facts the extractor never stored. The gate kept 8 of 12
adapters; the other four histories are too short to train on (three small local stores and
FactConsolidation's 14 rounds). With the stand-in, a sleep takes one to two
seconds per history; a real embedding model adds the time to embed about 1,500 short texts.

**Build sets with e5 (13 Nov; build data only, used to fix the mechanism).**
`scripts/sleep_calibrate.py` found no slot, fast-path and margin setting with at least 90%
rule-scored precision on five or more answers, so by the rule above the fast path is off
in every `sleep_*` system (`mem ask --sleep` still offers it). On FactConsolidation every
trained adapter lowered held-out MRR (0.737 to between 0.61 and 0.68) and the gate rejected
each one; the cause was the exam (one test per version, one question with several answers)
and in-batch negatives taken from the same long rounds, both fixed above. On the BEAM build
conversation the full adapter gained 0.002 held-out MRR but broke two passing tests and was
rejected; the variant without graph negatives gained 0.006 and was kept.

Repeated with the fixed code (`SLEEP_VERSION` 2):

- Calibration: on FactConsolidation the fast path would have answered 37-42% of questions
  at 48-55% precision (missed newer facts, multi-hop questions); on the stress build it
  fired on 3 of 42 (2 right, 1 the rule cannot score). Off.
- Stress build (42 questions, context only): the 8k context already holds the evidence for
  every system (98.8-100% of evidence turns), so these sets cannot show a difference in
  context, only in rank. MRR: LS 0.532 against L+ 0.518 (+0.014, 95% interval -0.010 to
  +0.044, 5 questions better, 5 worse); B4+A 0.631 against B4 0.634. The sleeps' own exam:
  held-out MRR 0.853 to 0.858 for the full adapter, kept on fewer than half the histories.
- BEAM build (one conversation, 18 questions with evidence): the full adapter lost 0.005
  held-out MRR and broke three tests: rejected. LS-noA (graph read path, no adapter) holds
  76.5% of evidence turns against L+'s 75.4% (one question).
- FactConsolidation build: 100% of evidence in context for every system; no adapter
  trained (14 rounds).
- Found here: a run resumed under new sleep code still used adapters kept by the old code
  (LS-hard and LS-ungated above). Old adapters now retire with their version.

So far: no harm and no measurable gain from the adapter on the build sets. The development
sets have more room (LongMemEval dev2 and BEAM test, where evidence is missed), and the
graph's read path (timelines, someone else's values marked) can only show end to end.

### 15.1 Adapted plan, development and held-out context runs (13 and 14 Nov)

The first paragraphs were written on 13 Nov after the build sets, before any development
run. The dated paragraphs after them record development in order, then the held-out
context runs made after the tag sleep-frozen.

The build sets, read next to the earlier results with gpt-4o-mini as the reader, showed the
plan aiming at the wrong bottleneck. On stress and FactConsolidation the 8k context already
holds 94-100% of the evidence; the answers fail at choosing among versions (FactConsolidation
facts with two versions: 30-32% right against 89% for facts stated once; stress "on a date":
25-62%, the oracle reader 25-88%) and at chaining (FactConsolidation multi-hop: 0-4%). A
retrieval adapter cannot help there. So the sleep now consolidates for answering:

- **It re-reads the raw conversation**, not only what the extractor stored: a sentence of a
  user turn that states one value ("I now go to Lantern Yoga", a numbered "The capital of
  Peru is Lima", "My mentor at work has changed. It's Irene Castell now.") becomes a
  candidate fact, rewritten to the third person; questions, hedges, plans and negations are
  skipped, and second-person text inside a user turn is marked as pasted. A sentence that
  names a value an attribute already had ("We're back at Foxglove Veterinary") rejoins that
  attribute; a withdrawal ("I've given up coworking") ends it.
- **Versions are ordered by when they were said**, to the sentence: on one day the later
  statement wins; unresolved only when two facts of one turn have no order. A state the
  extractor filed as an event ("left my old studio and signed up at X") is a state.
- **The graph answers plain lookups and chains itself**: the value now, the value on a named
  day, or a chain ("my thesis advisor's office building": the advisor now, then that
  person's office), each step taken only if it explains words of the question the chain
  left open. It declines when a word stays unexplained, when the value was said of someone
  else or withdrawn, or when a later sentence about the same attribute does not name it.
  Everything it declines goes to the reader, which also sees each attribute's history.
- **Measured without any model**: the share of build questions the graph answers and the
  share of those that are right, by the sets' own rules (`scripts/sleep_calibrate.py`, per
  question type). The fast path is used only if a setting reaches 90% precision on at least
  five answers; otherwise it stays off.

The adapter and its gate stay, as a secondary result.

Development used the stress build histories and the FactConsolidation 6k history (its 60
build questions and the 140 other 6k questions no split uses; the test set is the 32k
history), with a hash stand-in for the embedding model, no threshold, and no model call.
The graph answered 26 of the 42 stress build questions, 24 of them right (wrong: a vet
clinic chain where a link between two wordings was cut, and a withdrawal the linker had
attached to an unrelated fact); 48 of 100 FactConsolidation single-hop questions, all
right; and none of the 100 multi-hop questions (every chain left a word unexplained, so it
declined rather than guess). The thresholds are fixed with e5 by the calibration script
before any development run.

**Calibration with e5** (build sets only, no model call; `results/sleep_calibration/
e5-small-v2.md`). Precision held at 94-100% over the whole grid; coverage rose as the slot
threshold went up (looser slots merge unrelated keys, and the graph then declines). The
chosen setting, slot 0.92, fast 0.80, margin 0.05, answered 34 of the 102 build questions,
33 right: stress chains 7 of 12 answered (all right), two-hop 4 of 6, injected claims 6 of
6, look-alikes 3 of 6, corrections 4 of 6 (one wrong), counts none; FactConsolidation
single-hop 10 of 30, multi-hop none. The one wrong answer was the coworking withdrawal: the
extractor had linked "given up coworking" to "5 years of work experience at ___", and the
withdrawal followed the link. A withdrawal now moves to the one-value slot that shares more
of its words (at least two), together with what the same message said alongside it; with
the hash stand-in that question is now declined and nothing else changed (stress 25
answered, 24 right; the wrong one, the vet chain, was right with e5). The LS systems run
with the fast path at this setting.

**Development runs, context only** (e5, 13 Nov; `results/sleep_dev_*__e5`). Evidence turns
in the 8k context, L+ against LS: stress 100.0 / 100.0 (all systems 100), LongMemEval 99.5 /
99.5 (B4 92.9), FactConsolidation build 100 / 100; on these the sleep can only show through
the reader, as section 15.1 expects. BEAM, the one set where retrieval is not saturated:
L+ 71.8, LS 69.7, LS-noA 69.8, L+A 72.0, B4 66.6; evidence sessions L+ 84.7 against LS 78.3
(-6.5 points, p = 0.006; LS-noA -7.4), mostly instruction-following and preference
questions. The adapter alone is neutral to slightly positive (L+A MRR +0.029, p = 0.05);
the graph read path is what costs evidence. One likely cause: a vetoed link also stopped the
two facts being shown together, so the turn behind the other fact left the context. A veto
now removes only "replaced" (both facts are shown, each as current), and a timeline too long
for the remaining memory budget is skipped instead of ending the memories block.
`sleep_dev_beam_parts` adds timelines and vetoes to L+ one at a time to confirm which part
moved the evidence, and saves each memories block for `scripts/context_diff.py`.

The adapter gate on development histories: kept for 75% of BEAM histories (held-out MRR
0.728 to 0.762), 70% of stress, 72% of LongMemEval; the ICT-only adapter was kept for 0-37%.
On stress and LongMemEval the kept adapters raised the exam but not real retrieval (L+A MRR
-0.017 and -0.013 against L+, not significant): the exam's questions come from the graph's
own keys and are easier than users' questions.

`sleep_dev_beam_parts` (e5, after the veto change): against L+, evidence sessions LS-veto
+0.1, LS-tl -1.1, LS-noA -1.8 (none significant; LS-noA was -7.4 before the change), so the
veto had been the cost. What remained came from timelines on instruction-following questions
(55.2% of evidence turns in context for L+, 42.7% with timelines). `scripts/context_diff.py`
showed why: 116 of 170 timeline lines held ten or more "versions" (median about 310 tokens,
at most 1,800), such as "The user's name is … → 46 → drafting the will → East Janethaven →
Crystal". Slots are joined by cloze-key similarity one link at a time, and generic frames
("The user is interested in ___", "The assistant explained ___") are nearly identical
whatever the topic, so they chain into one slot: 171 facts in one BEAM history, 14 in a
stress history. The graph's own answers decline such slots (97% precision on the build
sets), but timelines showed them to the reader. A timeline is now shown only for a one-value
slot of two to six versions whose key shares a word with the question beyond its frame;
every other fact is shown on its own line. Building slots that cannot chain (each new key
close to the whole slot, not to one member) is the better fix, but it changes every sleep;
it is left for after this round.

**Slot building, revised (14 Nov; build sets only).** Slots used to grow one nearest key at
a time: a key joined the slot of its closest earlier key if their cosine reached the slot
threshold, and every stored update link that survived the veto joined two slots. Under e5,
keys that share a frame and a topic ("The assistant stated that an acute triangle has all
angles less than ___" and "... a right triangle has one angle exactly ___") are as close as
two wordings of one attribute, and the extractor's links also join "interested in X" to
"interested in Y". Now a key joins a slot only if it is close to the slot's mean key and
shares at least half its attribute words (Jaccard) with the key it joins through; a stored
link joins two slots only if one value replaces another (a one-value key, or the newer
statement says it changed) and the two slots' mean keys are close; a link that does neither
is vetoed. On seven stores (three BEAM histories, four stress histories) slots of more than
ten facts went from 43 to 4, the largest from 178 facts to 45. The calibration (e5, run in
the cloud from copies of the build stores) gives the same thresholds and a little more:
34 of 102 build questions answered from the graph, all 34 right (33 of 33 before; chains 8
of 12, was 7), and no wrong answer anywhere on the stress grid, where the old graph had
one at slot threshold 0.90; at the loosest slot threshold the graph answers twice as many
stress questions as before (38% against 19%). Two variants were tried and dropped: an
overlap measure on the shorter key, and requiring linked statements to share words; both
split real update chains (a key the user's own wording replaced, "The user goes to ___ now",
keeps none of the attribute's words) and gave wrong vet-clinic answers.

**Counting from the graph (14 Nov; build sets for the decision, development data only to
look at misses).** Stress count questions ("How many wheel-throwing classes at the Mudlark
pottery studio have I told you I went to?") have each occasion in its own session, and the
extractor links each occasion to the next as if it replaced it, so L+ shows one current
fact and its reader counts one. The graph now counts: the sessions in which the user said
the occasion happened, from the stored facts and from the user's own sentences, matching
every name in the question and half of its other words, and skipping plans, misses,
questions and other people's occasions. It declines without a name in the question, for
"how many different/kinds of", and when the question limits the time ("by July", "last
month"). Build: 6 of 6 count questions right; the calibration now answers 40 of 102 build
questions from the graph, all right, with the same thresholds. Development (stress test, no
model): 18 of 24 at first, every miss an undercount ("I took the sleeper train to Altamira
for work again" never says "trip"; "won" against "win"); with half the words required when
the question names something, and irregular past tenses mapped, 24 of 24.

**Belief maintenance (14 Nov).** A fact can end without being contradicted: the user ends
what it rests on. After consolidation the sleep closes a user's slot when a later statement
of theirs ends it, with the ending as the statement's own verb ("The user has stopped
consulting", "The user's book club has stopped meeting"; not "Since the user graduated
..."): the slot that statement fits best (the thing named after the verb, then the share of
attribute words), roles that exist only through what ended ("the Spanish tutor" when the
Spanish lessons stop, "the consulting client"), and what rests on a home the user left
("the property manager for my flat" after "bought a house and moved out"); a slot whose own
latest entry ends it ("left the running club") closes too. A statement that also starts
something is an update, a re-read copy of a used ending closes nothing more, and a slot
restated afterwards stays open. Development withdrawal questions: 9 of 10 slots now closed
(4 before), the graph's one wrong answer among them ("Daniel Okafor" for a flat the user
left) is gone; the tenth has no slot (the book club's pick is an event). Across the 36
build histories it closes nothing else, and no build answer changed.

**Certified answers (14 Nov).** The rule "at least 90% right on at least 5 build answers"
is replaced by Learn-then-Test: each setting is the hypothesis "its error rate is above
10%", with the exact binomial p-value of the errors seen on the build sets (undecided
answers count as errors), tested in one order fixed in advance (fast tau, then slot tau,
strictest first) at 5%, stopping at the first failure. Certified: slot 0.92, fast 0.88,
36 of 102 build questions answered, none wrong, p = 0.023, error bound 8.0% (one-sided
Clopper-Pearson, 95%). It answers four fewer questions than the uncertified 0.80 (chains 5
of 12 instead of 8); those go to the reader. An earlier version split the 5% across four
sequences, one per slot tau, and certified nothing; it was changed before any result was
used, and the order of the single sequence was fixed when it was written.

**Dreaming audit (14 Nov).** After maintenance the sleep checks each current one-value
belief of the user against the raw turns, with no model call. Support: the turns it cites
name at least half of its value's words. No later change: no user sentence dated after it
names the attribute without the value, either with most of the key's words (the check the
fast path already made on the ten best keyword-matched rounds, now over every user turn)
or with one of the attribute's own words and another name ("I moved my yoga membership
over to Tidewater Yoga" against a yoga studio slot whose value is Lantern Yoga);
questions, hedges, sentences about someone else or addressed to the user, and possessive
names ("Priya's app") do not count. A belief that fails is unsupported or contested from
that date, and the fast path does not answer from it alone (a contested belief still
answers for an earlier date). The first version, with the key-word share only, contested 9
slots and blocked nothing; the named-change rule does the work. Development (whole stress
set, 168 questions, no model, certified setting): 99 answered, 94 right, 2 wrong, 3
undecided, against 103, 95, 5 and 3 without it. The three wrong answers it blocks are all
stale: two updates the extractor never recorded ("Biscuit has a new vet clinic, Maple
Court Vets") and one filed in another slot ("I'm consulting for Brightwater Foods again");
the right answer it costs is a lookalike. Build sets: the same setting is certified (slot
0.92, fast 0.88), 34 answers instead of 36 (an injected and a two-hop question go to the
reader), none wrong, p = 0.028, error bound 8.4%. The two wrong answers left are the same
two-hop question in two histories (the thesis advisor's building), a chain the graph
follows to the wrong office. The audit also cleans the exam: a slot whose cited turns do
not name its value gets no test, and the turn that contests a slot joins its evidence (the
plan dropped contested slots from training; their turns still answer the slot's question,
the test only lacked the newest one).

**Speculative answering (14 Nov; measured on the next development run).** When the
certified fast path declines a lookup but the graph can still draft one (similarity down
to the fast tau less 0.04, or a doubt from the audit or a later round), system LS-spec
asks the reader to accept or reject the draft on a short prompt: the question, the draft,
the turns it cites and the turns or rounds behind each doubt, a few hundred tokens
instead of the 8,000-token read. Accepted, the draft is the answer; rejected, the full
read runs as in LS. Certified answers never reach the reader and questions with no draft
get the full read, so LS-spec differs from LS only on drafts. On development with no
model there are 12 such drafts: 3 right, 9 wrong, and every wrong one carries a doubt
with the sentence that replaced it, which is what the reader is shown. Kept only if it is
at least as accurate as LS on the development end-to-end run, with fewer reader seconds.


**Development end to end (14 Nov, code 77b4c6a, 50 stress questions, qwen2.5:7b).** LS
86.0% [76.0, 94.0] right, against 42.0% for L+ and 34.0% for B4: LS is ahead of L+ by 44.0
points [28.0, 60.0] (24 questions better, 2 worse, p = 1e-5), and in 15 of 32 histories (2
worse). The run before (code b45a87f, without counting, maintenance, the certificate or
the audit) had LS at 62.0%. LS's context is 2,548 tokens against 7,983, and over the 50
questions it sent the reader 165k input tokens in 42 calls, against 494k in 120 for L+. By
family LS gets chain 76.2% (L+ 19.0), count 100% (9.1), injected 100%, look-alike 100%
(71.4), two-hop 80% (100) and the one withdrawal question wrong (L+ right). The graph
answered 34 questions alone, 33 right; the wrong one, "At which pool does my daughter's
swimming coach coach?", got the coach's name. Of the 16 full reads, 10 are right: five
dated chain questions the graph declined, where the reader gave the current value or
declined, and the withdrawal, where the reader named the old property manager next to the
move that ended it.

**Speculative answering on that run.** LS-spec also scored 86.0% (the same questions). It
had two drafts, both dated chain values at similarity 0.875 and 0.876 (just under the
certified 0.88) with no doubt; the reader accepted both on about 300 input tokens each,
and both were right, so two full reads were saved: 37 calls and 146k input tokens against
42 and 165k. No draft was rejected on this set, so the reject path has been seen only on
development without a model. It meets its rule (as accurate as LS, with less reading) and
goes to the fresh and FactConsolidation runs as a fourth system, at almost no extra cost
there: its full reads are LS's, cached.

**BEAM development, context only (14 Nov, code 77b4c6a).** Evidence turns in context: LS
74.3%, L+ 71.8%, B4 66.6% (LS against L+ +2.5 [-0.5, +5.8], p = 0.12); evidence sessions
LS 87.2%, L+ 84.7%, B4 72.4% (+2.4 [+0.1, +5.2], p = 0.063); MRR LS 0.523 and L+ 0.526 (B4
0.565). The gate kept the adapter on 1 of 8 conversations (each rejected one broke 4 to 18
of 400 tests). Kept everywhere, LS-ungated ranks better (MRR 0.560, +0.034 [-0.004,
+0.071] against L+, p = 0.08) but recalls no more evidence sessions (-0.2). The adapter
stays a secondary result.

**After that run (14 Nov, before the tag).** The fast path now declines when a which/what
question names a thing that nothing on the answer's path names ("pool" for a slot about a
swimming coach; "vet" is named by "vets" or "Veterinary"). On the build sets the
certificate's fixed sequence, which stopped after fast 0.88 before (at the first code with
the certificate, on a wrong answer at slot 0.90), now certifies down to fast 0.80: 38
answers, none wrong, p = 0.018, error bound 7.6% (slot 0.92, margin 0.05), so the e5 fast
threshold becomes 0.80. Development without a model at that setting: 101 graph answers, 98
right, 2 wrong, 1 undecided (at 0.88 before the check: 99, 94, 2 and 3). Tried and
dropped: requiring the cited turn to name one of the attribute's own words, which would
have blocked the two wrong answers left on development (the extractor filed "another
professor in my department, Hugo Marchetti" as a new thesis advisor). It also made 56 more
slots unsupported and cost build answers, so that the certified setting fell to fast 0.92
with 30 answers.

**Development end to end at the frozen setting (14 Nov, code e9220cd).** The calibration
on the laptop reproduces the certificate (slot 0.92, fast 0.80, margin 0.05: 38 build
answers, none wrong, p = 0.018, bound 7.6%). LS 92.0% [84.0, 98.0] right, L+ 42.0%, B4
34.0%. The graph answered 37 of the 50 questions alone, all right; the reader read the
other 13 and got 9: two dated chain questions it answered with the current value, one it
declined, and the withdrawal, where it again named the old property manager next to the
move that ended it. Over the 50 questions LS sent the reader 135k input tokens in 32
calls, against 494k in 120 for L+, with a 2,068-token context. LS-spec matched LS exactly:
at the new threshold the two drafts of the earlier run are certified answers, and no
question left a draft, so speculative answering is measured again on fresh2.

**Held-out context runs (14 Nov, after the tag sleep-frozen, code ab2052f).** LongMemEval
test (141 questions with evidence labels): evidence turns in context LS 97.7%, L+ 97.6%,
LS-noA 97.6%, B4 94.0%; MRR LS 0.664, L+ 0.672, B4 0.737. LongMemEval test2: LS 97.3%, L+
96.1%, LS-noA 96.1%, B4 92.8%; MRR LS 0.657, L+ 0.675, B4 0.708. Both Ledger systems
recall more evidence than B4 on both sets (L+ against B4: +3.6 [1.4, 6.3] and +3.3 [0.5,
6.2] points), and B4 ranks better.

*Rule 1, sleep training helps:* not credited, as predicted. LS against LS-noA is +0.1
[-1.1, +1.4] points on test and +1.2 [-0.2, +3.0] on test2, with MRR -0.008 and -0.018;
B4+A against B4 is -0.4 and +0.1 points, MRR +0.000 and +0.007; on the nine unused BEAM
conversations (B4 against B4+A only, no facts) +0.3 points and MRR -0.016. Of the
predictions in the configs, written with the protocol, "the adapter adds 1 to 4 points"
held on test2 and failed on test, "B4+A at least level with B4" held on test2 and BEAM and
failed on test (-0.4), and "B4+A at least level on MRR" failed on BEAM. On four of the
BEAM conversations the extractor-free stores still held one or two slots, so the exam had
fewer than 10 tests and rejected the adapter instead of keeping it ungated as the config
describes; B4+A used it on 55% of the questions.

*Rule 2, counterfactual negatives:* not credited on LongMemEval. On questions about
someone other than the user (14 and 17) LS and LS-ict are level; LS-hard, trained on hard
negatives only, has the best recall on test (98.8%) and is level on test2. The stress
look-alike part of the rule waited for fresh2 (15.2).

*Rule 3, the gate:* it kept 75% and 79% of the sleeps. Kept everywhere, the adapter breaks
120 and 113 held-out exam tests instead of 115 and 106, recalls 1.5 and 0.2 points more
evidence than LS and ranks a little worse (MRR -0.009 and -0.008): the gate removes a few
regressions and costs a little recall, a small effect either way.

*Rule 5, adoption:* LS is at least level with L+ on held-out evidence recall on both
LongMemEval sets (+0.1, +1.2). BEAM's held-out set has no facts, so it says nothing about
LS; the stress fresh2 part waited for that run (15.2).

### 15.2 Final held-out results, end to end (15 Nov, frozen LS)

Both end-to-end held-out tests were run once, after the tag sleep-frozen, with the local
reader (qwen2.5:7b) for every system. Ledger Sleeps leads on both.

**Stress fresh2** (84 questions on 24 histories no run had used; stores built with
gpt-4o-mini as for every other store, $0.87). LS 90.5% [83.3, 96.4] right, L+ 72.6%, B4
69.0%. LS against L+: +17.9 points [+8.3, +27.4] (17 questions better, 2 worse, p =
0.0007; by history +14.6 [+2.8, +27.8]); against B4: +21.4 [+11.9, +31.0] (19 better, 1
worse, p = 0.00004). By family LS gets chains of updates 83.3% (L+ 45.8, B4 50.0),
counting 100% (both 50.0), look-alikes 91.7% (83.3, 66.7), pasted claims 100%, two-hop
100%, corrections 75.0% (83.3, 75.0); with half the context (4,174 tokens against about
7,980). All five predictions held, including LS ahead of L+ by at least 10 points. LS-spec
matched LS exactly (90.5%).

**FactConsolidation sample** (100 single-hop questions at 32k, scored by substring). LS
71.7% [62.6, 80.8] (99 answered: one question raised an error and has no answer), B4
60.0%, L+ 42.0%. LS against L+: +30.3 [+20.2, +40.4] (32 better, 2 worse, p = 7e-8);
against B4: +12.1 [+2.0, +22.2] (21 better, 9 worse, p = 0.04). On facts that changed (two
versions) LS gets 60.3% against 44.4% and 17.5%; on facts stated once, 97.1% against 88.6%
and 82.9%. The graph answered 45 of the 99 alone; LS declined 8.1% of questions against
3.0% for B4. All three predictions held; LS-spec scored 70.7% (-1.0, within its 2 points).

**Where the gain comes from** (counted from the same runs). All of it is on the questions
the graph answers alone. Fresh2: on those 40 questions LS is right 40 times, L+ 25 and B4
25; on the 44 LS sends to the reader, LS and L+ both get 36 and B4 33. FactConsolidation:
on the graph's 45, LS 42, L+ 16, B4 25; on the 54 read questions LS 29, L+ 25, B4 34. So
LS's full reads are level with Ledger's on fresh2 and behind hybrid retrieval's on
FactConsolidation; the graph wins where the reader has to choose among versions. Every full read
reached the 7B reader whole: the prompt tokens Ollama counted were 8.6k to 9.3k on the
stress sets and 9.5k to 19.8k on FactConsolidation, so no baseline lost context to a short
window. On fresh2 the rule could not decide 6 or 7 answers per system, which went to the
qwen2.5:7b judge; it credited B4 5 of 7, L+ 4 of 7 and LS 3 of 6, so scoring by rule
alone would widen LS's lead (FactConsolidation is all by rule). Whether a stronger reader
closes the gap was not tested (no API budget). The one hint is on development data: on the 50 development stress questions gpt-4o-mini scored 62%
as Ledger (without section 13's date markers) and 64% given exactly the evidence sessions
(`results/stress_test`), against 92% for LS with the 7B reader.

**Failure analysis** (LS's wrong answers in the same runs). Fresh2: 8 wrong, all full
reads, the graph having declined each. Four are dated chains, where the reader gave the
current value or declined although the timeline was in its context; three are
corrections, where it named the replaced or the withdrawn value; one is a look-alike, where
it named another person's running club. LS-recall's drafts fixed three of them (two dated
chains and the look-alike, 16.1). FactConsolidation: 28 wrong, 25 of them on facts stated
twice. 25 are full reads (16 older values chosen, 9 misses, 8 of them declines) and 3 are
the graph's own answers out of 45 (one older value, two values the benchmark's substring
rule does not accept). The pattern mirrors the gain: where the graph declines, the 7B
reader still struggles to pick the newer of two versions, even with the timeline in front
of it.

**Decision rules.** Rule 4 (LS against both baselines end to end on fresh data) holds on
both tests. Rule 5 (adoption): LS is at least level with L+ on held-out evidence recall on
both LongMemEval sets and ahead on fresh2; BEAM's held-out conversations have no facts, so
LS could not run there, and that part is untested. Rule 1 (sleep training helps) is not
credited (15.1, held-out context runs): the gains come from the graph and the read path,
not from the adapter. Rule 2 (counterfactual negatives) is not credited: LS-ict was not
run end to end, and on LongMemEval LS and LS-ict are level.

**What this does and does not show.** On questions where facts change over time, Ledger
Sleeps answers clearly better than both baselines on two held-out tests, at about half the
context. It does not rank evidence as well as hybrid retrieval (MRR 0.66 against 0.74 on
LongMemEval test), it was not run end to end on LongMemEval, and its memory costs more to
build than plain retrieval (extraction at ingestion, a sleep pass on the CPU).

## 16. LS-recall: the next version, built after the freeze

Written on 14 Nov after the tag sleep-frozen, on its own branch, before any fresh2 or
FactConsolidation result existed (its code is from 14 Nov; those runs started that night and
the next morning). LS stays exactly as
frozen and is the system section 15 reports; LS-recall is a separate system whose
additions are each behind a switch that is off in LS, so setting LS-recall aside (or
checking out sleep-frozen) gives LS back. Development and build sets only; the ranking
diagnosis below looked at the held-out LongMemEval lists after the freeze, so any held-out
ranking result for LS-recall is a second look and is reported as one. The code was frozen
on 15 Nov at ed12758 (tag `recall-frozen`, published as branch `frozen-recall`), with the
predictions below, before any run in 16.1.

**Drafts built at question time.** A question names its attribute, so at question time
every user slot whose key holds that attribute and the later sentences that change it go
on one dated line, for that question only (nothing is written back); the value in force on
the asked day is a draft. A belief that maintenance closed is drafted as an absence ("none
now: that ended on ..."). The reader checks every draft on a short prompt, as in
speculative answering. Stress development, no
model: 37 new drafts, 36 right by rule (24 reconstructions of questions LS reads in full,
7 reconstructions that replace a doubted draft, 5 absences), where LS-spec's drafts were 1
of 10 right. Certified answers and the build certificate are unchanged.

**The stepping-stone rule.** A chain whose first step's statement does not name that
step's attribute is not answered alone ("The user has a professor in their department
named Hugo Marchetti" does not say who the thesis advisor is). Development: the graph's
two-hop answers go from 12 (2 wrong) to 10 (none wrong), the two wrong ones becoming
drafts. Build sets with the rule (results/sleep_calibration/e5-small-v2-chain-support.md):
the same setting is certified, 38 answers, none wrong.

**Belief-routed ranking.** Gold evidence was in Ledger's top 50 for 99% of LongMemEval
questions; the order was the problem. Three witnesses now rank the same rounds: the raw
text as hybrid retrieval ranks it, Ledger's own order, and the rounds cited by the beliefs
the question matches. A question about what the assistant said is led by the raw text; a
belief matched at the slot tau (0.92) lets beliefs lead; anything else fuses raw text and
Ledger's order. The context is still packed from Ledger's order, so evidence in context is
unchanged by construction. MRR on LongMemEval development: 0.788, against 0.755 for B4 and
0.638 for L+ (+0.150 [+0.097, +0.205] against L+); BEAM development: 0.595, against 0.565
and 0.526 (+0.069 [+0.026, +0.113]); evidence in context identical to LS without the
adapter on both. The first version let beliefs lead at the draft tau and scored 0.635: by
match strength, belief-led ranking scored 0.89 at 0.90 or more and 0.33 to 0.65 below, so
the threshold was set at the slot tau, decided on development.

**Shadow reads.** A tenth of the graph's own answers (the same questions in every run) are
also read in full; the answer stays the graph's and the read is counted in its cost.
ledger.bounds turns the disagreements into a bound that holds at every look (a
Clopper-Pearson bound at level 0.05 / (n (n + 1))), and a deployment steps the fast
threshold back only when the matching lower bound passes 10%. Measured on the end-to-end
runs (16.1).

**Tried and dropped.** Packing by question shape (the best round of each session first for
order and summary questions): BEAM development summaries -1.7 points of evidence, event
order +0.5, all evidence -0.5; not kept. **Opt-in only.** Standing orders (the user's
instructions and preferences in every context, LS-orders): BEAM development instruction
following 53.6% to 64.6%, preferences 77.1% to 80.2%, event order -2.6, multi-session
-3.4, summaries -3.3, all evidence +0.9; it changes every prompt, so it is not part of
LS-recall. **Not built.** The personal vocabulary (the ranking result above came without
it), and timed or distinct counts and world-fact chains as drafts (no development or build
question asks them).

**Predictions for LS-recall, written before its first end-to-end run:** on stress
development and fresh2, and on the FactConsolidation sample, LS-recall at least level with
LS; on LongMemEval test and test2 (context only, a second look), MRR above B4's with
evidence in context equal to LS's; the shadow reads find no evidence that the graph's
error rate is above 10%.

### 16.1 Results (15 Nov, code ed12758)

Run once on the stores, caches and sleeps of section 15, with the same local reader. The new
code gives every system a new config hash, so B4, L+, LS and LS-spec were answered again
from the cache: every one of their answers scored exactly as in 15.2, question for question.

**End to end** (correct by rule):

| Set (questions) | B4 | L+ | LS | LS-recall |
|---|---|---|---|---|
| Stress development (50) | 34.0% | 42.0% | 92.0% | **94.0%** |
| Stress fresh2 (84) | 69.0% | 72.6% | 90.5% | **94.0%** [88.1, 98.8] |
| FactConsolidation sample (100; LS systems 99 answered) | 60.0% | 42.0% | **71.7%** | 70.7% |

Against LS, question by question: development 1 better (the withdrawal, now an absence
draft) and none worse; fresh2 3 better (two dated chains rebuilt across split slots, one
look-alike) and none worse; FactConsolidation none better and one worse. That one is the
question LS-spec also loses: a lookup drafted at similarity 0.989 carried the doubt "a
later round discusses the attribute", and the reader accepted the old value (English, where
the latest statement says French). The loss is speculative answering's, which LS-recall
includes, not one of its four additions. On fresh2 LS-recall is ahead of L+ by 21.4 points
[+11.9, +31.0]. Of its 34 drafts there (28 reconstructions, 5 absences, 1 lookup) the reader
accepted 19; with LS's 40 certified answers the graph answered 59 of the 84. Its reader
read 298k input tokens in 103 calls, against 430k in 105 for LS and 810k in 198 for L+,
shadow reads included, from a 2,373-token context (LS 4,174).

**Ranking, context only** (MRR of the first round holding evidence, top 50; the
LongMemEval sets are a second look, see above):

| Set (questions) | B4 | L+ | LS | LS-recall | LS-recall against B4 | against LS |
|---|---|---|---|---|---|---|
| LongMemEval test (141) | 0.737 | 0.672 | 0.664 | **0.771** | +0.034 [-0.000, +0.068] | +0.107 [+0.057, +0.157] |
| LongMemEval test2 (141) | 0.708 | 0.675 | 0.657 | **0.745** | +0.038 [-0.005, +0.079] | +0.088 [+0.037, +0.140] |
| BEAM development (142) | 0.565 | 0.526 | 0.523 | **0.598** | +0.033 [-0.005, +0.073] | +0.075 [+0.032, +0.120] |

Over the 282 LongMemEval questions LS-recall ranks above B4 by +0.036 [+0.010, +0.063].
Evidence in context is identical to LS's on every question of all three sets, as it must
be: the context is still packed from Ledger's order. LS-orders (opt-in) ranks at 0.786,
0.739 and 0.587 and holds a little more evidence (98.1% of evidence turns on LongMemEval
test against 97.7%; BEAM evidence sessions 88.0% against 87.2%).

**Shadow reads.** 18 reads over the three end-to-end sets (8, 5 and 5). The reader
disagreed with the graph 8 times, and all 18 graph answers were right by rule, so every
disagreement was the reader's error (a count of 7 for 8 classes, "I don't have enough
information", a wrong chief executive). Pooled, the anytime lower bound on disagreement is
9.8%, so no step back; on development alone (5 of 8) it passes 10% and a deployment would
have stepped back for nothing. Disagreement with a reader weaker than the graph's certified
answers is not evidence that the graph is wrong: shadow reads need a stronger reader, or a
tie-break by rule, before they can move the threshold.

**Predictions.** LS-recall at least level with LS: held on stress development (+2.0) and
fresh2 (+3.6), failed on FactConsolidation (-1.0, one question). MRR above B4's with
evidence equal to LS's on LongMemEval test and test2: held on both. Shadow reads find no
evidence that the graph's error rate is above 10%: held when pooled, with the false alarm on
development described above.

**Decision.** The rule for LS-recall fails by one question, so LS stays the frozen system
that section 15 reports, and LS-recall is reported as an extension. Its four additions lost
no question anywhere; they gain on every stress set, and belief-routed ranking takes Ledger's
ranking from below hybrid retrieval to above it at no cost in evidence. What the
FactConsolidation loss points to (a draft whose doubt is a later round about the same
attribute should go to the full read) would need fresh questions to test (16.2).

### 16.2 The plan going ahead

LS-recall is where Ledger Sleeps goes next; it is not adopted yet because its own rule
failed by one question. In order:

1. **Fix the one loss.** A draft whose doubt is a later round about the same attribute goes
   to the full read instead of the reader's short check: that doubt is exactly what the
   audit exists to catch, and the reader's quick yes overrode it. This was found on a
   held-out question, so it is a design change to be tested on new questions, not credited
   on that one.
2. **Make shadow reads a real alarm.** Judge disagreements by rule where the set allows it,
   or with a reader stronger than the graph's certified answers, before a disagreement may
   move a threshold.
3. **Test once more, fresh.** Freeze, then run LS-recall end to end on stress questions no
   run has used, and on LongMemEval and BEAM end to end when a strong judge is affordable.
   It becomes the default if it is at least level with Ledger Sleeps there and ranks at
   least as well as hybrid retrieval with Ledger's evidence in context.
4. **Then build what is designed and not built**: a personal vocabulary for ranking, timed
   and distinct counts as drafts, and world-fact chains, none of which the current
   development or build questions ask for.
