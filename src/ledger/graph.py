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
  slot only when the match is clear and nothing suggests a newer value was missed.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from .subjects import RELATIONS, fact_subject

GRAPH_VERSION = 6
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
_TURN = re.compile(r"^s(\d+):(\d+)$")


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
TAUS = {"e5-small-v2": {"slot": 0.90, "veto": 0.78, "fast": 0.90},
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
    return out


def entity_of(text: str, aliases: dict[str, str]) -> str:
    s = fact_subject(text)
    return aliases.get(s, s)


def build_graph(rows: list[dict], turn_text: dict[str, str], key_vecs: Callable[[list[str]], np.ndarray],
                cfg: GraphConfig | None = None, embedder_name: str = "") -> dict:
    """rows: facts (fid, text, kind, origin or speaker, mentioned_at, source_turn_ids as a
    list, superseded_by), oldest first. turn_text: turn id -> text (for correction cues).
    key_vecs: embeds cloze keys (normalised rows)."""
    cfg = cfg or GraphConfig()
    rows = sorted(rows, key=lambda r: (r["mentioned_at"] or "", _turn_pos(r["source_turn_ids"]),
                                       _fid_order(r["fid"])))
    aliases = entity_aliases([r["text"] for r in rows])
    items = []
    unparsed = 0
    for r in rows:
        body = reported_content(r["text"])
        c = cloze(body, cfg.max_value_words)
        ent = entity_of(body, aliases)
        content = _key_content(c[0], ent) if c else set()
        if c is None or not content or (len(content) < 2 and not functional(c[0])):
            unparsed += 1            # "The user is ___" says nothing about which attribute
            continue
        items.append({"fid": r["fid"], "entity": ent,
                      "family": kind_family(r["kind"]), "key": c[0], "value": c[1],
                      "date": (r["mentioned_at"] or "")[:10], "origin": r.get("origin") or
                      r.get("speaker") or "user", "src": list(r["source_turn_ids"]),
                      "text": r["text"], "superseded_by": r.get("superseded_by")})
    vecs = key_vecs([it["key"] for it in items]) if items else np.zeros((0, 1), np.float32)
    for it, v in zip(items, vecs):
        it["_vec"] = v
        it["_anchors"] = anchors(it["key"])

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
    events = []
    state_idx = []
    for i, it in enumerate(items):
        if it["family"] == "event":
            events.append({k: it[k] for k in ("fid", "entity", "key", "value", "date", "src")})
        else:
            state_idx.append(i)
    parent = {i: i for i in state_idx}

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    groups: dict[tuple, list[int]] = {}
    for i in state_idx:
        it = items[i]
        groups.setdefault((it["entity"], it["family"], it["_anchors"]), []).append(i)
    for idx in groups.values():
        if len(idx) < 2:
            continue
        m = np.vstack([items[i]["_vec"] for i in idx])
        sims = m @ m.T
        for a in range(len(idx)):
            best = int(np.argmax(np.where(np.arange(len(idx)) < a, sims[a], -9.0))) if a else -1
            if a and sims[a, best] >= cfg.tau:
                union(idx[best], idx[a])
    linked: set[int] = set()
    pos = {items[i]["fid"]: i for i in state_idx}
    for i in state_idx:
        it = items[i]
        sup = it["superseded_by"]
        if sup in pos and it["fid"] not in vetoed and items[pos[sup]]["family"] == it["family"]:
            union(i, pos[sup])
            linked.update((i, pos[sup]))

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
            v = {k: items[i][k] for k in ("fid", "value", "date", "origin", "src", "text")}
            if lead["entity"] == "user":
                v["owner"] = owner_of(v["value"], [turn_text.get(t, "") for t in v["src"]])
            versions.append(v)
        slots[sid] = {"slot": sid, "entity": lead["entity"], "family": lead["family"],
                      "key": key, "question": question_form(key), "questions": questions,
                      "functional": lead["family"] == "state" and bool(fkeys),
                      "linked": any(i in linked for i in members), "versions": versions}
        for i in members:
            fact_slot[items[i]["fid"]] = sid

    counts = {"update": 0, "correction": 0, "outside-claim": 0, "other-person": 0,
              "unresolved": 0}
    for sl in slots.values():
        _resolve(sl, turn_text, counts)

    out_slots = slots
    entities: dict[str, int] = {}
    for it in items:
        entities[it["entity"]] = entities.get(it["entity"], 0) + 1
    return {
        "version": GRAPH_VERSION, "embedder": embedder_name, "tau": cfg.tau,
        "veto_tau": cfg.veto_tau, "aliases": aliases, "entities": entities,
        "slots": out_slots, "events": events, "fact_slot": fact_slot, "vetoes": vetoes,
        "stats": {"facts": len(rows), "unparsed": unparsed, "slots": len(slots),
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
        if v["date"] == cur["date"] and not cue:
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
    live = [v for v in slot["versions"] if v["status"] not in ("outside-claim", "other-person")]
    if not live:
        return None
    if day is None:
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
    if re.search(r"\b(you|your)\b", question, re.I) and not re.search(r"\b(i|my|me)\b", question, re.I):
        return "assistant"
    return "user"


def _world_match(key: str, question_low: str) -> bool:
    names = [m.group(0).lower() for m in _CAPS.finditer(key.replace(BLANK, " "))
             if m.group(0) not in _NOT_A_NAME]
    return bool(names) and all(n in question_low for n in names)


def newer_mention(key: str, value: str, since: str, rounds: list[tuple[str, str]],
                  share: float = 0.75) -> bool:
    """True when a conversation round dated after `since` talks about the same attribute
    (most of the key's attribute words) without naming the value: the memory may have
    missed a later statement, so the graph should not answer alone. rounds: (date, text)."""
    words = {w for w in re.findall(r"[a-z0-9']+", key.lower().replace(BLANK, " "))
             if w not in _KEY_STOP and len(w) > 2 and w not in ("user's", "assistant's")}
    if not words:
        return False
    v = norm_value(value)
    for day, text in rounds:
        if not day or day[:10] <= since[:10]:
            continue
        low = text.lower()
        hit = sum(1 for w in words if w in low) / len(words)
        if hit >= share and v and v not in norm_value(text):
            return True
    return False


def fast_lookup(graph: dict, question: str, qvec: np.ndarray, slot_vecs: Callable[[list[str]], np.ndarray],
                asof_day: str | None, tau: float, margin: float) -> dict | None:
    """A deterministic answer when the question plainly asks for one attribute's value now
    (or on a named day) and one slot clearly matches; None otherwise."""
    if (_UNSUPPORTED_ASOF if asof_day else _UNSUPPORTED).search(question):
        return None
    ent = question_entity(question, graph.get("aliases", {}), graph.get("entities", {}))
    low = question.lower()
    cands = [s for s in graph["slots"].values()
             if s["family"] == "state" and s.get("functional", True) and (
                 s["entity"] == ent
                 # facts about the world ("The capital of Australia is ___"): every name and
                 # number in the slot's key appears in the question
                 or (s["entity"] not in ("user", "assistant") and not s["entity"].startswith("rel:")
                     and _world_match(s["key"], low)))]
    if not cands:
        return None
    forms = [(i, q) for i, s in enumerate(cands) for q in (s.get("questions") or [s["question"]])]
    fsims = slot_vecs([q for _, q in forms]) @ qvec
    sims = np.full(len(cands), -9.0)
    for (i, _), x in zip(forms, fsims):
        sims[i] = max(sims[i], float(x))                # a slot's best question form
    order = np.argsort(-sims)
    top = cands[int(order[0])]
    top_sim = float(sims[order[0]])
    second = float(sims[order[1]]) if len(order) > 1 else -1.0
    if top_sim < tau or top_sim - second < margin or top["state"] == "unresolved":
        return None
    v = version_on(top, asof_day)
    # The value must appear in a sentence the user said of themself (precision first: the
    # reader handles everything the fast path declines).
    if v is None or not v["value"] or v.get("owner", "self") != "self":
        return None
    tail = top["key"].split(BLANK, 1)[1].strip(" .") if BLANK in top["key"] else ""
    if tail and tail.split()[0].lower() in _PREPS:      # "Lantern Yoga", not "... for yoga"
        tail = ""
    return {"slot": top["slot"], "value": v["value"], "fid": v["fid"], "src": v["src"],
            "surface": f"{v['value']} {tail}".strip(),
            "statement": v["text"], "date": v["date"], "sim": round(top_sim, 4),
            "margin": round(top_sim - second, 4), "entity": ent, "asof": asof_day}
