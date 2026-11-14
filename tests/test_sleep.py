"""Ledger Sleeps (EVAL.md section 15): graph, exam, adapter, gate, read path and harness.
Offline: the hash embedder and the stub model, no network."""

import json
import os
from dataclasses import replace

import numpy as np
import pytest
from typer.testing import CliRunner

from ledger import graph as G
from ledger.adapter import Adapter, AdapterConfig, train_adapter
from ledger.embed import HashEmbedder
from ledger.exam import ExamResult, RoundIndex, make_tests, run_exam
from ledger.exam import Test as ExamTest
from ledger.memory import LedgerConfig
from ledger.sleep import SleepSpec, gate_decision, load_state, needs_sleep, proj_key, sleep
from ledger.types import Session, Turn
from memeval import run as runmod
from memeval.context_report import context_row, other_person
from memeval.data import load_longmemeval

EMB = HashEmbedder()
ROOT = os.path.dirname(os.path.dirname(__file__))


def fact(fid, text, day, src, kind="user_fact", origin="user", sup=None):
    return {"fid": fid, "text": text, "kind": kind, "origin": origin, "speaker": "user",
            "mentioned_at": day, "source_turn_ids": src, "superseded_by": sup}


ROWS = [
    fact("f1", "The user goes to Lotus Yoga studio.", "2023-01-05", ["s1:0"], sup="f3"),
    fact("f2", "The user's sister goes to Sunrise Yoga studio.", "2023-02-01", ["s2:0"]),
    fact("f3", "The user goes to Peak Yoga studio.", "2023-03-01", ["s3:0"]),
    fact("f4", "The user's car is a Subaru Outback.", "2023-01-05", ["s1:2"]),
    fact("f5", "The user's car is a Honda Civic.", "2023-03-02", ["s3:2"], origin="pasted"),
    fact("f6", "The user bought a new Osprey backpack.", "2023-03-03", ["s3:4"], kind="event"),
    fact("f7", "The user's favorite tea is green tea.", "2023-04-01", ["s4:0"],
         kind="preference"),
    # two values from one turn, order unknown: unresolved (different turns: the later wins)
    fact("f8", "The user's favorite tea is oolong tea.", "2023-04-01", ["s4:0"],
         kind="preference"),
    # f10 < f9 as text: order must come from the turns, not the ids
    fact("f9", "The user's dentist is Dr. Rao.", "2023-04-02", ["s5:0"], sup="f10"),
    fact("f10", "The user's dentist is Dr. Mehta.", "2023-04-02", ["s5:2"]),
    # the extractor filed a neighbour's studio as the user's
    fact("f11", "The user goes to Quiet Lotus studio.", "2023-03-05", ["s3:6"]),
]
TURNS = {"s1:0": "I go to Lotus Yoga studio twice a week.",
         "s2:0": "My sister goes to Sunrise Yoga studio.",
         "s3:0": "I switched gyms. I now go to Peak Yoga studio.",
         "s3:6": "Quick update. My neighbour Farah goes to Quiet Lotus studio, by the way.",
         "s5:2": "Actually, sorry, my dentist is Dr. Mehta, not Dr. Rao."}


@pytest.fixture(scope="module")
def graph():
    return G.build_graph(ROWS, TURNS, lambda ks: EMB.embed(ks),
                         G.GraphConfig.for_embedder(EMB.name), EMB.name)


def slot_of(g, key_part, entity="user"):
    return next(s for s in g["slots"].values() if key_part in s["key"] and s["entity"] == entity)


# ------------------------------------------------------------------ cloze and keys
def test_cloze_keeps_the_kind_and_masks_the_name():
    assert G.cloze("The user goes to Lotus Yoga studio.") == ("The user goes to ___ studio",
                                                               "Lotus Yoga")
    assert G.cloze("The user's car is a Subaru Outback.") == ("The user's car is ___",
                                                               "Subaru Outback")
    key, value = G.cloze("The user bought a new Osprey backpack.")
    assert value == "Osprey" and "backpack" in key and G.BLANK in key
    assert G.cloze("Hi.") is None


def test_question_forms_are_in_the_users_voice():
    assert G.question_form("The user goes to ___ studio") == "Which studio do I go to?"
    assert G.question_form("The user's dentist is ___") == "What is my dentist?"
    assert (G.question_form("The user's sister goes to ___ studio")
            == "Which studio does my sister go to?")
    assert G.question_form("The user lives in ___") == "Where do I live?"


def test_thresholds_follow_the_embedding_models_scale():
    assert G.default_taus("e5-small-v2")["slot"] > G.default_taus("text-embedding-3-large-1024")["slot"]
    assert G.default_taus("text-embedding-3-small") == G.default_taus("text-embedding-3-large")


# ------------------------------------------------------------------ graph
def test_graph_slots_and_conflict_states(graph):
    yoga = slot_of(graph, "goes to ___ studio")
    assert yoga["state"] == "update"
    assert [(v["value"], v["status"]) for v in yoga["versions"]] == [
        ("Lotus Yoga", "replaced"), ("Peak Yoga", "current"), ("Quiet Lotus", "other-person")]
    assert yoga["functional"] and yoga["current"] == "f3"
    assert yoga["versions"][0]["valid_to"] == "2023-03-01"
    # the sister's studio is her own slot, not a version of the user's
    sister = slot_of(graph, "studio", entity="rel:sister")
    assert [v["value"] for v in sister["versions"]] == ["Sunrise Yoga"]
    car = slot_of(graph, "car is")
    assert car["state"] == "outside-claim" and car["current"] == "f4"
    assert slot_of(graph, "favorite tea")["state"] == "unresolved"
    dentist = slot_of(graph, "dentist")
    assert dentist["state"] == "correction" and dentist["current"] == "f10"
    assert [e["value"] for e in graph["events"]] == ["Osprey"]
    assert not any("backpack" in s["key"] for s in graph["slots"].values())
    assert G.loads(G.dumps(graph)) == graph


def test_owner_of_reads_whose_value_the_turn_states():
    assert G.owner_of("Quiet Lotus", ["My neighbour Farah goes to Quiet Lotus for yoga."]) == "other"
    assert G.owner_of("Lantern Yoga", ["Hi. I now go to Lantern Yoga. My sister loves it."]) == "self"
    assert G.owner_of("Subaru", ["I drive a hatchback."]) == "unknown"


def test_open_ended_keys_list_values_instead_of_replacing():
    rows = [fact("a", "The user plans to visit Japan.", "2023-01-01", ["s1:0"]),
            fact("b", "The user plans to visit Peru.", "2023-02-01", ["s2:0"]),
            fact("c", "The user is interested in pottery.", "2023-02-01", ["s2:2"])]  # too vague
    g = G.build_graph(rows, {}, lambda ks: EMB.embed(ks), G.GraphConfig(tau=0.7, veto_tau=0.1),
                      EMB.name)
    assert g["stats"]["unparsed"] == 1 and len(g["slots"]) == 1
    s = next(iter(g["slots"].values()))
    assert not s["functional"] and s["state"] == "multi"
    assert [v["status"] for v in s["versions"]] == ["listed", "listed"]


