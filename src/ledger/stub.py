"""A deterministic, rule-based stand-in for the language model.

It produces schema-valid outputs from simple word-overlap heuristics so the whole
pipeline (ingest, linking, retrieval, reading, verification, judging) runs offline
in tests. It is not a memory method and is never used for reported results.
"""

from __future__ import annotations

import re
from typing import Any

_W = re.compile(r"[a-z0-9]+")
_STOP = set(
    ["the", "a", "an", "of", "to", "in", "on", "and", "or", "is", "was", "were", "be", "been", "i", "you", "my", "your", "it", "that", "this", "for", "with", "at", "by", "from", "as", "are", "have", "has", "had", "do", "did", "what", "which", "who", "when", "where", "how", "me", "we", "our", "can", "could", "would", "will", "just", "so", "about", "any", "some", "there", "their", "they", "them", "he", "she", "his", "her", "its", "not", "no", "yes", "user", "assistant", "said", "told", "tell", "mentioned"]
)
_STATE = ["live", "lives", "moved", "move", "work", "works", "job", "city", "named", "drive",
          "own", "have", "favorite", "favourite"]


def _terms(s: str) -> set[str]:
    return {w for w in _W.findall((s or "").lower()) if w not in _STOP and len(w) > 1}


def _sentences(s: str) -> list[str]:
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+", s or "") if x.strip()]


def respond(tag: str, messages: list[dict], schema: dict | None, inp: Any) -> Any:
    inp = inp or {}
    if tag == "extract":
        return _extract(inp)
    if tag == "link":
        return _link(inp)
    if tag == "analyze":
        return _analyze(inp)
    if tag == "read":
        return _read(inp)
    if tag in ("verify", "verify_repair"):
        return _verify(inp)
    if tag == "speculate":          # accept a graph draft only when nothing doubts it
        return {"verdict": "reject" if inp.get("doubts") else "accept"}
    if tag == "rewrite":
        claims = inp.get("claims", [])
        return {"answer": " ".join(claims) or "I don't have enough information.",
                "abstain": not claims}
    if tag == "judge":
        return _judge(inp)
    if tag == "judge_nugget":       # BEAM rubric item: share of its words in the response
        gold, resp = _terms(str(inp.get("rubric", ""))), _terms(inp.get("response", ""))
        share = len(gold & resp) / len(gold) if gold else 0.0
        return {"score": 1.0 if share >= 0.6 else 0.5 if share >= 0.3 else 0.0, "reason": "stub"}
    if tag == "judge_equiv":        # do two snippets describe the same event?
        a, b = _terms(str(inp.get("first", ""))), _terms(str(inp.get("second", "")))
        return "YES" if a and len(a & b) / len(a) >= 0.6 else "NO"
    return {} if schema else ""


def _extract(inp: dict) -> dict:
    import os
    import time

    time.sleep(float(os.environ.get("LEDGER_STUB_SLEEP", "0")))   # lets tests kill mid-ingest
    facts = []
    turns = inp.get("turns", [])
    for i, (role, content) in enumerate(turns):
        for sent in _sentences(content)[:4]:
            low = f" {sent.lower()} "
            if role == "user" and (" i " in low or " my " in low or " i'm " in low):
                text = "The user said: " + sent
                kind = "preference" if re.search(r"\b(love|like|prefer|hate|vegetarian)\b", low) \
                    else "user_fact"
                terms = _terms(sent)
                if terms & {"live", "lives", "moved", "move"}:
                    ents = ["home city"]
                else:
                    ents = sorted(terms & set(_STATE))[:2] or sorted(terms)[:1]
                facts.append({"text": text, "kind": kind, "speaker": "user", "source_turns": [i],
                              "entities": ents, "when": _when(low), "quoted": False})
            elif role == "assistant" and re.search(r"\b(recommend|suggest|try)\b", low):
                facts.append({"text": "The assistant said: " + sent, "kind": "assistant_info",
                              "speaker": "assistant", "source_turns": [i],
                              "entities": sorted(_terms(sent))[:1], "when": _when(low),
                              "quoted": False})
    first_user = next((c for r, c in turns if r == "user"), "")
    return {"facts": facts[:25], "digest": " ".join(first_user.split()[:25])}


def _when(low: str) -> dict:
    base = {"kind": "none", "date": None, "days": None, "weekday": None, "direction": None,
            "phrase": None}
    m = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", low)
    if m:
        return {**base, "kind": "absolute", "date": m.group(1)}
    if "yesterday" in low:
        return {**base, "kind": "offset", "days": -1}
    if "tomorrow" in low:
        return {**base, "kind": "offset", "days": 1}
    m = re.search(r"(\d+) weeks? ago", low)
    if m:
        return {**base, "kind": "offset", "days": -7 * int(m.group(1))}
    return base


def _link(inp: dict) -> dict:
    links = []
    for new_id, new_text, old_id, old_text in inp.get("pairs", []):
        nt, ot = _terms(new_text), _terms(old_text)
        if nt == ot:
            links.append({"new": new_id, "old": old_id, "label": "SAME"})
        elif nt & ot & set(_STATE) or ({"moved"} & nt and {"live", "lives"} & ot):
            links.append({"new": new_id, "old": old_id, "label": "UPDATES"})
    return {"links": links}


def _analyze(inp: dict) -> dict:
    q = (inp.get("question") or "").lower()
    return {
        "rewrites": [" ".join(sorted(_terms(q)))] if _terms(q) else [],
        "time_window": {"start": None, "end": None},
        "aggregate": bool(re.search(r"\b(how many|total|list|all the)\b", q)),
        "current_state": bool(re.search(r"\b(now|current|currently|latest)\b", q)),
        "about_assistant": bool(re.search(r"\b(you|your) (said|told|suggest|recommend)", q)),
        "advice": bool(re.search(r"\b(recommend|suggest|should i|ideas?)\b", q)),
    }


def _read(inp: dict) -> dict:
    q = _terms(inp.get("question", ""))
    best, best_tid, best_overlap = "", None, 0
    for tid, content in inp.get("excerpts", []):
        for sent in _sentences(content) or [content]:
            ov = len(q & _terms(sent))
            if ov > best_overlap:
                best, best_tid, best_overlap = sent, tid, ov
    extra = {"calc": []} if inp.get("programs") else {}
    if best_overlap < 2 or best_tid is None:
        return {"notes": [], "answer": "I don't have that information in our past conversations.",
                "claims": [], "abstain": True, **extra}
    return {"notes": [{"source": best_tid, "note": best}], "answer": best,
            "claims": [{"text": best, "cites": [best_tid]}], "abstain": False, **extra}


def _verify(inp: dict) -> dict:
    out = []
    for i, it in enumerate(inp.get("items", [])):
        ct = _terms(it.get("claim", ""))
        support = max((len(ct & _terms(c)) for c in it.get("cited", [])), default=0)
        out.append({"claim": i, "supported": "yes" if support >= 2 else "no"})
    return {"verdicts": out}


def _judge(inp: dict) -> str:
    if inp.get("abstention"):
        r = (inp.get("response") or "").lower()
        return "yes" if ("don't have" in r or "not" in r or "never" in r) else "no"
    gold, resp = _terms(str(inp.get("answer", ""))), _terms(inp.get("response", ""))
    if not gold:
        return "no"
    return "yes" if len(gold & resp) / len(gold) >= 0.6 else "no"
