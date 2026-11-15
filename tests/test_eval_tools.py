"""The keep-or-drop rule, selective answering, judge validation helpers, config handoff, cost model."""

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_keep_rule_is_the_preregistered_one():
    decide = _script("keep_plan").decide
    assert decide("new", 1, 0)[0] and decide("new", 0, 1)[0]
    assert not decide("new", 0, 0)[0] and not decide("new", -1, 3)[0]
    assert decide("safety", -1, 0)[0] and not decide("safety", -2, 0)[0]
    assert decide("cost", 0, 0)[0] and not decide("cost", -1, 0)[0]
    assert decide("core", -1, 0)[0] and not decide("core", -2, 0)[0]


def test_selective_confidence_and_curve():
    from memeval.selective import confidence, risk_coverage
    ok = {"abstain": False, "claims": [{"verdict": "supported"}, {"verdict": "repaired"}]}
    half = {"abstain": False, "claims": [{"verdict": "supported"}, {"verdict": "dropped"}],
            "debug": {"verify": {"changed_answer": True}}}
    assert confidence(ok) == 1.0 and confidence(half) == 0.25
    assert confidence({"abstain": True, "claims": []}) is None
    assert confidence({"abstain": False, "claims": [{"verdict": "unchecked"}]}) is None
    r = risk_coverage([(1.0, True), (0.9, True), (0.2, False), (0.1, False)])
    assert r["acc_at"][0.5] == 100.0 and r["acc_at"][1.0] == 50.0
    assert r["aurc"] == r["aurc_oracle"] < r["aurc_random"]


def test_judge_validation_helpers():
    jv = _script("judge_validation")
    assert jv.kappa([True, False, True, False], [True, False, True, False]) == 1.0
    assert abs(jv.kappa([True, True, False, False], [True, False, True, False])) < 1e-9

    class Q:
        answer, is_abstention, stratum = "3 days", False, "temporal-reasoning"
    kinds = {k: e for k, _, e in jv.perturbations(Q, "Paris")}
    assert kinds["exact"] and kinds["padded"] and not kinds["hedge"]
    assert not kinds["number off by one"] and not kinds["refusal"]


def test_keep_file_feeds_test_configs_but_not_the_keep_run(tmp_path):
    from memeval.run import load_config
    (tmp_path / "keep.yaml").write_text("ledger: {use_programs: false}\n", encoding="utf-8")
    (tmp_path / "a.yaml").write_text("ledger_file: keep.yaml\nledger: {use_time: false}\n",
                                     encoding="utf-8")
    (tmp_path / "b.yaml").write_text("extends: a.yaml\nledger_file: null\nledger: {}\n",
                                     encoding="utf-8")
    assert load_config(str(tmp_path / "a.yaml"))["ledger"] == {"use_programs": False,
                                                               "use_time": False}
    assert load_config(str(tmp_path / "b.yaml"))["ledger"] == {}


def test_fresh_subset_is_disjoint_and_deterministic():
    """The second split never reuses a first-split question and is reproducible."""
    import json
    from pathlib import Path

    from memeval.data import make_fresh_subset

    root = Path(__file__).resolve().parents[1]
    data = root / "data/raw/longmemeval_s_cleaned.json"
    if not data.exists():
        import pytest
        pytest.skip("dataset not downloaded")
    from memeval.data import load_longmemeval
    first = json.loads((root / "data/subset_ids.json").read_text(encoding="utf-8"))
    used = set(first["dev"]) | set(first["test"])
    qs = load_longmemeval(data)
    a = make_fresh_subset(qs, used)
    b = make_fresh_subset(qs, used)
    assert a == b
    assert len(a["dev2"]) == 100 and len(a["test2"]) == 150
    assert not (set(a["dev2"]) & set(a["test2"]))
    assert not ((set(a["dev2"]) | set(a["test2"]) | set(a["spare"])) & used)
    assert len(a["dev2"]) + len(a["test2"]) + len(a["spare"]) == len(qs) - len(used)


def test_cost_model_reads_the_stored_runs():
    cm = _script("cost_model")
    price = cm.prices()
    assert price["gpt-4o-mini"] == (0.15, 0.60)
    read = {(r["test"], r["system"]): r for r in cm.reading(price)}
    ls, led = read[("stress fresh2 (84)", "Ledger Sleeps")], read[("stress fresh2 (84)", "Ledger")]
    assert ls["n"] == led["n"] == 84
    assert ls["tokens_in"] < led["tokens_in"] and ls["no_model_call"] > 0.4
    ing = cm.ingestion(price)
    assert ing["sessions"] == 7093 and 0.001 < ing["usd"] < 0.0015
    secs = cm.sleep_seconds()
    assert len(secs) == 300 and 30 < sorted(secs)[150] < 50