def test_stored_links_join_differently_worded_versions():
    rows = [fact("a", "The user's Spanish tutor is Lucia Ferrer.", "2022-04-26", ["s1:0"], sup="b"),
            fact("b", "The user switched Spanish tutors and is now taking lessons with Carmen Serrano.",
                 "2022-05-02", ["s2:0"], sup="c"),
            fact("c", "The user has a new Spanish tutor named Mateo Rojas.", "2022-05-08", ["s3:0"])]
    g = G.build_graph(rows, {}, lambda ks: EMB.embed(ks), G.GraphConfig(tau=0.99, veto_tau=0.05),
                      EMB.name)
    tutor = [s for s in g["slots"].values() if len(s["versions"]) == 3]
    assert len(tutor) == 1 and tutor[0]["functional"] and tutor[0]["state"] == "update"
    assert tutor[0]["question"] == "What is my Spanish tutor?"
    assert G.version_on(tutor[0], "2022-05-03")["value"] == "Carmen Serrano"


def test_world_facts_and_reported_facts():
    assert G.reported_content("The user learned that goaltender is associated with the sport "
                              "of pesäpallo.").startswith("Goaltender is associated")
    assert G.reported_content("The user mentioned that their sister lives in Goa.").startswith(
        "The user mentioned")
    assert G.functional("The capital of Australia is ___")
    assert G.functional("John Keats died in the city of ___")
    assert not G.functional("The user plans to visit ___")


def test_a_later_round_about_the_attribute_stops_the_fast_path():
    key = "Rugby union was created in the country of ___"
    later = [("2024-01-08", "Fact 12: Rugby union was created in the country of India.")]
    assert G.newer_mention(key, "England", "2024-01-04", later)
    assert not G.newer_mention(key, "England", "2024-01-09", later)        # older round
    assert not G.newer_mention(key, "India", "2024-01-04", later)          # names the value
    assert not G.newer_mention(key, "England", "2024-01-04", [("2024-01-08", "Union rules.")])
    tutor = "The user's Spanish tutor is ___"
    other = [("2023-07-01", "My neighbour Farah has a Spanish tutor too, Mateo Rojas.")]
    assert not G.newer_mention(tutor, "Julian Pastor", "2023-06-13", other)  # someone else's


def test_raw_turns_are_reread_into_statements():
    turns = [{"tid": "s1:t0", "date": "2023-06-11", "text":
              "Quick update. I now go to Lantern Yoga. Can you suggest a warm-up? "
              "Maybe I'll try Tidewater Yoga next."},
             {"tid": "s2:t0", "date": "2023-06-12", "text":
              "My thesis advisor has changed. It's Professor Tobias Arnesen now."},
             {"tid": "s3:t0", "date": "2023-06-13", "text":
              "Dev got this. --- From: Orchard Desk To: Dev. Your desk at Orchard Desk is ready."},
             {"tid": "s4:t0", "date": "2023-06-14", "text":
              "The following facts:\n0. The capital of Peru is Lima.\n1. Robert A. Heinlein "
              "wrote Starship Troopers."}]
    st = {r["text"]: r for r in G.raw_statements(turns)}
    assert "The user now goes to Lantern Yoga." in st                  # first person, rewritten
    assert not any("Tidewater" in t for t in st)                       # a hedge is not a fact
    assert "The user's thesis advisor is Professor Tobias Arnesen now." in st   # joined
    pasted = [r for t, r in st.items() if "Orchard Desk is ready" in t]
    assert pasted and pasted[0]["origin"] == "pasted"                 # someone else's message
    assert "The capital of Peru is Lima." in st and st["The capital of Peru is Lima."]["pos"]
    assert any("Robert A. Heinlein" in t for t in st)                  # initials stay inside


def test_rereading_finds_updates_the_extractor_missed():
    rows = [fact("a", "The user registered Biscuit at Foxglove Veterinary.", "2023-06-12",
                 ["s1:t0"], kind="event", sup="b"),
            fact("b", "The user changed vets and Biscuit is now registered at Pawprint "
                      "Veterinary.", "2023-06-19", ["s2:t0"]),
            fact("c", "The user's dog is named Biscuit.", "2023-06-12", ["s1:t0"])]
    turns = [{"tid": "s3:t0", "date": "2023-06-27",
              "text": "We're back at Foxglove Veterinary with Biscuit. The other clinic was far."}]
    g = G.build_graph(rows + G.raw_statements(turns), {}, lambda ks: EMB.embed(ks),
                      G.GraphConfig(tau=0.7, veto_tau=0.05), EMB.name)
    vet = next(s for s in g["slots"].values() if any(v["fid"] == "b" for v in s["versions"]))
    assert [v["value"] for v in vet["versions"]] == ["Foxglove Veterinary", "Pawprint Veterinary",
                                                     "Foxglove Veterinary"]
    assert G.version_on(vet, None)["src"] == ["s3:t0"]           # back to the first, now
    assert g["aliases"].get("name:biscuit") == "user"             # the user's dog is the user's


def test_withdrawn_values_are_not_current():
    rows = [fact("a", "The user's coworking space is Paper Mill Commons.", "2023-06-04", ["s1:t0"],
                 sup="b"),
            fact("b", "The user's coworking space is no longer Paper Mill Commons.", "2023-06-12",
                 ["s2:t0"])]
    g = G.build_graph(rows, {}, lambda ks: EMB.embed(ks), G.GraphConfig(tau=0.7, veto_tau=0.05),
                      EMB.name)
    s = next(iter(g["slots"].values()))
    assert s["state"] == "withdrawn" and G.version_on(s, None) is None
    assert G.version_on(s, "2023-06-05")["value"] == "Paper Mill Commons"


def test_a_withdrawal_linked_to_another_attribute_joins_the_one_it_names():
    rows = [fact("a", "The user has 5 years of work experience at ABC Corporation.",
                 "2023-05-21", ["s1:t0"], sup="c"),
            fact("b", "The user has started working from a coworking space called Paper Mill "
                 "Commons.", "2023-06-04", ["s2:t0"]),
            fact("c", "The user has given up coworking completely and now works from home.",
                 "2023-06-12", ["s3:t0"])]
    g = G.build_graph(rows, {}, lambda ks: EMB.embed(ks), G.GraphConfig(tau=0.99,
                      veto_tau=0.05), EMB.name)
    home = next(s for s in g["slots"].values()
                if any(v["value"] == "Paper Mill Commons" for v in s["versions"]))
    assert home["state"] == "withdrawn" and G.version_on(home, None) is None
    work = next(s for s in g["slots"].values()
                if any(v["value"] == "ABC Corporation" for v in s["versions"]))
    assert all("coworking" not in v["text"] for v in work["versions"])


