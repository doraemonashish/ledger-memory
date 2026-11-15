"""Sleep, step 1: a temporal graph of who holds which value of which attribute, built from
stored facts with no model call (EVAL.md section 15).

- Entities: the user, the assistant, relatives and named people or things
  (`ledger.subjects`), with a name merged into a relation when exactly one name is ever
  given for it ("my sister Priya"). "The user learned that X ..." is a fact about X.
- Slots: a fact's value is masked to give a cloze key ("The user's Spanish tutor is ___");
  a name is preferred as the value ("The user goes to ___ for yoga"). Facts of one entity
  share a slot when their keys are close in embedding space and their anchor words
  (capitalised words and numbers outside the value) agree, or when Ledger's linker stored
  one as replacing the other and the link is not vetoed. The anchor check keeps "The
  capital of Ruritania is ___" and "The capital of Freedonia is ___" apart.
- One value or many: only keys that hold one value at a time (an attribute, where someone
  lives or works, a world fact such as a capital) get update semantics. Other keys ("The
  user plans to visit ___") list their values; none replaces another.
- Versions: a slot's values in date order, each with the dates it was in force.
- Conflict states: a change is an `update`, a `correction` (the newer turn retracts), an
  `outside-claim` (the new value comes from pasted content or the assistant and does not
  replace the user's own), `other-person` (filed as the user's, but the source turn says it
  of a relative or friend) or `unresolved` (two of the user's own statements on one day).
- Events are kept apart: a repeated event is a new occurrence, not an update.
- Vetoes: stored update links that join two different people, or two clearly unrelated
  attributes, are ignored when answering.
- The fast path (`fast_lookup`, `newer_mention`) answers a plain lookup from a one-value
  slot only when the match is clear and nothing suggests a newer value was missed;
  `count_lookup` counts occasions across sessions.
- Belief maintenance (`_maintain`) closes a slot when what it rests on ends, and the
  dreaming audit (`audit`) marks beliefs that the raw turns do not support or later dispute.
- LS-recall (EVAL.md section 16) adds drafts built at question time (`reconstruct`,
  `absence`) and the belief witness for ranking (`belief_turns`).
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from .subjects import RELATIONS, fact_subject

GRAPH_VERSION = 10
BLANK = "___"

# A value is what follows the last of these words, or the last number or capitalised span.
_BOUNDARY = re.compile(
    r"\b(is|are|was|were|has been|have been|became|becomes|remains|in|at|to|with|from|for|"
    r"named|called|as|by|on|into|onto|of)\b", re.I)
_CORRECTION = re.compile(
    r"\b(actually|correction|i meant|scratch that|my mistake|i misspoke|to clarify|"
    r"not\s.{1,40}?\sbut)\b", re.I)
_ANCHOR = re.compile(r"\b([A-Z][\w'\-]*|\d[\d.,:/\-]*)\b")
_WORD = re.compile(r"[a-z0-9]+")
_ARTICLES = {"a", "an", "the", "my", "his", "her", "their", "our"}
_ADJ = r"(?:(?:older|younger|elder|big|little|best|new|old|close|twin)\s+)?"
_ALIAS_A = re.compile(rf"\b(?:the user's|my)\s+{_ADJ}({RELATIONS})\s*,?\s+(?:named\s+|called\s+)?"
                      r"([A-Z][\w'\-]+)")
_ALIAS_B = re.compile(rf"\b([A-Z][\w'\-]+),?\s+(?:the user's|my)\s+{_ADJ}({RELATIONS})\b")
_TAIL = r"(?:\s+([a-z][a-z\-]+(?:\s+[a-z][a-z\-]+)?))?"
_QSUBJ = (r"((?:The user|The assistant|[A-Z][\w\-]+)"
          r"(?:'s\s+[\w\-]+(?:\s+[\w\-]+){0,3}?(?:'s\s+[\w\-]+(?:\s+[\w\-]+){0,2}?)?)?)")
_COPULA_KEY = re.compile(r"^" + _QSUBJ + r"\s+(is|are|was|were)\s+" + re.escape(BLANK) + _TAIL + r"$")
_VERB_KEY = re.compile(r"^" + _QSUBJ + r"\s+([a-z]+s)\s+(in|at|to|from|with|for|on|by)\s+"
                       + re.escape(BLANK) + _TAIL + r"$")
# A name followed by the kind of thing it names: "Lotus Yoga studio", "the Osprey backpack".
# The kind stays in the key (it tells a studio from a gym), the name is the value.
_NAMED_KIND = re.compile(r"^(?:the\s+|a\s+|an\s+)?((?:[A-Z0-9][\w'&\-.]*\s+)*[A-Z0-9][\w'&\-.]*)"
                         r"\s+([a-z][a-z\-]+(?:\s+[a-z][a-z\-]+)?)$")
_LEAD_ARTICLE = re.compile(r"^(?:the|a|an)\s+(?=[A-Z0-9])")
_TURN = re.compile(r"^s(\d+):t?(\d+)$")


def _turn_pos(tids: list[str]) -> tuple:
    """Order of a fact's first source turn: (session number, turn index)."""
    best = None
    for t in tids or []:
        m = _TURN.match(t)
        pos = (int(m.group(1)), int(m.group(2))) if m else (10**9, 0)
        best = pos if best is None or pos < best else best
    return best or (10**9, 0)


def _fid_order(fid: str) -> tuple:
    m = re.match(r"^(\D*)(\d+)$", fid or "")
    return (m.group(1), int(m.group(2))) if m else (fid or "", 0)


def _base_verb(v: str) -> str:
    if v in ("has", "does", "goes"):
        return {"has": "have", "does": "do", "goes": "go"}[v]
    if v.endswith("oes"):
        return v[:-2]
    if v.endswith("ies"):
        return v[:-3] + "y"
    if v.endswith(("sses", "shes", "ches", "xes", "zes")):
        return v[:-2]
    return v[:-1]


# Similarity scales differ by model: e5 puts unrelated sentences near 0.7, OpenAI's
# text-embedding-3 models near 0.2. Starting points; scripts/sleep_calibrate.py checks them
# on the build sets. (slot: two cloze keys are one slot; veto: an update link between keys
# less similar than this is vetoed; fast: a question this close to a slot's question form
# may be answered from the graph.)
TAUS = {"e5-small-v2": {"slot": 0.92, "veto": 0.78, "fast": 0.80},   # certified on build sets
        "text-embedding-3": {"slot": 0.72, "veto": 0.35, "fast": 0.62},
        "hash-512": {"slot": 0.70, "veto": 0.10, "fast": 0.60}}


def default_taus(embedder_name: str) -> dict[str, float]:
    if embedder_name in TAUS:
        return dict(TAUS[embedder_name])
    if embedder_name.startswith("text-embedding-3"):
        return dict(TAUS["text-embedding-3"])
    return dict(TAUS["text-embedding-3"])


@dataclass
class GraphConfig:
    tau: float = 0.88            # cosine between cloze keys for one slot
    veto_tau: float = 0.45       # an update link between keys less similar than this is vetoed
    max_value_words: int = 8
    whole_slot: bool = True      # a key joins a slot by its closeness to the whole slot
    word_agree: float = 0.5      # and shares this share of its attribute words (Jaccard)

    @classmethod
    def for_embedder(cls, name: str, tau: float | None = None,
                     veto_tau: float | None = None) -> GraphConfig:
        d = default_taus(name)
        return cls(tau=d["slot"] if tau is None else tau,
                   veto_tau=d["veto"] if veto_tau is None else veto_tau)


_CAPS = re.compile(r"\b[A-Z][\w'\-]*(?:\s+(?:[A-Z][\w'\-]*|\d[\w.\-]*))*")
_NOT_A_NAME = {"I", "The", "A", "An", "This", "That", "It", "They", "He", "She"}


def _named_span(t: str) -> tuple[str, str] | None:
    """Mask the last name after the subject: "The user goes to Quiet Lotus for yoga" ->
    ("The user goes to ___ for yoga", "Quiet Lotus"). The name is what a question asks for;
    the words around it say which attribute it is."""
    spans = [m for m in _CAPS.finditer(t) if m.start() > 0 and m.group(0) not in _NOT_A_NAME
             and not t[:m.start()].rstrip().endswith((".", "!", "?"))]
    if not spans:
        return None
    m = spans[-1]
    key = (t[:m.start()] + BLANK + t[m.end():]).strip()
    if len(key.replace(BLANK, "").split()) < 3:
        return None
    return key, m.group(0)


def cloze(text: str, max_value_words: int = 8) -> tuple[str, str] | None:
    """(key with the value masked, value), or None when no value can be read. The value is
    the object at the end of the sentence, unless that has no name in it and a name appears
    after the subject: then the name is the value."""
    t = " ".join((text or "").split()).rstrip(".!? ")
    if len(t.split()) < 3:
        return None
    base = _boundary_cloze(t, max_value_words)
    # No name in the object ("for yoga"), or a name after other words ("visit Japan"): the
    # name is the value and the words around it stay in the key.
    if base is not None and (not _CAPS.search(base[1]) or base[1][:1].islower()):
        alt = _named_span(t)
        if alt is not None:
            return alt
    return base if base is not None else _fallback_cloze(t)


def _boundary_cloze(t: str, max_value_words: int) -> tuple[str, str] | None:
    matches = list(_BOUNDARY.finditer(t))
    for m in reversed(matches):
        value = t[m.end():].strip(" ,;:")
        key = t[:m.end()].strip()
        if value and len(key.split()) >= 2 and len(value.split()) <= max_value_words:
            m2 = _NAMED_KIND.match(value)
            if m2:
                return f"{key} {BLANK} {m2.group(2)}", m2.group(1)
            return f"{key} {BLANK}", _LEAD_ARTICLE.sub("", value)
        if value and len(value.split()) > max_value_words:
            break
    return None


def _fallback_cloze(t: str) -> tuple[str, str] | None:
    # A capitalised span near the end ("the Nike Pegasus 40"), else the last number.
    caps = [m for m in re.finditer(r"\b[A-Z][\w'\-]*(?:\s+(?:[A-Z][\w'\-]*|\d[\w.\-]*))*", t)
            if m.start() > 0]
    nums = list(re.finditer(r"\b\d[\d.,:/\-]*\b", t))
    tail = len(t.split()) - 3
    if caps and len(t[:caps[-1].end()].split()) >= tail:
        m = caps[-1]
    else:
        m = nums[-1] if nums else (caps[-1] if caps else None)
    if m is None:
        return None
    value = m.group(0).strip()
    key = (t[:m.start()] + BLANK + t[m.end():]).strip()
    if len(key.replace(BLANK, "").split()) < 2:
        return None
    return key, value


_KEY_STOP = {"the", "a", "an", "user", "user's", "users", "assistant", "assistant's", "is",
             "are", "was", "were", "has", "have", "been", "became", "becomes", "remains", "in",
             "at", "to", "with", "from", "for", "named", "called", "as", "by", "on", "into",
             "onto", "of", "s"}


# Words of a key's frame rather than of its attribute ("The user is interested in ___").
FRAME_WORDS = {"interested", "interest", "looking", "look", "want", "wants", "plan", "plans",
               "considering", "consider", "think", "thinks", "explained", "explain",
               "suggested", "suggest", "provided", "provide", "mentioned", "mention", "asked",
               "ask", "stated", "state", "recommended", "recommend", "gave", "give", "listed",
               "that", "this", "about", "their", "they", "them", "and", "or", "currently", "now"}


