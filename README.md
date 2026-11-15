# Ledger: agent memory across sessions, with sources for every claim

Ledger gives a chat agent a memory of past conversations. The memory survives restarts,
fits in a fixed context budget, and every claim the agent makes about the past points to
the exact turns it came from, so you can check it.

Under the hood it is one SQLite database, with each user kept separate: an append-only log
of every turn, facts extracted from it with dates attached, and links from newer facts to the
ones they replace.
Answers are built from a small, budgeted slice of that, and each claim's citations are
checked before the answer goes out. The `memeval` harness in this repo compares it with nine
baselines and an oracle on LongMemEval.

Between conversations, Ledger Sleeps reorganises the memory with no model call: a graph of
what held when, beliefs that end when what they rest on ends, an audit against the raw
turns, and a statistical certificate for when the graph may answer alone. On two held-out
tests with a local 7B reader it answers 90.5% and 71.7% correctly, against 69.0% and 60.0%
for hybrid retrieval ([below](#ledger-sleeps-a-memory-that-works-on-itself-between-conversations)).

Design: [DESIGN.md](DESIGN.md) · Evaluation: [EVAL.md](EVAL.md) · Lab notebook:
[NOTES.md](NOTES.md) · Walkthrough video: _link_

## Results

LongMemEval-S, 150 held-out test questions. Every system uses the same reader
(gpt-4o-mini) and the same 8k-token context, except where noted.

| System | Accuracy [95% CI] | Cites labelled evidence\* |
|---|---|---|
| **Ledger** | **78.7% [72.0–84.7]** | **98.9%** |
| Hybrid retrieval (BM25 + e5, fused), best baseline | 70.7% [63.3–78.0] | 73.9% |
| Extract-and-overwrite memory (Mem0-style) | 59.3% | – |
| Whole history in context (~106k tokens) | 56.0% | – |
| Oracle: only the sessions that hold the answer | 80.0% | – |
| Ledger, gpt-4o reader | 86.0% [80.0–91.3] | – |
| Hybrid retrieval, gpt-4o reader | 79.3% [72.7–85.3] | – |

\*Share of correct answers whose citations include a turn the benchmark labels as evidence
(EVAL.md section 7).

Ledger is 8.0 points ahead of hybrid retrieval on this test (p = 0.036, or 0.071 after
correcting for nine comparisons), which on 150 questions is suggestive rather than settled.
So I drew 150 more questions the system had never seen and ran it once more: 76.0% against
66.0%, a 10-point lead (p = 0.014). Over all 300 held-out questions the gap is 9.0 points
[+4.0, +14.0], p = 0.0007. Dense retrieval alone (69.3%) is about as close as hybrid; every
other baseline is behind by a margin that survives the correction.

**Beyond LongMemEval-S** (EVAL.md section 12). LongMemEval-S is close to saturated for
strong systems, so I added three harder tests, each frozen before it was run once:

| Test (questions) | Ledger | Hybrid retrieval | Other reference points |
|---|---|---|---|
| Stress tests on real 115k-token histories (168) | 85.7% | 85.7% | extract-and-overwrite 51.2%, oracle 86.3% |
| BEAM, 8 conversations, 10 abilities (160) | 46.7 | 50.1 | rubric score, BEAM's own judge |
| FactConsolidation, 32k (200) | 26.0% | 28.5% | not what Ledger was built for: 2,310 contradicting synthetic facts |

Ledger's lead does not carry over as a lead: it ties retrieval on the stress tests and is
3.4 points behind on BEAM and 2.5 on FactConsolidation, all within noise. It does beat extract-and-overwrite memory by 34.5
points, and it wins clearly on counting across sessions (83% against 58%). Where it loses is
attribution (a look-alike fact about someone else, a message pasted for someone else) and, on
BEAM, details buried in long code and drafts that never reach the 8k context.

**Two fixes from those failures** (EVAL.md section 13). Over half of Ledger's stress-test
misses were questions about an earlier date ("who was my tutor on 11 May?"), so a date named
in the question now marks each changing fact as in force, already replaced or not yet stated
on that day, computed in code from the stored history. And a fact about another person can no
longer replace the user's own. Developed on build sets only, then tested once on questions
nothing had touched:

| Fresh test (questions) | Before | After |
|---|---|---|
| Stress tests, 24 new histories (84) | 83.3% | **89.3%** |
| of which value on an earlier date (12) | 33.3% | **83.3%** |
| BEAM, 2 new conversations (40) | 34.3 | 34.0 |
| LongMemEval-S dev2 (100) | 68.0% | 67.0% |

Both are on by default now (`configs/ledger.yaml`). The version evaluated in the sections
before is `configs/experiments/keep.yaml`, and the branch `longmemeval-final` keeps the code
as it was before the fixes.

## Ledger Sleeps: a memory that works on itself between conversations

Between conversations Ledger sleeps, with no language-model call (EVAL.md section 15). It
builds a graph of which value each attribute of the user's life held when; ends facts
whose support ended ("Daniel is the property manager for my flat" stops when the user
moves out of the flat); checks each belief against the raw conversation; and certifies,
with a statistical test on build sets, when the graph may answer on its own (error under
10% at 95% confidence). At question time a certified belief answers alone with its
citation, and everything else goes to the reader with the graph's timelines.

Tested once, after a freeze, end to end, with a local 7B reader (qwen2.5:7b) for every
system:

| Held-out test (questions) | Ledger Sleeps | Ledger | Hybrid retrieval |
|---|---|---|---|
| Stress fresh2: 24 histories no run had used (84) | **90.5%** | 72.6% | 69.0% |
| of which chains of updates (24) | **83.3%** | 45.8% | 50.0% |
| FactConsolidation, 32k, single-hop (100)\* | **71.7%** | 42.0% | 60.0% |
| of which facts that changed (63) | **60.3%** | 17.5% | 44.4% |

\*One 32k history whose questions section 12 had used, never used to develop Ledger Sleeps,
so a boundary check rather than a fresh test. The local reader stopped on a repeating
output for one question, so Ledger Sleeps' score (and LS-recall's below) is over 99 (71.0%
with that question counted wrong).

Ledger Sleeps is ahead of Ledger by 17.9 points on fresh2 [+8.3, +27.4] and 30.3 on
FactConsolidation [+20.2, +40.4], and ahead of hybrid retrieval by 21.4 [+11.9, +31.0] and
12.1 [+2.0, +22.2]; every prediction written before the runs held. The graph answered
about half the questions alone, and the reader read about half as many tokens.

Where it is not better: on LongMemEval (held out, context only) it finds as much evidence
as Ledger (97.7% of evidence turns against 97.6%) but ranks it worse than hybrid retrieval
(MRR 0.66 against 0.74; LS-recall, below, fixes this); the per-user retrieval adapter the
sleep trains did not measurably help; and its memory costs more to build than plain
retrieval (extraction, then the sleep pass on the CPU).

**LS-recall** (EVAL.md section 16) is Ledger Sleeps plus four additions built after the
freeze, each behind a switch that is off in Ledger Sleeps: drafts built at question time
(a chain the sleep split is rebuilt on one dated line; a fact that ended is drafted as
"none now"), a stepping-stone rule for chains, belief-routed ranking, and shadow reads.

| Test (questions) | Ledger Sleeps | LS-recall | Hybrid retrieval |
|---|---|---|---|
| Stress fresh2 (84) | 90.5% | **94.0%** | 69.0% |
| FactConsolidation (100)\* | **71.7%** | 70.7% | 60.0% |
| LongMemEval test, ranking (MRR, 141) | 0.664 | **0.771** | 0.737 |
| LongMemEval test2, ranking (MRR, 141) | 0.657 | **0.745** | 0.708 |

On the stress questions LS-recall gains three questions on fresh2 and one on development
(94.0% against 92.0%) and loses none. On FactConsolidation it loses one question, the one
speculative answering also loses: the reader accepted an old value the graph had flagged
as possibly replaced. The rule written before its runs (at least level with Ledger Sleeps
on stress development, fresh2 and FactConsolidation) therefore fails by one question, and
Ledger Sleeps stays the frozen system.

Belief-routed ranking removes Ledger Sleeps' ranking weakness: on both LongMemEval sets it
ranks above hybrid retrieval (+0.036 MRR over the 282 questions [+0.010, +0.063]; BEAM
development 0.598 against 0.565) with exactly the same evidence in context as Ledger
Sleeps. The LongMemEval sets had been looked at after the freeze, so this is a second look,
not a fresh test. Shadow reads (the reader re-answers a tenth of the graph's own answers)
showed that a 7B reader is a poor check on the graph: it disagreed 8 times in 18, and the
graph was right all 8 times.

## What worked and what didn't

| Tried | Result |
|---|---|
| Extracting typed, dated facts from each session and retrieving them next to the raw turns | Carries the whole gain: without it Ledger drops to 67.3%, level with plain retrieval |
| Hybrid keyword + embedding retrieval over whole question-answer rounds | Finds the evidence 99.8% of the time; reading it is now the weak step |
| Chain-of-Note reading (notes on each excerpt before answering) | Small gain (+2), but the reader refuses less often when it should |
| Provenance (pasted text is never treated as the user's own words) | No accuracy gain on LongMemEval (2 points higher without it, not significant); it is the only thing that stops the injection scenarios (3/3 vs 0/3) |
| Supersession links and a citation verifier | No accuracy gain (each 2 points higher switched off, not significant); they buy fact history and checked citations |
| Query rewriting, and answer programs (the model states arithmetic, code computes it) | Rewriting cost 3 dev questions and programs gained none, so both were dropped before the test |
| Later: keep claims the verifier rejects, flagged, instead of dropping them | No effect on 150 dev questions; the verifier never dropped a claim there |
| Later: more raw text for questions about what the assistant said | +1 question on dev, dropped |
| Later: show each date's distance from the question date, computed in code | +6 on dev, but no gain on test (2 questions down on the fresh test2, 2 up on the main test): it helps counting and date questions, but the reader stops refusing questions it can't answer |
| Keyword search for Hindi and other Indic scripts | Was broken (words split at vowel signs, Indic query words dropped); fixed |
| Sleep: the graph's read path (certified answers, timelines, belief maintenance, the audit, counting sessions in code) | Carries Ledger Sleeps' gains: stress counting questions 100% (Ledger 50%), chains of updates 83.3% (45.8%) |
| Sleep: a per-user retrieval adapter trained on the graph's own exam | No measurable gain on held-out evidence or ranking; the exam was easier than real questions (EVAL.md 15.1) |
| Shadow reads judged by the 7B reader | A poor alarm: every disagreement was the reader's mistake (EVAL.md 16.1) |

What I would try next: check that a question's premise exists in memory before answering;
extract each fact's subject as its own field, checked against the turn; and send any
speculative draft that a later round doubts to the full read. Counting in code, the other
idea from the LongMemEval failures, is now done by the sleep's graph. Details in
[EVAL.md](EVAL.md), sections 5, 8, 11 and 16.

## Quickstart

Needs [uv](https://docs.astral.sh/uv/) and Python 3.10+.

```bash
git clone https://github.com/doraemonashish/ledger-memory && cd ledger-memory
cp .env.example .env            # add OPENAI_API_KEY (or: uv run python scripts/set_key.py, input hidden)
make setup                      # pinned deps + local e5 embeddings, downloads and hash-checks LongMemEval
make test                       # offline tests (stub model and a fake OpenAI server)
make demo                       # cross-session demo with restarts (gpt-4o-mini)
```

Without an API key everything also runs locally with [Ollama](https://ollama.com):

```bash
ollama pull qwen2.5:7b-instruct
make demo PROFILE=ollama
```

Ollama's default context window is small and it cuts long prompts without warning. For
anything beyond the demo, raise it before starting Ollama (Windows: `setx
OLLAMA_CONTEXT_LENGTH 16384` and restart the app; macOS/Linux: `OLLAMA_CONTEXT_LENGTH=16384
ollama serve`). Local mode is for trying things out; the reported results use the API models.

Before spending anything, these run locally (Ollama) and again with the key:

```bash
uv run python scripts/preflight.py --profile ollama     # key, schemas, live calls, context window
uv run python scripts/scenario_check.py --profile ollama --variants all   # 13 behaviour scenarios
uv run python -m memeval.run configs/experiments/local_dev.yaml           # 7 real questions, every system
uv run python scripts/estimate_cost.py                  # projected $ and hours for the paid plan
```

## Checking it in a few minutes, without an API key

```bash
make setup                        # pinned deps + hash-checked LongMemEval download
make test                         # offline tests: persistence, provenance, supersession, dates
make demo PROFILE=stub            # cross-session demo with restarts, deterministic stub model
LEDGER_OFFLINE=1 make results     # rebuilds every table in results/ from the raw outputs in runs/
```

The last command reproduces the committed tables exactly: from a clean checkout, `git
status` shows nothing changed afterwards. The stub model only exercises the mechanics; for
real answers use `make demo`.

## Using the memory

Each `mem` command is a new process, so whatever it remembers came from disk. The CLI runs
`configs/ledger.yaml`: the evaluated configuration plus the two fixes adopted in EVAL.md
section 13. Point `LEDGER_CONFIG` at `configs/experiments/keep.yaml` to run exactly the
version evaluated in sections 4 to 12, or at another YAML file to try something else.

```bash
uv run mem ingest demo/asha_s1.json demo/asha_s2.json --user asha   # past sessions (JSON)
uv run mem chat --user asha                  # chat; the session is saved on /exit
uv run mem ask "Where do I live now?" --user asha --budget 8000
uv run mem trace last --user asha --html out/trace.html   # claims -> cited turns -> verdicts
uv run mem facts --user asha --all           # extracted facts, current and superseded
uv run mem history s1:f0 --user asha         # every version of one fact
uv run mem stats --user asha
uv run mem forget --user asha                # erase everything stored for a user

# Sleep (EVAL.md section 15; no model call)
uv run mem sleep --user asha                 # graph, exam, adapter, gate; prints the report
uv run mem graph --user asha                 # each attribute's versions and how they changed
uv run mem exam --user asha                  # the self-exam and the tests that still fail
uv run mem ask "Where do I live now?" --user asha --sleep   # answer from the sleep state
uv run mem chat --user asha --sleep          # and sleep again after the session is saved
uv run python scripts/demo_sleep.py          # walkthrough: four stress questions, what one sleep
                                             # builds and how each is answered (--reader: Ollama;
                                             # needs the stress stores, see its message)
```

A session file is `{"date": "2026-10-03T19:10", "turns": [{"role": "user", "content": "..."}, ...]}`
(or a list of them). Memory lives in `~/.ledger/ledger.db` (override with `LEDGER_HOME` or
`--db`). The trace also lists any names the answer mentions that none of its claims back.

From Python, reading the same memory with the same settings as the CLI:

```python
from pathlib import Path

from ledger.cli import cli_config          # the default settings (configs/ledger.yaml)
from ledger.config import load_profile
from ledger.llm import LLMClient
from ledger.memory import Ledger
from ledger.store import Store

home = Path.home() / ".ledger"
llm = LLMClient(load_profile("openai"), home / "llm_cache.db")
led = Ledger(Store(home / "ledger.db"), llm, cli_config())
ans = led.answer("asha", "Which shoes did you recommend?", "2026-11-07T10:00", budget=8000)
print(ans.text, [(c.text, c.cites, c.verdict) for c in ans.claims])
```

## Running the evaluation

| Step | Command | What it does |
|---|---|---|
| 1 | `make subset` | Builds `data/subset_ids.json`: 50 dev + 150 test questions, stratified, seed 2026 |
| 2 | `make eval-dev-smoke` | 20 dev questions, every system, cheap judge. The first paid run |
| 3 | `make eval-dev` | All 50 dev questions, for tuning |
| 4 | `make freeze` | Tags `v-frozen`; the harness refuses the test split before this tag exists (published as branch `frozen`, because the remote rejects tag pushes) |
| 5 | `make eval` | **The one command**: main test run, ablations, budget sweep, citation audits, judge checks, then every table |
| 6 | `make results` | Rebuilds every table and plot from `runs/` with the network off (`LEDGER_OFFLINE=1`) |
| 7 | `make subset-fresh`, `make ingest-fresh`, `make changes`, `make test2` | The second split from the 300 unused questions (dev2 100, test2 150), the later changes and the one test2 run (EVAL.md section 11). test2 is refused before the local tag `test2-frozen` (published as branch `frozen-test2`) |
| 8 | `make valset` | What the existing runs say about validation sets and choosing questions (`results/valset/`, no model calls) |
| 9 | `make hard-setup`, `make hard-cost`, `make hard-build`, `make hard-freeze`, `make hard-test` | The evaluations beyond LongMemEval-S (EVAL.md section 12): download and convert FactConsolidation and BEAM, check the stress tests, show the cost, run the build sets, freeze, run each test once. `make hard-more` runs the rest when more credits are available |
| 10 | `make general-dev`, `git tag general-frozen`, `make general-test` | The two fixes of EVAL.md section 13: development on build sets and LongMemEval-S dev2, then the fresh test once |
| 11 | `make next-dev`, `git tag next-frozen`, `make next-test` | Read-time changes for BEAM (EVAL.md section 14): written down but not run; its two untouched sets went to step 12 instead |
| 12 | `make sleep-calibrate`, `make sleep-build`, `make sleep-dev`, `make sleep-dev-e2e`, `make sleep-freeze`, `make sleep-heldout`, `make sleep-fresh` | Ledger Sleeps and LS-recall (EVAL.md sections 15 and 16): thresholds and the certificate from the build sets, development runs, the freeze (tag `sleep-frozen`, published as branch `frozen-sleep`), then the held-out context runs and the end-to-end runs with the local reader (Ollama). The fresh2 stores are built once beforehand with `stress_fresh2.yaml --ingest-only` ($0.87) |

Each run writes raw outputs to `runs/<name>/` (`answers.jsonl`, `judge.jsonl`,
`ingest.jsonl`, `usage.jsonl`, `run.json`) and tables to `results/<name>/README.md`, plus
LongMemEval-format hypothesis files in `results/<name>/hyp/` for the official scorer. Runs
resume where they stopped. Every model call is cached in `cache/llm_cache.db`, so a rerun
with the same cache costs nothing and works offline.

Model choices live in `configs/models.yaml` (profiles `openai`, `openai_4o_reader`, `ollama`,
`ollama_small`, `sarvam_reader`, `stub`) and experiments in `configs/experiments/`. A
spending guard stops paid calls at `spend_cap_usd` ($49 in `configs/models.yaml`; set
`LEDGER_SPEND_CAP` in `.env` to use another cap without editing the file). A run stopped by
the guard keeps its finished answers and resumes when run again. `make check-judge` checks
the judge prompts against the official LongMemEval and BEAM code.

## Runtime and cost

Sections 1 to 11 of EVAL.md cost **$41.17** by the usage log (the log runs about 5% above
what OpenAI bills):

| Item | Cost |
|---|---|
| Dev runs | $4.33 |
| Main test (incl. the one-off ingest of 7,093 sessions, $9.03) | $12.59 |
| Citation audits and judge checks | $1.22 |
| Ablations | $1.24 |
| Budget sweep | $1.95 |
| gpt-4o reader | $7.03 |
| Second split: ingest of 8,814 new sessions | $11.06 |
| Second split: the later changes, the gpt-4o re-judge, test2 | $1.75 |

Per question, Ledger costs $0.0015 to answer with gpt-4o-mini, plus about $0.06 per
47-session history at ingest. The whole-history baseline costs $0.0161 per question.

On a laptop with an OpenAI account allowed 2M gpt-4o-mini tokens a minute, the main test run
(11 systems × 150 questions, including ingest) took 1 h 37 min with 8 question workers and 6
extraction workers. Ledger's median answer takes 5.7 s. Wall-clock time is set by the rate
limit, not by money: `scripts/preflight.py --profile openai` reads your real limits, and
`estimate_cost.py --limits out/preflight_openai.json` plans with them. At a new account's
200k tokens a minute, plan on about 11 hours.

The evaluations beyond LongMemEval-S (EVAL.md section 12) cost $5.08 in all: build sets
$0.96, stress test $1.43, BEAM $1.92, FactConsolidation $0.77. `make hard-cost` prints the
estimate from exact token counts before anything is spent; the remaining systems and the
larger sets would cost about $17 more. The two fixes in section 13 cost about $1.3 to
develop and test; section 14 was not run. Ledger Sleeps and LS-recall (sections 15 and 16)
cost $0.87, for gpt-4o-mini to extract the fresh2 stores; everything else ran on a laptop
(e5 embeddings on the CPU, qwen2.5:7b through Ollama). In all, about $48.4.

## Repository map

```text
src/ledger/     the memory: store, ingest, retrieval, reader, verifier, CLI; sleep (graph.py,
                exam.py, adapter.py, sleep.py, bounds.py)
src/memeval/    the harness: data, systems (B0-B6, oracle, Ledger), judge, metrics, stats, report
configs/        model profiles and experiment configs
scripts/        data download, splits, preflight, cost estimate, scenario checks, keep-or-drop
                rules, citation audit, judge validation, the unattended local suite, and for
                section 12: benchmark download and conversion, stress-test generation,
                validation-set study, subset check; for Ledger Sleeps: threshold
                calibration and certificate, context diffs, the walkthrough demo
data/           split ids, pinned hashes, benchmark sources and subsets, stress tests
tests/          unit, persistence, provenance, regression and end-to-end harness tests,
                and a fake OpenAI server for the paid code paths
demo/           the Asha sessions and 13 behaviour scenarios
DESIGN.md       architecture and decisions        EVAL.md   protocol and results
NOTES.md        lab notebook: what I tried, what failed, what changed
runs/ results/  raw outputs and generated tables (committed)
```
