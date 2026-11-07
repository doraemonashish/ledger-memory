"""Claim-level verification with one repair attempt.

Each claim is checked against the text of the turns it cites. A claim that fails
gets one repair attempt: the best-matching turns from the assembled context are
proposed as new citations and checked again. Claims that still fail are dropped,
and the answer is rewritten from the surviving claims (or the system abstains).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import prompts as P
from .llm import LLMClient
from .temporal import fmt_day
from .types import Claim, Usage

_W = re.compile(r"[a-z0-9]+")
_STOP = set(["the", "a", "an", "of", "to", "in", "on", "and", "or", "is", "was", "were", "be", "been", "i", "you", "my", "your", "it", "that", "this", "for", "with", "at", "by", "from", "as", "are", "have", "has", "had", "do", "did", "user", "assistant"])


def _terms(s: str) -> set[str]:
    return {w for w in _W.findall(s.lower()) if w not in _STOP and len(w) > 1}


_COMMON_CAPS = set(["the", "a", "an", "i", "you", "your", "my", "user", "users", "assistant", "it", "this", "that", "they", "he", "she", "we", "on", "in", "at", "for", "and", "but", "yes", "no", "if", "so", "to", "of", "as", "by", "our", "their", "his", "her", "its", "there", "here", "what", "which", "who", "when", "where", "why", "how", "also", "then", "now", "today", "tomorrow", "yesterday", "january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "mr", "mrs", "ms", "dr"])


def specifics(text: str) -> list[str]:
    """Proper nouns in a claim (capitalised words that are not common words, weekdays or
    months). Numbers are left out on purpose: answers often compute them (days until, totals)."""
    out = []
    for w in re.findall(r"\b[A-Z][A-Za-z'\-]+\b", text):
        lw = w.lower().strip("'-")
        lw = lw.removesuffix("'s")
        if lw and lw not in _COMMON_CAPS and lw not in out:
            out.append(lw)
    return out


def _missing(claim: str, cites: list[str], turns: dict) -> list[str]:
    text = " ".join(turns[c][2].lower() for c in cites if c in turns)
    return [w for w in specifics(claim) if w not in text]


def complete_cites(claim: str, cites: list[str], turns: dict) -> tuple[list[str], list[str]]:
    """Make sure every proper noun in the claim appears in some cited turn, adding the context
    turns that contain the missing ones. Returns (cites, still-missing names)."""
    cites = [c for c in cites if c in turns]
    miss = _missing(claim, cites, turns)
    while miss:
        best = max(turns, key=lambda t: sum(w in turns[t][2].lower() for w in miss))
        if best in cites or not any(w in turns[best][2].lower() for w in miss):
            break
        cites.append(best)
        miss = _missing(claim, cites, turns)
    return cites, miss


@dataclass
class VerifyResult:
    text: str
    claims: list[Claim]
    abstain: bool
    usage: Usage
    dropped: int
    repaired: int


def _check(llm: LLMClient, question: str, items: list[tuple[str, list[str]]],
           turns: dict[str, tuple[str, str, str]], usage: Usage, tag: str) -> list[str]:
    """items: (claim text, cited ids). Returns 'yes' | 'partial' | 'no' per claim."""
    blocks, stub_items = [], []
    for i, (text, cites) in enumerate(items):
        quoted = "\n".join(
            f"  [{c}] ({fmt_day(turns[c][0])}) {turns[c][1]}: {' '.join(turns[c][2].split())[:1500]}"
            for c in cites if c in turns) or "  (no cited turns)"
        blocks.append(f"Claim {i}: {text}\nCited turns:\n{quoted}")
        stub_items.append({"claim": text, "cited": [turns[c][2] for c in cites if c in turns]})
    user = f"Question: {question}\n\n" + "\n\n".join(blocks) + "\n\n" + P.VERIFY_INSTRUCTIONS
    res = llm.complete("reader", [{"role": "system", "content": P.VERIFY_SYSTEM},
                                  {"role": "user", "content": user}],
                       schema=P.VERIFY_SCHEMA, schema_name="verdicts", tag=tag,
                       max_tokens=400, stub_input={"items": stub_items})
    usage.add(res.usage)
    out = ["no"] * len(items)
    for v in (res.data or {}).get("verdicts", []):
        try:
            i = int(v.get("claim"))
        except (TypeError, ValueError):
            continue
        if 0 <= i < len(items):
            out[i] = v.get("supported", "no")
    return out


def verify(
    llm: LLMClient,
    question: str,
    answer: str,
    claims: list[Claim],
    abstain: bool,
    turns: dict[str, tuple[str, str, str]],   # tid -> (date, role, content) for context turns
) -> VerifyResult:
    usage = Usage()
    if abstain or not claims:
        for c in claims:
            c.verdict = "unchecked"
        return VerifyResult(answer, claims, abstain, usage, 0, 0)

    # Deterministic guard first: names in a claim must appear in the turns it cites.
    missing = {}
    for c in claims:
        c.cites, missing[id(c)] = complete_cites(c.text, c.cites, turns)
    verdicts = _check(llm, question, [(c.text, c.cites) for c in claims], turns, usage, "verify")
    failed = []
    for c, v in zip(claims, verdicts):
        if v in ("yes", "partial") and c.cites and not missing[id(c)]:
            c.verdict = "supported"
        else:
            failed.append(c)

    repaired = 0
    if failed:
        # Propose up to three context turns per failed claim (most shared terms), then check
        # each (claim, turn) pair on its own so only turns that support the claim are kept.
        pairs = []
        for ci, c in enumerate(failed):
            ct = _terms(c.text)
            ranked = sorted(turns, key=lambda tid: len(ct & _terms(turns[tid][2])), reverse=True)
            pairs += [(ci, t) for t in ranked[:3] if ct & _terms(turns[t][2])]
        if pairs:
            v2 = _check(llm, question, [(failed[ci].text, [t]) for ci, t in pairs], turns, usage,
                        "verify_repair")
            good: dict[int, list[str]] = {}
            for (ci, t), v in zip(pairs, v2):
                if v in ("yes", "partial"):
                    good.setdefault(ci, []).append(t)
            for ci, cites in good.items():
                cites, miss = complete_cites(failed[ci].text, cites, turns)
                if not miss:
                    failed[ci].cites, failed[ci].verdict = cites, "repaired"
                    repaired += 1
        for c in failed:
            if c.verdict != "repaired":
                c.verdict = "dropped"

    dropped = sum(c.verdict == "dropped" for c in claims)
    kept = [c for c in claims if c.verdict in ("supported", "repaired")]
    text = answer
    if dropped:
        if not kept:
            text, abstain = "I don't have enough information in our past conversations to answer that.", True
        else:
            listing = "\n".join(f"- {c.text}" for c in kept)
            res = llm.complete(
                "reader",
                [{"role": "system", "content": P.REWRITE_SYSTEM},
                 {"role": "user", "content": f"Question: {question}\n\nVerified claims:\n{listing}"
                                             f"\n\n{P.REWRITE_INSTRUCTIONS}"}],
                schema=P.REWRITE_SCHEMA, schema_name="final", tag="rewrite", max_tokens=400,
                stub_input={"claims": [c.text for c in kept]})
            usage.add(res.usage)
            text = str((res.data or {}).get("answer", text))
            abstain = bool((res.data or {}).get("abstain", False))
    return VerifyResult(text, claims, abstain, usage, dropped, repaired)
