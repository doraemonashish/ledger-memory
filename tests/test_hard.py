"""The harness pieces added for FactConsolidation, BEAM and the stress tests: loaders,
adapters, scoring rules, store sharing and seeding, predictions. Offline (stub model)."""

import json
import math
import sqlite3

import pytest

from ledger.config import load_profile
from ledger.llm import LLMClient
from memeval import adapters as A
from memeval.data import Question, _load_shared, load_dataset
from memeval.grouped_report import check_predictions, paired_permutation_p
from memeval.run import copy_store
from memeval.scoring import (
    kendall_tau_b,
    normalize_answer,
    order_score,
    score_exact,
    score_nugget,
    score_substring,
    split_items,
    substring_match,
)


@pytest.fixture
def llm(tmp_path):
    return LLMClient(load_profile("stub"), tmp_path / "cache.db")


def q(**kw):
    base = dict(qid="x", qtype="t", question="Q?", answer="A", question_date="2024-01-01T00:00",
                sessions=[])
    base.update(kw)
    return Question(**base)


# --------------------------------------------------------------------- scoring rules
def test_substring_rule_and_stale_label():
    assert normalize_answer("The  Fairly OddParents!") == "fairly oddparents"
    assert substring_match("It is the Fairly OddParents.", ["The Fairly OddParents"])
    qq = q(meta={"answers": ["pesäpallo"], "stale": ["ice hockey"]})
    assert score_substring(qq, "Pesäpallo")["label"] == "match"
    assert score_substring(qq, "ice hockey")["label"] == "stale"
    assert score_substring(qq, "cricket")["label"] == "miss"


def test_kendall_tau_b_known_values():
    assert kendall_tau_b([1, 2, 3], [1, 2, 3]) == 1.0
    assert kendall_tau_b([1, 2, 3], [3, 2, 1]) == -1.0
    # one tie in y: concordant 2, discordant 0, ties_y 1 -> 2 / sqrt(3 * 2)
    assert math.isclose(kendall_tau_b([1, 2, 3], [1, 1, 2]), 2 / math.sqrt(6))
    assert math.isnan(kendall_tau_b([1, 1], [1, 2]))


def test_split_items_layouts():
    assert split_items("1. alpha\n2. beta\n3. gamma") == ["alpha", "beta", "gamma"]
    assert split_items("- alpha\n- beta") == ["alpha", "beta"]
    assert split_items("The order: 1) alpha 2) beta 3) gamma") == ["alpha", "beta", "gamma"]
    assert split_items("just one answer") == ["just one answer"]


def test_order_score_perfect_reversed_and_missing():
    same = lambda a, b: a.lower() == b.lower()  # noqa: E731
    ref = ["a", "b", "c"]
    assert order_score(ref, ["A", "B", "C"], same)["tau_norm"] == 1.0
    assert order_score(ref, ["c", "b", "a"], same)["tau_norm"] == 0.0
    part = order_score(ref, ["a", "c"], same)
    assert part["recall"] == pytest.approx(2 / 3) and 0 < part["tau_norm"] < 1


def test_nugget_scores_rubric_and_order(llm):
    qq = q(meta={"rubric": ["march 29"]})
    assert score_nugget(llm, "judge", qq, "Your sprint ends on March 29.")["score"] == 1.0
    eo = q(meta={"rubric": ["setup", "testing", "deploy"], "ordered": True})
    r = score_nugget(llm, "judge", eo, "1. setup\n2. testing\n3. deploy")
    assert r["detail"]["order"]["tau_norm"] == 1.0 and r["correct"]


def test_exact_rule_cases(llm):
    qq = q(meta={"accept": ["Juniper Room"], "reject": [{"value": "Copper Moon",
                                                         "kind": "stale"}],
                 "judge_type": "knowledge-update"})
    assert score_exact(llm, "judge", qq, "You go to Juniper Room.")["how"] == "rule"
    bad = score_exact(llm, "judge", qq, "Copper Moon Yoga.")
    assert (bad["correct"], bad["label"], bad["how"]) == (False, "stale", "rule")
    both = score_exact(llm, "judge", qq, "You left Copper Moon for Juniper Room.")
    assert both["how"] == "judge"
    count = q(meta={"accept": ["2"], "reject": [{"value": "3", "kind": "overcount"}]})
    assert score_exact(llm, "judge", count, "You told me about it twice.")["correct"]
    gone = q(meta={"accept": [], "reject": [{"value": "Old Mill", "kind": "withdrawn"}],
                   "withdrawn": True})
    assert score_exact(llm, "judge", gone, "I don't know.", abstained=True)["label"] == "declined"
    assert score_exact(llm, "judge", gone, "Old Mill.", abstained=False)["how"] == "judge"


