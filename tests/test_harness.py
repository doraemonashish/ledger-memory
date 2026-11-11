import json
import os

from memeval import run as runmod
from memeval.data import load_longmemeval, make_subset
from memeval.stats import holm, mcnemar_exact


def test_fixture_experiment_end_to_end(tmp_path, monkeypatch):
    monkeypatch.setenv("LEDGER_RUNS_DIR", str(tmp_path / "runs"))
    monkeypatch.setenv("LEDGER_RESULTS_DIR", str(tmp_path / "results"))
    cfg = tmp_path / "fx.yaml"
    root = os.path.dirname(os.path.dirname(__file__))
    cfg.write_text(open(os.path.join(root, "configs/experiments/fixture.yaml"), encoding="utf-8").read()
                   .replace("extends: base.yaml", f"extends: {root}/configs/experiments/base.yaml")
                   .replace("cache/fixture_cache.db", str(tmp_path / "cache.db"))
                   .replace("stores/fixture", str(tmp_path / "stores")), encoding="utf-8", newline="\n")
    run_dir = runmod.main([str(cfg)])
    answers = [json.loads(line) for line in (run_dir / "answers.jsonl").read_text(encoding="utf-8").splitlines()]
    systems = {a["system"] for a in answers}
    assert systems == {"B0", "B1", "B1t", "B2", "B3", "B4", "B4P", "B5", "B6", "L", "O"}
    assert not (run_dir / "errors.jsonl").exists(), (run_dir / "errors.jsonl").read_text(encoding="utf-8")
    judged = (run_dir / "judge.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(judged) == len(answers)
    readme = (tmp_path / "results" / "fixture" / "README.md").read_text(encoding="utf-8")
    assert "## Main results" in readme and "McNemar" in readme
    assert (tmp_path / "results" / "fixture" / "accuracy_vs_budget.png").exists()
    # Rerun resumes: nothing new is answered.
    runmod.main([str(cfg)])
    again = (run_dir / "answers.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(again) == len(answers)


def test_subset_is_stratified_and_disjoint():
    qs = load_longmemeval(os.path.join(os.path.dirname(__file__), "fixtures/mini_longmemeval.json"))
    sub = make_subset(qs, n_dev=4, n_test=7, seed=1)
    assert not set(sub["dev"]) & set(sub["test"])
    assert sub == make_subset(qs, n_dev=4, n_test=7, seed=1)


def test_stats():
    a = [True] * 30 + [False] * 10
    b = [True] * 20 + [False] * 20
    n10, n01, p = mcnemar_exact(a, b)
    assert (n10, n01) == (10, 0) and p < 0.01
    adj = holm({"x": 0.01, "y": 0.04, "z": 0.5})
    assert adj["x"] == 0.03 and adj["y"] == 0.08 and adj["z"] == 0.5