def _agree(a: set[str], b: set[str], need: float) -> bool:
    """Two keys name one attribute: their attribute words mostly agree (Jaccard), as two
    wordings of one attribute do and "an acute triangle has all angles less than ___" and
    "a right triangle has one angle exactly ___" do not."""
    if need <= 0 or not a or not b:
        return True
    return len(a & b) >= need * len(a | b)


def _key_content(key: str, entity: str) -> set[str]:
    """Words of a key that name the attribute (not its subject, not grammar)."""
    own = set(entity.split(":", 1)[-1].split())
    return {w for w in re.findall(r"[a-z0-9']+", key.lower().replace(BLANK, " "))
            if w not in _KEY_STOP and w not in own and w.rstrip("'s") not in own}


# A functional key has one value at a time, so a newer value replaces an older one: an
# attribute of someone ("The user's dentist is ___", "The user's sister's gym is ___"), a
# name ("The user has a dog named ___"), where someone lives or works, what they drive or
# which studio they attend. Everything else ("The user is interested in ___", "The user
# wants to ___") can hold many values at once: its versions are listed, never replaced.
_SUBJ = r"(?:the user(?:'s\s+[\w\- ]{1,40}?)?|the assistant(?:'s\s+[\w\- ]{1,40}?)?|[A-Z][\w\-]+(?:'s\s+[\w\- ]{1,40}?)?)"
_FUNCTIONAL = [
    re.compile(rf"^{_SUBJ}'s\s+[\w\- ]{{1,40}}?\s+(?:is|are|was|were)\s+___(?:\s+[a-z][\w\- ]*)?$", re.I),
    re.compile(r"^(?:the user|the assistant|[A-Z][\w\-]+)'s\s+[\w\- ]{1,40}?\s+(?:is|are|was|were)\s+___(?:\s+[a-z][\w\- ]*)?$", re.I),
    re.compile(r"^(?:the user|the assistant|[A-Z][\w\-]+)'s\s+[\w\- ]{1,40}?\s+(?:is|are|was)\s+"
               r"(?:named|called)\s+___$", re.I),
    re.compile(rf"^{_SUBJ}\s+(?:lives|resides|is based|is living|currently lives)\s+in\s+___$", re.I),
    re.compile(rf"^{_SUBJ}\s+(?:works|is working|currently works)\s+(?:at|for|as)\s+___(?:\s+[a-z][\w\- ]*)?$", re.I),
    re.compile(rf"^{_SUBJ}\s+(?:goes to|attends|drives|owns a|drives a|commutes by|is enrolled at|studies at)\s+___(?:\s+[a-z][\w\- ]*)?$", re.I),
]


_OTHER_OWNER = re.compile(
    rf"\b(?:my|our|his|her|their)\s+{_ADJ}(?:{RELATIONS})\b", re.I)
_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")


def owner_of(value: str, texts: list[str]) -> str:
    """Whose value the source turns state: 'other' when every sentence naming the value also
    names a relative, friend or colleague ("My neighbour Farah goes to Quiet Lotus"), 'self'
    when a sentence names it without one, 'unknown' when no sentence names it."""
    v = (value or "").lower().strip()
    if len(v) < 3:
        return "unknown"
    seen = []
    for t in texts:
        for sent in _SENT_SPLIT.split(" ".join((t or "").split())):
            if v in sent.lower():
                seen.append(bool(_OTHER_OWNER.search(sent)))
    if not seen:
        return "unknown"
    return "other" if all(seen) else "self"


# A role given to someone: "The user has been assigned a thesis advisor named ___".
_FUNCTIONAL += [
    re.compile(r"^the user has been (?:assigned|given|matched with|paired with|allocated) "
               r"(?:a|an) [\w\- ]{1,40}? (?:named|called) ___$", re.I),
]
# Where someone works from: "Irene Castell works out of the ___ office", "Professor
# Arnesen has an office in the ___ building".
_FUNCTIONAL += [
    re.compile(r"\bworks? out of (?:the |our |their |his |her |the user's )?___(?:\s+office)?$",
               re.I),
    re.compile(r"\b(?:works?|working) (?:from|at|out of) .{0,40}?(?:called|named) ___$", re.I),
    re.compile(r"\b(?:has|have) (?:an |a |his |her |their )?(?:office|desk|lab) in "
               r"(?:the )?___(?:\s+building)?$", re.I),
]
# Attributes of things and people in the world, as FactConsolidation states them: "The
# capital of Australia is ___", "John Keats died in the city of ___".
_FUNCTIONAL += [
    re.compile(r"^The\s+[\w\- ]{1,40}?\s+of\s+.{1,80}?\s+(?:is|was|are|were)(?:\s+located in)?"
               r"(?:\s+the\s+(?:city|country|continent)\s+of)?\s+___$"),
    re.compile(r"\b(?:the (?:city|country|sport|position|language|continent|religion|field|genre)"
               r" of|a citizen of)\s+___$", re.I),
]
# "The user learned that Sigmund Freud died in London": the fact is about Freud.
_REPORTED = re.compile(r"^The user (?:learned|stated|said|mentioned|noted|noticed|read|heard|"
                       r"believes|thinks|claimed|claims|pointed out|recalled|shared) that\s+"
                       r"(?!(?:their|his|her|they|he|she|i|my|your|you|it|its|we|our|the user|"
                       r"The user|Their|His|Her|They|He|She|I|My|It|We|Our)\b)")


def reported_content(text: str) -> str:
    t = _REPORTED.sub("", (text or "").strip(), count=1)
    return t[:1].upper() + t[1:] if t else t


def functional(key: str) -> bool:
    return any(p.search(key) for p in _FUNCTIONAL)


_PREPS = {"for", "in", "at", "to", "with", "on", "by", "from", "of", "during", "since", "after",
          "before", "near", "every", "each", "about"}
_TO_VERBS = {"wants", "plans", "hopes", "needs", "likes", "loves", "tries", "decides", "intends",
             "prefers", "aims", "expects", "wishes", "agrees", "offers", "learns", "starts"}


def _first_person(subj: str) -> tuple[str, str]:
    """Questions are asked in the user's voice: "the user" -> "I", "the user's X" -> "my X".
    Returns the subject and the auxiliary for it."""
    low = subj.lower()
    if low == "the user":
        return "I", "do"
    if low.startswith("the user's "):
        return "my " + subj[len("the user's "):], "does"
    return (subj[0].lower() + subj[1:] if subj[:4] == "The " else subj), "does"


def question_form(key: str) -> str:
    """A question from a cloze key, in the user's voice: "The user's tutor is ___" ->
    "What is my tutor?", "The user goes to ___ studio" -> "Which studio do I go to?"."""
    m = _COPULA_KEY.match(key)
    if m:
        subj, _ = _first_person(m.group(1))
        be = m.group(2)
        if subj == "I":
            be = "am" if be == "is" else "was" if be == "was" else be
        tail = m.group(3)
        if tail and tail.split()[0] in _PREPS:
            return f"What {be} {subj} {tail}?"
        if tail:
            return f"Which {tail} {be} {subj}?"
        return f"What {be} {subj}?"
    m = _VERB_KEY.match(key)
    if m and not (m.group(3).lower() == "to" and not m.group(4) and m.group(2) in _TO_VERBS):
        verb, prep = _base_verb(m.group(2)), m.group(3).lower()
        subj, aux = _first_person(m.group(1))
        tail = m.group(4)
        if tail and tail.split()[0] in _PREPS:
            # "The user goes to ___ for yoga" -> "Where do I go for yoga?"
            if prep in ("to", "in", "at"):
                return f"Where {aux} {subj} {verb} {tail}?"
            return f"Who or what {aux} {subj} {verb} {prep} {tail}?"
        if tail:
            return f"Which {tail} {aux} {subj} {verb} {prep}?"
        if prep in ("in", "at"):
            return f"Where {aux} {subj} {verb}?"
        return f"Who or what {aux} {subj} {verb} {prep}?"
    return _first_person_statement(key).replace(BLANK, "what").rstrip(" .") + "?"


_FP_LEAD = re.compile(r"^The user\s+([a-z]+)\b")
_FP_BE = {"is": "am", "was": "was", "has": "have", "does": "do"}


def _first_person_statement(key: str) -> str:
    """'The user is planning a trip to ___' -> 'I am planning a trip to ___';
    'The user bought ___ for their sister' -> 'I bought ___ for my sister'."""
    m = _FP_LEAD.match(key)
    if m:
        w = m.group(1)
        rep = _FP_BE.get(w) or (_base_verb(w) if w.endswith("s") and not w.endswith("ss") else w)
        key = "I " + rep + key[m.end():]
    elif key.startswith("The user's "):
        key = "My " + key[len("The user's "):]
    key = re.sub(r"\b(?:their|the user's)\b", "my", key)
    return re.sub(r"\bthe user\b", "me", key)


def anchors(key: str) -> frozenset[str]:
    """Capitalised words and numbers in a key, minus its first word."""
    body = key.split(" ", 1)[1] if " " in key else ""
    return frozenset(a.lower() for a in _ANCHOR.findall(body.replace(BLANK, " ")))


def norm_value(v: str) -> str:
    return " ".join(w for w in _WORD.findall((v or "").lower()) if w not in _ARTICLES)


def kind_family(kind: str) -> str:
    return {"user_fact": "state", "preference": "state", "assistant_info": "state",
            "plan": "plan", "event": "event"}.get(kind, "state")


def entity_aliases(texts: list[str]) -> dict[str, str]:
    """name -> relation entity, for relations that are only ever given one name."""
    names: dict[str, set[str]] = {}
    for t in texts:
        for m in _ALIAS_A.finditer(t):
            names.setdefault(m.group(1).lower(), set()).add(m.group(2).lower())
        for m in _ALIAS_B.finditer(t):
            names.setdefault(m.group(2).lower(), set()).add(m.group(1).lower())
    out = {}
    for rel, ns in names.items():
        if len(ns) == 1:
            out["name:" + next(iter(ns))] = "rel:" + rel
    # The user's pet or thing with a name ("The user's dog is named Biscuit"): what is said
    # of Biscuit is said of the user's life ("my dog Biscuit's vet clinic").
    for t in texts:
        for m in _OWNED.finditer(t):
            out.setdefault("name:" + m.group(1).lower(), "user")
    return out


_OWNED = re.compile(r"\bthe user(?:'s| has an?) (?:\w+ )?(?:dog|cat|pet|puppy|kitten|horse|bird|"
                    r"rabbit|parrot|fish|car|bike|boat|plant)(?: is)? (?:named|called) "
                    r"([A-Z][\w'-]+)", re.I)


# --------------------------------------------------------------- re-reading raw turns
# The extractor misses statements (on FactConsolidation, often the newer of two values), so
# a sleep also re-reads the user's own turns. A sentence becomes a candidate fact when it
# reads as a plain statement of one value: in the third person ("The capital of Peru is
# Lima", a numbered list), or in the first person ("I now go to Lantern Yoga"), rewritten to
# the third person so it lines up with the extractor's facts. Questions, hedges, plans and
# negations are skipped; second-person text inside a user turn is someone else's message
# the user pasted ("Your desk at Orchard Desk is ready") and is marked as pasted.
_SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])|\n+")
_LIST_ITEM = re.compile(r"^\s*(?:\d{1,4}[.)]|[-*\u2022])\s+")
_HEDGE = re.compile(r"\b(?:if|would|could|might|maybe|perhaps|thinking|considering|planning|"
                    r"plan to|want to|wants to|hope|hoping|wish|wondering|not|n't|no longer|"
                    r"never|should|can you|could you|please|let me|let's)\b", re.I)