def test_a_chain_is_followed_only_while_it_explains_the_question():
    rows = [fact("a", "The user's thesis advisor is Professor Hugo Marchetti.", "2023-09-28",
                 ["s1:t0"], sup="b"),
            fact("b", "The user's thesis advisor is Professor Tobias Arnesen.", "2023-10-10",
                 ["s3:t0"]),
            fact("c", "Professor Hugo Marchetti has an office in the Ravel building.",
                 "2023-10-02", ["s2:t0"]),
            fact("d", "Professor Tobias Arnesen has an office in the Dunmore building.",
                 "2023-10-07", ["s4:t0"]),
            fact("e", "The author of Our Mutual Friend is Charles Darwin.", "2024-01-01", ["s5:t0"])]
    turn = {"s3:t0": "My thesis advisor is Professor Tobias Arnesen now."}
    g = G.build_graph(rows, turn, lambda ks: EMB.embed(ks), G.GraphConfig(tau=0.95,
                      veto_tau=0.05), EMB.name)

    def ask(q):
        qv = EMB.embed([q], kind="query")[0]
        return G.fast_lookup(g, q, qv, lambda t: EMB.embed(t, kind="query"), None, 0.0, 0.0)

    hit = ask("In which building is my thesis advisor's office?")
    assert hit["value"] == "Dunmore" and [p["value"] for p in hit["path"]] == [
        "Professor Tobias Arnesen", "Dunmore"]
    assert ask("Who is my thesis advisor?")["value"] == "Professor Tobias Arnesen"
    # "Our Mutual Friend" is a title, not the user; the spouse is not known: no answer
    assert G.question_entity("What is the spouse of the author of Our Mutual Friend?",
                             g["aliases"], g["entities"]) != "user"
    assert ask("What is the country of citizenship of the spouse of the author of "
               "Our Mutual Friend?") is None


def test_fast_lookup_now_on_a_day_and_never_when_unresolved(graph):
    def ask(q, day=None, tau=0.3):
        qv = EMB.embed([q], kind="query")[0]
        return G.fast_lookup(graph, q, qv, lambda t: EMB.embed(t, kind="query"), day, tau, 0.0)

    now = ask("Which studio do I go to now?")
    assert now["surface"] == "Peak Yoga studio" and now["src"] == ["s3:0"]
    then = ask("Which studio did I go to on 1 February 2023?", day="2023-02-01")
    assert then["value"] == "Lotus Yoga"
    assert ask("Which studio does my sister go to?")["value"] == "Sunrise Yoga"
    assert ask("What is my favorite tea?") is None                 # unresolved
    assert ask("How many studios have I been to?") is None         # not a lookup
    assert ask("Which studio do I go to now?", tau=0.99) is None   # not similar enough


def test_vetoes_cut_links_between_unrelated_keys():
    rows = [fact("a", "The user's dentist is Dr. Rao.", "2023-01-01", ["s1:0"], sup="b"),
            fact("b", "The user's favorite instrument is the violin.", "2023-02-01", ["s2:0"]),
            fact("c", "The user's gym is Gold's Gym.", "2023-01-01", ["s1:2"], sup="d"),
            fact("d", "The user's sister's gym is Cult Fit.", "2023-02-01", ["s2:2"]),
            fact("e", "The user's tutor is Ines.", "2023-01-01", ["s1:4"], sup="f"),
            fact("f", "The user's tutor is Carmen.", "2023-02-01", ["s2:4"])]
    g = G.build_graph(rows, {}, lambda ks: EMB.embed(ks),
                      G.GraphConfig(tau=0.7, veto_tau=0.9), EMB.name)
    why = {v["fid"]: v["why"] for v in g["vetoes"]}
    assert why == {"a": "unrelated attributes", "c": "different people"}


# ------------------------------------------------------------------ adapter
def test_adapter_starts_as_identity_and_round_trips():
    rng = np.random.default_rng(0)
    q = rng.normal(size=(5, 64)).astype(np.float32)
    q /= np.linalg.norm(q, axis=1, keepdims=True)
    a = Adapter.identity(64, rank=8)
    assert np.allclose(a.apply(q), q, atol=1e-6)
    b = Adapter.loads(a.dumps())
    assert np.allclose(a.A, b.A) and np.allclose(a.B, b.B)
    assert a.apply(np.ones(32, np.float32)).shape == (32,)     # another model's vector: untouched


def test_adapter_learns_a_users_mapping():
    rng = np.random.default_rng(1)
    d, n = 48, 120
    P = rng.normal(size=(n, d)).astype(np.float32)
    P /= np.linalg.norm(P, axis=1, keepdims=True)
    R = np.linalg.qr(rng.normal(size=(d, d)))[0].astype(np.float32)
    Q = P @ R * 0.6 + P * 0.4                    # queries are a distorted view of positives
    Q /= np.linalg.norm(Q, axis=1, keepdims=True)

    def top1(qs):
        return float(np.mean(np.argmax(qs @ P.T, axis=1) == np.arange(n)))

    ad, stats = train_adapter(Q, P, [np.zeros((0, d), np.float32)] * n,
                              AdapterConfig(rank=16, steps=200, lr=5e-3, l2=1e-4), seed=0)
    assert stats["loss_last"] < stats["loss_first"]
    assert top1(ad.apply(Q)) > top1(Q)


# ------------------------------------------------------------------ exam and gate
def test_gate_rejects_a_planted_regression_and_too_few_held_out_tests():
    tests = [ExamTest(f"t{i}", f"q{i}", ["s1:0"], slot=f"k{i}") for i in range(60)]
    held = [t.tid for t in tests if t.held_out]
    assert 5 <= len(held) <= 25                       # about a fifth, decided by slot
    before = ExamResult({t.tid: 1 for t in tests})
    planted = dict(before.ranks)
    for tid in [t.tid for t in tests if not t.held_out][:5]:
        planted[tid] = None                           # five passing tests now fail
    spec = SleepSpec(min_held_out=1)
    ok, gate, lost = gate_decision(before, ExamResult(planted), tests, spec)
    assert not ok and len(lost) == 5 and "would fail" in gate["note"]
    worse = ExamResult({t.tid: 1 for t in tests if t.tid not in held} | {t: 3 for t in held})
    better = ExamResult({t.tid: (2 if t.tid in held else 1) for t in tests})
    assert gate_decision(better, before, tests, spec)[0]
    assert not gate_decision(before, worse, tests, spec)[0]
    ok, gate, _ = gate_decision(better, before, tests, SleepSpec(min_held_out=100))
    assert not ok and "no verdict" in gate["note"]


def test_one_exam_test_per_slot_with_every_version_as_evidence(graph):
    tests = {t.slot: t for t in make_tests(graph)}
    assert len(tests) == len(make_tests(graph))
    yoga = tests[slot_of(graph, "goes to ___ studio")["slot"]]
    assert yoga.query == "Which studio do I go to?"
    assert yoga.pos_turns == ["s1:0", "s3:0"]          # both of the user's studios
    assert "s3:6" in yoga.neg_turns                     # the neighbour's studio is a negative


