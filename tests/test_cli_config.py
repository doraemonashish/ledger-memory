"""The `mem` CLI must run a configuration the evaluation measured: keep.yaml plus the two
switches adopted in EVAL.md section 13 (configs/ledger.yaml)."""

from dataclasses import replace

import yaml

from ledger.cli import DEFAULT, cli_config
from ledger.config import repo_root
from ledger.memory import LedgerConfig


def test_cli_uses_the_kept_configuration():
    assert DEFAULT.exists()
    cfg = cli_config()
    # keep.yaml (decided on dev): query analysis and answer programs dropped, everything else on
    assert cfg.use_query_analysis is False
    assert cfg.use_programs is False
    assert cfg.use_facts and cfg.use_time and cfg.use_supersession and cfg.use_verifier
    assert cfg.use_provenance and cfg.reader_mode == "cn"
    assert cfg.asof_markers and cfg.subject_guard


def test_cli_default_is_keep_plus_the_two_switches():
    keep = yaml.safe_load((repo_root() / "configs/experiments/keep.yaml").read_text())["ledger"]
    assert cli_config() == replace(LedgerConfig(), **keep, asof_markers=True,
                                   subject_guard=True)


def test_cli_config_override_and_fallback(tmp_path, monkeypatch):
    alt = tmp_path / "alt.yaml"
    alt.write_text("ledger:\n  use_verifier: false\n  unknown_key: 1\n", encoding="utf-8")
    monkeypatch.setenv("LEDGER_CONFIG", str(alt))
    assert cli_config().use_verifier is False          # override applied, unknown keys ignored
    monkeypatch.setenv("LEDGER_CONFIG", str(tmp_path / "missing.yaml"))
    assert cli_config() == LedgerConfig()               # no file: built-in defaults


def test_ls_recall_config_is_the_cli_default_plus_ls_recall(monkeypatch):
    """configs/ls_recall.yaml with --sleep runs LS-recall as evaluated (sleep_systems.yaml),
    without shadow reads."""
    path = repo_root() / "configs/ls_recall.yaml"
    keys = set(yaml.safe_load(path.read_text())["ledger"])
    assert keys <= set(LedgerConfig.__dataclass_fields__)      # no key silently ignored
    monkeypatch.setenv("LEDGER_CONFIG", str(path))
    assert cli_config() == replace(cli_config_default(), speculate=True, recall=True,
                                   chain_support=True, rank_route=True)


def cli_config_default() -> LedgerConfig:
    keep = yaml.safe_load((repo_root() / "configs/experiments/keep.yaml").read_text())["ledger"]
    return replace(LedgerConfig(), **keep, asof_markers=True, subject_guard=True)
