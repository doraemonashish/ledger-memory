"""Read-time switches added after the BEAM diagnosis (EVAL.md section 14)."""
from dataclasses import asdict, replace

from ledger import memory as M
from ledger import prompts as P
from ledger.assemble import TurnRec, focus_text, pack_units, render_excerpts, render_turn
from ledger.memory import LedgerConfig
from ledger.tokens import count_tokens
from memeval.run import LATER_SWITCHES, ledger_hash_view


def _long_text():
    filler = " ".join(f"line{i} of the build script with flags and paths" for i in range(300))
    return "Here is the full deploy script. " + filler + " The retry limit is Zephyr 7. " + filler


def test_focus_keeps_the_opening_and_the_matching_passage():
    text = _long_text()
    assert "Zephyr" not in render_turn(TurnRec("s1:t1", "s1", 1, "assistant", text, "2024-01-01"), 300)
    out = focus_text(text, 300, {"retry", "limit", "zephyr"})
    assert out.startswith("Here is the full deploy script.")
    assert "Zephyr 7" in out and "…" in out
    assert count_tokens(out) <= 300 + 5


def test_focus_leaves_short_text_and_unmatched_text_alone():
    assert focus_text("short reply", 100, {"anything"}) == "short reply"
    text = _long_text()
    out = focus_text(text, 300, {"nothingmatches"})
    # No passage matches: the opening is kept, as plain truncation would.
    assert out[:200] == " ".join(text.split())[:200]


def test_packing_without_focus_is_unchanged():
    t = TurnRec("s1:t1", "s1", 1, "assistant", _long_text(), "2024-01-01")
    p1, c1 = pack_units([[t]], 2000)
    p2, c2 = pack_units([[t]], 2000, focus=None)
    assert render_excerpts(p1, c1) == render_excerpts(p2, c2)


def test_new_switches_leave_recorded_hashes_alone():
    base = ledger_hash_view(LedgerConfig())
    for k in ("prefs_always", "focus_long_turns", "conflict_note"):
        assert k in LATER_SWITCHES and k not in base
    on = ledger_hash_view(replace(LedgerConfig(), prefs_always=5))
    assert on["prefs_always"] == 5
    assert set(asdict(LedgerConfig())) - set(base) == set(LATER_SWITCHES)


def _capture_reader(monkeypatch):
    seen = {}
    real = M.read

    def spy(*a, **kw):
        seen["extra"] = kw.get("extra_instructions", "")
        return real(*a, **kw)
    monkeypatch.setattr(M, "read", spy)
    return seen


def test_conflict_note_reaches_the_reader_only_when_on(stub_ledger, demo_sessions, monkeypatch):
    ledger, store, _ = stub_ledger
    ledger.ingest("asha", demo_sessions)
    seen = _capture_reader(monkeypatch)
    ledger.answer("asha", "Where do I live?", "2026-11-07")
    assert P.CONFLICT_READER_NOTE not in seen["extra"]
    ledger.answer("asha", "Where do I live?", "2026-11-07",
                  config=replace(ledger.cfg, conflict_note=True))
    assert P.CONFLICT_READER_NOTE in seen["extra"]


def test_preferences_join_the_context_for_an_unrelated_question(stub_ledger, demo_sessions):
    ledger, store, _ = stub_ledger
    ledger.ingest("asha", demo_sessions)
    cfg = replace(ledger.cfg, use_query_analysis=False)
    pref = [r for r in store.facts("asha") if r["kind"] == "preference"]
    assert pref
    q = "Suggest a quick lunch for a busy day."
    off = ledger.answer("asha", q, "2026-11-07", config=cfg)
    on = ledger.answer("asha", q, "2026-11-07", config=replace(cfg, prefs_always=3))
    src = set(json_ids(pref))
    assert src <= set(on.debug["memory_src_ids"])
    assert len(set(on.debug["memory_src_ids"])) >= len(set(off.debug["memory_src_ids"]))


def json_ids(rows):
    import json
    return [t for r in rows for t in json.loads(r["source_turn_ids"])]


def test_chosen_dev_questions_come_from_reported_runs_only():
    import json
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "scripts"))
    import choose_dev
    data = choose_dev.build()
    assert json.dumps(data, indent=1, sort_keys=True) + "\n" == (
        root / "data" / "dev_chosen.json").read_text(encoding="utf-8")
    subsets = json.loads((root / "data" / "hard_subsets.json").read_text(encoding="utf-8"))
    used = set(subsets["beam_100k_test"]) | set(subsets["beam_100k_build"])
    fresh2 = set(subsets["beam_100k_fresh2"])
    assert set(data["beam_dev_chosen"]) <= used and not (fresh2 & used)
    assert not fresh2 & set(subsets["beam_100k_fresh"])