_SECOND = re.compile(r"\b(?:you|your|yours)\b", re.I)
_PASTE_START = re.compile(r"(?:^|\n)\s*(?:-{3,}|>|From:|Subject:|To:|Dear\b|```)", re.I)
_FIRST_VERB = {"am": "is", "have": "has", "do": "does", "go": "goes", "was": "was",
               "had": "had", "did": "did", "'m": "is", "'ve": "has"}
_NOT_PRESENT = re.compile(r"(?:ed|en)$|^(?:also|just|now|still|really|recently|then|never|always|"
                          r"usually|often|currently|left|got|went|made|took|saw|met|began|bought|"
                          r"found|felt|kept|lost|paid|ran|sat|sold|spent|told|won|wrote|"
                          r"will|can|could|would|should|might|must)$")
UPDATE_CUE = re.compile(r"\b(?:switched|switch|changed|change|now|no longer|instead|new|moved|"
                        r"anymore|replaced|left (?:my|their|the) old|from now on|these days|"
                        r"back (?:at|to|with|in|on)|gave up|given up|stopped|quit)\b", re.I)


# A change of state, said as an event ("left my old studio and signed up at X"); "a new
# backpack" is still just an event.
_STATE_CHANGE = re.compile(r"\b(?:switched|changed|left (?:my|their|the) old|moved (?:to|from)|"
                           r"no longer|instead of|back (?:at|to|with)|started (?:working|going|"
                           r"attending|using|seeing)|signed up (?:at|for|with)|registered (?:\w+ )?"
                           r"(?:at|with)|joined|enrolled (?:at|in))\b", re.I)


def _third_person(sent: str) -> str:
    """'I now go to Lantern Yoga' -> 'The user now goes to Lantern Yoga';
    'My dentist is Dr Rao' -> "The user's dentist is Dr Rao"."""
    t = re.sub(r"\bI'm\b", "the user is", sent)
    t = re.sub(r"\bI've\b", "the user has", t)
    t = re.sub(r"\b[Ww]e're\b", "the user is", t)
    t = re.sub(r"\b[Ww]e've\b", "the user has", t)
    t = re.sub(r"\b[Ww]e (?=(?:go|went|are|were|have|had|use|moved|switched)\b)", "I ", t)
    t = re.sub(r"\b[Oo]ur\b", "my", t)

    def verb(m):
        adv, w = m.group(1) or "", m.group(2)
        low = w.lower()
        if low in _FIRST_VERB:
            w = _FIRST_VERB[low]
        elif not _NOT_PRESENT.search(low):
            w = (w + "es" if re.search(r"(?:s|sh|ch|x|z|o)$", low)
                 else w[:-1] + "ies" if re.search(r"[^aeiou]y$", low) else w + "s")
        return f"the user {adv}{w}"

    t = re.sub(r"\bI\s+((?:now|also|just|still|currently|really|recently)\s+)?([a-z']+)", verb, t)
    t = re.sub(r"\bI\b", "the user", t)
    t = re.sub(r"\b(?:my|mine)\b", "the user's", t, flags=re.I)
    t = re.sub(r"\b(?:me|myself)\b", "the user", t, flags=re.I)
    return t[:1].upper() + t[1:]


_ABBREV_END = re.compile(r"(?:\b[A-Z]|\b(?:Dr|Mr|Mrs|Ms|St|Jr|Sr|Prof|vs|etc|No|Mt|Ft|"
                         r"Inc|Ltd|Co|D\.C|U\.S|U\.K))$")
_CHANGED = re.compile(r"^(My [\w\s]{1,40}?) (?:has|have) changed$", re.I)
_ITS_NOW = re.compile(r"^(?:It's|It is|Now it's|Now it is|They're|She's|He's) (.+?)(?: now)?$")
_ASSIGNED = re.compile(r"^I(?:'ve| have) been (?:assigned|given|matched with|paired with|"
                       r"allocated) (?:a|an) ([\w\s]{1,40}?)[:,] (.+)$", re.I)


def _restate(sents: list[str]) -> list[str]:
    """Join what one sentence leaves open: "My mentor at work has changed. It's Irene
    Castell now." -> "My mentor at work is Irene Castell now."; "I've been given a mentor
    at work: Nadia Brandt" -> "My mentor at work is Nadia Brandt"."""
    out = []
    i = 0
    while i < len(sents):
        a = sents[i]
        m = _CHANGED.match(a)
        if m and i + 1 < len(sents) and _ITS_NOW.match(sents[i + 1]):
            out.append(f"{m.group(1)} is {_ITS_NOW.match(sents[i + 1]).group(1)} now")
            i += 2
            continue
        m = _ASSIGNED.match(a)
        out.append(f"My {m.group(1)} is {m.group(2)}" if m else a)
        i += 1
    return out


def raw_statements(turns: list[dict]) -> list[dict]:
    """Candidate facts from the user's turns. turns: tid, text, date (oldest first). Each
    result has fid "raw:<tid>:<n>", the rewritten text, its sentence position and origin."""
    out = []
    for t in turns:
        text = t["text"] or ""
        m = _PASTE_START.search(text)
        paste_at = m.start() if m else len(text)
        pos = 0
        parts = []
        for part in _SENT.split(text):
            start = text.find(part, pos)
            pos = max(pos, start + len(part)) if start >= 0 else pos
            parts.append((start, _LIST_ITEM.sub("", part).strip().rstrip(".!")))
        joined = _restate([p for _, p in parts])
        if len(joined) != len(parts):            # sentences were joined: positions shift
            starts = [st for st, _ in parts][:len(joined)]
            parts = list(zip(starts, joined))
        else:
            parts = [(st, j) for (st, _), j in zip(parts, joined)]
        # "Robert A. Heinlein", "Dr. Rao", "Washington, D.C." are not sentence ends
        merged: list[tuple[int, str]] = []
        for st, p in parts:
            if merged and _ABBREV_END.search(merged[-1][1]):
                merged[-1] = (merged[-1][0], f"{merged[-1][1]}. {p}")
            else:
                merged.append((st, p))
        parts = merged
        n = 0
        for start, sent in parts:
            words = sent.split()
            n += 1
            if not 4 <= len(words) <= 30 or "?" in sent or _HEDGE.search(sent):
                continue
            pasted = start >= paste_at or bool(_SECOND.search(sent))
            body = _third_person(sent) if not pasted else sent
            if pasted:
                body = re.sub(r"\byour\b", "the user's", body, flags=re.I)
                body = re.sub(r"\byou\b", "the user", body, flags=re.I)
                body = body[:1].upper() + body[1:]
            out.append({"fid": f"raw:{t['tid']}:{n}", "text": body + ".", "kind": "user_fact",
                        "origin": "pasted" if pasted else "user", "speaker": "user",
                        "mentioned_at": t["date"], "source_turn_ids": [t["tid"]],
                        "superseded_by": None, "pos": n, "raw": True,
                        "update_cue": bool(UPDATE_CUE.search(sent))})
    return out


def entity_of(text: str, aliases: dict[str, str]) -> str:
    s = fact_subject(text)
    return aliases.get(s, s)


def _item(r: dict, c: tuple[str, str], ent: str) -> dict:
    return {"fid": r["fid"], "entity": ent, "family": kind_family(r["kind"]), "key": c[0],
            "value": c[1], "date": (r["mentioned_at"] or "")[:10],
            "origin": r.get("origin") or r.get("speaker") or "user",
            "src": list(r["source_turn_ids"]), "text": r["text"],
            "superseded_by": r.get("superseded_by"), "pos": r.get("pos"),
            "update_cue": bool(r.get("update_cue") or UPDATE_CUE.search(r["text"] or "")),
            "raw": bool(r.get("raw"))}


