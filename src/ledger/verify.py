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


_COMMON_CAPS = set(["the", "a", "an", "i", "you", "your", "my", "user", "users", "assistant", "it", "this", "that", "they", "he", "she", "we", "on", "in", "at", "for", "and", "but", "yes", "no", "if", "so", "to", "of", "as", "by", "our", "their", "his", "her", "its", "there", "here", "what", "which", "who", "when", "where", "why", "how", "also", "then", "now", "today", "tomorrow", "yesterday", "january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "mr", "mrs", "ms", "dr",
    "mon", "tue", "tues", "wed", "thu", "thur", "thurs", "fri", "sat", "sun", "jan", "feb", "mar", "apr", "jun",
    "jul", "aug", "sep", "sept", "oct", "nov", "dec"])
_CAP = re.compile(r"\b[A-Z][A-Za-z'\-]+\b")
_NUMS = re.compile(r"\d+(?:[.,]\d+)?")


def _initial(text: str, start: int) -> bool:
    """True if the word at `start` begins a sentence, bullet or parenthesis."""
    before = text[:start].rstrip()
    return not before or before[-1] in ".!?:;-(\n\"'"


def name_words(texts) -> set[str]:
    """Words written capitalised mid-sentence somewhere in the given texts: the
    vocabulary of names actually used in the conversation."""
    out = set()
    for t in texts:
        for m in _CAP.finditer(t):
            if not _initial(t, m.start()):
                out.add(m.group(0).lower().strip("'-").removesuffix("'s"))
    return out


def specifics(text: str, names: set[str] | None = None) -> list[str]:
    """Proper nouns in a claim: capitalised words that are not common words, weekdays or
    months (or their abbreviations). A sentence-initial capital ("Suggested ...") counts
    only if the conversation itself uses that word as a name. Numbers are left out on
    purpose: answers often compute them (days until, totals)."""
    out = []
    for m in _CAP.finditer(text):
        lw = m.group(0).lower().strip("'-").removesuffix("'s")
        if not lw or lw in _COMMON_CAPS or lw in out:
            continue
        if _initial(text, m.start()) and (names is None or lw not in names):
            continue
        out.append(lw)
    return out


_LABEL = re.compile(r"\b[A-Z][a-z]+:")


def uncited_names(answer: str, claims, question: str = "") -> list[str]:
    """Proper names in the answer text that no surviving claim states and the question does
    not contain: content the reader wrote outside its cited claims (often a new suggestion in
    an advice answer). Reported with every answer (`mem ask`, `mem trace`), so nothing in an
    answer passes as cited when it is not. Numbers are left out, as in `specifics`: answers
    compute them from cited premises."""
    kept = " ".join(c.text for c in claims if getattr(c, "verdict", "") != "dropped")
    ref = f"{kept} {question}".lower()
    body = _LABEL.sub(" ", answer)          # list labels ("Total:", "Note:") are not names
    names = name_words([body, kept, question])
    return [w for w in specifics(body, names) if w not in ref]


def _missing(claim: str, cites: list[str], turns: dict, names: set[str] | None = None) -> list[str]:
    text = " ".join(turns[c][2].lower() for c in cites if c in turns)
    return [w for w in specifics(claim, names) if w not in text]


_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


def _num(n: str) -> str:
    return n.replace(",", "").lstrip("0") or "0"


def lexical_support(claim: str, cites: list[str], turns: dict) -> float:
    """Share of the claim's content words found in its cited turns. A date in the claim
    must be a cited turn's own date (or written in it); every other number must appear as
    a whole number in the turn text, or support is 0."""
    cited = [turns[c] for c in cites if c in turns]
    content = " ".join(t[2] for t in cited)
    dates = {t[0][:10] for t in cited} | set(_DATE.findall(content))
    if any(d not in dates for d in _DATE.findall(claim)):
        return 0.0
    rest = _DATE.sub(" ", claim)
    tnums = {_num(n) for n in _NUMS.findall(content)}
    if any(_num(n) not in tnums for n in _NUMS.findall(rest)):
        return 0.0
    ct = _terms(rest)
    tt = _terms(content + " " + " ".join(fmt_day(t[0]) for t in cited))
    return sum(_soft_in(w, tt) for w in ct) / len(ct) if ct else 0.0


