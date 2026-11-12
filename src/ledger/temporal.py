"""Date handling: parsing benchmark timestamps and resolving relative dates.

Extraction asks the model for *relative* date descriptions (offset in days, weekday,
or a date without a year) instead of absolute dates. Code resolves them against the
session date. This keeps the extraction prompt independent of the session date, so
the same session appearing in many histories is extracted once (cache hit), and the
arithmetic is done by code rather than by the model.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta

_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def parse_date(s: str) -> str:
    """Normalise a timestamp to ISO 'YYYY-MM-DDTHH:MM'.

    Accepts ISO strings and LongMemEval's format, e.g. '2023/05/20 (Sat) 02:21'.
    """
    s = s.strip()
    m = re.match(r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})(?:\s*\([A-Za-z]+\))?(?:[ T](\d{1,2}):(\d{2}))?",
                 s)
    if not m:
        raise ValueError(f"unrecognised date: {s!r}")
    y, mo, d, hh, mm = m.groups()
    return f"{int(y):04d}-{int(mo):02d}-{int(d):02d}T{int(hh or 0):02d}:{int(mm or 0):02d}"


def day(iso: str) -> date:
    return datetime.fromisoformat(iso[:10]).date()


def days_before(iso: str | None, ref_iso: str | None) -> str:
    """Distance from the question date, computed in code so the reader compares numbers
    instead of doing date arithmetic: '34 days before the question'."""
    if not iso or not ref_iso:
        return ""
    try:
        n = (day(ref_iso) - day(iso)).days
    except (TypeError, ValueError):
        return ""
    if n == 0:
        return "same day as the question"
    unit = "day" if abs(n) == 1 else "days"
    return f"{n} {unit} before the question" if n > 0 else f"{-n} {unit} after the question"


def fmt_day(iso: str | None) -> str:
    if not iso:
        return "unknown date"
    d = day(iso)
    return f"{d.isoformat()} ({d.strftime('%a')})"


_NUMW = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
         "seven": 7, "eight": 8, "nine": 9, "ten": 10, "a couple of": 2, "a few": 3}
_N = r"(\d+|a couple of|a few|an|a|one|two|three|four|five|six|seven|eight|nine|ten)"
_WD = "|".join(_WEEKDAYS)


def resolve_phrase(phrase: str | None, session_iso: str) -> str | None:
    """Resolve the literal words ("last Sunday", "two weeks ago", "yesterday") in code.
    Returns None for anything vague ("last week", "recently", a bare weekday), so the
    caller falls back to the model's structured reading."""
    if not phrase:
        return None
    p = " ".join(phrase.lower().split())
    base = day(session_iso)

    def off(n: int) -> str:
        return (base + timedelta(days=n)).isoformat()

    if re.search(r"\bday before yesterday\b", p):
        return off(-2)
    if re.search(r"\bday after tomorrow\b", p):
        return off(2)
    if re.search(r"\b(yesterday|last night)\b", p):
        return off(-1)
    if re.search(r"\btomorrow\b", p):
        return off(1)
    if re.search(r"\b(today|tonight|this morning|this afternoon|this evening|just now)\b", p):
        return off(0)
    m = re.search(_N + r" (day|week)s? ago\b", p)
    if m:
        n = int(m.group(1)) if m.group(1).isdigit() else _NUMW[m.group(1)]
        return off(-n * (7 if m.group(2) == "week" else 1))
    m = re.search(r"\bin " + _N + r" (day|week)s?\b", p)
    if m:
        n = int(m.group(1)) if m.group(1).isdigit() else _NUMW[m.group(1)]
        return off(n * (7 if m.group(2) == "week" else 1))
    m = re.search(r"\b(last|this past|past|next|this coming|coming|this)\s+(" + _WD + r")\b", p)
    if m:
        direction = {"this past": "last", "past": "last", "this coming": "next",
                     "coming": "next"}.get(m.group(1), m.group(1))
        return resolve_when({"kind": "weekday", "weekday": m.group(2), "direction": direction},
                            session_iso)
    return None


_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
           "september", "october", "november", "december"]


def date_is_grounded(iso: str, source_text: str) -> bool:
    """An absolute date from the model is trusted only if the conversation states it: its
    year, or its month (name or 3-letter form) with its day number, appears in the text."""
    try:
        d = date.fromisoformat(iso[:10])
    except ValueError:
        return False
    t = source_text.lower()
    if str(d.year) in t or iso[:10] in t:
        return True
    month = _MONTHS[d.month - 1]
    has_month = month in t or re.search(r"\b" + month[:3] + r"\b", t) is not None
    return has_month and re.search(rf"\b0?{d.day}(st|nd|rd|th)?\b", t) is not None