def test_shared_rounds_are_never_in_batch_negatives():
    rng = np.random.default_rng(3)
    d = 32
    P = rng.normal(size=(2, d)).astype(np.float32)
    P /= np.linalg.norm(P, axis=1, keepdims=True)
    near = P[0] + 0.06 * rng.normal(size=d).astype(np.float32)
    near /= np.linalg.norm(near)                        # the same round, seen through another
    P = np.vstack([P[0], near, P[1]])                   # question: close, not identical
    Q = P + 0.05 * rng.normal(size=P.shape).astype(np.float32)
    Q /= np.linalg.norm(Q, axis=1, keepdims=True)
    cfg = AdapterConfig(rank=4, steps=50, batch=3, lr=5e-3)
    empty = [np.zeros((0, d), np.float32)] * 3
    _, masked = train_adapter(Q, P, empty, cfg, groups=[frozenset("a"), frozenset("a"),
                                                        frozenset("b")])
    _, naive = train_adapter(Q, P, empty, cfg)
    assert masked["loss_first"] < naive["loss_first"]  # no contradiction left to fight


def test_exam_is_deterministic(stub_ledger, demo_sessions):
    led, store, _ = stub_ledger
    led.ingest("asha", demo_sessions)
    from ledger.sleep import build
    g = build(store, "asha", led.embedder, SleepSpec())
    tests = make_tests(g)
    assert tests and tests == make_tests(g)
    index = RoundIndex(store, "asha", led.embedder.name)
    qv = led.embedder.embed([t.query for t in tests], kind="query")
    assert run_exam(index, tests, qv).ranks == run_exam(index, tests, qv).ranks


# ------------------------------------------------------------------ sleep and state
def test_sleep_state_per_user_projection_and_model(stub_ledger, demo_sessions):
    led, store, _ = stub_ledger
    led.ingest("asha", demo_sessions[:1])
    led.ingest("ravi", demo_sessions[1:])
    emb = led.embedder.name
    assert needs_sleep(store, "asha", "p", emb)
    rep = sleep(store, "asha", led.embedder, SleepSpec(proj="p", gate=False, min_rounds=0))
    assert rep["committed"] and rep["sleep_no"] == 1
    assert not needs_sleep(store, "asha", "p", emb)
    st = load_state(store, "asha", "p", emb)
    assert st.graph is not None and st.adapter is not None
    assert st.adapter.meta["ns"] == "asha"
    # nothing leaks to another user, projection or embedding model
    assert load_state(store, "ravi", "p", emb).graph is None
    assert load_state(store, "asha", "q", emb).graph is None
    assert load_state(store, "asha", "p", "other-model").graph is None
    assert store.sleeps("asha", proj_key("p", emb))
    # a gated sleep whose adapter is rejected keeps the earlier adapter in force
    led.ingest("asha", [("s9", Session("extra", "2026-12-01T10:00",
                                        [Turn("user", "I now live in Mysore."),
                                         Turn("assistant", "Noted.")]))])
    assert needs_sleep(store, "asha", "p", emb)
    rep2 = sleep(store, "asha", led.embedder, SleepSpec(proj="p", min_held_out=10**6,
                                                         min_rounds=0))
    assert not rep2["committed"]
    st2 = load_state(store, "asha", "p", emb)
    assert st2.sleep_no == 2 and st2.adapter is not None          # sleep 1's adapter
    import ledger.sleep as sleepmod
    old_version = sleepmod.SLEEP_VERSION
    sleepmod.SLEEP_VERSION = old_version + 1           # newer code: everyone sleeps again
    try:
        assert sleepmod.needs_sleep(store, "asha", "p", emb)
        sleepmod._STATE.clear()
        assert load_state(store, "asha", "p", emb).adapter is None   # old adapters retire
    finally:
        sleepmod._STATE.clear()
        sleepmod.SLEEP_VERSION = old_version
    store.forget("asha")
    assert not store.sleeps("asha", proj_key("p", emb))
    assert load_state(store, "asha", "p", emb).graph is None


def test_answer_reads_the_sleep_state(stub_ledger, demo_sessions):
    led, store, _ = stub_ledger
    led.ingest("asha", demo_sessions)
    sleep(store, "asha", led.embedder, SleepSpec(proj="main", gate=False, min_rounds=0))
    cfg = replace(led.cfg, sleep_proj="main", slot_timelines=True, graph_vetoes=True,
                  use_query_analysis=False)
    a = led.answer("asha", "Where do I live?", "2026-12-01T10:00", config=cfg,
                   context_only=True)
    assert a.text == "" and a.usage.calls == 0 and a.context_ids
    assert a.debug["context_only"] and a.debug["adapter"] and a.debug["ranked_units"]
    b = led.answer("asha", "Where do I live?", "2026-12-01T10:00", config=cfg)
    assert b.debug["sleep_no"] == 1 and b.debug["adapter"]
    assert "Extracted memories" in a.debug["memory_text"]          # kept for diagnosis


def test_a_vetoed_pair_is_still_shown_together(stub_ledger, demo_sessions):
    led, store, _ = stub_ledger
    led.ingest("asha", demo_sessions)
    rows = {r["fid"]: dict(r) for r in store.facts("asha")}
    f1, f2 = list(rows)[:2]
    for f in (f1, f2):                                  # the vetoed link is already cut
        rows[f]["superseded_by"] = None
    cfg = replace(led.cfg, subject_guard=True)
    a = {"current_state": False}
    alone, _, _ = led._render_memories("asha", {f1: 1.0}, {f: rows[f] for f in (f1, f2)},
                                       2000, cfg, a)
    paired, _, src = led._render_memories("asha", {f1: 1.0}, {f: rows[f] for f in (f1, f2)},
                                          2000, cfg, a, pairs={f1: f2, f2: f1})
    assert rows[f2]["text"] not in alone and rows[f2]["text"] in paired
    assert set(json.loads(rows[f2]["source_turn_ids"])) <= src


def test_new_switches_leave_recorded_hashes_alone():
    base = LedgerConfig()
    for k, v in runmod.LATER_SWITCHES.items():
        assert getattr(base, k) == v, k
    view = runmod.ledger_hash_view(base)
    for k in ("sleep_proj", "slot_timelines", "graph_vetoes", "fast_path", "fast_tau",
              "fast_margin"):
        assert k not in view
    assert "fast_path" in runmod.ledger_hash_view(replace(base, fast_path=True))


# ------------------------------------------------------------------ report helpers
def test_context_row_mrr_and_recall():
    q = load_longmemeval(os.path.join(ROOT, "tests/fixtures/mini_longmemeval.json"))[0]
    _, gold = q.id_maps()
    g = sorted(gold)[0]
    ans = {"context_ids": [g], "context_tokens": 10,
           "debug": {"ranked_units": [["zz:0"], ["zz:1"], [g]], "adapter": True}}
    row = context_row(q, ans)
    assert row["mrr"] == pytest.approx(1 / 3) and row["hit10"] == 1.0
    assert row["ev_turn_recall"] == len({g} & gold) / len(gold)
    assert context_row(q, {**ans, "debug": {"ranked_units": [["zz:0"]]}})["mrr"] == 0.0
    assert other_person("Which studio does my sister go to?") == "yes"
    assert other_person("How many days did I spend in Japan?") == "no"


