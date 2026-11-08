"""Answer programs: the reader states *what* to compute and code computes it.

Models find the right dates and items but get the arithmetic wrong (on the local run the
reader cited 2026-03-02 and 2026-04-15 and answered "13 days"; it listed four plants and
said "three"). With programs on, the reader fills `calc` with typed operations over values
it read from the records and writes [[calc]] where the result goes; this module checks the
inputs and computes the result. Claims still cite the turns the inputs came from, so the
verifier checks the premises and the arithmetic needs no checking.

Ops: days_between, weeks_between, months_between, date_add, weekday, count, sum,
difference, earliest, latest.
"""

from __future__ import annotations

import re
from datetime import date, timedelta

OPS = ["days_between", "weeks_between", "months_between", "date_add", "weekday", "count",
       "sum", "difference", "earliest", "latest"]

CALC_SCHEMA = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {
            "op": {"type": "string", "enum": OPS},
            "dates": {"type": "array", "items": {"type": "string"}},
            "numbers": {"type": "array", "items": {"type": "number"}},
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {"name": {"type": "string"},
                                   "qty": {"type": ["number", "null"]},
                                   "date": {"type": ["string", "null"]},
                                   "cite": {"type": ["string", "null"]}},
                    "required": ["name", "qty", "date", "cite"],
                },
            },
        },
        "required": ["op", "dates", "numbers", "items"],
    },
}

_ISO = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})")


def _date(s) -> date | None:
    m = _ISO.search(str(s or ""))
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _fmt_num(x: float) -> str:
    if abs(x - round(x)) < 1e-9:
        return f"{int(round(x)):,}"
    return f"{x:,.2f}".rstrip("0").rstrip(".")


def _plural(n: float, unit: str) -> str:
    return f"{_fmt_num(n)} {unit}{'' if abs(n) == 1 else 's'}"


def run_op(op: dict, today: str | None = None) -> tuple[str | None, str]:
    """Returns (result text, explanation). Result is None if the inputs are unusable.
    today: the question date; a *_between op given one date measures up to it."""
    kind = op.get("op")
    dates = [d for d in (_date(x) for x in op.get("dates") or []) if d]
    if kind in ("days_between", "weeks_between", "months_between") and len(dates) == 1 \
            and _date(today):
        dates.append(_date(today))
    nums = [float(x) for x in op.get("numbers") or [] if isinstance(x, (int, float))]
    items = [i for i in op.get("items") or [] if isinstance(i, dict) and str(i.get("name", "")).strip()]
    if kind in ("days_between", "weeks_between", "months_between"):
        if len(dates) < 2:
            return None, f"{kind} needs two dates"
        a, b = dates[0], dates[1]
        days = abs((b - a).days)
        if kind == "days_between":
            return _plural(days, "day"), f"{a} to {b} = {days} days"
        if kind == "weeks_between":
            w = days / 7
            txt = _plural(round(w), "week") if abs(w - round(w)) < 0.15 else \
                f"about {_plural(round(w, 1), 'week')} ({days} days)"
            return txt, f"{a} to {b} = {days} days = {w:.2f} weeks"
        lo, hi = min(a, b), max(a, b)
        months = (hi.year - lo.year) * 12 + hi.month - lo.month - (hi.day < lo.day)
        rest = (hi - _add_months(lo, months)).days
        txt = _plural(months, "month") + (f" and {_plural(rest, 'day')}" if rest else "")
        return txt, f"{lo} to {hi} = {months} months {rest} days"
    if kind == "date_add":
        if not dates or not nums:
            return None, "date_add needs a date and a number of days"
        d = dates[0] + timedelta(days=int(nums[0]))
        return f"{d.isoformat()} ({d.strftime('%A')})", f"{dates[0]} + {int(nums[0])} days"
    if kind == "weekday":
        if not dates:
            return None, "weekday needs a date"
        return dates[0].strftime("%A"), f"{dates[0]} is a {dates[0].strftime('%A')}"
    if kind == "count":
        if not items:
            return None, "count needs items"
        seen, total, parts = set(), 0.0, []
        for i in items:
            key = (_norm(i["name"]), i.get("cite"))
            if key in seen:                       # same item from the same turn listed twice
                continue
            seen.add(key)
            q = i.get("qty")
            q = float(q) if isinstance(q, (int, float)) and q > 0 else 1.0
            total += q
            parts.append(f"{i['name']} x{_fmt_num(q)}")
        return _fmt_num(total), " + ".join(parts) + f" = {_fmt_num(total)}"
    if kind == "sum":
        vals = nums or [float(i["qty"]) for i in items if isinstance(i.get("qty"), (int, float))]
        if not vals:
            return None, "sum needs numbers"
        return _fmt_num(sum(vals)), " + ".join(_fmt_num(v) for v in vals) + f" = {_fmt_num(sum(vals))}"
    if kind == "difference":
        if len(nums) < 2:
            return None, "difference needs two numbers"
        return _fmt_num(nums[0] - nums[1]), f"{_fmt_num(nums[0])} - {_fmt_num(nums[1])}"
    if kind in ("earliest", "latest"):
        dated = [(d, i["name"]) for i in items if (d := _date(i.get("date")))]
        if len(dated) < 2:
            return None, f"{kind} needs at least two dated items"
        pick = min(dated) if kind == "earliest" else max(dated)
        return pick[1], ", ".join(f"{n} {d}" for d, n in sorted(dated))
    return None, f"unknown op {kind!r}"


