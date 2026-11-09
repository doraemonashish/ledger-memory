"""Every name an answer states must come from a cited claim, or be reported as uncited."""

from ledger.types import Claim
from ledger.verify import uncited_names


def test_names_outside_claims_are_reported():
    claims = [Claim("The user lives in Bengaluru.", ["s2:t0"], "supported")]
    ans = "You live in Bengaluru. You might enjoy Cubbon Park on weekends."
    assert uncited_names(ans, claims, "Where do I live now?") == ["cubbon", "park"]


def test_names_from_claims_or_question_are_not_reported():
    claims = [Claim("The assistant recommended the Brooks Ghost 16.", ["s2:t3"], "supported")]
    ans = "I recommended the Brooks Ghost 16 for your Bengaluru runs."
    assert uncited_names(ans, claims, "Which shoes did you recommend for Bengaluru?") == []


def test_dropped_claims_do_not_count_as_support():
    claims = [Claim("The user lives in Pune.", ["s1:t0"], "dropped")]
    assert uncited_names("You live in Pune.", claims, "Where do I live?") == ["pune"]


def test_chat_mode_verifies_claims(stub_ledger, demo_sessions):
    led, store, _ = stub_ledger
    led.ingest("asha", demo_sessions)
    a = led.answer("asha", "Which running shoes did you recommend?", "2026-11-07T10:00",
                   mode="chat")
    assert all(c.verdict != "unchecked" for c in a.claims)
    assert "uncited" in a.debug


def test_list_labels_are_not_names():
    claims = [Claim("The user's hobbies are cooking and photography.", ["s1:t0"], "supported")]
    assert uncited_names("1. Cooking\n2. Photography\n\nTotal: 2 hobbies", claims, "How many hobbies?") == []