# ------------------------------------------------------------------ harness
def _fixture_cfg(tmp_path, extra: str, name: str = "fxs") -> str:
    cfg = tmp_path / f"{name}.yaml"
    cfg.write_text(f"""extends: {ROOT}/configs/experiments/base.yaml
name: {name}
dataset: tests/fixtures/mini_longmemeval.json
manifest_key: null
subset: null
split: all
profile: stub
cache: {tmp_path / 'cache.db'}
store_dir: {tmp_path / 'stores'}
budgets: [4000]
name_with_embedder: true
systems_from: {os.path.relpath(os.path.join(ROOT, 'configs/experiments/sleep_systems.yaml'), tmp_path)}
systems_only: [B4, B4+A, L+, LS, LS-ungated]
reference: L+
{extra}
""", encoding="utf-8", newline="\n")
    return str(cfg)


def test_context_only_run_then_answering_run(tmp_path, monkeypatch):
    monkeypatch.setenv("LEDGER_RUNS_DIR", str(tmp_path / "runs"))
    monkeypatch.setenv("LEDGER_RESULTS_DIR", str(tmp_path / "results"))
    run_dir = runmod.main([_fixture_cfg(tmp_path, "context_only: true")])
    assert run_dir.name == "fxs__hash"
    assert not (run_dir / "errors.jsonl").exists(), (run_dir / "errors.jsonl").read_text()
    answers = [json.loads(x) for x in (run_dir / "answers.jsonl").read_text().splitlines()]
    assert {a["system"] for a in answers} == {"B4", "B4+A", "L+", "LS", "LS-ungated"}
    assert all(a["answer"]["debug"].get("ranked_units") is not None for a in answers)
    assert all(a["answer"]["usage"]["calls"] == 0 for a in answers)
    assert not (run_dir / "judge.jsonl").exists()
    sleeps = [json.loads(x) for x in (run_dir / "sleep.jsonl").read_text().splitlines()]
    assert {s["proj"] for s in sleeps} == {"main", "ungated"}
    readme = (tmp_path / "results" / "fxs__hash" / "README.md").read_text()
    assert "## Main results" in readme and "## Sleep" in readme and "MRR" in readme
    import importlib.util
    import shutil
    spec = importlib.util.spec_from_file_location("context_diff",
                                                  os.path.join(ROOT, "scripts/context_diff.py"))
    cd = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cd)
    monkeypatch.setattr(cd, "repo_root", lambda: tmp_path)
    (tmp_path / "tests" / "fixtures").mkdir(parents=True)
    shutil.copy(os.path.join(ROOT, "tests/fixtures/mini_longmemeval.json"),
                tmp_path / "tests" / "fixtures")
    diff = cd.main(str(run_dir), ["LS"]).read_text()
    assert "## LS" in diff and "Memories block, mean tokens" in diff
    # The same stores answer next: nothing sleeps again, and every system is judged.
    run2 = runmod.main([_fixture_cfg(tmp_path, "", name="fxs_answer")])
    assert run2.name == "fxs_answer__hash"
    assert not (run2 / "errors.jsonl").exists(), (run2 / "errors.jsonl").read_text()
    assert not (run2 / "sleep.jsonl").exists()
    assert len((run2 / "judge.jsonl").read_text().splitlines()) == len(answers)


def test_two_sleep_specs_cannot_share_a_projection(tmp_path, monkeypatch):
    monkeypatch.setenv("LEDGER_RUNS_DIR", str(tmp_path / "runs"))
    cfg = tmp_path / "bad.yaml"
    cfg.write_text(f"""extends: {ROOT}/configs/experiments/base.yaml
name: bad
dataset: tests/fixtures/mini_longmemeval.json
manifest_key: null
subset: null
split: all
profile: stub
cache: {tmp_path / 'cache.db'}
store_dir: {tmp_path / 'stores'}
systems:
  - {{name: A, type: ledger, sleep: {{proj: x}}}}
  - {{name: B, type: ledger, sleep: {{proj: x, gate: false}}}}
""", encoding="utf-8")
    with pytest.raises(SystemExit):
        runmod.main([str(cfg)])


def test_existing_stores_only_never_extracts(tmp_path, monkeypatch):
    monkeypatch.setenv("LEDGER_RUNS_DIR", str(tmp_path / "runs"))
    with pytest.raises(SystemExit, match="no store at"):
        runmod.main([_fixture_cfg(tmp_path, "context_only: true\nexisting_stores_only: true")])


def test_cli_sleep_graph_exam_and_ask(tmp_path, monkeypatch):
    from ledger.cli import app
    monkeypatch.setenv("LEDGER_HOME", str(tmp_path))
    monkeypatch.setenv("LEDGER_DB", str(tmp_path / "ledger.db"))
    monkeypatch.setenv("LEDGER_CACHE", str(tmp_path / "cache.db"))
    r = CliRunner()
    demo = [os.path.join(ROOT, "demo", n) for n in ("asha_s1.json", "asha_s2.json")]
    assert r.invoke(app, ["ingest", *demo, "--user", "asha", "--profile", "stub"]).exit_code == 0
    out = r.invoke(app, ["sleep", "--user", "asha", "--profile", "stub", "--no-gate"])
    assert out.exit_code == 0 and "sleep asha #1" in out.output
    assert "too little to learn from" in out.output        # two short sessions
    again = r.invoke(app, ["sleep", "--user", "asha", "--profile", "stub"])
    assert "nothing new" in again.output
    g = r.invoke(app, ["graph", "--user", "asha", "--profile", "stub"])
    assert g.exit_code == 0 and "slots shown" in g.output
    e = r.invoke(app, ["exam", "--user", "asha", "--profile", "stub"])
    assert e.exit_code == 0 and "#1" in e.output
    a = r.invoke(app, ["ask", "Where do I live?", "--user", "asha", "--profile", "stub",
                       "--sleep", "--json"])
    assert a.exit_code == 0 and json.loads(a.output)["debug"]["sleep_no"] == 1


def test_only_a_small_slot_the_question_is_about_is_a_timeline():
    from ledger.memory import _timeline_fits

    def slot(key, values, functional=True):
        return {"key": key, "functional": functional,
                "versions": [{"value": v, "date": f"2023-05-{i + 10:02d}", "status": "replaced"}
                             for i, v in enumerate(values)]}
    cowork = slot("The user has started working from a coworking space called ___",
                  ["Kiln Works", "Paper Mill Commons", "home"])
    assert _timeline_fits(cowork, "Which coworking space do I work from now?", None)
    assert not _timeline_fits(cowork, "Where did I buy my bike?", None)
    assert not _timeline_fits(cowork, "Which coworking space do I work from now?", "2023-05-10")
    merged = slot("The user is interested in ___", [f"topic {i}" for i in range(14)])
    assert not _timeline_fits(merged, "What am I interested in investing in?", None)
    frame = slot("The user is interested in ___", ["art", "film"])
    assert not _timeline_fits(frame, "What am I interested in?", None)     # frame words only
    assert not _timeline_fits(slot("The user's gym is ___", ["A", "B"], functional=False),
                              "Which gym do I go to?", None)


def _same_vec(keys):
    """Every key equally close: only the word and link rules can tell them apart."""
    return np.ones((len(keys), 4), dtype=np.float32) / 2.0


def _slot_of(g, fid):
    return next(sid for sid, s in g["slots"].items() if any(v["fid"] == fid for v in s["versions"]))