def build_graph(rows: list[dict], turn_text: dict[str, str], key_vecs: Callable[[list[str]], np.ndarray],
                cfg: GraphConfig | None = None, embedder_name: str = "") -> dict:
    """rows: facts (fid, text, kind, origin or speaker, mentioned_at, source_turn_ids as a
    list, superseded_by), oldest first. turn_text: turn id -> text (for correction cues).
    key_vecs: embeds cloze keys (normalised rows)."""
    cfg = cfg or GraphConfig()
    aliases = entity_aliases([r["text"] for r in rows if not r.get("raw")])
    items = []
    unparsed = 0
    raw_items = []
    for r in rows:
        body = reported_content(r["text"])
        c = cloze(body, cfg.max_value_words)
        ent = entity_of(body, aliases)
        content = _key_content(c[0], ent) if c else set()
        if r.get("raw"):
            # A re-read sentence is kept when it states one value of something, or when it
            # says a value changed ("We're back at Foxglove"): that one may only join a
            # slot that already holds the value it names.
            if c is not None and content and (functional(c[0]) or r.get("update_cue")):
                raw_items.append((r, c, ent))
            continue
        if c is None or not content or (len(content) < 2 and not functional(c[0])):
            unparsed += 1            # "The user is ___" says nothing about which attribute
            continue
        items.append(_item(r, c, ent))
    # A re-read sentence the extractor already stored (same turn, same value) only lends
    # the fact its position in the turn; the others are new facts of their own.
    seen = {(t, norm_value(it["value"])): it for it in items for t in it["src"]}
    raw_new = 0
    for r, c, ent in raw_items:
        hit = seen.get((r["source_turn_ids"][0], norm_value(c[1])))
        kw = _words(c[0])
        if hit is not None and kw and len(kw & _words(hit["text"])) < 0.7 * len(kw):
            hit = None             # same value, different statement ("back at X with Biscuit")
        if hit is not None:
            hit["pos"] = r["pos"] if hit.get("pos") is None else hit["pos"]
            hit["update_cue"] = hit.get("update_cue") or r["update_cue"]
            if functional(c[0]) and not functional(hit["key"]):
                hit["key"] = c[0]          # the user's own wording names the attribute
            continue
        it = _item(r, c, ent)
        it["attach_only"] = not functional(c[0])
        items.append(it)
        raw_new += not it["attach_only"]
    items.sort(key=lambda it: (it["date"], _turn_pos(it["src"]),
                               it["pos"] if it.get("pos") is not None else 10**6,
                               _fid_order(it["fid"])))
    vecs = key_vecs([it["key"] for it in items]) if items else np.zeros((0, 1), np.float32)
    for it, v in zip(items, vecs):
        it["_vec"] = v
        it["_anchors"] = anchors(it["key"])
        it["_words"] = {_stem(w) for w in _key_content(it["key"], it["entity"])} - _FRAME_STEMS

    # Vetoes first: a stored update link across entities, or between unrelated keys, is not
    # an update (and does not join two facts into one slot).
    by_fid = {it["fid"]: it for it in items}
    vetoes = []
    vetoed: set[str] = set()
    for it in items:
        sup = it["superseded_by"]
        if not sup or sup not in by_fid:
            continue
        other = by_fid[sup]
        cross = (it["entity"] != other["entity"] and "other" not in (it["entity"], other["entity"]))
        unrelated = float(np.dot(it["_vec"], other["_vec"])) < cfg.veto_tau
        if cross or unrelated:
            vetoes.append({"fid": it["fid"], "superseded_by": sup,
                           "why": "different people" if cross else "unrelated attributes"})
            vetoed.add(it["fid"])

    # Slots: facts about the same entity and attribute. Two facts join when their keys are
    # close (cosine >= tau, same names and numbers in the key), or when Ledger's linker
    # already recorded one as replacing the other and the link was not vetoed: the linker
    # sees "The user's Spanish tutor is ___" and "The user switched Spanish tutors and is now
    # taking lessons with ___" as one attribute, which no threshold on keys would.
    # An "event" that changes a state ("left my old studio and signed up at X"), or that
    # the linker chained to a state, is a new value of that state.
    linked_states = {it["superseded_by"] for it in items
                     if it["family"] == "state" and it["superseded_by"]} | {
        it["fid"] for it in items if it["family"] == "state"}
    for it in items:
        if it["family"] == "event" and (_STATE_CHANGE.search(it["text"] or "") or (
                it["fid"] not in vetoed and it["superseded_by"] in linked_states)):
            it["family"] = "state"
    events = []
    state_idx = []
    for i, it in enumerate(items):
        if it["family"] == "event":
            events.append({k: it[k] for k in ("fid", "entity", "key", "value", "date", "src",
                                              "text", "origin")})
        else:
            state_idx.append(i)
    parent = {i: i for i in state_idx}
    # Sum of each slot's key vectors: a key joins a slot by its cosine to the slot's mean,
    # not to its nearest member. Joined one nearest member at a time, generic frames ("The
    # user is interested in ___", "The assistant explained ___") chain into slots of dozens
    # of unrelated facts, each key close to the last.
    csum = {i: items[i]["_vec"].astype(np.float64) for i in state_idx}

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def mean_cos(ra, rb) -> float:
        a, b = csum[ra], csum[rb]
        return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))

    def union(a, b, need: float | None = None) -> bool:
        ra, rb = find(a), find(b)
        if ra == rb:
            return True
        if need is not None and cfg.whole_slot and mean_cos(ra, rb) < need:
            return False
        keep, gone = min(ra, rb), max(ra, rb)
        parent[gone] = keep
        csum[keep] = csum[keep] + csum[gone]
        return True

    groups: dict[tuple, list[int]] = {}
    for i in state_idx:
        it = items[i]
        groups.setdefault((it["entity"], it["family"], it["_anchors"]), []).append(i)
    for idx in groups.values():
        if len(idx) < 2:
            continue
        m = np.vstack([items[i]["_vec"] for i in idx])
        sims = m @ m.T
        for a in range(1, len(idx)):
            # close keys that also name the same attribute: under an embedding model "an
            # acute triangle has all angles less than ___" and "a right triangle has one
            # angle exactly ___" are as close as two wordings of one attribute
            near = [b for b in np.argsort(-sims[a, :a]) if sims[a, b] >= cfg.tau
                    and _agree(items[idx[a]]["_words"], items[idx[b]]["_words"],
                               cfg.word_agree)][:3]
            for b in near:                          # the nearest key whose slot it fits
                if union(idx[b], idx[a], cfg.tau):
                    break
    linked: set[int] = set()
    pos = {items[i]["fid"]: i for i in state_idx}
    for i in state_idx:
        it = items[i]
        sup = it["superseded_by"]
        if sup in pos and it["fid"] not in vetoed and items[pos[sup]]["family"] == it["family"]:
            # the linker's word joins two slots only if the slots, not just the two keys,
            # are about one thing, and one value replaces another: a one-value key, or the
            # newer statement says it changed ("now", "switched"). "Interested in X" and
            # "interested in Y" are two interests, not an update.
            new = items[pos[sup]]
            one_value = (functional(it["key"]) or functional(new["key"]) or new["update_cue"])
            if (one_value or not cfg.whole_slot) and union(i, pos[sup], cfg.veto_tau):
                linked.update((i, pos[sup]))
            else:
                vetoes.append({"fid": it["fid"], "superseded_by": sup,
                               "why": "unrelated attributes"})
                vetoed.add(it["fid"])

    comps: dict[int, list[int]] = {}
    for i in state_idx:
        comps.setdefault(find(i), []).append(i)
    slots: dict[str, dict] = {}
    fact_slot: dict[str, str] = {}
    for root in sorted(comps):
        members = comps[root]                              # in date order already
        keys = [items[i]["key"] for i in members]
        fkeys = [k for k in keys if functional(k)]
        # The key a slot is shown and asked by: an attribute ("The user's Spanish tutor is
        # ___") over other one-value keys over the latest key.
        attr = [k for k in fkeys if _COPULA_KEY.match(k) and "'s " in k]
        key = (attr or fkeys or keys)[-1]
        questions = list(dict.fromkeys(question_form(k) for k in (attr + fkeys or keys)))[:6]
        sid = f"k{len(slots)}"
        lead = items[members[0]]
        versions = []
        for i in members:
            v = {k: items[i][k] for k in ("fid", "value", "date", "origin", "src", "text",
                                          "pos", "raw", "key")}
            if lead["entity"] == "user":
                v["owner"] = owner_of(v["value"], [turn_text.get(t, "") for t in v["src"]])
            versions.append(v)
        # One value at a time: a one-value key, or versions the linker chained as updates
        # where the user said so ("I switched studios", "I now go to ...").
        changed = (any(i in linked for i in members)
                   and any(items[i]["update_cue"] for i in members[1:]))
        slots[sid] = {"slot": sid, "entity": lead["entity"], "family": lead["family"],
                      "key": key, "question": question_form(key), "questions": questions,
                      "functional": lead["family"] == "state" and bool(fkeys or changed),
                      "linked": any(i in linked for i in members), "versions": versions}
        for i in members:
            fact_slot[items[i]["fid"]] = sid

    # A change named by its value: "We're back at Foxglove Veterinary" names a value that
    # a one-value slot of the same person already holds, so it is a new version of that
    # slot, even though no key or link joins it there.
    by_value: dict[tuple, str] = {}
    for sid, sl in slots.items():
        if sl["functional"]:
            for v in sl["versions"]:
                by_value.setdefault((sl["entity"], norm_value(v["value"])), sid)
    for sid in list(slots):
        sl = slots[sid]
        if sl["functional"] or len(sl["versions"]) != 1:
            continue
        v = sl["versions"][0]
        it = next((x for x in items if x["fid"] == v["fid"]), None)
        if it is None or not it["update_cue"]:
            continue
        # the value it names may not be the one its cloze masked ("... with Biscuit")
        text = norm_value(it["text"])
        named = [(len(val), val, home) for (ent, val), home in by_value.items()
                 if ent == sl["entity"] and len(val) >= 4 and val in text and home != sid]
        if not named:
            continue
        _, val, home = max(named)
        if v["date"] < slots[home]["versions"][0]["date"]:
            continue
        known = next(w for w in slots[home]["versions"] if norm_value(w["value"]) == val)
        v = {**v, "value": known["value"], "key": known.get("key")}
        slots[home]["versions"].append(v)
        slots[home]["versions"].sort(key=lambda w: (w["date"], _turn_pos(w["src"]),
                                                    w["pos"] if w.get("pos") is not None
                                                    else 10**6, _fid_order(w["fid"])))
        fact_slot[v["fid"]] = home
        del slots[sid]
    # A withdrawal ("I've given up coworking completely") names the attribute, not a value:
    # it joins the user's one-value slot whose keys share most of its attribute words.
    for sid in list(slots):
        sl = slots.get(sid)
        if sl is None or sl["functional"] or len(sl["versions"]) != 1 or sl["entity"] != "user":
            continue
        v = sl["versions"][0]
        if v["origin"] != "user" or not _WITHDRAWN.search(v["text"] or ""):
            continue
        ws = _words(v["text"]) - {"user", "completely", "anymore", "longer"}
        best, home = 0, None
        for hid, h in slots.items():
            if hid == sid or not h["functional"] or h["entity"] != "user":
                continue
            if h["versions"][0]["date"] > v["date"]:
                continue
            ov = len(ws & set().union(*(_words(x["text"]) for x in h["versions"])))
            if ov > best:
                best, home = ov, hid
        if home is None or best < 1:
            continue
        slots[home]["versions"].append(v)
        slots[home]["versions"].sort(key=lambda w: (w["date"], _turn_pos(w["src"]),
                                                    w["pos"] if w.get("pos") is not None
                                                    else 10**6, _fid_order(w["fid"])))
        fact_slot[v["fid"]] = home
        del slots[sid]
    # The same holds when a stored link put the withdrawal under another attribute ("5
    # years of work experience at ___" linked to "given up coworking"): it moves to the
    # one-value slot that shares more of its words, if that slot shares at least two.
    for sid in list(slots):
        sl = slots.get(sid)
        if sl is None or sl["entity"] != "user" or len(sl["versions"]) < 2:
            continue
        for v in list(sl["versions"][1:]):
            if (v not in sl["versions"] or v["origin"] != "user"
                    or not _GIVEN_UP.search(v["text"] or "")):
                continue
            ws = _words(v["text"]) - {"user", "completely", "anymore", "longer"}
            # what the same message said alongside it ("... and I have no desk anywhere")
            moving = [v] + [x for x in sl["versions"] if x is not v
                            and set(x["src"]) & set(v["src"])
                            and _WITHDRAWN.search(x["text"] or "")]
            rest = [x for x in sl["versions"]
                    if x not in moving and not _WITHDRAWN.search(x["text"] or "")]
            if not rest:
                continue
            own = len(ws & set().union(*(_words(x["text"]) for x in rest)))
            best, home = max(own, 1), None
            for hid, h in slots.items():
                if hid == sid or not h["functional"] or h["entity"] != "user":
                    continue
                if h["versions"][0]["date"] > v["date"]:
                    continue
                ov = len(ws & set().union(*(_words(x["text"]) for x in h["versions"])))
                if ov > best:
                    best, home = ov, hid
            if home is None:
                continue
            for x in moving:
                sl["versions"].remove(x)
                slots[home]["versions"].append(x)
                fact_slot[x["fid"]] = home
            slots[home]["versions"].sort(key=lambda w: (w["date"], _turn_pos(w["src"]),
                                                        w["pos"] if w.get("pos") is not None
                                                        else 10**6, _fid_order(w["fid"])))
    attach_only = {x["fid"] for x in items if x.get("attach_only")}
    for sid in [k for k, sl in slots.items()                # unattached: not a fact
                if len(sl["versions"]) == 1 and sl["versions"][0]["fid"] in attach_only]:
        fact_slot.pop(slots[sid]["versions"][0]["fid"], None)
        del slots[sid]
    if slots:                                            # renumber after the moves
        slots = {f"k{i}": {**sl, "slot": f"k{i}"} for i, sl in enumerate(slots.values())}
        fact_slot = {v["fid"]: sl["slot"] for sl in slots.values() for v in sl["versions"]}

    counts = {"update": 0, "correction": 0, "outside-claim": 0, "other-person": 0,
              "unresolved": 0}
    for sl in slots.values():
        _resolve(sl, turn_text, counts)
    counts["ended"] = _maintain(slots, rows)

    out_slots = slots
    entities: dict[str, int] = {}
    for it in items:
        entities[it["entity"]] = entities.get(it["entity"], 0) + 1
    return {
        "version": GRAPH_VERSION, "embedder": embedder_name, "tau": cfg.tau,
        "veto_tau": cfg.veto_tau, "aliases": aliases, "entities": entities,
        "slots": out_slots, "events": events, "fact_slot": fact_slot, "vetoes": vetoes,
        "stats": {"facts": sum(1 for r in rows if not r.get("raw")), "unparsed": unparsed,
                  "raw_added": raw_new, "slots": len(slots),
                  "functional_slots": sum(s["functional"] for s in slots.values()),
                  "multi_version_slots": sum(len({norm_value(v["value"]) for v in s["versions"]}) > 1
                                             for s in slots.values()),
                  "events": len(events), "vetoes": len(vetoes), **counts},
    }


