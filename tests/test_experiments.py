"""The later changes (EVAL.md section 11). Each is a switch that is off by default, so the
evaluated configuration behaves exactly as before unless one is turned on."""

from __future__ import annotations

import sqlite3

from ledger.assemble import TurnRec, pack_units, render_excerpts
from ledger.memory import LedgerConfig, asks_about_assistant
from ledger.store import Store, fts_query
from ledger.temporal import days_before
from ledger.types import Claim
from ledger.verify import verify


# ---------- Indic keyword search

def test_hindi_words_are_indexed_whole(tmp_path):
    st = Store(tmp_path / "s.db")
    st.db.execute("INSERT INTO turns_fts(content, ns, tid) VALUES (?, ?, ?)",
                  ("मैंने पिछले हफ्ते नई गाड़ी खरीदी", "u", "t1"))
    st.db.execute("INSERT INTO turns_fts(content, ns, tid) VALUES (?, ?, ?)",
                  ("गांव में घर बनाया", "u", "t2"))
    st.db.execute("CREATE VIRTUAL TABLE v USING fts5vocab(turns_fts, 'row')")
    terms = {r[0] for r in st.db.execute("SELECT term FROM v")}
    assert {"गाड़ी", "खरीदी", "पिछले", "हफ्ते"} <= terms
    assert "ग" not in terms and "ड" not in terms        # no consonant fragments
    assert [i for i, _ in st.fts("u", "turns", "गाड़ी कब खरीदी?", 5)] == ["t1"]
    st.close()


def test_tamil_and_bengali_words_are_indexed_whole(tmp_path):
    st = Store(tmp_path / "s.db")
    st.db.execute("INSERT INTO turns_fts(content, ns, tid) VALUES (?, ?, ?)",
                  ("நான் புதிய வீடு வாங்கினேன் আমি নতুন বাড়ি কিনেছি", "u", "t1"))
    st.db.execute("CREATE VIRTUAL TABLE v USING fts5vocab(turns_fts, 'row')")
    terms = {r[0] for r in st.db.execute("SELECT term FROM v")}
    assert {"வாங்கினேன்", "বাড়ি", "কিনেছি"} <= terms
    st.close()


def test_english_query_unchanged():
    # Text without Indic characters gives the same query as before the fix.
    assert fts_query("What car did I buy last week? Café near Main St.") == \
        '"car" OR "buy" OR "last" OR "week" OR "caf" OR "near" OR "main" OR "st"'
    assert fts_query("गाड़ी कब खरीदी।") == '"गाड़ी" OR "कब" OR "खरीदी"'


def test_english_tokenization_unchanged(tmp_path):
    text = "I bought a Honda Civic on 2023-05-20; it's red (café visit)."
    old = sqlite3.connect(":memory:")
    old.execute("CREATE VIRTUAL TABLE t USING fts5(x)")
    old.execute("CREATE VIRTUAL TABLE v USING fts5vocab(t, 'row')")
    old.execute("INSERT INTO t VALUES (?)", (text,))
    st = Store(tmp_path / "s.db")
    st.db.execute("INSERT INTO turns_fts(content, ns, tid) VALUES (?, ?, ?)", (text, "u", "t1"))
    st.db.execute("CREATE VIRTUAL TABLE v USING fts5vocab(turns_fts, 'row')")
    assert {r[0] for r in old.execute("SELECT term FROM v")} == \
        {r[0] for r in st.db.execute("SELECT term FROM v")}
    st.close()


# ---------- routing for questions about what the assistant said

def test_asks_about_assistant():
    assert asks_about_assistant("What was the 7th job you listed?")
    assert asks_about_assistant("I'm going back to our previous conversation about Lisbon. "
                                "Can you remind me of the restaurant?")
    assert asks_about_assistant("What was your recommendation for the hike?")
    assert not asks_about_assistant("Can you suggest a hotel for my trip to Miami?")
    assert not asks_about_assistant("How many dinner parties did I attend last month?")


def test_later_changes_are_off_by_default():
    c = LedgerConfig()
    assert c.verify_drop is True and c.assistant_memory_share < 0 and c.time_offsets is False


# ---------- dates relative to the question

def test_days_before():
    assert days_before("2023-05-20", "2023-06-23") == "34 days before the question"
    assert days_before("2023-06-22", "2023-06-23") == "1 day before the question"
    assert days_before("2023-06-23", "2023-06-23") == "same day as the question"
    assert days_before("2023-06-25", "2023-06-23") == "2 days after the question"
    assert days_before(None, "2023-06-23") == ""


def test_excerpt_headers_offsets_only_when_asked():
    p, _ = pack_units([[TurnRec("s1:0", "s1", 0, "user", "I adopted a cat.", "2023-05-20")]],
                      1000)
    plain = render_excerpts(p)
    assert "before the question" not in plain
    dated = render_excerpts(p, ref_date="2023-06-23")
    assert "34 days before the question" in dated
    assert dated.replace(" · 34 days before the question", "") == plain


# ---------- verifier: flag instead of drop

class _NoLLM:
    """Every model check says 'no'; the rewrite must never be called when nothing drops."""
    def complete(self, role, messages, **kw):
        tag = kw.get("tag")
        if tag in ("verify", "verify_repair"):
            n = messages[-1]["content"].count("Claim ")
            from ledger.types import Usage

            class R:
                data = {"verdicts": [{"i": i, "supported": "no"} for i in range(max(n, 4))]}
                usage = Usage()
            return R()
        raise AssertionError(f"unexpected call: {tag}")


def _claims():
    return [Claim(text="The user adopted a dog named Rex.", cites=["s1:0"])]


TURNS = {"s1:0": ("2023-05-20", "user", "We got a puppy last week, his name is Max.")}


def test_verifier_default_still_drops():
    vr = verify(_NoLLM(), "What is my dog's name?", "Rex.", _claims(), False, TURNS,
                lexical=False)
    assert vr.dropped == 1 and vr.abstain          # default: no claim left, so abstain


def test_verifier_flags_instead_of_dropping():
    vr = verify(_NoLLM(), "What is my dog's name?", "Rex.", _claims(), False, TURNS,
                lexical=False, drop_failed=False)
    assert vr.dropped == 0 and vr.unverified == 1
    assert vr.text == "Rex." and not vr.abstain
    assert vr.claims[0].verdict == "unverified"