def test_close_keys_join_only_when_they_name_the_same_attribute():
    rows = [fact("a", "The assistant stated that an acute triangle has all angles less than 90.",
                 "2024-03-03", ["s1:t1"], kind="assistant_info", origin="assistant"),
            fact("b", "The assistant stated that a right triangle has one angle exactly 90.",
                 "2024-03-03", ["s1:t3"], kind="assistant_info", origin="assistant"),
            fact("c", "The assistant stated that an acute triangle has all angles less than 80.",
                 "2024-03-04", ["s2:t1"], kind="assistant_info", origin="assistant")]
    g = G.build_graph(rows, {}, _same_vec, G.GraphConfig(tau=0.9, veto_tau=0.5), "same")
    assert _slot_of(g, "a") == _slot_of(g, "c") != _slot_of(g, "b")
    old = G.build_graph(rows, {}, _same_vec, G.GraphConfig(tau=0.9, veto_tau=0.5,
                                                           whole_slot=False, word_agree=0), "same")
    assert _slot_of(old, "a") == _slot_of(old, "b")            # what single links did


def test_a_stored_link_joins_facts_only_when_one_value_replaces_another():
    rows = [fact("a", "The user is interested in investing in index funds.", "2023-04-01",
                 ["s1:t0"], sup="b"),
            fact("b", "The user is interested in creating content for YouTube.", "2023-04-15",
                 ["s2:t0"]),
            fact("c", "The user goes to Lotus Yoga studio.", "2023-05-01", ["s3:t0"], sup="d"),
            fact("d", "The user switched yoga studios and now goes to Peak Yoga.", "2023-06-01",
                 ["s4:t0"])]
    g = G.build_graph(rows, {}, _same_vec, G.GraphConfig(tau=0.99, veto_tau=0.5,
                                                          word_agree=0.9), "same")
    assert _slot_of(g, "a") != _slot_of(g, "b")                 # two interests, not an update
    assert {"fid": "a", "superseded_by": "b", "why": "unrelated attributes"} in g["vetoes"]
    assert _slot_of(g, "c") == _slot_of(g, "d")                 # "switched ... now": an update


def test_count_answers_count_sessions_where_the_user_said_it_happened():
    turns = [{"tid": "s1:t0", "date": "2023-07-01",
              "text": "I went to a wheel-throwing class at the Mudlark pottery studio today."},
             {"tid": "s2:t0", "date": "2023-07-08",
              "text": "Had a wheel-throwing class at the Mudlark pottery studio this evening."},
             {"tid": "s2:t2", "date": "2023-07-08",
              "text": "Another wheel-throwing class at Mudlark pottery studio, as I said."},
             {"tid": "s3:t0", "date": "2023-07-10",
              "text": "I might go to a wheel-throwing class at Mudlark pottery studio next week."},
             {"tid": "s4:t0", "date": "2023-07-11",
              "text": "My sister went to a wheel-throwing class at the Mudlark pottery studio."}]
    g = {"events": [{"fid": "f9", "entity": "user", "origin": "user", "date": "2023-07-15",
                     "src": ["s5:t0"], "text": "The user attended a wheel-throwing class at the "
                                               "Mudlark pottery studio."}], "slots": {}}
    q = "How many wheel-throwing classes at the Mudlark pottery studio have I told you I went to?"
    hit = G.count_lookup(g, q, turns)
    assert hit["count"] == 3 and hit["src"] == ["s1:t0", "s2:t0", "s5:t0"]
    assert G.count_lookup(g, q.replace("went to?", "went to before July?"), turns) is None
    assert G.count_lookup(g, "How many different pottery studios have I been to?", turns) is None
    assert G.count_lookup(g, "How many classes have I told you about?", turns) is None   # vague


def test_the_fast_path_setting_is_certified_by_learn_then_test():
    import importlib.util
    spec = importlib.util.spec_from_file_location("cal", os.path.join(ROOT, "scripts/sleep_calibrate.py"))
    cal = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cal)

    def row(fired, wrong=0, unknown=0, n=100):
        return {"fired": fired, "right": fired - wrong - unknown, "wrong": wrong,
                "unknown": unknown, "n": n}
    fast = {"0.9|0.9|0.05": row(30), "0.9|0.8|0.05": row(45),           # 0.9^30 = 0.04
            "0.9|0.7|0.05": row(60, wrong=9), "0.9|0.6|0.05": row(80)}  # fails: stops here
    rec = cal.recommend([{"fast": fast}], {"slot": 0.9})
    assert rec["fast_path"] and rec["fast_tau"] == 0.8                # 0.6 never tested
    assert rec["certificate"]["errors"] == 0 and rec["certificate"]["error_bound"] < 0.07
    assert [t["fast_tau"] for t in rec["tests"]] == [0.9, 0.8, 0.7]
    few = cal.recommend([{"fast": {"0.9|0.9|0.05": row(20)}}], {"slot": 0.9})  # 0.9^20 = 0.12
    assert not few["fast_path"]
    undecided = cal.recommend([{"fast": {"0.9|0.9|0.05": row(30, unknown=3)}}], {"slot": 0.9})
    assert not undecided["fast_path"]                                  # counted as errors
    assert abs(cal.error_bound(0, 40, 0.05) - (1 - 0.05 ** (1 / 40))) < 1e-6


def test_a_fact_ends_when_what_it_rests_on_ends():
    rows = [fact("a", "The user's property manager for their flat is Daniel Okafor.", "2023-03-02",
                 ["s1:t0"]),
            fact("b", "The user's Spanish tutor is Diego Lozano.", "2023-03-05", ["s2:t0"]),
            fact("c", "The user is taking swim lessons on Mondays.", "2023-03-06", ["s3:t0"]),
            fact("d", "The user has stopped Spanish lessons and no longer has a tutor.",
                 "2023-06-01", ["s4:t0"]),
            fact("e", "The user has bought their own house and moved out.", "2023-06-22",
                 ["s5:t0"]),
            fact("f", "Since the user graduated in 2012, the user remembers the campus.",
                 "2023-07-01", ["s6:t0"])]
    g = G.build_graph(rows, {}, lambda ks: EMB.embed(ks), G.GraphConfig(tau=0.99,
                      veto_tau=0.05), EMB.name)
    by = {s["versions"][0]["value"]: s for s in g["slots"].values()}
    manager, tutor = by["Daniel Okafor"], by["Diego Lozano"]
    assert manager["state"] == "withdrawn" and manager["versions"][-1]["ended_by"] == "rests on"
    assert G.version_on(manager, None) is None
    assert G.version_on(manager, "2023-05-01")["value"] == "Daniel Okafor"   # before the move
    assert tutor["state"] == "withdrawn" and G.version_on(tutor, None) is None
    swim = next(s for s in g["slots"].values() if "swim" in s["key"])
    assert swim.get("current") is not None                     # "Spanish lessons" only
    assert g["stats"]["ended"] == 1      # the tutor was already ended by the withdrawal itself