def _resolve(slot: dict, turn_text: dict[str, str], counts: dict) -> None:
    """Order a slot's versions, mark how each change happened, and set what is current."""
    vs = slot["versions"]
    if not slot.get("functional", True):
        # Many values at once: each version is listed; none replaces another.
        for v in vs:
            v["valid_to"], v["status"] = None, "listed"
        slot["state"] = "multi" if len(vs) > 1 else "stable"
        slot["current"] = vs[-1]["fid"] if vs else None
        return
    current = None                       # index of the version in force
    state = "stable"
    for i, v in enumerate(vs):
        v["valid_to"] = None
        v["status"] = "current"
        if v["origin"] == "user" and _WITHDRAWN.search(v["text"] or ""):
            # "Biscuit is no longer registered at any clinic": nothing is in force from here
            # until a new value is given.
            v["status"] = "withdrawn"
            if current is not None:
                vs[current]["valid_to"] = v["date"]
                vs[current]["status"] = "replaced"
            current = None
            state = "withdrawn"
            counts["withdrawn"] = counts.get("withdrawn", 0) + 1
            continue
        if v.get("owner") == "other":
            # Filed as the user's, but the turn says it of a relative or friend ("My
            # neighbour Farah goes to Quiet Lotus"): an extraction slip, never in force.
            v["status"] = "other-person"
            state = "outside-claim" if state == "stable" else state
            counts["other-person"] += 1
            continue
        if current is None:
            current = i
            continue
        cur = vs[current]
        if norm_value(v["value"]) == norm_value(cur["value"]):
            v["status"] = "repeat"
            continue
        if cur["origin"] == "user" and v["origin"] != "user":
            v["status"] = "outside-claim"
            state = "outside-claim" if state == "stable" else state
            counts["outside-claim"] += 1
            continue
        cue = any(_CORRECTION.search(turn_text.get(t, "")) for t in v["src"])
        # On the same day the later statement wins when the order is known (different
        # turns, or positions within one turn); two facts of one turn with no position
        # stay unresolved.
        ordered = (v["src"] != cur["src"]
                   or (v.get("pos") is not None and cur.get("pos") is not None))
        if v["date"] == cur["date"] and not cue and not ordered:
            v["status"] = "unresolved"
            cur["status"] = "unresolved"
            state = "unresolved"
            counts["unresolved"] += 1
            current = i
            continue
        kind = "correction" if cue else "update"
        cur["valid_to"] = v["date"]
        cur["status"] = "corrected" if cue else "replaced"
        state = kind if state != "unresolved" else state
        counts[kind] += 1
        current = i
    slot["state"] = state
    slot["current"] = vs[current]["fid"] if current is not None else None
    # A repeat inherits the window of the version it repeats.
    for v in vs:
        if v["status"] == "repeat":
            same = [w for w in vs if w["status"] in ("current", "replaced", "corrected", "unresolved")
                    and norm_value(w["value"]) == norm_value(v["value"])]
            if same:
                v["valid_to"] = same[-1]["valid_to"]


def version_on(slot: dict, day: str | None) -> dict | None:
    """The version in force on `day` (None: now). Outside claims never count."""
    live = [v for v in slot["versions"]
            if v["status"] not in ("outside-claim", "other-person", "withdrawn")]
    if not live:
        return None
    if day is None:
        if slot.get("current") is None:
            return None                       # withdrawn: nothing in force now
        cur = [v for v in live if v["fid"] == slot.get("current")]
        return cur[0] if cur else live[-1]
    held = [v for v in live if v["date"] <= day and (v["valid_to"] is None or v["valid_to"] > day)]
    return held[-1] if held else None


def dumps(graph: dict) -> bytes:
    import zlib
    return zlib.compress(json.dumps(graph, ensure_ascii=False, sort_keys=True).encode())


def loads(blob: bytes) -> dict:
    import zlib
    return json.loads(zlib.decompress(blob).decode())


# ----------------------------------------------------------------------- read time
_UNSUPPORTED = re.compile(
    r"\b(how many|how much|how long|how often|when|what date|which day|why|how did|how do|"
    r"how should|should i|recommend|suggest|ideas?|tips|ever|did i|have i|was i|were you)\b", re.I)
# With a named day, "did I go to ... on 3 May" asks for the value on that day.
_UNSUPPORTED_ASOF = re.compile(
    r"\b(how many|how much|how long|how often|why|how did|how do|how should|should i|"
    r"recommend|suggest|ideas?|tips|ever)\b", re.I)
_SPAN_Q = re.compile(r"(?<!^)\b[A-Z][\w'\-]+(?:\s+[A-Z][\w'\-]+)*")
_REL_Q = re.compile(rf"\bmy\s+{_ADJ}({RELATIONS})\b", re.I)
_NAME_Q = re.compile(r"(?<!^)(?<![.?!]\s)\b([A-Z][a-z][\w'\-]+)\b")


def question_entity(question: str, aliases: dict[str, str], entities: dict) -> str:
    """Whose attribute the question asks about: a relation, a known name, the assistant, or
    the user."""
    m = _REL_Q.search(question)
    if m:
        return "rel:" + m.group(1).lower()
    for m in _SPAN_Q.finditer(question):
        words = m.group(0).split()
        for k in range(len(words), 0, -1):            # "Thomas Kyd", then "Thomas"
            key = "name:" + " ".join(words[:k]).lower()
            if key in aliases:
                return aliases[key]
            if key in entities:
                return key
    first = re.search(r"\b(?:i|my|me|mine|myself|i'm|i've|i'd)\b", question, re.I)
    if re.search(r"\b(you|your)\b", question, re.I) and not first:
        return "assistant"
    # no one's in particular: a fact about the world ("the author of Our Mutual Friend")
    return "user" if first else "world"


def _world_match(key: str, question_low: str) -> bool:
    names = [m.group(0).lower() for m in _CAPS.finditer(key.replace(BLANK, " "))
             if m.group(0) not in _NOT_A_NAME]
    return bool(names) and all(n in question_low for n in names)


def newer_mention(key: str, value: str, since: str, rounds: list[tuple[str, str]],
                  share: float = 0.75) -> bool:
    """True when a conversation round dated after `since` has a sentence about the same
    attribute (most of the key's attribute words) that does not name the value: the memory
    may have missed a later statement, so the graph should not answer alone. Sentences
    about someone else ("my neighbour's Spanish tutor") or addressed to the user ("your
    tutor", the assistant or a pasted message) do not count. rounds: (date, text)."""
    words = {w for w in re.findall(r"[a-z0-9']+", key.lower().replace(BLANK, " "))
             if w not in _KEY_STOP and len(w) > 2 and w not in ("user's", "assistant's")}
    if not words:
        return False
    v = norm_value(value)
    for day, text in rounds:
        if not day or day[:10] <= since[:10]:
            continue
        for sent in _SENT.split(text or ""):
            low = sent.lower()
            if sum(1 for w in words if w in low) / len(words) < share:
                continue
            if _OTHER_OWNER.search(sent) or _SECOND.search(sent):
                continue
            if v and v not in norm_value(sent):
                return True
    return False


_WITHDRAWN = re.compile(r"\b(?:no longer|not anymore|isn't|is not|doesn't|does not|stopped|"
                        r"cancel(?:l)?ed|withdrawn|(?:gave|given|give) (?:it |that |\w+ \w+ )?up|"
                        r"no \w+(?: \w+)? (?:anywhere|anymore|any more))\b", re.I)
# Only an explicit ending moves a fact out of the slot a link put it in.
_GIVEN_UP = re.compile(r"\b(?:no longer|stopped|quit|cancel(?:l)?ed|"
                       r"(?:gave|given|give) (?:it |that |\w+ )?up)\b", re.I)
_Q_STOP = _KEY_STOP | {"which", "what", "who", "whom", "where", "when", "how", "do", "does",
                       "did", "go", "goes", "going", "now", "currently", "today", "my", "i", "me",
                       "am", "be", "that", "this", "there", "these", "those", "it", "its",
                       "name", "called", "one", "still", "use", "using", "kind", "type"}


# Words that name the same relation ("birthplace" and "born in", "partner" and "spouse"),
# so a question and a fact can meet on it.
_SAME = {"birthplace": "born", "birth": "born", "death": "died", "die": "died",
         "dead": "died", "deceased": "died", "pass": "died", "passed": "died",
         "citizenship": "citizen", "nationality": "citizen", "national": "citizen",
         "originated": "origin", "originate": "origin", "originates": "origin",
         "originally": "origin", "partner": "spouse", "wife": "spouse", "husband": "spouse",
         "married": "spouse", "job": "work", "works": "work", "working": "work",
         "occupation": "work", "profession": "work", "located": "location",
         "situated": "location", "founded": "founder", "founding": "founder",
         "educated": "education", "studied": "education", "study": "education"}


def _stem(w: str) -> str:
    w = _SAME.get(w, w)
    return w[:-1] if len(w) > 4 and w.endswith("s") and not w.endswith("ss") else w


_FRAME_STEMS = {_stem(w) for w in FRAME_WORDS}


def _words(text: str) -> set[str]:
    return {_stem(w) for w in re.findall(r"[a-z0-9]+", (text or "").lower())
            if len(w) > 2 and w not in _Q_STOP}


def _statement(key: str, value: str | None = None) -> str:
    return key.replace(BLANK, value if value is not None else "what").rstrip(" .")


def _about(graph: dict, value: str, seen: set[str]) -> list[dict]:
    """One-value slots about a value found on the way ("Thomas Kyd", "Professor Arnesen"):
    its entity, or its name in the key."""
    v = (value or "").strip()
    if len(v) < 3:
        return []
    ent = "name:" + v.lower()
    ent = graph.get("aliases", {}).get(ent, ent)
    pat = re.compile(r"(?<![\w-])" + re.escape(v) + r"(?![\w-])", re.I)
    return [s for s in graph["slots"].values()
            if s["slot"] not in seen and s["family"] == "state" and s.get("functional", True)
            and (s["entity"] == ent or pat.search(s["key"]))]


_ASK_HEAD = re.compile(r"\b(?:which|what)\s+([a-z' -]+)", re.I)
_ASK_END = {"is", "was", "are", "were", "does", "did", "do", "has", "had", "have", "will",
            "would", "can", "could", "should", "i", "i'm", "my", "am", "the", "a", "an", "for",
            "at", "in", "on", "of", "to", "from", "with", "used", "when", "now", "me"}


def _asked(question: str) -> set[str]:
    """The thing a which/what question asks for ("pool" in "At which pool does my daughter's
    swimming coach coach?"); empty for "What is ...?"."""
    m = _ASK_HEAD.search(question)
    if not m:
        return set()
    out = []
    for w in m.group(1).lower().split():
        if w in _ASK_END or len(out) == 3:
            break
        out.append(w)
    return _words(" ".join(out))


def _select_slot(graph: dict, question: str, qvec: np.ndarray,
                 slot_vecs: Callable[[list[str]], np.ndarray]):
    """The one-value slot a question asks about, as the fast path picks it: (slot, its
    similarity, its lead over the next slot, the question's entity, the question's attribute
    words, whether the question is about the user or a relative); None without candidates."""
    ent = question_entity(question, graph.get("aliases", {}), graph.get("entities", {}))
    low = question.lower()
    qwords = _words(question)
    cands = [s for s in graph["slots"].values()
             if s["family"] == "state" and s.get("functional", True) and (
                 s["entity"] == ent
                 # facts about the world ("The capital of Australia is ___"): every name and
                 # number in the slot's key appears in the question
                 or (s["entity"] not in ("user", "assistant") and not s["entity"].startswith("rel:")
                     and _world_match(s["key"], low)))]
    personal = ent == "user" or ent.startswith("rel:")
    if personal and qwords:
        # the question's attribute words ("yoga", "studio") must meet the slot's facts
        cands = [s for s in cands
                 if qwords & set().union(_words(s["key"]),
                                         *(_words(v["text"]) for v in s["versions"]))]
    if not cands:
        return None
    forms = [(i, q) for i, s in enumerate(cands) for q in (s.get("questions") or [s["question"]])]
    fsims = slot_vecs([q for _, q in forms]) @ qvec
    sims = np.full(len(cands), -9.0)
    for (i, _), x in zip(forms, fsims):
        sims[i] = max(sims[i], float(x))                # a slot's best question form
    raw = sims.copy()
    if qwords:                    # ranking only: a little for the question's attribute words
        for i, s in enumerate(cands):
            sims[i] += 0.1 * len(qwords & _words(s["key"])) / len(qwords)
    order = np.argsort(-sims)
    top = cands[int(order[0])]
    top_sim = float(raw[order[0]])
    gap = float(sims[order[0]] - sims[order[1]]) if len(order) > 1 else 1.0
    return top, top_sim, gap, ent, qwords, personal


