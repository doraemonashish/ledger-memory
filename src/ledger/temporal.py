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


def resolve_when(when: dict | None, session_iso: str) -> str | None:
    """Resolve an extracted 'when' object to an absolute YYYY-MM-DD, or None."""
    if not when:
        return None
    base = day(session_iso)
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