def test_the_audit_checks_each_current_belief_against_the_raw_turns():
    def slot(key, value, src, day):
        return {"entity": "user", "functional": True, "current": "f-" + value, "key": key,
                "versions": [{"fid": "f-" + value, "value": value, "src": src, "date": day,
                              "status": "current"}]}
    g = {"slots": {
        "a": slot("The user's property manager for their flat is ___", "Daniel Okafor",
                  ["s1:t0"], "2023-03-02"),
        "b": slot("The user's piano teacher is ___", "Mrs. Ito", ["s1:t2"], "2023-03-02"),
        "c": slot("The user's swimming coach at the club is ___", "Ravi", ["s1:t4"], "2023-03-02"),
        "d": slot("The user's book club meets at ___", "Hollis Library", ["s1:t6"], "2023-03-02"),
        "e": slot("The user left their old yoga studio and signed up at ___", "Lantern Yoga",
                  ["s1:t8"], "2023-03-02")}}
    turns = [{"tid": "s1:t0", "date": "2023-03-02", "text": "Daniel Okafor manages our flat."},
             {"tid": "s1:t2", "date": "2023-03-02", "text": "I just started piano lessons."},
             {"tid": "s1:t4", "date": "2023-03-02", "text": "Ravi coaches me at the swim club."},
             {"tid": "s1:t6", "date": "2023-03-02", "text": "Book club meets at Hollis Library."},
             {"tid": "s1:t8", "date": "2023-03-02", "text": "I signed up at Lantern Yoga."},
             {"tid": "s3:t0", "date": "2023-04-01", "text": "Did yoga at home with Priya's app."},
             {"tid": "s2:t0", "date": "2023-05-10",
              "text": "Big news. Our property manager for the flat is someone new since May."},
             {"tid": "s2:t2", "date": "2023-05-10",
              "text": "Would a new swimming coach at the club be better?"},
             {"tid": "s4:t0", "date": "2023-06-01",
              "text": "Quick update. I moved my yoga membership over to Tidewater Yoga."}]
    counts = G.audit(g, turns)
    verdict = {k: s["audit"]["verdict"] for k, s in g["slots"].items()}
    assert verdict == {"a": "contested", "b": "unsupported", "c": "audited", "d": "audited",
                       "e": "contested"}
    assert g["slots"]["a"]["audit"]["since"] == "2023-05-10"          # still true before then
    assert g["slots"]["e"]["audit"]["turn"] == "s4:t0"   # yoga and another name, not Priya's
    assert counts == {"audited": 2, "unsupported": 1, "contested": 2}
    for sl in g["slots"].values():
        sl.update(question="?", family="state")
    exam = {t.slot: t for t in make_tests(g)}
    assert "b" not in exam                                  # unsupported: no test
    assert exam["e"].pos_turns == ["s1:t8", "s4:t0"]       # the contesting turn is evidence


def test_speculation_lets_the_reader_accept_or_reject_a_graph_draft(stub_ledger, demo_sessions,
                                                                      monkeypatch):
    import time

    import ledger.memory as M
    from ledger.types import Usage
    led, store, _ = stub_ledger
    led.ingest("asha", demo_sessions)
    tid = sorted(store.turns_by_id("asha", ["s2:t0", "s2:t2"]))[0]
    calls = []

    def fake(store_, ns, graph, q, qd, qv, eq, tau, margin, draft=False, chain_support=False):
        calls.append((round(tau, 2), draft))
        if not draft:
            return None                                  # the certified setting declines
        return {"value": "Bengaluru", "surface": "Bengaluru", "statement": "moved", "src": [tid],
                "date": "2026-11-20", "asof": None, "path": [], "sim": 0.85, "margin": 0.1,
                "doubts": list(doubts)}
    monkeypatch.setattr(M, "graph_answer", fake)
    cfg = replace(led.cfg, fast_tau=0.9, speculate=True)
    doubts = []
    ans, note = led._fast_answer("asha", {}, "Where do I live now?", "2026-12-01", None, cfg,
                                 Usage(), time.time())
    assert calls == [(0.9, False), (0.86, True)]
    assert ans.text.startswith("Bengaluru") and note["verdict"] == "accept"
    assert ans.debug["speculation"]["draft"] == "Bengaluru"
    doubts = [{"why": "a later round discusses the attribute", "date": "2026-11-25",
               "text": "I might move again."}]
    ans, note = led._fast_answer("asha", {}, "Where do I live now?", "2026-12-01", None, cfg,
                                 Usage(), time.time())
    assert ans is None and note["verdict"] == "reject"         # the full read answers
    off, _ = led._fast_answer("asha", {}, "Where do I live now?", "2026-12-01", None,
                              replace(cfg, speculate=False), Usage(), time.time())
    assert off is None and calls[-1] == (0.9, False)


def test_the_fast_path_knows_what_a_which_question_asks_for():
    assert G._asked("At which pool does my daughter's swimming coach coach?") == {"pool"}
    assert G._asked("Which vet clinic is Biscuit registered at now?") == {"vet", "clinic"}
    assert G._asked("In which building is my thesis advisor's office?") == {"building"}
    assert G._asked("What is my yoga studio now?") == set()        # nothing named: no check


def _recall_graph():
    def slot(sid, key, versions, functional=False, state="stable", current=None):
        return {"slot": sid, "entity": "user", "family": "state", "key": key,
                "question": key.replace("___", "what"), "functional": functional,
                "state": state, "current": current, "versions": versions}

    def ver(fid, value, day, src, text, status="listed", owner="self"):
        return {"fid": fid, "value": value, "date": day, "src": [src], "text": text,
                "status": status, "owner": owner, "valid_to": None}
    return {"aliases": {}, "entities": {}, "slots": {
        "k1": slot("k1", "The user's book club has picked the book '___",
                   [ver("f1", "The Fennel Year'", "2023-06-09", "s1:t0",
                        "The user's book club picked The Fennel Year.", owner="unknown")]),
        "k2": slot("k2", "The user is currently reading the book ___ as part of their book club",
                   [ver("f2", "Ashgrove Letters", "2023-06-18", "s2:t0",
                        "The user is reading Ashgrove Letters for book club.")]),
        "k3": slot("k3", "The user's property manager for their flat is ___",
                   [ver("f3", "Daniel Okafor", "2023-06-11", "s3:t0",
                        "The property manager for the user's flat is Daniel Okafor."),
                    ver("f4", "", "2023-06-22", "s4:t0",
                        "The user has bought their own house and moved out.", status="withdrawn")],
                   functional=True, state="withdrawn")}}


