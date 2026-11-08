# Ledger: evaluation

> Status: protocol, systems and pre-registered expectations are final. Every number marked
> **TBD** is produced by `make eval` (or the commands in section 9) and copied from
> `results/`. Nothing below was tuned on the test split.

## 1. Benchmark and protocol

**LongMemEval-S, cleaned release** (Wu et al., ICLR 2025; cleaned Sep 2025). Each of 500
questions comes with its own chat history of about 50 sessions (about 115k tokens), dated,
with labelled evidence sessions and turns. Question types: single-session user,
single-session assistant, single-session preference, knowledge update, temporal reasoning,
multi-session, plus abstention variants (questions whose premise never appeared). Chosen
because it tests exactly the requirements (persistence across many sessions, updates,
time, abstention) and its turn-level evidence labels make provenance measurable.

**Split.** A stratified sample of 200 questions (seed 2026, largest-remainder allocation
across the 7 strata): 50 for development, 150 for test. `scripts/make_subset.py --check`
reproduces it byte for byte; data files are pinned by SHA-256
(`data/manifest.json`).

**Freeze.** All design decisions, prompts and the keep-or-drop step (section 5) use dev
only. Test runs refuse to start until configs are frozen with a git tag (`make freeze`);
the tag precedes every test result in the history.

**Judge.** The official LongMemEval judge prompts (per question type, abstention
handled), with gpt-4o-2024-08-06 for test and gpt-4o-mini for dev. Validated in section 6.

**Statistics.** Accuracy with 95% bootstrap confidence intervals (10,000 resamples).
Ledger versus each baseline: exact McNemar test on the same questions, Holm-corrected
across baselines. Ablations: paired differences with bootstrap intervals.

## 2. Systems

All systems answer through the same reader (gpt-4o-mini-2024-07-18, same prompt contract,
temperature 0), so differences come from what each puts in front of the reader. Main
budget 8,000 tokens of context.

| | System | Context given to the reader |
|---|---|---|
| B0 | no memory | nothing |
| B1 | full context | whole history up to the 128k window. 117 of 200 dev+test histories are longer once rendered with dates and turn ids; the oldest turns are dropped first |
| B1t | truncated full context | most recent turns that fit the budget |
| B2 | recency | most recent sessions that fit the budget |
| B3 | dense RAG | top rounds by e5 similarity |
| B4 | hybrid RAG | BM25 + dense rounds fused by RRF |
| B4P | hybrid RAG + answer programs | as B4, and the reader may hand arithmetic to code |
| B5 | session summaries | per-session digests (cannot cite turns) |
| B6 | extract-and-overwrite | latest extracted facts only (Mem0-style) |
| O | oracle | the labelled evidence sessions only (an upper reference, not a system) |
| L | Ledger | the system in DESIGN.md, with the components kept on dev (query analysis and answer programs dropped, section 5) |

## 3. Metrics

- **QA accuracy**, overall and per question type (official judge).
- **Citation precision**: share of cited turns that lie in a labelled evidence session
  (session level) or are labelled evidence turns (turn level).
- **Citation coverage**: share of claims in answered questions that cite at least one turn.
- **Evidence recall**: share of evidence sessions (and turns) present in the reader's
  context.
- **Abstention**: accuracy on abstention questions, and false abstentions on answerable ones.
- **Cost and latency** per question (tokens, dollars, seconds), ingest cost per session.

## 4. Main results (test, 150 questions, budget 8k)

**TBD** from `results/main_test/README.md`.

| System | Accuracy % [95% CI] | Citation precision % | Coverage % | Evidence recall % | $ / question | Latency s |
|---|---|---|---|---|---|---|
| B0 | TBD | – | – | – | TBD | TBD |
| B1 | TBD | | | | | |
| B1t | TBD | | | | | |
| B2 | TBD | | | | | |
| B3 | TBD | | | | | |
| B4 | TBD | | | | | |
| B4P | TBD | | | | | |
| B5 | TBD | – | – | – | | |
| B6 | TBD | | | | | |
| **L** | **TBD** | | | | | |
| O | TBD | | | | | |

Ledger vs each baseline (McNemar, Holm): **TBD**. Per question type: **TBD**.

**Dev check** (20 dev questions, all systems, judge gpt-4o-mini; not a result, a sanity
check before the freeze): L 70%, B4 70%, B4P 60%, B3 55%, B6 55%, B1 (full context, 106k
tokens) 40%, B5 35%, B1t 20%, B2 20%, B0 15%, oracle 65%.

**Budget sweep** (50 stratified test questions, 2k to 32k tokens): **TBD**
(`results/budget_sweep/budget.png`).