def _add_months(d: date, n: int) -> date:
    y, m = divmod(d.month - 1 + n, 12)
    y, m = d.year + y, m + 1
    for day in (d.day, 30, 29, 28):
        try:
            return date(y, m, day)
        except ValueError:
            continue
    return date(y, m, 28)


def _norm(s: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", s.lower())).removesuffix("s")


_PH = re.compile(r"\[\[\s*calc\s*(\d*)\s*\]\]", re.IGNORECASE)
_INT = re.compile(r"(?<![\w.,-])\d+(?:,\d{3})*(?:\.\d+)?(?![\w.,]\d)")


def apply(answer: str, calc: list[dict], today: str | None = None) -> tuple[str, list[dict]]:
    """Compute every op and put the results into the answer. Returns (answer, log)."""
    log = []
    results: list[str | None] = []
    for op in calc or []:
        if not isinstance(op, dict):
            continue
        res, why = run_op(op, today)
        results.append(res)
        log.append({"op": op.get("op"), "result": res, "detail": why})
    def sub(m):
        k = int(m.group(1)) - 1 if m.group(1) else 0
        return results[k] if 0 <= k < len(results) and results[k] else "(could not compute)"

    if not any(results):
        return _PH.sub(sub, answer), log

    if _PH.search(answer):
        out = _PH.sub(sub, answer)
        for entry in log:
            entry["placed"] = "placeholder"
        return out, log
    # No placeholder. Numbers in the answer, as digits or words ("three"):
    #   one agrees with the result      -> keep the answer
    #   exactly one, and it disagrees   -> the model did the arithmetic itself; trust code
    #   otherwise                       -> add the computed value in brackets
    first = next(r for r in results if r)
    m = re.match(r"(?:about )?([\d,]+(?:\.\d+)?)", first)
    target = m.group(1).replace(",", "") if m else None
    mentions = [(x.group(0), _value(x.group(0))) for x in _NUMERIC.finditer(answer)]
    if target is not None and len(results) == 1:
        if any(v == target for _, v in mentions):
            log[0]["placed"] = "agreed"
            return answer, log
        if len(mentions) == 1:
            log[0]["placed"] = f"replaced {mentions[0][0]}"
            return answer.replace(mentions[0][0], m.group(1), 1), log
    if first:
        log[0]["placed"] = "appended"
        return f"{answer.rstrip()} (computed: {first})", log
    log[0]["placed"] = "not placed"
    return answer, log


_WORDS = {w: str(i) for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen twenty".split())}
_NUMERIC = re.compile(r"(?<![\w.,-])\d+(?:,\d{3})*(?:\.\d+)?(?![\w.,]\d)|\b(?:" +
                      "|".join(_WORDS) + r")\b", re.IGNORECASE)


def _value(tok: str) -> str:
    t = tok.lower().replace(",", "")
    return _WORDS.get(t, t)