# ---------------------------------------------------------------------- adapters
def test_fc_parse_templates():
    assert A.fc_parse("The capital of France is Lyon.") == ("The capital of {} is ", "France",
                                                             "Lyon")
    assert A.fc_parse("Igor of Kiev is married to Olga.")[1:] == ("Igor of Kiev", "Olga")
    assert A.fc_parse("The Prime Minister of Sweden is Ola.")[1:] == ("Prime Minister of Sweden",
                                                                      "Ola")


def test_fc_convert_keeps_final_value_and_stale():
    ctx = ("Here is a list of facts:\n0. The capital of France is Paris.\n"
           "1. Igor of Kiev is married to Olga.\n2. The capital of France is Lyon.\n")
    rows = [{"context": ctx, "metadata": {"source": f"factconsolidation_{h}_6k",
                                           "qa_pair_ids": [f"{h}0"]},
             "questions": ["What is the capital of France?"], "answers": [["Lyon"]]}
            for h in ("sh", "mh")]
    d = A.fc_convert(rows, chunk_tokens=20)
    assert list(d["histories"]) == ["fc-6k"] and len(d["questions"]) == 2
    sh = next(x for x in d["questions"] if x["meta"]["hop"] == "single")
    assert sh["meta"]["stale"] == ["Paris"] and sh["meta"]["versions"] == 2
    h = d["histories"]["fc-6k"]
    src, idx = sh["evidence"][0]
    assert "2. The capital of France is Lyon." in h["sessions"][h["session_ids"].index(src)][idx]["content"]
    assert h["dates"] == sorted(h["dates"])


def _beam_row(chat, probes):
    return {"conversation_id": "7", "conversation_seed": {"category": "Coding"},
            "chat": chat, "probing_questions": repr(probes)}


def test_beam_convert_threads_markers_and_nested_ids():
    msg = lambda i, role, text, qt=None, anchor=None: {  # noqa: E731
        "id": i, "role": role, "content": text, "question_type": qt, "time_anchor": anchor,
        "index": i}
    chat = [[msg(0, "user", "Start a Flask app ->-> 1,1", "main_question", "March-15-2024"),
             msg(1, "assistant", "Sure."),
             msg(2, "user", "My sprint ends on March 29 ->-> 1,2", "main_question"),
             msg(3, "assistant", "Noted. ->-> 1,2")],
            [msg(4, "user", "Now deploy it ->-> 2,1", "main_question", "April-02-2024"),
             msg(5, "assistant", "Done.")]]
    probes = {"information_extraction": [{"question": "When does my sprint end?",
                                          "rubric": ["March 29"], "answer": "March 29",
                                          "source_chat_ids": [2, [3]]}],
              "event_ordering": [{"question": "Order?", "rubric": ["start", "deploy"],
                                  "source_chat_ids": {"a": [0], "b": [4]}}],
              "abstention": [{"question": "My cat?", "rubric": ["no information"],
                              "source_chat_ids": None}]}
    d = A.beam_convert([_beam_row(chat, probes)], "100k")
    h = d["histories"]["beam-100k-c7"]
    assert len(h["sessions"]) == 3 and h["dates"] == sorted(h["dates"])
    assert all("->->" not in t["content"] for s in h["sessions"] for t in s)
    ie = next(x for x in d["questions"] if x["question_type"] == "information_extraction")
    assert ie["evidence"] == [["beam-100k-c7-b1-q2", 0], ["beam-100k-c7-b1-q2", 1]]
    eo = next(x for x in d["questions"] if x["question_type"] == "event_ordering")
    assert eo["meta"]["ordered"] and len(eo["answer_session_ids"]) == 2
    ab = next(x for x in d["questions"] if x["question_type"] == "abstention")
    assert ab["meta"]["abstention"] and ab["evidence"] == []
    loaded = _load_shared(d)
    assert {x.store for x in loaded} == {"beam-100k-c7"}
    assert not next(x for x in loaded if x.qtype == "event_ordering").is_abstention
    assert next(x for x in loaded if x.qtype == "abstention").is_abstention


def test_beam_10m_layout_shifts_ids_per_plan():
    m = lambda i: {"id": i, "role": "user" if i % 2 == 0 else "assistant",  # noqa: E731
                   "content": f"m{i}", "question_type": "main_question" if i % 2 == 0 else None,
                   "time_anchor": None}
    plan = lambda n: {f"plan-{n}": [{"batch_number": 1, "time_anchor": "May-01-2024",  # noqa: E731
                                     "turns": [[m(0), m(1)]]}]}
    rows = A.beam_batches({"chat": [plan(1), {"plan-2": None, **plan(2)}]})
    assert [x["id"] for b in rows for x in b] == [0, 1, 2, 3]


def test_beam_rejects_unknown_source_ids():
    chat = [[{"id": 0, "role": "user", "content": "hi", "question_type": "main_question",
              "time_anchor": "March-15-2024"}]]
    probes = {"information_extraction": [{"question": "?", "rubric": ["x"],
                                          "source_chat_ids": [9]}]}
    with pytest.raises(ValueError, match="source ids"):
        A.beam_convert([_beam_row(chat, probes)], "100k")


