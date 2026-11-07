import ledger.stub as stub
from ledger.reader import normalize_cite, read


def test_claims_cite_only_context_turns(stub_ledger, demo_sessions):
    led, store, _ = stub_ledger
    led.ingest("asha", demo_sessions)
    a = led.answer("asha", "Which running shoes did you recommend for the half marathon?",
                   "2026-11-07T10:00")
    assert a.claims, "expected at least one claim"
    for c in a.claims:
        assert c.cites and set(c.cites) <= set(a.context_ids)
        assert all(not x.split(":")[1].startswith("f") for x in c.cites)   # never cite facts


def test_fabricated_citation_is_rejected(stub_ledger, monkeypatch):
    _, _, llm = stub_ledger
    monkeypatch.setattr(stub, "_read", lambda inp: {
        "notes": [], "answer": "x", "abstain": False,
        "claims": [{"text": "made up", "cites": ["s99:t9", "s1:t0"]}]})
    r = read(llm, "q?", "2026-11-07T10:00", "ctx", {"s1:t0"})
    assert r.claims[0].cites == ["s1:t0"] and r.invalid_cites == 1


def test_cite_normalisation():
    assert normalize_cite("[S12:T3]") == "s12:t3"
    assert normalize_cite("s4 t0") == "s4:t0"
    assert normalize_cite("nonsense") is None
