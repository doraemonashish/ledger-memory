"""Budgeted context assembly shared by Ledger and every baseline.

All systems render past conversations the same way (session headers with dates,
turns tagged with their ids), so the reader sees an identical format and the only
thing that differs between systems is *which* records fill the budget.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .temporal import days_before, fmt_day
from .tokens import count_tokens, truncate_tokens


@dataclass
class TurnRec:
    tid: str
    sid: str
    idx: int
    role: str
    content: str
    date: str


@dataclass
class Packed:
    """Turns chosen to fill a budget, grouped by session."""
    turns: dict[str, list[TurnRec]] = field(default_factory=dict)   # sid -> turns
    session_dates: dict[str, str] = field(default_factory=dict)
    tokens: int = 0
    truncated: int = 0

    def turn_ids(self) -> list[str]:
        return [t.tid for ts in self.turns.values() for t in ts]


def render_turn(t: TurnRec, max_tokens: int) -> str:
    text = " ".join(t.content.split())
    text = truncate_tokens(text, max_tokens)
    return f"[{t.tid}] {t.role}: {text}"


def _sid_key(sid: str) -> int:
    try:
        return int(sid.lstrip("s"))
    except ValueError:
        return 0


def render_excerpts(p: Packed, max_turn_tokens: dict[str, int] | None = None,
                    title: str = "Conversation excerpts", ref_date: str | None = None) -> str:
    max_turn_tokens = max_turn_tokens or {}
    if not p.turns:
        return f"## {title}\n(none)"
    lines = [f"## {title}"]
    for sid in sorted(p.turns, key=lambda s: (p.session_dates.get(s, ""), _sid_key(s))):
        head = f"### Session {sid} · {fmt_day(p.session_dates.get(sid))}"
        if ref_date:
            off = days_before(p.session_dates.get(sid), ref_date)
            head += f" · {off}" if off else ""
        lines.append(head)
        for t in sorted(p.turns[sid], key=lambda x: x.idx):
            lines.append(render_turn(t, max_turn_tokens.get(t.tid, 10_000)))
    return "\n".join(lines)


def pack_units(units: list[list[TurnRec]], budget: int, *, default_turn_cap: int = 350,
               top_turn_cap: int = 1200, top_n: int = 3) -> tuple[Packed, dict[str, int]]:
    """Greedily add units (rounds, or whole sessions) in priority order until the
    token budget is full. Long turns are truncated: the top_n units get a generous
    per-turn cap, the rest a tighter one. Returns the packed turns and the per-turn
    caps to render with."""
    p = Packed()
    caps: dict[str, int] = {}
    seen: set[str] = set()
    for rank, unit in enumerate(units):
        cap = top_turn_cap if rank < top_n else default_turn_cap
        new = [t for t in unit if t.tid not in seen]
        if not new:
            continue
        cost = sum(count_tokens(render_turn(t, cap)) + 1 for t in new)
        if p.tokens + cost > budget:
            # Try a tighter cap once before giving up on this unit.
            cap2 = max(80, cap // 3)
            cost2 = sum(count_tokens(render_turn(t, cap2)) + 1 for t in new)
            if p.tokens + cost2 > budget:
                continue
            cap, cost = cap2, cost2
            p.truncated += 1
        if new[0].sid not in p.turns:
            p.tokens += 12  # session header
        for t in new:
            p.turns.setdefault(t.sid, []).append(t)
            p.session_dates[t.sid] = t.date
            caps[t.tid] = cap
            seen.add(t.tid)
        p.tokens += cost
    return p, caps


def pack_recent_tokens(turns: list[TurnRec], budget: int) -> tuple[Packed, dict[str, int]]:
    """Most recent turns that fit in the budget, untruncated (B1 at a budget)."""
    p = Packed()
    chosen: list[TurnRec] = []
    for t in reversed(turns):
        cost = count_tokens(render_turn(t, 100_000)) + 1
        if p.tokens + cost > budget:
            break
        chosen.append(t)
        p.tokens += cost
    for t in reversed(chosen):
        p.turns.setdefault(t.sid, []).append(t)
        p.session_dates[t.sid] = t.date
    p.tokens += 12 * len(p.turns)
    return p, {}