def test_recall_time_reconstruction_puts_differently_worded_slots_on_one_line():
    import numpy as np
    g = _recall_graph()
    turns = [{"tid": "s1:t0", "date": "2023-06-09", "text": "Our book club picked The Fennel Year."},
             {"tid": "s2:t0", "date": "2023-06-18", "text": "I'm reading Ashgrove Letters for book club."},
             {"tid": "s5:t0", "date": "2023-07-02",
              "text": "Quick update. Our book club switched to Nine Winters in Tallow."}]
    unit = np.ones(4) / 2.0
    vecs = lambda texts: np.tile(unit, (len(texts), 1))          # every form matches  # noqa: E731
    q = "Which book was my book club reading on 13 June 2023?"
    d = G.reconstruct(g, q, unit, vecs, "2023-06-13", turns, 0.76)
    assert d["value"] == "The Fennel Year" and d["kind"] == "reconstructed"   # quote stripped
    assert [p["value"] for p in d["timeline"]] == ["The Fennel Year", "Ashgrove Letters",
                                                   "Nine Winters in Tallow"]
    now = G.reconstruct(g, "Which book is my book club reading now?", unit, vecs, None, turns, 0.76)
    assert now["value"] == "Nine Winters in Tallow" and now["timeline"][-1]["raw"]
    assert G.reconstruct(g, q, unit, vecs, "2023-06-01", turns, 0.76) is None    # nothing yet


def test_a_closed_belief_drafts_its_absence():
    import numpy as np
    g = _recall_graph()
    unit = np.ones(4) / 2.0
    vecs = lambda texts: np.tile(unit, (len(texts), 1))          # noqa: E731
    d = G.absence(g, "Who is the property manager for my flat now?", unit, vecs, 0.76, 0.0)
    assert d["kind"] == "absence" and d["ended"] == "Daniel Okafor"
    assert d["src"] == ["s4:t0", "s3:t0"] and d["date"] == "2023-06-22"
    assert G.absence(g, "Which book is my book club reading now?", unit, vecs, 0.76, 0.0) is None


def test_recall_drafts_only_where_ls_declines_or_doubts(stub_ledger, demo_sessions, monkeypatch):
    import ledger.graph as GG
    led, store, _ = stub_ledger
    later = {"value": "B", "surface": "B", "date": "2023-07-01", "doubts": [], "kind": "reconstructed"}
    monkeypatch.setattr(GG, "reconstruct", lambda *a, **k: dict(later))
    monkeypatch.setattr(GG, "absence", lambda *a, **k: {"kind": "absence", "surface": "none now"})
    clean = {"surface": "A", "date": "2023-06-01", "doubts": []}
    doubted = dict(clean, doubts=[{"why": "a later sentence names the attribute"}])
    args = ("asha", {}, "Which X now?", "2023-08-01", None, None, 0.76, 0.05)
    assert led._recall_draft(*args, clean)["surface"] == "A"        # nothing doubts it: kept
    assert led._recall_draft(*args, doubted)["surface"] == "B"      # a later value replaces it
    assert led._recall_draft(*args, None)["kind"] == "absence"      # now, no draft: absence
    dated = ("asha", {}, "Which X on 1 June 2023?", "2023-08-01", None, None, 0.76, 0.05)
    assert led._recall_draft(*dated, None)["surface"] == "B"


def test_shadow_bound_holds_at_every_look_and_steps_back_only_on_real_trouble():
    from ledger.bounds import anytime_upper, shadow_verdict, upper
    assert anytime_upper(0, 0) == 1.0
    assert upper(0, 40, 0.05) < anytime_upper(0, 40) < 0.25      # wider: valid at every n
    assert not shadow_verdict(0, 40)["step_back"]
    assert shadow_verdict(20, 40)["step_back"]                       # clearly above 10%
    assert not shadow_verdict(1, 3)["step_back"]                     # too few reads to tell


def test_a_shadow_read_records_agreement_and_keeps_the_graph_answer(stub_ledger, demo_sessions):
    from ledger.memory import _shadow_pick
    from ledger.types import Answer, Usage
    led, store, _ = stub_ledger
    led.ingest("asha", demo_sessions)
    hit = {"value": "zzz-not-said", "surface": "zzz-not-said"}
    fast = Answer(text="zzz-not-said (most recently)", claims=[], abstain=False, context_ids=[],
                  context_tokens=0, usage=Usage(), latency_ms=1.0, debug={"fast_path": hit})
    out = led._shadow("asha", "Where do I live?", "2026-12-01", fast, None,
                      replace(led.cfg, shadow=1.0), "")
    assert out.text == "zzz-not-said (most recently)"              # still the graph's answer
    assert out.debug["shadow"]["agree"] is False and out.usage.calls >= 1
    picks = [_shadow_pick(f"q{i}", "2026-01-01", 0.1) for i in range(1000)]
    assert 60 < sum(picks) < 140 and picks == [_shadow_pick(f"q{i}", "2026-01-01", 0.1)
                                               for i in range(1000)]


def test_belief_routed_ranking_changes_the_order_only(stub_ledger, demo_sessions, monkeypatch):
    import ledger.graph as GG
    led, store, _ = stub_ledger
    led.ingest("asha", demo_sessions)
    plain = led.answer("asha", "Where do I live now?", "2026-12-01", context_only=True)
    routed = led.answer("asha", "Where do I live now?", "2026-12-01", context_only=True,
                        config=replace(led.cfg, rank_route=True))
    assert routed.context_ids == plain.context_ids                  # the context is the same
    assert routed.debug["route"]["how"] == "plain"                  # no sleep: no beliefs
    rounds = {r["rid"]: r for r in store.rounds("asha")}
    order = list(rounds)
    last = json.loads(rounds[order[-1]]["turn_ids"])
    monkeypatch.setattr(GG, "belief_turns", lambda *a, **k: (0.9, last))

    class State:
        graph = {"slots": {}}
    ranked, how = led._route_rank("asha", "Where do I live now?", "2026-12-01", order, rounds,
                                  led.embedder.embed(["Where do I live now?"], kind="query"),
                                  State(), led.cfg)
    assert how["how"] == "belief" and ranked[0] == order[-1]       # the cited round leads
    assert sorted(ranked) == sorted(order)
    _, how = led._route_rank("asha", "What was the app you recommended?", "2026-12-01", order,
                             rounds, led.embedder.embed(["x"], kind="query"), State(), led.cfg)
    assert how["how"] == "assistant"


def test_the_stepping_stone_rule_turns_a_weak_chain_into_a_draft(monkeypatch):
    import ledger.memory as M
    key = "The user has been assigned a thesis advisor named ___"
    assert not G._names_attribute(key, "The user has a professor in their department named "
                                       "Professor Hugo Marchetti.")
    assert G._names_attribute(key, "The user's thesis advisor is Professor Tobias Arnesen.")
    hit = {"value": "Whitcombe", "surface": "Whitcombe building", "path": [], "src": ["s1:t0"],
           "date": "2023-05-01", "weak_first": ["s1:t0"]}
    monkeypatch.setattr(G, "fast_lookup", lambda *a, **k: dict(hit))
    monkeypatch.setattr(G, "count_lookup", lambda *a, **k: None)
    monkeypatch.setattr(M, "_user_turns", lambda *a, **k: [])
    args = (None, "ns", {"slots": {}}, "In which building is my thesis advisor's office "
            "on 1 June 2023?", "2023-06-02", None, None, 0.8, 0.05)
    assert M.graph_answer(*args)["surface"] == "Whitcombe building"     # LS: unchanged
    assert M.graph_answer(*args, chain_support=True) is None            # LS-recall: no
    d = M.graph_answer(*args, draft=True, chain_support=True)
    assert d["doubts"][0]["why"].startswith("the chain's first step")