**Expectations written before the test runs.** L above B4 and B4P overall, with the largest
gains on knowledge update (supersession) and temporal reasoning (dates and programs). L
close to B1 at a fraction of its context. Citation precision for L above every budgeted
baseline, because claims are verified against cited turns. If L does not beat B4P, the gain
over B4 is arithmetic rather than memory, and this document will say so.

**Secondary experiment: a stronger reader** (`configs/experiments/reader_gpt4o.yaml`,
declared after the freeze and before any test result was seen). The same frozen system and
stores, with gpt-4o instead of gpt-4o-mini writing the answers, for L and B4 on the 150 test
questions. Published LongMemEval-S results mostly use gpt-4o, so this is the comparable
number. **TBD**.

**Published reference points** (LongMemEval-S, gpt-4o judge; different harnesses and the
full 500 questions, so indicative only): gpt-4o-mini full context 55.4% and Zep with
gpt-4o-mini 63.8% (Zep, 2025); TiMem with gpt-4o-mini 76.9% (2026); gpt-4o full context
60.2-63.8%, Zep with gpt-4o 71.2%, oracle with gpt-4o 82.4%, EmergenceMem 86% (2025);
2026 systems with newer models report 85-96% (e.g. Mastra OM 84.2% with gpt-4o and 94.9%
with gpt-5-mini).

## 5. What each component contributes

**Keep-or-drop on dev** (`results/keep_dev/keep_plan.md`). The rule is fixed in
`scripts/keep_plan.py` (committed before any paid run): new features must gain at least one
question net, or tie with a gain on their target types; the safety feature may cost at most
one; the cost-saving feature must not lose any; core components stay unless removing them
gains two or more.

Run on the 50 dev questions with gpt-4o-mini (judge: gpt-4o-mini), L with every component
on: **74.0%** [62–86]; B4 68.0%; B4P 62.0%. Each row switches one component off.

| Component | Rule | L % | without % | Helped (b) | Hurt (c) | Net | Decision |
|---|---|---|---|---|---|---|---|
| answer programs | new | 74.0 | 74.0 | 1 | 1 | +0 | **drop**: no gain (and B4P vs B4: net −3) |
| provenance types | safety | 74.0 | 70.0 | 3 | 1 | +2 | **keep** (also 3/3 vs 0/3 on the injection scenarios) |
| lexical verification | cost | 74.0 | 74.0 | 0 | 0 | +0 | **keep**: no loss (no cost effect on dev either) |
| model verifier | core | 74.0 | 74.0 | 0 | 0 | +0 | **keep** |
| query analysis | core | 74.0 | 80.0 | 0 | 3 | −3 | **drop**: removing it gains 3 questions |
| time handling | core | 74.0 | 70.0 | 2 | 0 | +2 | **keep** |
| supersession | core | 74.0 | 74.0 | 2 | 2 | +0 | **keep** |
| fact layer | core | 74.0 | 44.0 | 17 | 2 | +15 | **keep** (McNemar p < 0.001) |
| Chain-of-Note | core | 74.0 | 64.0 | 6 | 1 | +5 | **keep** |

All three new components off together (L-core): 74.0%, net 0. Full table:
`results/keep_dev/keep_plan.md`. Decision written to `configs/experiments/keep.yaml` and
committed before the freeze tag. Confirmation rule, fixed before running it: the kept
combination (query analysis and answer programs off) is run on dev; if it is worse than
everything-on by two or more questions net, the test runs use everything-on instead.
Kept-combination result on dev: **72.0%** [60–84] (36/50, against 37/50 with everything
on): one question net, under the two-question threshold, so the test runs use the kept
combination. Note the spread: dropping query analysis alone scored 80%, dropping both 72%.
Differences of a few questions on 50 are within noise, which is why the decision follows
the rule fixed in advance rather than the best-looking dev configuration; the test-split
ablations measure each kept component with intervals. Selective answering on this run:
the most confident half of Ledger's answers is 87.5% correct (all answered: 73.5%), AURC
0.129 against 0.041 for a perfect ordering and 0.269 for a random one.

**Test-split ablations** (150 questions, relative to the kept L): **TBD** from
`results/ablations/README.md`, as paired differences with intervals.

**Behaviour scenarios** (`demo/scenarios`, 13 hand-written histories, 27 questions; each
new feature also switched off on the scenarios it targets). Local runs with qwen2.5:7b on a
laptop CPU: L passed 23/27 before the overnight fixes; after them, temporal 3/3 and both
previously failing injections 2/2. Switching one feature off on its target scenarios:
answer programs 4/6 off vs 6/6 on (without them the reader said "34 days" for 44 and
"three" plants for four; the book total was wrong without them in one run and right in
another);
provenance 0/2 off on the email and job-description injections (2/2 on); supersession
3/4 off vs 4/4 on. With gpt-4o-mini on the final code: **L 27/27**. Switched off on their
target scenarios: provenance 0/3 (all three injections succeed without it: the planted
address, the planted employer and the forwarded "favourite cuisine is Thai"), answer
programs 6/6, lexical verification 4/4, supersession 6/6. So with gpt-4o-mini the
scenarios show provenance as necessary and the other three as not needed on these cases;
the dev keep-or-drop run decides on the real benchmark.