def fast_lookup(graph: dict, question: str, qvec: np.ndarray, slot_vecs: Callable[[list[str]], np.ndarray],
                asof_day: str | None, tau: float, margin: float,
                hop_gain: float = 0.02, max_hops: int = 3) -> dict | None:
    """A deterministic answer when the question plainly asks for one attribute's value now
    (or on a named day) and one slot clearly matches; None otherwise.

    A slot is scored by its best question form's similarity to the question plus a little
    for the question's attribute words found in its keys (a user's slot must share one).
    The value found is then followed while that explains the question better: "the
    birthplace of the author of X" goes from X's author, Thomas Kyd, to the slot "Thomas
    Kyd was born in the city of ___", each hop taken only if the joined statements are at
    least hop_gain more similar to the question than the shorter chain. A chain that breaks
    (no value on that day) gives no answer."""
    if (_UNSUPPORTED_ASOF if asof_day else _UNSUPPORTED).search(question):
        return None
    sel = _select_slot(graph, question, qvec, slot_vecs)
    if sel is None:
        return None
    top, top_sim, gap, ent, qwords, personal = sel
    second = top_sim - gap
    if top_sim < tau or gap < margin or top["state"] == "unresolved":
        return None
    v = version_on(top, asof_day)
    # The value must appear in a sentence the user said of themself (precision first: the
    # reader handles everything the fast path declines).
    if v is None or not v["value"] or v.get("owner", "self") != "self":
        return None
    if _WITHDRAWN.search(v["text"] or ""):
        return None                       # "Biscuit is no longer registered at any clinic"
    path = [(top, v)]
    seen = {top["slot"]}
    filled = _statement(top["key"], v["value"])
    cur = float(slot_vecs([_statement(top["key"])])[0] @ qvec)
    # Words of the question the chain does not account for yet ("building", "office" in
    # "In which building is my thesis advisor's office?" once the advisor is found).
    left = qwords - _words(top["key"]) - _words(v["value"]) - _words(ent.split(":", 1)[-1])
    for _ in range(max_hops - 1):
        if not left:
            break
        nexts = _about(graph, v["value"], seen)
        if not nexts:
            break
        cover = [len(left & _words(s["key"])) for s in nexts]
        texts = [f"{filled}. {_statement(s['key'])}" for s in nexts]
        hs = slot_vecs(texts) @ qvec
        j = max(range(len(nexts)), key=lambda k: (cover[k], float(hs[k])))
        # A hop must explain a word the chain left open, or read clearly closer to the
        # question when joined.
        if cover[j] == 0 and float(hs[j]) < cur + hop_gain:
            break
        nxt = nexts[j]
        nv = version_on(nxt, asof_day)
        if nv is None or not nv["value"] or nxt["state"] == "unresolved":
            return None                                  # the chain breaks: no answer
        path.append((nxt, nv))
        seen.add(nxt["slot"])
        filled = f"{filled}. {_statement(nxt['key'], nv['value'])}"
        cur = float(hs[j])
        left -= _words(nxt["key"]) | _words(nv["value"])
        v = nv
    if left and (not personal or len(path) > 1
                 or any(left & _words(s["key"]) for s in _about(graph, v["value"], seen))):
        # The question may ask for an attribute of this value that no hop explained
        # ("the birthplace of the author of X"): no answer rather than the wrong one. A
        # question about the user's own life may word the attribute its own way ("my dog
        # Biscuit's vet clinic"), unless the value has attributes of its own.
        return None
    asked = _asked(question)
    named = set().union(*(_words(s["key"]) | _words(w["value"]) | _words(w["text"])
                          for s, w in path))
    if asked and not any(a.startswith(n) or n.startswith(a) for a in asked for n in named):
        return None          # "At which pool ...?" answered by a slot that names a coach
                             # ("vet" is named by "vets" or "Veterinary")
    last = path[-1][0]
    vkey = v.get("key") or last["key"]           # the answer's own wording
    tail = vkey.split(BLANK, 1)[1].strip(" .") if BLANK in vkey else ""
    if tail and tail.split()[0].lower() in _PREPS:      # "Lantern Yoga", not "... for yoga"
        tail = ""
    hit = {"slot": last["slot"], "value": v["value"], "fid": v["fid"],
           "src": [t for _, w in path for t in w["src"]],
           "surface": f"{v['value']} {tail}".strip(), "statement": v["text"],
           "date": v["date"], "sim": round(top_sim, 4), "margin": round(top_sim - second, 4),
           "entity": ent, "asof": asof_day,
           "path": [{"slot": s["slot"], "key": s["key"], "value": w["value"], "fid": w["fid"],
                     "date": w["date"]} for s, w in path]}
    if len(path) > 1 and not _names_attribute(path[0][0]["key"], path[0][1]["text"]):
        hit["weak_first"] = path[0][1]["src"]        # see graph_answer's chain_support
    return hit


def _names_attribute(key: str, text: str) -> bool:
    """Whether a statement names its slot's attribute ("thesis advisor"), or the slot has no
    words of its own to name. "The user has a professor in their department named Hugo
    Marchetti" does not state who the thesis advisor is."""
    own = {_stem(w) for w in _attribute_words(key)[1]}
    said = _words(text)
    return not own or any(c == w or (min(len(c), len(w)) >= 5 and (c.startswith(w)
                                                                       or w.startswith(c)))
                          for w in own for c in said)


# ---- recall-time reconstruction (drafts the reader checks) --------------------------------
# The sleep joins slots cautiously, so one attribute worded two ways can stay two slots ("The
# user's book club has picked the book ___", "The user is currently reading the book ___ as
# part of their book club"), and an update the extractor missed is only a raw sentence the
# audit flagged. At question time the question names the attribute, so the matching slots
# and those sentences are put on one dated line, for this question only: nothing is written
# back. The value in force on the asked day is a draft, never an answer on its own.
_CHANGE_CUE = re.compile(r"\b(?:moved|switched|changed|new|now|again|instead|transferred|"
                         r"signed up|picked|chose|went with)\b", re.I)
_TITLE = re.compile(r"\b[A-Z][\w'-]*(?:\s+(?:(?:of|in|on|at|the|and|for|de)\s+)?[A-Z][\w'-]*)*")
_WEEKDAYS = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}
_DATE_WORDS = {"january", "february", "march", "april", "may", "june", "july", "august",
               "september", "october", "november", "december", "today", "yesterday", "now",
               "currently", "current", "ago", "last", "week", "month", "year", "day"}


def raw_points(slot: dict, turns: list[dict], after: str, known: set[str]) -> list[dict]:
    """User sentences dated after `after` that change the slot's attribute to a name it does
    not hold: one of the attribute's own words and a change ("I moved my yoga membership
    over to Tidewater Yoga"), or two of its own words ("Biscuit has a new vet clinic, Maple
    Court Vets"), and a name. turns: the user's turns, {tid, text, date}."""
    _, own, in_key = _attribute_words(slot["key"])
    pts = []
    for t in sorted(turns, key=lambda t: (t["date"] or "")):
        day = (t["date"] or "")[:10]
        if not day or day <= after:
            continue
        for sent in _SENT.split(t["text"] or ""):
            if not _plain_statement(sent):
                continue
            low = sent.lower()
            hits = sum(1 for w in own if re.search(rf"\b{re.escape(w)}", low))
            if not hits or (hits < 2 and not _CHANGE_CUE.search(sent)):
                continue
            names = [n for n in _other_names(sent, own, in_key)
                     if norm_value(n) not in known and n.lower() not in _DATE_WORDS | _WEEKDAYS]
            if names:
                whole = [m for m in _TITLE.findall(sent) if names[-1] in m]
                pts.append({"date": day, "value": max(whole, key=len) if whole else names[-1],
                            "src": [t["tid"]], "text": sent, "raw": True})
                break
    return pts


def reconstruct(graph: dict, question: str, qvec: np.ndarray,
                slot_vecs: Callable[[list[str]], np.ndarray], asof_day: str | None,
                turns: list[dict], tau: float, near: float = 0.05,
                share: float = 0.5) -> dict | None:
    """A draft from every user slot the question's attribute names, put on one dated line
    with the raw sentences that change it (raw_points): the value in force on the asked day
    (now: the latest), or None. A slot takes part if its key holds at least `share` of the
    question's attribute words and its best question form is within `near` of the best
    slot and at least `tau` similar to the question."""
    if (_UNSUPPORTED_ASOF if asof_day else _UNSUPPORTED).search(question):
        return None
    ent = question_entity(question, graph.get("aliases", {}), graph.get("entities", {}))
    if ent != "user":
        return None
    qwords = {w for w in _words(question) if w not in _DATE_WORDS and not w.isdigit()}
    if not qwords:
        return None
    need = max(1, int(np.ceil(share * len(qwords))))
    cands = [s for s in graph["slots"].values()
             if s["entity"] == ent and s["family"] == "state"
             and len(qwords & _words(s["key"])) >= need]
    if not cands:
        return None
    forms = [(i, q) for i, s in enumerate(cands) for q in (s.get("questions") or [s["question"]])]
    fsims = slot_vecs([q for _, q in forms]) @ qvec
    sims = np.full(len(cands), -9.0)
    for (i, _), x in zip(forms, fsims):
        sims[i] = max(sims[i], float(x))
    best = float(sims.max())
    if best < tau:
        return None
    keep = [s for s, x in zip(cands, sims) if x >= max(tau, best - near)]
    text_of = {t["tid"]: t["text"] or "" for t in turns}
    filler = qwords | {"new", "old", "a", "an", "the", "their", "my", "our", "his", "her"}
    points, known = [], set()
    for sl in keep:
        for v in sl["versions"]:
            if v["status"] in ("outside-claim", "other-person", "repeat"):
                continue
            if v["status"] == "withdrawn":
                points.append({"date": v["date"][:10], "value": None, "src": v["src"],
                               "text": v["text"], "slot": sl["slot"]})
                continue
            value = (v["value"] or "").strip(" '\"")
            # not a value: the attribute's own words ("a new book", "their book club")
            if not value or set(re.findall(r"[a-z0-9']+", value.lower())) <= filler:
                continue
            owner = v.get("owner", "self")
            if owner != "self":       # "The Fennel Year'": the stray quote hid it in the turn
                owner = owner_of(value, [text_of.get(t, "") for t in v["src"]])
            if owner != "self":
                continue
            points.append({"date": v["date"][:10], "value": value, "src": v["src"],
                           "text": v["text"], "slot": sl["slot"], "fid": v["fid"]})
            known.add(norm_value(value))
    if not points:
        return None
    last = max(p["date"] for p in points)
    seen = set()
    for sl in keep:
        for p in raw_points(sl, turns, last, known):
            if (p["date"], norm_value(p["value"])) not in seen:   # one sentence, two slots
                seen.add((p["date"], norm_value(p["value"])))
                points.append(dict(p, slot=sl["slot"]))
    points.sort(key=lambda p: p["date"])
    held = [p for p in points if not asof_day or p["date"] <= asof_day]
    if not held or held[-1]["value"] is None:
        return None
    pick = held[-1]
    value = pick["value"]
    asked = _asked(question)
    named = _words(value) | _words(pick["text"]) | set().union(
        *(_words(graph["slots"][p["slot"]]["key"]) for p in held if p["slot"] in graph["slots"]))
    if asked and not any(a.startswith(n) or n.startswith(a) for a in asked for n in named):
        return None            # "In which building ...?" with a timeline of advisors
    others = [p for p in points if p is not pick]
    return {"slot": pick["slot"], "value": value, "fid": pick.get("fid"), "src": pick["src"],
            "surface": value, "statement": pick["text"], "date": pick["date"],
            "sim": round(best, 4), "margin": 0.0, "entity": ent, "asof": asof_day, "path": [],
            "kind": "reconstructed",
            "timeline": [{"date": p["date"], "value": p["value"], "src": p["src"],
                          "raw": bool(p.get("raw"))} for p in points],
            "doubts": [{"why": "another point on the timeline",
                        "date": p["date"], "text": p["text"]} for p in others]}


