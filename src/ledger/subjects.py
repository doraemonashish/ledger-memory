"""Whose fact is it. Extracted facts start with their subject ("The user ...",
"The user's sister ...", "Farah ..."). Supersession should only connect two versions of
the same person's fact: "Farah has a Spanish tutor named Carmen" does not replace "The
user's Spanish tutor is Ines". The linker has made exactly that mistake, so answering
checks it again."""

from __future__ import annotations

import re

RELATIONS = (
    "sister|brother|siblings?|mother|father|mom|mum|dad|parents?|wife|husband|partner|"
    "spouse|girlfriend|boyfriend|fianc[eé]e?|friends?|best friend|colleagues?|co-?workers?|"
    "boss|manager|neighbou?rs?|cousins?|sons?|daughters?|kids?|child|children|baby|"
    "roommates?|flatmates?|housemates?|uncle|aunt|niece|nephew|grandmother|grandfather|"
    "grandma|grandpa|grandparents?|in-laws?|mother-in-law|father-in-law|sister-in-law|"
    "brother-in-law|teammates?|classmates?|mentor|family"
)
_ADJ = r"(?:(?:older|younger|elder|big|little|best|new|old|close|twin)\s+)?"
_REL = re.compile(rf"^the user's {_ADJ}({RELATIONS})\b", re.I)
_NAME = re.compile(r"^([A-Z][\w'\-]+(?:\s+[A-Z][\w'\-]+)?)\b")


def fact_subject(text: str) -> str:
    """'user', 'assistant', 'rel:<relation>' or 'name:<name>' (lower case); 'other'
    when no subject can be read."""
    t = (text or "").strip()
    low = t.lower()
    if low.startswith("the assistant"):
        return "assistant"
    m = _REL.match(t)
    if m:
        return "rel:" + m.group(1).lower()
    if low.startswith("the user"):
        return "user"
    m = _NAME.match(t)
    if m and m.group(1).lower() not in ("the", "a", "an", "this", "that", "it", "they"):
        return "name:" + m.group(1).lower()
    return "other"


def _key_word(subject: str) -> str:
    return subject.split(":", 1)[1] if ":" in subject else subject


def different_people(old_text: str, new_text: str) -> bool:
    """True when a newer fact is about someone else than the older one, so it cannot
    replace it. Only clear cases: one side about the user, the other about a relative or a
    named person who is not mentioned in the user's fact ("The user's dog Biscuit ..." and
    "Biscuit ..." stay connected)."""
    a, b = fact_subject(old_text), fact_subject(new_text)
    if a == b or "other" in (a, b) or "assistant" in (a, b):
        return False
    if a == "user" and b != "user":
        return _key_word(b) not in old_text.lower()
    if b == "user" and a != "user":
        return _key_word(a) not in new_text.lower()
    return True                  # two different relatives or names