def _soft_in(w: str, words: set[str]) -> bool:
    """Exact match, or the same word in another form: a shared prefix of at least 4
    letters covering all but the last two letters of the shorter word (named/name,
    puppies/puppy, adopted/adopt). Numbers must match exactly."""
    if w in words:
        return True
    if w.isdigit() or len(w) < 4:
        return False
    for v in words:
        if len(v) < 4 or v.isdigit():
            continue
        k = 0
        for a, b in zip(w, v):
            if a != b:
                break
            k += 1
        if k >= max(4, min(len(w), len(v)) - 2):
            return True
    return False


LEXICAL_ACCEPT = 0.85   # near-verbatim claims are accepted without a model call


def complete_cites(claim: str, cites: list[str], turns: dict,
                   names: set[str] | None = None) -> tuple[list[str], list[str]]:
    """Make sure every proper noun in the claim appears in some cited turn, adding the context
    turns that contain the missing ones. Returns (cites, still-missing names)."""
    cites = [c for c in cites if c in turns]
    miss = _missing(claim, cites, turns, names)
    while miss:
        best = max(turns, key=lambda t: sum(w in turns[t][2].lower() for w in miss))
        if best in cites or not any(w in turns[best][2].lower() for w in miss):
            break
        cites.append(best)
        miss = _missing(claim, cites, turns, names)
    return cites, miss


@dataclass
class VerifyResult:
    text: str
    claims: list[Claim]
    abstain: bool
    usage: Usage
    dropped: int
    repaired: int
    lexical: int = 0
    unverified: int = 0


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
    computed: list[str] | None = None,        # answer-program results (for the rewrite)
    lexical: bool = True,                     # accept near-verbatim claims without a model
    provenance: bool = False,                 # drop claims that state pasted text as fact
    drop_failed: bool = True,                 # False: keep a claim the check rejects, flagged
) -> VerifyResult:
    usage = Usage()
    if abstain or not claims:
        for c in claims:
            c.verdict = "unchecked"
        return VerifyResult(answer, claims, abstain, usage, 0, 0)

    # Deterministic checks first: names in a claim must appear in the turns it cites, and a
    # near-verbatim claim is accepted without asking a model (cheaper, and immune to a
    # weak verifier rejecting a claim its turn states word for word).
    names = name_words(t[2] for t in turns.values())
    missing = {}
    to_check, lexical, failed_early = [], 0, []
    if provenance:
        from .provenance import pasted_only
        for c in claims:
            if pasted_only(c.text, c.cites, turns):
                failed_early.append(c)          # no repair: other turns cannot make it the user's
    for c in claims:
        if c in failed_early:
            continue
        c.cites, missing[id(c)] = complete_cites(c.text, c.cites, turns, names)
        if lexical and c.cites and not missing[id(c)] and \
                lexical_support(c.text, c.cites, turns) >= LEXICAL_ACCEPT:
            c.verdict = "supported"
            lexical += 1
        else:
            to_check.append(c)
    verdicts = (_check(llm, question, [(c.text, c.cites) for c in to_check], turns, usage,
                       "verify") if to_check else [])
    failed = []
    for c, v in zip(to_check, verdicts):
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
            recheck = _check(llm, question, [(failed[ci].text, [t]) for ci, t in pairs], turns, usage,
                        "verify_repair")
            good: dict[int, list[str]] = {}
            for (ci, t), v in zip(pairs, recheck):
                if v in ("yes", "partial"):
                    good.setdefault(ci, []).append(t)
            for ci, cites in good.items():
                cites, miss = complete_cites(failed[ci].text, cites, turns, names)
                if not miss:
                    failed[ci].cites, failed[ci].verdict = cites, "repaired"
                    repaired += 1
        for c in failed:
            if c.verdict != "repaired":
                # Provenance failures are always dropped (below). With drop_failed off, a
                # claim the model check rejects is kept and marked instead: in the test
                # ablation the hard drop removed more true claims than false ones.
                c.verdict = "dropped" if drop_failed else "unverified"

    for c in failed_early:
        c.verdict = "dropped"
    dropped = sum(c.verdict == "dropped" for c in claims)
    kept = [c for c in claims if c.verdict in ("supported", "repaired")]
    text = answer
    if dropped:
        if not kept:
            text, abstain = "I don't have enough information in our past conversations to answer that.", True
        else:
            listing = "\n".join(f"- {c.text}" for c in kept)
            if computed:
                listing += "\n\nComputed by code from those claims: " + "; ".join(computed)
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
    unverified = sum(c.verdict == "unverified" for c in claims)
    return VerifyResult(text, claims, abstain, usage, dropped, repaired, lexical, unverified)