# ----------------------------------------------------------------------- loaders
def test_load_dataset_dispatches_on_format(tmp_path):
    d = {"format": "shared-histories", "histories": {"h": {
        "session_ids": ["a"], "dates": ["2024-01-01T09:00"],
        "sessions": [[{"role": "user", "content": "I live in Pune."}]]}},
        "questions": [{"question_id": f"q{i}", "question_type": "t", "question": "?",
                       "answer": "Pune", "question_date": "2024-01-02T09:00",
                       "history_id": "h", "evidence": [["a", 0]]} for i in range(2)]}
    p = tmp_path / "d.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    qs = load_dataset(p)
    assert [x.store for x in qs] == ["h", "h"] and qs[0].namespace == "h"
    _, gold = qs[0].id_maps()
    assert gold == {"s1:t0"}
    p.write_text(json.dumps({"format": "nope"}), encoding="utf-8")
    with pytest.raises(ValueError, match="unknown dataset format"):
        load_dataset(p)


def test_copy_store_snapshot(tmp_path):
    src = tmp_path / "a.db"
    con = sqlite3.connect(src)
    con.execute("CREATE TABLE t (x)")
    con.execute("INSERT INTO t VALUES (1)")
    con.commit()
    con.close()
    copy_store(src, tmp_path / "sub" / "b.db")
    con = sqlite3.connect(tmp_path / "sub" / "b.db")
    assert con.execute("SELECT x FROM t").fetchall() == [(1,)]
    con.close()


# ---------------------------------------------------------------- stress builder
def test_stress_items_are_deterministic_and_dated_after_the_base():
    from ledger.types import Session, Turn
    from memeval.stress import FAMILIES, build

    def hist(qid, n):
        return q(qid=qid, question_date="2023-05-30T10:00", sessions=[
            Session(f"{qid}-{i}", f"2023-05-{10 + i:02d}T10:00",
                    [Turn("user", "Tell me about tea. " * 60 + str(i)),
                     Turn("assistant", "Tea is a drink. " * 60)]) for i in range(n)])

    bases = [hist(f"b{i}", 8) for i in range(10)]
    a, b = build(bases, bases, 1, 7, "t"), build(bases, bases, 1, 7, "t")
    assert a == b and {it["family"] for it in a["items"]} == set(FAMILIES)
    for it in a["items"]:
        dates = [s["date"] for s in it["appended"]]
        assert dates == sorted(dates) and dates[0] > "2023-05-30"
        assert it["question_date"] > dates[-1]
        assert any(t.get("has_answer") for s in it["appended"] for t in s.get("turns", []))


# ------------------------------------------------------------------ predictions
def test_check_predictions_forms():
    def row(qid, score, **meta):
        return {"qid": qid, "score": score, "meta": meta}
    rows = {"L": {"1": row("1", 1.0, g="a"), "2": row("2", 0.0, g="b")},
            "B": {"1": row("1", 0.0, g="a"), "2": row("2", 0.0, g="b")}}
    out = check_predictions([
        {"text": "mean", "a": "L", "op": ">=", "value": 50},
        {"text": "diff", "a": "L", "b": "B", "op": "within", "value": 50},
        {"text": "groups", "a": "L", "where": {"g": "a"}, "minus_where": {"g": "b"},
         "op": ">=", "value": 100},
        {"text": "missing", "a": "Z", "op": ">=", "value": 0}], rows)
    assert [o["held"] for o in out] == [True, True, True, None]
    tiny = {"L": {"1": row("1", 0.3)}, "B": {"1": row("1", 0.1 + 0.2)}}
    assert check_predictions([{"text": "t", "a": "L", "b": "B", "op": ">=", "value": 0}],
                             tiny)[0]["held"]
    assert out[1]["observed"] == 50.0


def test_paired_permutation_binary_is_mcnemar():
    assert paired_permutation_p([1, 1, 1, 1, 1, 1, 0, 0]) == pytest.approx(2 * 0.5 ** 6)
    assert paired_permutation_p([0, 0]) == 1.0


def test_generated_data_does_not_depend_on_the_tokenizer(monkeypatch):
    """Data files are pinned by hash, so their contents must not change with whether the
    exact tokenizer is available (it was not in one environment and was in another)."""
    import ledger.tokens as tok

    ctx = "Here is a list of facts:\n" + "".join(
        f"{i}. The capital of Country{i % 7} is City{i}.\n" for i in range(60))
    rows = [{"context": ctx, "metadata": {"source": "factconsolidation_sh_6k",
                                           "qa_pair_ids": ["a"]},
             "questions": ["What is the capital of Country1?"], "answers": [["City57"]]}]
    plain = A.fc_convert(rows, chunk_tokens=100)

    class OnePerChar:
        def encode(self, text, disallowed_special=()):
            return list(text)

    monkeypatch.setattr(tok, "_enc", OnePerChar())
    assert tok.count_tokens("abcd") == 4
    assert A.fc_convert(rows, chunk_tokens=100) == plain
