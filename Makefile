# Ledger: one-command entry points. See README.md.
PROFILE ?= openai
DEMO = LEDGER_HOME=out/demo uv run mem
RUNS = $(wildcard runs/*/run.json)
# scenario report for keep-plan: a fresh `make scenarios` run if there is one, else the committed one
SCENARIOS = $(firstword $(wildcard out/scenarios/openai/report.json) results/scenarios/openai/report.json)

.PHONY: sleep-calibrate sleep-build sleep-dev sleep-dev-e2e sleep-freeze sleep-heldout sleep-fresh sleep-demo next-dev next-test general-dev general-test valset beam-subset-check hard-setup hard-check hard-cost hard-build hard-freeze hard-test hard-more
.PHONY: cost keep-dev keep-plan audit judge-adversarial judge-sheet judge-score local-suite setup test fixture demo subset subset-check check-judge preflight scenarios estimate ingest-test subset-fresh subset-fresh-check ingest-fresh changes test2 eval-dev-smoke eval-dev freeze eval eval-main eval-ablations eval-sweep eval-reader eval-m eval-local eval-local-dev results clean

setup:            ## install pinned deps (incl. local e5 embeddings) and download + hash-check the data
	uv sync --extra dev --extra local
	uv run python scripts/download_data.py

test:             ## unit, persistence and provenance tests (offline, stub model)
	uv run pytest

fixture:          ## offline end-to-end run of the whole harness on the synthetic fixture
	uv run python -m memeval.run configs/experiments/fixture.yaml

demo:             ## Asha demo: each step is a fresh process, so memory must come from disk
	$(DEMO) forget --user asha --yes
	$(DEMO) ingest demo/asha_s1.json --user asha --profile $(PROFILE)
	@echo "---- process exits; a new process ingests session 2 ----"
	$(DEMO) ingest demo/asha_s2.json --user asha --profile $(PROFILE)
	@echo "---- process exits; a new process answers from memory ----"
	$(DEMO) ask "Where do I live now?" --user asha --date 2026-11-07 --profile $(PROFILE)
	$(DEMO) ask "Which running shoes did you recommend to me?" --user asha --date 2026-11-07 --profile $(PROFILE)
	$(DEMO) ask "How many days are left until my half marathon?" --user asha --date 2026-11-07 --profile $(PROFILE)
	$(DEMO) ask "What did I tell you about my cat?" --user asha --date 2026-11-07 --profile $(PROFILE)
	$(DEMO) facts --user asha --all
	$(DEMO) trace last --user asha --html out/demo/trace.html
	@echo "---- Ledger Sleeps: the memory sleeps (no model call), then answers from its beliefs ----"
	$(DEMO) sleep --user asha --profile $(PROFILE)
	$(DEMO) graph --user asha --profile $(PROFILE)
	$(DEMO) ask "Where do I live now?" --user asha --date 2026-11-07 --profile $(PROFILE) --sleep

subset:           ## build data/subset_ids.json (50 dev / 150 test, seed 2026)
	uv run python scripts/make_subset.py

subset-check:     ## verify the committed subset is reproduced byte for byte
	uv run python scripts/make_subset.py --check

check-judge:      ## diff our judge prompts against the official LongMemEval script
	uv run python scripts/check_judge_prompts.py

eval-dev-smoke:   ## first paid run: 20 dev questions, all systems (a few dollars)
	uv run python -m memeval.run configs/experiments/dev_smoke.yaml

eval-dev:         ## all 50 dev questions (tuning)
	uv run python -m memeval.run configs/experiments/dev.yaml

keep-dev:         ## leave-one-out run on dev: what each Ledger component contributes
	uv run python -m memeval.run configs/experiments/keep_dev.yaml

keep-plan:        ## apply the pre-registered keep/drop rule; writes configs/experiments/keep.yaml
	uv run python scripts/keep_plan.py runs/keep_dev --scenarios $(SCENARIOS)

freeze:           ## freeze configs before any test run
	git tag v-frozen && echo "tagged v-frozen at $$(git rev-parse --short HEAD)"

eval: eval-main eval-ablations eval-sweep eval-reader audit judge-adversarial results  ## THE one command: every test-set experiment in EVAL.md, then all tables (M slice: see eval-m)

eval-main:
	uv run python -m memeval.run configs/experiments/main_test.yaml
eval-ablations:
	uv run python -m memeval.run configs/experiments/ablations.yaml
eval-sweep:
	uv run python -m memeval.run configs/experiments/budget_sweep.yaml
eval-reader:      ## secondary experiment: same frozen system, gpt-4o writes the answers
	uv run python -m memeval.run configs/experiments/reader_gpt4o.yaml
eval-m:
	uv run python -m memeval.run configs/experiments/m_slice.yaml
audit:            ## erase-and-re-ask citation audit of Ledger and the strongest baseline
	uv run python scripts/citation_audit.py runs/main_test --system L
	uv run python scripts/citation_audit.py runs/main_test --system B4

judge-adversarial: ## the judge on answers with known labels
	uv run python scripts/judge_validation.py adversarial runs/main_test --n 36

judge-sheet:      ## blind labelling sheet for 50 judged answers (fill your_label)
	uv run python scripts/judge_validation.py sheet runs/main_test --n 50

judge-score:      ## agreement between you and the judge
	uv run python scripts/judge_validation.py score runs/main_test

local-suite:      ## everything local, unattended (Ollama): tests, scenarios, keep run, audit, judge
	uv run python scripts/local_suite.py

eval-local:       ## small fully local run with Ollama (no API key)
	uv run python -m memeval.run configs/experiments/local_smoke.yaml

eval-local-dev:   ## 7 real dev questions, small haystacks, every system + judge, fully local
	uv run python -m memeval.run configs/experiments/local_dev.yaml

preflight:        ## check a profile end to end before spending: key, schemas, live calls, limits
	uv run python scripts/preflight.py --profile $(PROFILE)

scenarios:        ## behaviour tests: 13 hand-written histories, one memory skill each
	uv run python scripts/scenario_check.py --profile $(PROFILE)

estimate:         ## projected $ and wall-clock for the paid plan (exact input token counts)
	uv run python scripts/estimate_cost.py

ingest-test:      ## build test-set stores (extraction) before freezing: no answers, no scores
	uv run python -m memeval.run configs/experiments/main_test.yaml --ingest-only

subset-fresh:     ## build data/subset_fresh_ids.json (dev2 100 / test2 150 from the unused questions, seed 2027)
	uv run python scripts/make_subset_fresh.py

subset-fresh-check: ## verify the committed second split is reproduced byte for byte
	uv run python scripts/make_subset_fresh.py --check

ingest-fresh:     ## build the dev2 then test2 stores (extraction + linking): no answers, no scores
	uv run python -m memeval.run configs/experiments/ingest_dev2.yaml --ingest-only
	uv run python -m memeval.run configs/experiments/ingest_test2.yaml --ingest-only

changes:          ## the later changes on dev and dev2, the gpt-4o re-judge, then the keep rule
	uv run python -m memeval.run configs/experiments/changes_dev.yaml
	uv run python -m memeval.run configs/experiments/changes_dev2.yaml
	uv run python -m memeval.run configs/experiments/dev2_gpt4o_judge.yaml
	uv run python scripts/changes_keep.py

test2:            ## the one test2 run (needs the local tag test2-frozen), then the same change on the main test
	uv run python -m memeval.run configs/experiments/test2.yaml
	uv run python -m memeval.run configs/experiments/changes_test.yaml

valset:           ## what the existing runs say about validation sets ($0, no model calls)
	uv run python scripts/valset_study.py

beam-subset-check: ## are the BEAM test conversations typical? (after beam_test and beam_pool)
	uv run python scripts/subset_check.py

hard-setup:       ## benchmarks beyond LongMemEval-S: download (7 MB), convert, check pins
	uv sync --extra dev --extra local --extra hard
	uv run python scripts/download_hard.py
	uv run python scripts/prepare_hard.py
	uv run python scripts/make_stress.py --check

hard-check:       ## the committed subsets and stress files are reproduced exactly
	uv run python scripts/prepare_hard.py --check
	uv run python scripts/make_stress.py --check

hard-cost:        ## projected $ for the runs below, from exact token counts ($0)
	uv run python scripts/hard_cost.py

hard-build:       ## build sets: inspect items and reports freely (about $1.20)
	uv run python -m memeval.run configs/experiments/stress_build.yaml
	uv run python -m memeval.run configs/experiments/beam_build.yaml
	uv run python -m memeval.run configs/experiments/fc_build.yaml

hard-freeze:      ## freeze before any of the test runs below
	git tag hard-frozen && echo "tagged hard-frozen at $$(git rev-parse --short HEAD)"

hard-test:        ## each test set once, the systems that fit the current credits (about $4.80)
	uv run python -m memeval.run configs/experiments/stress_test.yaml --systems B4,B6,L,O
	uv run python -m memeval.run configs/experiments/beam_test.yaml --systems B4,L
	uv run python -m memeval.run configs/experiments/fc_test.yaml --systems B4,L

hard-more:        ## with a new key (set LEDGER_SPEND_CAP in .env): every remaining system and set
	uv run python -m memeval.run configs/experiments/stress_test.yaml
	uv run python -m memeval.run configs/experiments/beam_test.yaml
	uv run python -m memeval.run configs/experiments/fc_test.yaml
	uv run python -m memeval.run configs/experiments/beam_pool.yaml
	uv run python -m memeval.run configs/experiments/fc_long.yaml
	uv run python -m memeval.run configs/experiments/stress_large.yaml

general-dev:      ## the two fixes of EVAL section 13 on build and dev sets only (about $0.30)
	uv run python -m memeval.run configs/experiments/stress_build_plus.yaml
	uv run python -m memeval.run configs/experiments/beam_build_plus.yaml
	uv run python -m memeval.run configs/experiments/lme_dev2_plus.yaml

general-test:     ## once, after the tag general-frozen: fresh stress questions and BEAM (about $1.10)
	uv run python -m memeval.run configs/experiments/stress_fresh.yaml
	uv run python -m memeval.run configs/experiments/beam_fresh.yaml

next-dev:         ## read-time changes of EVAL section 14 on chosen dev questions (about $1)
	uv run python scripts/choose_dev.py --check
	uv run python -m memeval.run configs/experiments/beam_dev_next.yaml --systems B4,L+,L++
	uv run python -m memeval.run configs/experiments/stress_dev_next.yaml
	uv run python -m memeval.run configs/experiments/lme_dev_next.yaml
	uv run python -m memeval.run configs/experiments/beam_dev_next.yaml

next-test:        ## once, after the tag next-frozen: 9 new BEAM conversations, 84 new stress questions (about $4)
	uv run python -m memeval.run configs/experiments/stress_fresh2.yaml
	uv run python -m memeval.run configs/experiments/beam_fresh2.yaml

results:          ## rebuild every table and plot from runs/ with the network off
	@for r in $(dir $(RUNS)); do LEDGER_OFFLINE=1 uv run python -m memeval.report $$r; done
	@LEDGER_OFFLINE=1 uv run python scripts/cost_model.py > /dev/null

cost:             ## what Ledger Sleeps would cost to run, from the stored runs (results/cost_model.md)
	uv run python scripts/cost_model.py

clean:
	rm -rf out stores/fixture cache/fixture_cache.db

# --- Ledger Sleeps and LS-recall (EVAL.md sections 15 and 16). Context-only runs make no model
# call; set LEDGER_EMBEDDER for an API embedding model (run names then carry it).
sleep-calibrate:  ## thresholds from the build sets only ($0, no model call)
	uv run python scripts/sleep_calibrate.py

sleep-build:      ## context-only plumbing runs on the build sets ($0)
	uv run python -m memeval.run configs/experiments/sleep_build_stress.yaml
	uv run python -m memeval.run configs/experiments/sleep_build_fc.yaml
	uv run python -m memeval.run configs/experiments/sleep_build_beam.yaml

sleep-dev:        ## context-only development runs ($0)
	uv run python -m memeval.run configs/experiments/sleep_dev_stress.yaml
	uv run python -m memeval.run configs/experiments/sleep_dev_beam.yaml
	uv run python -m memeval.run configs/experiments/sleep_dev_lme.yaml

sleep-dev-e2e:    ## 50 chosen stress questions end to end with the local reader (Ollama)
	uv run python -m memeval.run configs/experiments/sleep_dev_stress_e2e.yaml

sleep-freeze:     ## freeze the mechanism before any held-out or fresh run
	git tag sleep-frozen

sleep-heldout:    ## context-only held-out runs (needs the tag sleep-frozen; $0)
	uv run python -m memeval.run configs/experiments/sleep_heldout_lme_test.yaml
	uv run python -m memeval.run configs/experiments/sleep_heldout_lme_test2.yaml
	uv run python -m memeval.run configs/experiments/sleep_heldout_beam.yaml

sleep-fresh:      ## the fresh end-to-end runs with the local reader (needs sleep-frozen)
	uv run python -m memeval.run configs/experiments/sleep_fresh_stress.yaml
	uv run python -m memeval.run configs/experiments/sleep_fc_sample.yaml

sleep-demo:       ## walkthrough: four stress questions, what one sleep builds and how each is answered
	uv run python scripts/demo_sleep.py
