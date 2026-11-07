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
