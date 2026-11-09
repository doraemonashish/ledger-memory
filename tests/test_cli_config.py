"""The `mem` CLI must run the configuration the evaluation measured (configs/experiments/keep.yaml)."""

from ledger.cli import KEEP, cli_config
from ledger.memory import LedgerConfig


def test_cli_uses_the_kept_configuration():
    assert KEEP.exists()
    cfg = cli_config()
    # keep.yaml (decided on dev): query analysis and answer programs dropped, everything else on
    assert cfg.use_query_analysis is False
    assert cfg.use_programs is False
    assert cfg.use_facts and cfg.use_time and cfg.use_supersession and cfg.use_verifier
    assert cfg.use_provenance and cfg.reader_mode == "cn"


def test_cli_config_override_and_fallback(tmp_path, monkeypatch):
    alt = tmp_path / "alt.yaml"
    alt.write_text("ledger:\n  use_verifier: false\n  unknown_key: 1\n", encoding="utf-8")
    monkeypatch.setenv("LEDGER_CONFIG", str(alt))
    assert cli_config().use_verifier is False          # override applied, unknown keys ignored
    monkeypatch.setenv("LEDGER_CONFIG", str(tmp_path / "missing.yaml"))
    assert cli_config() == LedgerConfig()               # no file: built-in defaults