def resolve_fact_date(when: dict | None, fact_text: str, source_text: str,
                      session_iso: str) -> str | None:
    """Event date for an extracted fact, checked rather than trusted:
    1. relative words code can read ("today", "last Sunday") in the model's phrase or in
       the fact itself;
    2. otherwise the model's structured reading, except that an absolute date must be
       stated in the conversation (a 7B model stored "adopted a puppy today", said on
       2026-03-02, as 2023-04-15)."""
    for phrase in ((when or {}).get("phrase"), fact_text):
        r = resolve_phrase(str(phrase), session_iso) if phrase else None
        if r:
            return r
    r = resolve_when(when, session_iso)
    if r and (when or {}).get("kind") in ("absolute", "date") and \
            not date_is_grounded(r, source_text):
        return None
    return r


def resolve_when(when: dict | None, session_iso: str) -> str | None:
    """Resolve an extracted 'when' object to an absolute YYYY-MM-DD, or None. The literal
    phrase, when code can read it, wins over the model's own arithmetic."""
    if not when:
        return None
    base = day(session_iso)
    if when.get("phrase"):
        r = resolve_phrase(str(when["phrase"]), session_iso)
        if r:
            return r
    kind = (when.get("kind") or "none").lower()
    try:
        if kind == "absolute" and when.get("date"):
            ds = when["date"].strip()
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", ds):
                return date.fromisoformat(ds).isoformat()
            m = re.fullmatch(r"(\d{1,2})-(\d{1,2})", ds)
            if m:
                cand = date(base.year, int(m.group(1)), int(m.group(2)))
                return cand.isoformat()
            return None
        if kind == "offset" and when.get("days") is not None:
            return (base + timedelta(days=int(when["days"]))).isoformat()
        if kind == "weekday" and when.get("weekday"):
            wd = when["weekday"].strip().lower()[:3]
            idx = next((i for i, w in enumerate(_WEEKDAYS) if w.startswith(wd)), None)
            if idx is None:
                return None
            direction = (when.get("direction") or "this").lower()
            delta = idx - base.weekday()
            if direction == "last":
                delta = delta - 7 if delta >= 0 else delta
            elif direction == "next":
                delta = delta + 7 if delta <= 0 else delta
            return (base + timedelta(days=delta)).isoformat()
    except (ValueError, TypeError, OverflowError):
        return None
    return None


def in_window(iso: str | None, start: str | None, end: str | None, slack_days: int = 1) -> bool:
    if not iso or (not start and not end):
        return False
    d = day(iso)
    try:
        if start and d < date.fromisoformat(start[:10]) - timedelta(days=slack_days):
            return False
        if end and d > date.fromisoformat(end[:10]) + timedelta(days=slack_days):
            return False
    except ValueError:
        return False
    return True


# Month names only capitalised, as questions write them ("may" is also a verb).
_MONTH_NAMES = "|".join([m.capitalize() for m in _MONTHS]
                        + [m[:3].capitalize() for m in _MONTHS if m != "may"])
_DAY_MONTH = re.compile(
    r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(" + _MONTH_NAMES + r")\.?(?:,?\s+(\d{4}))?\b")
_MONTH_DAY = re.compile(
    r"\b(" + _MONTH_NAMES + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?\b")
_ISO_DAY = re.compile(r"\b(\d{4})[-/](\d{1,2})[-/](\d{1,2})\b")


def dates_in(text: str, ref_iso: str | None) -> list[str]:
    """Calendar days written out in a question ("on 14 June 2023", "June 14", "2023-06-14"),
    as ISO dates. A day without a year takes the latest such day not after the reference
    date. Vague references ("last week", "in June") give nothing."""
    if not text:
        return []
    try:
        ref = day(ref_iso) if ref_iso else None
    except (TypeError, ValueError):
        ref = None
    found: list[str] = []

    def add(y: str | None, mo: int, d: int) -> None:
        try:
            if y:
                found.append(date(int(y), mo, d).isoformat())
            elif ref:
                cand = date(ref.year, mo, d)
                if cand > ref:
                    cand = date(ref.year - 1, mo, d)
                found.append(cand.isoformat())
        except ValueError:
            pass

    def month_no(name: str) -> int:
        name = name.lower()[:3]
        return [m[:3] for m in _MONTHS].index(name) + 1

    for m in _DAY_MONTH.finditer(text):
        add(m.group(3), month_no(m.group(2)), int(m.group(1)))
    for m in _MONTH_DAY.finditer(text):
        add(m.group(3), month_no(m.group(1)), int(m.group(2)))
    for m in _ISO_DAY.finditer(text):
        add(m.group(1), int(m.group(2)), int(m.group(3)))
    return list(dict.fromkeys(found))
