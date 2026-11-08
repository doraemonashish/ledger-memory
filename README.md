# Ledger: provenance-first agent memory across sessions

Ledger gives an agent memory of past conversations that survives restarts, stays within a
fixed context budget, and backs every claim about the past with the exact turns it came from.
It keeps an append-only log of every turn in one SQLite file, derives facts with validity
dates from it, retrieves within a token budget, and checks each claim in an answer against
the turns it cites. The `memeval` harness evaluates it on LongMemEval against six baselines.

- Design: [DESIGN.md](DESIGN.md) · Evaluation: [EVAL.md](EVAL.md) · Walkthrough video: _link_
- Status: system and harness complete and tested offline; dev and test runs in progress.

## Quickstart

Requires [uv](https://docs.astral.sh/uv/) and Python 3.10+.

```bash
git clone https://github.com/doraemonashish/ledger-memory && cd ledger-memory
cp .env.example .env            # add OPENAI_API_KEY
make setup                      # install pinned deps + local e5 embeddings, download and hash-check LongMemEval
make test                       # offline tests (stub model and a fake OpenAI server)
make demo                       # cross-session demo with restarts (uses gpt-4o-mini)
```

No API key? Everything also runs fully local with [Ollama](https://ollama.com):

```bash
ollama pull qwen2.5:7b-instruct
make demo PROFILE=ollama
```

Ollama's default context window is small and it truncates longer prompts silently. For
anything beyond the demo, raise it before starting Ollama (Windows: `setx OLLAMA_CONTEXT_LENGTH 16384`,
then restart the Ollama app; macOS/Linux: `OLLAMA_CONTEXT_LENGTH=16384 ollama serve`).
Local mode is for demos and development; reported results use the API models.

Before spending anything, these run locally (Ollama) and again with the key:

```bash
uv run python scripts/preflight.py --profile ollama     # key, schemas, live calls, context window
uv run python scripts/scenario_check.py --profile ollama --variants all   # 9 behaviour tests
uv run python -m memeval.run configs/experiments/local_dev.yaml           # 7 real questions, every system
uv run python scripts/estimate_cost.py                  # projected $ and hours for the paid plan
```

## Using the memory

Each `mem` command is a new process, so whatever it remembers came from disk.

```bash
uv run mem ingest demo/asha_s1.json demo/asha_s2.json --user asha   # past sessions (JSON)
uv run mem chat --user asha                  # chat; the session is saved on /exit
uv run mem ask "Where do I live now?" --user asha --budget 8000
uv run mem trace last --user asha --html out/trace.html   # claims -> cited turns -> verdicts
uv run mem facts --user asha --all           # extracted facts, current and superseded
uv run mem history s1:f0 --user asha         # supersession chain for one fact
uv run mem stats --user asha
uv run mem forget --user asha                # erase everything stored for a user
```

A session file is `{"date": "2026-10-03T19:10", "turns": [{"role": "user", "content": "..."}, ...]}`
(or a list of them). Memory lives in `~/.ledger/ledger.db` (override with `LEDGER_HOME` or `--db`).

From Python:

```python
from ledger.config import load_profile
from ledger.llm import LLMClient
from ledger.memory import Ledger
from ledger.store import Store

led = Ledger(Store("ledger.db"), LLMClient(load_profile("openai"), "llm_cache.db"))
ans = led.answer("asha", "Which shoes did you recommend?", "2026-11-07T10:00", budget=8000)
print(ans.text, [(c.text, c.cites, c.verdict) for c in ans.claims])
```

## Running the evaluation

| Step | Command | What it does |
|---|---|---|
| 1 | `make subset` | Builds `data/subset_ids.json`: 50 dev + 150 test questions, stratified, seed 2026 (commit it) |
| 2 | `make eval-dev-smoke` | 20 dev questions, every system, cheap judge. First paid run |
| 3 | `make eval-dev` | All 50 dev questions, for tuning |
| 4 | `make freeze` | Tags `v-frozen`; the harness refuses the test split before this tag exists |
| 5 | `make eval` | **The one command**: main test run, ablations, budget sweep, M slice, then every table |
| 6 | `make results` | Rebuilds every table and plot from `runs/` with the network off (`LEDGER_OFFLINE=1`) |

Each run writes raw outputs to `runs/<name>/` (`answers.jsonl`, `judge.jsonl`, `ingest.jsonl`,
`usage.jsonl`, `run.json`) and tables to `results/<name>/README.md`, plus LongMemEval-format
hypothesis files in `results/<name>/hyp/` for the official scorer. Reruns resume from where
they stopped. All model calls are cached in `cache/llm_cache.db`, so a rerun with the shared
cache costs nothing and works offline.

Model choices live in `configs/models.yaml` (profiles `openai`, `ollama`, `sarvam_reader`,
`stub`); experiments in `configs/experiments/`. A spending guard stops paid calls at
`spend_cap_usd` (default $90).

**Before the final test run:** `make check-judge` diffs the judge prompts in
`src/memeval/judge.py` against the official LongMemEval evaluation script.

## Runtime and cost

_Measured numbers go here after the runs._ `scripts/estimate_cost.py` counts input tokens
exactly from the real prompts and questions: the whole plan (dev check, keep-or-drop run,
main test, ablations, budget sweep) is about 107M gpt-4o-mini tokens plus 0.8M gpt-4o judge
tokens, about **$24**. Wall-clock is set by the account's rate limit, not by money: about
11.5 hours at a new account's tier-1 limit (200k tokens/min), about 2-3 hours at tier 2 or
above with more workers. `scripts/preflight.py --profile openai` reads your real limits and
`estimate_cost.py --limits out/preflight_openai.json` re-plans with them.

## Repository map

```text
src/ledger/     the memory system: store, ingest, retrieval, reader, verifier, CLI
src/memeval/    the harness: data, systems (B0-B6, oracle, Ledger), judge, metrics, stats, report
configs/        model profiles and experiment configs
scripts/        data download, subset, preflight, cost estimate, scenario checks, keep-or-drop,
                citation audit, judge validation, the unattended local suite
tests/          unit, persistence, provenance, regression and end-to-end harness tests,
                and a fake OpenAI server for the paid code paths
demo/           the scripted Asha sessions and 13 behaviour scenarios
DESIGN.md       architecture and decisions        EVAL.md   protocol and results
NOTES.md        lab notebook: what was tried, what failed, what changed
runs/ results/  raw outputs and generated tables (committed)
```
