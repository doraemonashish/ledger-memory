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


def test_sloppy_model_output_is_coerced(stub_ledger, demo_sessions, monkeypatch):
    """Small local models write "t0" for 0, omit 'when', or return strings for lists."""
    led, store, _ = stub_ledger
    monkeypatch.setattr(stub, "_extract", lambda inp: {"digest": "d", "facts": [
        {"text": "The user lives in Pune.", "kind": "fact", "speaker": "User",
         "source_turns": ["t0"], "entities": "home city"},
        {"text": "The assistant suggested a schedule.", "kind": "assistant_info",
         "speaker": "assistant", "source_turns": "1", "entities": [], "when": "soon"},
        {"text": "Zqx vbn.", "kind": "event", "speaker": "user", "source_turns": ["t99"]},
    ]})
    st = led.ingest("asha", demo_sessions[:1])
    assert st.facts == 2 and st.invalid_facts == 1
    rows = store.facts("asha")
    assert rows[0]["kind"] == "user_fact" and rows[0]["source_turn_ids"] == '["s1:t0"]'


def test_garbage_source_ids_are_aligned_to_the_supporting_turn(stub_ledger, demo_sessions,
                                                               monkeypatch):
    """A small local model wrote "source_turns": [true]. The fact must still trace to the
    turn that says it, and the store records that the source was aligned, not extracted."""
    led, store, _ = stub_ledger
    monkeypatch.setattr(stub, "_extract", lambda inp: {"digest": "d", "facts": [
        {"text": "The user is vegetarian and wants nutrition tips.", "kind": "preference",
         "speaker": "user", "source_turns": [True], "entities": ["diet"]},
        {"text": "The assistant suggested a banana with peanut butter before long runs.",
         "kind": "assistant_info", "speaker": "assistant", "source_turns": [True], "entities": []},
        {"text": "The user lives in Pune.", "kind": "user_fact", "speaker": "user",
         "source_turns": [3], "entities": ["home city"]},          # wrong turn: t3 is the assistant
    ]})
    led.ingest("asha", demo_sessions[:1])
    rows = {r["text"][:20]: r for r in store.facts("asha")}
    assert rows["The user is vegetari"]["source_turn_ids"] == '["s1:t2"]'
    assert rows["The user is vegetari"]["source_method"] == "aligned"
    assert rows["The assistant sugges"]["source_turn_ids"] == '["s1:t3"]'
    assert rows["The user lives in Pu"]["source_turn_ids"] == '["s1:t0"]'
    assert rows["The user lives in Pu"]["source_method"] == "realigned"


def test_names_in_a_claim_must_appear_in_its_cited_turns():
    from ledger.verify import complete_cites, specifics
    turns = {"s1:t0": ("2026-10-03", "user", "Hi! I live in Pune and I'm training."),
             "s2:t0": ("2026-11-02", "user", "Big news: I moved to Bengaluru last week."),
             "s2:t3": ("2026-11-02", "assistant", "I recommend the Brooks Ghost 16.")}
    assert specifics("You lived in Pune before moving to Bengaluru on Monday.") == ["pune", "bengaluru"]
    cites, miss = complete_cites("The user lived in Pune before moving to Bengaluru.", ["s2:t0"], turns)
    assert cites == ["s2:t0", "s1:t0"] and miss == []          # the Pune turn is added
    cites, miss = complete_cites("The user lives in Chennai.", ["s1:t0"], turns)
    assert miss == ["chennai"]                                   # a name no turn contains


def test_link_reply_using_fact_text_instead_of_ids(stub_ledger, demo_sessions, monkeypatch):
    led, store, _ = stub_ledger
    monkeypatch.setattr(stub, "_link", lambda inp: {"links": [
        {"new": p[1], "old": p[3], "label": "updates"} for p in inp["pairs"]
        if "Bengaluru" in p[1] and "Pune" in p[3]]})
    st = led.ingest("asha", demo_sessions)
    assert st.updates == 1
