def test_move_supersedes_old_city(stub_ledger, demo_sessions):
    led, store, _ = stub_ledger
    st = led.ingest("asha", demo_sessions)
    assert st.updates >= 1
    facts = {r["fid"]: r for r in store.facts("asha")}
    pune = next(r for r in facts.values() if "Pune" in r["text"])
    blr = next(r for r in facts.values() if "Bengaluru" in r["text"])
    assert pune["superseded_by"] == blr["fid"]          # old fact kept, pointing to the new one
    assert pune["valid_to"] == "2026-11-02"
    assert blr["superseded_by"] is None
    chain = [r["fid"] for r in store.fact_chain("asha", pune["fid"])]
    assert chain == [pune["fid"], blr["fid"]]


def test_reingest_is_idempotent(stub_ledger, demo_sessions):
    led, store, _ = stub_ledger
    led.ingest("asha", demo_sessions)
    st = led.ingest("asha", demo_sessions)
    assert st.sessions == 0 and st.skipped == 2
    assert store.session_count("asha") == 2
