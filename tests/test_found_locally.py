"""Regression tests for defects found by the local Ollama scenario run (2026-11-07).
Each case is the real input that failed."""

from ledger.temporal import resolve_phrase, resolve_when
from ledger.verify import LEXICAL_ACCEPT, _missing, lexical_support, name_words, specifics

TURNS = {
    "s1:t0": ("2026-03-02T17:00", "user", "I adopted a beagle puppy today! His name is Bruno."),
    "s1:t1": ("2026-03-02T17:00", "assistant", "Try a chickpea salad with feta, a paneer bhurji wrap."),
    "s2:t0": ("2026-04-15T19:30", "user", "I moved to Pune last year. Pune is lovely."),
}
NAMES = name_words(t[2] for t in TURNS.values())


def test_weekday_abbreviations_from_our_own_headers_are_not_names():
    # The reader copies "(Mon)" from the session header; the guard dropped the claim.
    assert specifics("User adopted a beagle puppy named Bruno on 2026-03-02 (Mon).", NAMES) == ["bruno"]
    assert specifics("User started guitar lessons on 2026-04-15 (Wed).", NAMES) == []


def test_sentence_initial_verbs_are_not_names_but_real_names_are():
    assert specifics("Suggested chickpea salad and paneer bhurji wrap.", NAMES) == []
    assert specifics("Recommended one-pot meals.", NAMES) == []
    assert specifics("Pune is where the user lives.", NAMES) == ["pune"]     # used as a name
    assert _missing("Bruno is a beagle.", ["s1:t1"], TURNS, NAMES) == ["bruno"]


def test_near_verbatim_claim_is_accepted_without_a_model():
    claim = "User adopted a beagle puppy named Bruno on 2026-03-02 (Mon)."
    assert lexical_support(claim, ["s1:t0"], TURNS) >= LEXICAL_ACCEPT


def test_lexical_support_needs_every_number_and_most_words():
    assert lexical_support("User adopted 2 beagle puppies named Bruno.", ["s1:t0"], TURNS) == 0.0
    assert lexical_support("User caught nine bass on the earlier trip.", ["s1:t0"], TURNS) < 0.5


def test_relative_dates_are_read_from_the_literal_phrase():
    # Said on Wednesday 2026-06-10; the model answered "offset -7" (2026-06-03).
    assert resolve_when({"kind": "offset", "days": -7, "phrase": "last Sunday"},
                        "2026-06-10T07:45") == "2026-06-07"
    assert resolve_phrase("this past Friday", "2026-06-10T00:00") == "2026-06-05"
    assert resolve_phrase("two weeks ago", "2026-06-10T00:00") == "2026-05-27"
    assert resolve_phrase("the day before yesterday", "2026-06-10T00:00") == "2026-06-08"
    assert resolve_phrase("in 3 days", "2026-06-10T00:00") == "2026-06-13"
    assert resolve_phrase("last week", "2026-06-10T00:00") is None         # vague: model decides
    assert resolve_when({"kind": "offset", "days": -3, "phrase": "recently"},
                        "2026-06-10T00:00") == "2026-06-07"                # fallback


def test_word_forms_match_but_different_words_do_not():
    from ledger.verify import _soft_in
    assert _soft_in("named", {"name"}) and _soft_in("puppies", {"puppy"})
    assert not _soft_in("dislikes", {"likes"}) and not _soft_in("bought", {"buy"})
    assert not _soft_in("caught", {"cause"}) and not _soft_in("2026", {"2025"})