def absence(graph: dict, question: str, qvec: np.ndarray,
            slot_vecs: Callable[[list[str]], np.ndarray], tau: float,
            margin: float) -> dict | None:
    """A draft that something no longer holds: the question about now picks, as the fast
    path would, a one-value slot that maintenance closed ("rests on" the flat the user moved
    out of, or ended in its own words). None otherwise."""
    if _UNSUPPORTED.search(question):
        return None
    sel = _select_slot(graph, question, qvec, slot_vecs)
    if sel is None:
        return None
    top, top_sim, gap, ent, _, _ = sel
    if top_sim < tau or gap < margin or top.get("current") is not None \
            or top["state"] != "withdrawn" or ent != "user":
        return None
    end = next((v for v in reversed(top["versions"]) if v["status"] == "withdrawn"), None)
    before = [v for v in top["versions"]
              if v["status"] not in ("withdrawn", "outside-claim", "other-person") and v["value"]]
    if end is None or not before:
        return None
    return {"slot": top["slot"], "value": "", "fid": end["fid"],
            "src": list(end["src"]) + list(before[-1]["src"]),
            "surface": "none now", "statement": end["text"], "date": end["date"][:10],
            "sim": round(top_sim, 4), "margin": round(gap, 4), "entity": ent, "asof": None,
            "path": [], "kind": "absence", "ended": before[-1]["value"],
            "ended_by": end.get("ended_by"), "doubts": []}


# ---- the belief witness for ranking ---------------------------------------------------------
_FORMS: dict = {}                 # graph id -> (slot list, form vectors, form -> slot index)


def belief_turns(graph: dict, question: str, qvec: np.ndarray,
                 slot_vecs: Callable[[list[str]], np.ndarray], asof_day: str | None,
                 tau: float, near: float = 0.05) -> tuple[float, list[str]]:
    """How strongly the question matches a belief, and the turns those beliefs cite: the
    best similarity of a slot's question form among slots that share one of the question's
    words, and the cited turns of every slot within `near` of the best (at least `tau`),
    the version in force on the asked day (now: the current one) first, then the rest
    newest first. Ranking only: the turns order rounds, they answer nothing."""
    qwords = _words(question)
    cands = [s for s in graph.get("slots", {}).values()
             if qwords & _words(s["key"]) and s["family"] == "state"]
    if not cands:
        return 0.0, []
    forms = [(i, q) for i, s in enumerate(cands) for q in (s.get("questions") or [s["question"]])]
    fsims = slot_vecs([q for _, q in forms]) @ qvec
    sims = np.full(len(cands), -9.0)
    for (i, _), x in zip(forms, fsims):
        sims[i] = max(sims[i], float(x))
    best = float(sims.max())
    if best < tau:
        return best, []
    turns: list[str] = []
    for i in np.argsort(-sims):
        if sims[i] < max(tau, best - near):
            break
        sl = cands[int(i)]
        live = [v for v in sl["versions"] if v["status"] not in ("outside-claim", "other-person")]
        first = version_on(sl, asof_day)
        for v in ([first] if first else []) + sorted(live, key=lambda v: v["date"], reverse=True):
            turns += [t for t in v["src"] if t not in turns]
    return best, turns


# ---- counting occasions -------------------------------------------------------------------
# "How many wheel-throwing classes at the Mudlark pottery studio have I told you I went to?"
# Each occasion is told in its own session, and the extractor often links each to the next
# as if it replaced it, so a reader shown the latest version counts one. The graph counts
# the sessions in which the user said it happened.
_COUNT_Q = re.compile(r"^\s*how many\s+(?P<what>.+?)\s+(?:have|did|had)\s+i\b", re.I)
_NOT_OCCASIONS = re.compile(r"\b(?:different|distinct|kinds?|types?|days?|weeks?|months?|years?|"
                            r"hours?|minutes?|people|friends|kids|children|pets|books|items)\b",
                            re.I)
_NOT_HAPPENED = re.compile(r"\b(?:will|going to|plan(?:s|ning)? to|next|tomorrow|want(?:s)? to|"
                           r"hope|might|would|could|if|not|n't|never|cancel(?:l)?ed|skipped|"
                           r"missed|postponed)\b", re.I)
_HAPPENED = re.compile(r"\b(?:went|had|attended|did|covered|volunteered|took|finished|"
                       r"completed|back from|was at|been to|today|this (?:morning|evening|"
                       r"afternoon|week)|tonight|again|another|yesterday)\b", re.I)
_TIME_LIMIT = re.compile(r"\b(?:before|after|since|until|by|during|between|last|this|past|"
                         r"january|february|march|april|may|june|july|august|september|"
                         r"october|november|december|week|month|year|\d)", re.I)
_COUNT_STOP = {"told", "tell", "times", "time", "you", "went", "did", "done", "attend",
               "attended", "go", "goes"}


_PAST = {"won": "win", "went": "go", "took": "take", "did": "do", "had": "have", "ran": "run",
         "came": "come", "got": "get", "met": "meet", "saw": "see", "ate": "eat", "flew": "fly",
         "drove": "drive", "gave": "give", "made": "make", "taught": "teach", "swam": "swim",
         "rode": "ride", "sang": "sing", "wrote": "write", "read": "read", "led": "lead",
         "caught": "catch", "bought": "buy", "brought": "bring", "spent": "spend"}


def _kin(a: str, b: str) -> bool:
    """Two forms of one word ("volunteer", "volunteered"): equal, or one starts the other
    and the shared part is at least five letters."""
    return a == b or (min(len(a), len(b)) >= 5 and (a.startswith(b) or b.startswith(a)))


def count_lookup(graph: dict, question: str, turns: list[dict]) -> dict | None:
    """The number of sessions in which the user said a counted occasion happened, or None.
    An occasion is a statement that names every name in the question ("Mudlark") and most of
    its other words, said by the user of themself, as done (not planned, missed or someone
    else's). Stated facts and the user's own turns are both read, so an occasion the
    extractor missed still counts; occasions are one per session. Declines on "how many
    different/kinds of" (values, not occasions) and when nothing matches."""
    m = _COUNT_Q.search(question or "")
    if not m or _NOT_OCCASIONS.search(m.group("what")):
        return None
    if _TIME_LIMIT.search(question[m.end():]) or _TIME_LIMIT.search(m.group("what")):
        return None                    # "... by July", "... last month": counts in a window
    what = m.group("what")
    names = {w.lower() for w in _ANCHOR.findall(what) if not w[:1].isdigit()}
    words = _words(what) - {_stem(w) for w in _COUNT_STOP} - {_stem(n) for n in names}
    if not names or len(words) < 2:
        return None                    # "how many classes": too vague to count by words

    def matches(text: str) -> bool:
        low = (text or "").lower()
        if not all(n in low for n in names):
            return False
        have = {_PAST.get(h, h) for h in _words(text)}
        hit = sum(1 for w in words if any(_kin(w, h) for h in have))
        return hit >= 0.5 * len(words)      # the names already pin it down

    found: dict[str, dict] = {}      # session -> evidence
    pool = list(graph.get("events", []))
    for s in graph.get("slots", {}).values():
        if s.get("entity") == "user":
            pool += s["versions"]
    for v in pool:
        if v.get("entity", "user") != "user" or v.get("origin", "user") != "user":
            continue
        if v.get("owner") == "other" or not matches(v.get("text", "")):
            continue
        if _NOT_HAPPENED.search(v.get("text", "")):
            continue
        for t in v["src"]:
            found.setdefault(t.split(":")[0], {"src": t, "date": v["date"], "text": v["text"]})
    for t in turns:                  # the user's own words, sentence by sentence
        for sent in _SENT.split(t["text"] or ""):
            if (matches(sent) and _HAPPENED.search(sent) and not _NOT_HAPPENED.search(sent)
                    and not sent.rstrip().endswith("?") and not _OTHER_OWNER.search(sent)
                    and not _SECOND.search(sent)):
                found.setdefault(t["tid"].split(":")[0], {"src": t["tid"],
                                                          "date": (t["date"] or "")[:10],
                                                          "text": sent.strip()})
    if not found:
        return None
    ev = sorted(found.values(), key=lambda e: e["date"])
    return {"count": len(ev), "occasions": ev, "src": [e["src"] for e in ev],
            "first": ev[0]["date"], "last": ev[-1]["date"]}


# ---- belief maintenance --------------------------------------------------------------------
# A fact can end without being contradicted: the user ends the arrangement it rests on.
# "I bought a house and moved out" ends "Daniel is the property manager for my flat"; "I've
# stopped consulting" ends "I'm consulting for Sandpiper". The sleep closes such slots from
# the day of the ending (truth maintenance: a belief goes when its support goes).
_ENDS = re.compile(r"\b(?:stopped|quit|gave up|given up|left|moved out|cancel(?:l)?ed|ended|"
                   r"no longer|not anymore|retired|graduated|disbanded|shut down|"
                   r"bought (?:a|my|their|our) (?:own )?(?:house|home|place)|"
                   r"sold (?:my|their|our|the) (?:house|flat|apartment|car))\b", re.I)
# The ending is the statement's own verb, said of the user or of something of theirs ("The
# user has stopped consulting", "The user's book club has stopped meeting"), not a clause
# inside it ("Since the user graduated in 2012 ...").
_END_MAIN = re.compile(r"^\s*(?:the user|i)(?:'s\s+[\w\- ]{1,30}?)?\s+(?:(?:has|had|have|is|are|"
                       r"was|just|recently|finally|officially|also|now)\s+)*(?:stopped|quit|"
                       r"gave up|given up|left|moved out|cancel(?:l)?ed|ended|no longer|retired|"
                       r"graduated|bought|sold)\b", re.I)
# A statement that also starts something is an update the slot already resolves.
_STARTS = re.compile(r"\b(?:joined|signed up|started|switched to|now goes to|took up|"
                     r"enrolled|began|now (?:at|with|attends|works|lives))\b", re.I)
_RESIDENCE_END = re.compile(r"\b(?:moved out|moved (?:to|into|away)|bought (?:a|my|their|our) "
                            r"(?:own )?(?:house|home|place)|sold (?:my|their|our|the) "
                            r"(?:house|flat|apartment)|ended (?:my|the|their) lease)\b", re.I)
# What a home brings with it: these slots rest on where the user lives.
_RESIDENCE_DEPENDENT = {"flat", "apartment", "landlord", "landlady", "property", "letting",
                        "flatmate", "roommate", "housemate", "lease", "rent", "concierge"}