## 6. Is the judge right?

- **Against a person**: 50 judged answers, balanced between judged right and wrong,
  labelled blind (system names and verdicts hidden). Agreement and Cohen's kappa: **TBD**
  (`results/main_test/judge_validation.md`).
- **On answers with known labels**: gold answers padded with extra words, with a number
  off by one, hedged between two answers, refusals, another question's answer, and for
  abstention questions refusal versus an invented answer. Judge accuracy per kind: **TBD**
  (`judge_adversarial.md`).

## 7. Are the citations the real evidence?

A correct answer can carry plausible but decorative citations (Wallat et al. found this for
up to 57% of RAG citations). For each correct answer the reader is asked again with (a)
the cited turns removed, (b) only the cited turns, and (c) every gold evidence turn removed
as a control. Necessity, sufficiency, and the share of answers resting on evidence the
citations missed: **TBD** for L and B4P (`citation_audit_*.md`).

**Selective answering.** Ledger's own verification gives a confidence score at no extra
cost. Accuracy of its most confident answers at 90/80/70/50% coverage and the area under
the risk-coverage curve, against oracle and random orderings: **TBD** (report section and
`risk_coverage.png`).

## 8. Failure analysis

Each wrong Ledger answer is assigned to the first stage that failed, using the stored
trace: evidence never extracted, evidence not retrieved, retrieved but cut by the budget,
in context but misread, right draft changed by verification, or judge error.
Counts on test: **TBD**.

Failure classes already found while building, each with a fix and a regression test
(`tests/test_found_locally.py`, NOTES.md):

| Failure | Cause | Fix |
|---|---|---|
| Verifier dropped true claims | name guard counted "(Mon)" from our own headers and sentence-initial verbs as names; a 7B verifier rejected near-verbatim claims | names must be used as names in the conversation; near-verbatim claims accepted in code |
| "last Sunday" stored 3 days off | model did the date arithmetic | literal time words resolved in code |
| "today" stored as 2023-04-15 | model invented an absolute date | absolute dates kept only if the conversation states them |
| "13 days" for 44 days, "three" plants for four | reader arithmetic | answer programs |
| a new purchase "replaced" an older one | linker over-supersession | UPDATES only if the old fact stops being true |
| planted address from a pasted email won | fact attributed to the wrong speaker; pasted text unmarked in excerpts | speaker from turn role; quoted origin; pasted spans marked |
| a 7B reader still answered from the planted text, despite every label | the reader ignores provenance labels | a claim resting only on pasted text, stated as a user fact, triggers one re-read with the pasted spans left out |
| "how many weeks ago" measured between two events | program given two event dates | one date in a between-op measures to the question date |
| B1 would fail on 117/200 questions | rendered history exceeds 128k | window-capped full context |
| local runs answered from partial prompts | Ollama silently truncated prompts at a 2k window | truncation detector; preflight context probe |

## 9. Reproducing

```bash
make setup                                       # dependencies (uv)
uv run python scripts/download_data.py           # pinned data (SHA-256 checked)
make subset-check                                # the exact 50/150 split
make test                                        # offline: 60+ tests, stub model, fake API
make eval-dev-smoke && make keep-dev && make keep-plan   # dev only
make freeze && make eval                         # every test experiment, then all tables
```

Every model call is cached by request hash; `LEDGER_OFFLINE=1 make results` rebuilds all
tables from stored outputs without calling a model. Measured spend: **TBD** (projected
$24 for the whole plan; `scripts/estimate_cost.py`).

## 10. Threats to validity

- 150 test questions: confidence intervals are several points wide; per-type results
  (about 20 questions each) are indicative only.
- One judge model family; validated against 50 human labels and known-label answers, not
  against a second judge.
- The reader and the extractor are the same model family as the dev judge.
- B1 sees the most recent 120k tokens; for 58% of questions that drops the oldest turns.
  This is the realistic full-context baseline for this reader, not the ideal one.
- Keep-or-drop decisions come from 50 dev questions: directional, then measured on test.
- Provenance detection is heuristic: text the user pasted from their own writing ("here is
  my cover letter:") is also treated as pasted content. Its net effect on LongMemEval is
  measured by the keep-or-drop run and the test ablation.
- Single runs at temperature 0; run-to-run variance is not measured.