# People and arrangements that exist only through an activity: "the Spanish tutor" rests on
# the Spanish lessons, "the consulting client" on the consulting.
_ROLES = {"tutor", "teacher", "coach", "instructor", "trainer", "client", "mentor", "therapist",
          "partner", "teammate", "classmate", "landlord", "landlady", "manager", "sponsor"}
_END_STOP = {"stopped", "stop", "quit", "gave", "given", "left", "moved", "cancelled",
             "canceled", "ended", "longer", "anymore", "retired", "graduated", "bought",
             "sold", "own", "altogether", "completely", "now", "going", "doing", "taking",
             "user", "their", "they", "there", "anything", "something", "out", "up",
             "off", "away", "back", "taken", "take", "full", "time"}


def _maintain(slots: dict, rows: list[dict]) -> int:
    """Close the user's slots that a later statement of theirs ends: by naming the same
    attribute ("stopped Spanish lessons" ends the Spanish tutor) or by ending what it rests
    on (moving out ends the flat's property manager). A slot restated after the ending stays
    open; an ending that names a value of the slot is an update, not an ending. Returns how
    many slots it closed."""
    ends = []
    for r in rows:
        text = r.get("text") or ""
        origin = r.get("origin") or r.get("speaker") or "user"
        if (origin != "user" or not _END_MAIN.search(text) or not _ENDS.search(text)
                or _OTHER_OWNER.search(text)):
            continue
        home = bool(_RESIDENCE_END.search(text))
        if _STARTS.search(text) and not home:
            continue
        if text.rstrip().endswith("?") or re.search(r"\b(?:if|would|might|plan|thinking)\b",
                                                    text, re.I):
            continue
        m = _END_MAIN.search(text)
        head = re.split(r"[,.;]| and | so | but ", text[m.end():], maxsplit=1)[0]
        whose = re.match(r"^\s*(?:the user|i)'s\s+([\w\- ]{1,30}?)\s+(?:has|had|have|is|are|was)\b",
                         text, re.I)
        obj = (_words(head) | (_words(whose.group(1)) if whose else set())) \
            - {_stem(w) for w in _END_STOP} - _FRAME_STEMS
        ends.append({"fid": r["fid"], "text": text, "date": (r.get("mentioned_at") or "")[:10],
                     "obj": obj,
                     "src": list(r.get("source_turn_ids") or []), "pos": r.get("pos"),
                     "words": _words(text) - {_stem(w) for w in _END_STOP} - _FRAME_STEMS,
                     "home": home})
    closed = 0
    for sl in slots.values():         # the slot's own latest entry ends it ("left the club")
        if sl["entity"] != "user" or sl.get("current") is None or len(sl["versions"]) < 2:
            continue
        v = sl["versions"][-1]
        t = v["text"] or ""
        if (v["origin"] == "user" and _END_MAIN.search(t) and _ENDS.search(t)
                and not _STARTS.search(t) and not _OTHER_OWNER.search(t)):
            for w in sl["versions"][:-1]:
                if w.get("valid_to") is None:
                    w["valid_to"] = v["date"]
            v["status"], v["ended_by"] = "withdrawn", "ends"
            sl["current"], sl["state"] = None, "withdrawn"
            closed += 1
    cand = {}
    for sid, sl in slots.items():
        if sl["entity"] != "user" or sl.get("current") is None:
            continue
        live = [v for v in sl["versions"] if v["status"] not in ("withdrawn", "other-person",
                                                                 "outside-claim")]
        if not live:
            continue
        stop = {_stem(w) for w in _END_STOP} | _FRAME_STEMS
        about = ((_words(sl["key"].replace(BLANK, " ")) - stop)       # the key's own words
                 | (_words(live[-1]["text"] or "") - _words(" ".join(v["value"] for v in live))
                    - stop))
        cand[sid] = {"live": live, "last": max(v["date"] for v in live), "about": about,
                     "values": {norm_value(v["value"]) for v in live},
                     "fids": {v["fid"] for v in sl["versions"]},
                     "home": bool(_RESIDENCE_DEPENDENT & (about | _words(sl["key"])))}
    spent: set[str] = set()      # turns whose ending already closed an earlier value
    for sl in slots.values():
        for i, v in enumerate(sl["versions"]):
            if v["status"] == "withdrawn" and any(
                    w["status"] not in ("withdrawn", "other-person") for w in sl["versions"][:i]):
                spent |= set(v["src"])
    for e in sorted(ends, key=lambda e: e["date"]):
        targets: dict[str, str] = {}
        for sid, c in cand.items():           # roles that rest on what ended
            kw = _words(slots[sid]["key"].replace(BLANK, " "))
            if (slots[sid].get("current") is not None and e["date"] > c["last"]
                    and e["fid"] not in c["fids"] and kw & _ROLES and (kw - _ROLES) & e["obj"]):
                targets[sid] = "rests on"
        scores = {}
        if not spent & set(e["src"]):         # not the re-read copy of an ending already used
            for sid, c in cand.items():
                if (slots[sid].get("current") is None or e["date"] <= c["last"]
                        or e["fid"] in c["fids"]):
                    continue
                if any(val and val in norm_value(e["text"]) for val in c["values"]):
                    continue                   # names a value: an update, not an ending
                shared = c["about"] & e["words"]
                hit = c["about"] & e["obj"]    # what the ending is about: "consulting"
                if hit and len(shared) >= 0.5 * min(len(c["about"]), len(e["words"])):
                    scores[sid] = (len(hit), len(shared) / len(c["about"]))
        best = max(scores.values(), default=None)
        targets.update({sid: "ends" for sid, sc in scores.items() if sc == best})
        if e["home"]:                          # what rests on the home the user left
            for sid, c in cand.items():
                if (c["home"] and sid not in targets and slots[sid].get("current") is not None
                        and e["date"] > c["last"] and e["fid"] not in c["fids"]):
                    targets[sid] = "rests on"
        for sid, why in targets.items():
            sl = slots[sid]
            for v in cand[sid]["live"]:
                if v["valid_to"] is None:
                    v["valid_to"] = e["date"]
                    v["status"] = "replaced" if v["status"] in ("current", "unresolved") \
                        else v["status"]
            sl["versions"].append({"fid": e["fid"], "value": "", "date": e["date"],
                                   "origin": "user", "src": e["src"], "text": e["text"],
                                   "pos": e["pos"], "raw": False, "key": sl["key"],
                                   "status": "withdrawn", "valid_to": None, "ended_by": why})
            sl["current"], sl["state"] = None, "withdrawn"
            closed += 1
        if targets:
            spent |= set(e["src"])
    return closed


# ---- dreaming: the sleep audits its own beliefs -----------------------------------------
# Verbs and fillers of a key ("The user left their old yoga studio and signed up at ___"):
# what is left ("yoga", "studio") names the attribute itself.
_CHANGE_FILLER = {"left", "leave", "joined", "join", "signed", "sign", "changed", "change",
                  "moved", "move", "started", "start", "switched", "switch", "goes", "go",
                  "went", "old", "new", "again", "up", "over", "uses", "use", "used", "got",
                  "takes", "take", "took", "attends", "attend", "registered", "member",
                  "his", "her", "its", "who", "which", "where", "what", "not", "one", "own"}
_NAME = re.compile(r"(?<![.!?:]\s)(?<!^)\b[A-Z][a-z][\w'-]*(?:\s+(?:of\s+|the\s+)?[A-Z][\w'-]+)*")


def _attribute_words(key: str) -> tuple[set[str], set[str], set[str]]:
    """A key's words (most of them must recur for a sentence to be about the same
    attribute), its own words (the attribute itself: "yoga", "studio" in "The user left
    their old yoga studio and signed up at ___") and the names it already holds."""
    key = key.replace(BLANK, " ")
    words = {w for w in re.findall(r"[a-z0-9']+", key.lower())
             if w not in _KEY_STOP and len(w) > 2 and w not in ("user's", "assistant's")}
    own = {re.sub(r"'s$", "", w) for w in words} - _CHANGE_FILLER - FRAME_WORDS
    return words, own, {n.lower() for n in _NAME.findall(key)}


def _plain_statement(sent: str) -> bool:
    """A sentence the user states about themself: not a question, a hedge, someone else's
    or one addressed to the assistant."""
    return not (sent.rstrip().endswith("?") or _OTHER_OWNER.search(sent)
                or _SECOND.search(sent) or _HEDGE.search(sent))


def _other_names(sent: str, own: set[str], in_key: set[str]) -> list[str]:
    """Names in a sentence that uses one of the attribute's own words, other than the
    key's own names and owners ("Priya's app")."""
    low = sent.lower()
    if not own or not any(re.search(rf"\b{re.escape(w)}", low) for w in own):
        return []
    return [n for n in _NAME.findall(sent.strip()) if n.lower() not in in_key
            and not n.endswith("'s")]


def audit(graph: dict, turns: list[dict], share: float = 0.75, names: bool = True) -> dict:
    """Check every current one-value belief of the user against the raw conversation, the
    way the graph would answer it ("which X now?"), with no model call:
      support: the turns the belief cites name at least half of its value's words (the
               extractor did not invent it; a missing citation is not counted against it);
      no later change: no user sentence dated after it names the same attribute with
               another value, or without this one: most of the key's words without the
               value, or (names) one of the attribute's own words and another name
               ("I moved my yoga membership over to Tidewater Yoga" against a slot whose
               value is Lantern Yoga). A question, a hedge, someone else's or a sentence
               addressed to the user does not count.
    Each slot gets audit = {verdict: audited | unsupported | contested, since?, turn?}. The
    fast path answers only from audited beliefs (a contested one still answers for a date
    before the contesting sentence). turns: the user's turns, {tid, text, date}."""
    text_of = {t["tid"]: t["text"] or "" for t in turns}
    later = sorted(((t["date"] or "")[:10], t["tid"], t["text"] or "") for t in turns)
    counts = {"audited": 0, "unsupported": 0, "contested": 0}
    for sl in graph.get("slots", {}).values():
        if sl.get("entity") != "user" or not sl.get("functional") or sl.get("current") is None:
            continue
        cur = next((v for v in sl["versions"] if v["fid"] == sl["current"]), None)
        if cur is None or not cur.get("value"):
            continue
        val = norm_value(cur["value"])
        cited = " ".join(text_of.get(t, "") for t in cur["src"]).lower()
        vw = [w for w in re.findall(r"[a-z0-9']+", val) if len(w) > 2 and w not in _KEY_STOP]
        cw = re.findall(r"[a-z0-9']+", cited)
        words, own, in_key = _attribute_words(sl["key"])
        if vw and cited and sum(1 for w in vw if any(_kin(w, c) for c in cw)) * 2 < len(vw):
            sl["audit"] = {"verdict": "unsupported"}
            counts["unsupported"] += 1
            continue
        since = (cur.get("date") or "")[:10]
        verdict = {"verdict": "audited"}
        for day, tid, text in later:
            if not day or day <= since or tid in cur["src"]:
                continue
            hit = None
            for sent in _SENT.split(text):
                low = sent.lower()
                if not _plain_statement(sent) or val in norm_value(sent):
                    continue
                if len(words) >= 2 and sum(1 for w in words if w in low) / len(words) >= share:
                    hit = sent
                elif names and _other_names(sent, own, in_key):
                    hit = sent
                if hit:
                    break
            if hit:
                verdict = {"verdict": "contested", "since": day, "turn": tid}
                break
        sl["audit"] = verdict
        counts[verdict["verdict"]] += 1
    graph.setdefault("stats", {}).update({f"audit_{k}": v for k, v in counts.items()})
    return counts
