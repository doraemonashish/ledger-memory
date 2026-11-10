"""Core data types shared by the memory system and the evaluation harness."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Turn:
    role: str                 # "user" | "assistant"
    content: str
    has_answer: bool = False  # evaluation label only; systems never read it


@dataclass
class Session:
    source_id: str            # original id, e.g. a LongMemEval haystack session id
    date: str                 # ISO 8601, "YYYY-MM-DDTHH:MM"
    turns: list[Turn]


@dataclass
class Usage:
    calls: int = 0
    cached_calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    usd: float = 0.0

    def add(self, other: Usage) -> Usage:
        self.calls += other.calls
        self.cached_calls += other.cached_calls
        self.tokens_in += other.tokens_in
        self.tokens_out += other.tokens_out
        self.usd += other.usd
        return self

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Claim:
    text: str
    cites: list[str]
    verdict: str = "unchecked"   # supported | repaired | unverified | dropped | unchecked


@dataclass
class Answer:
    text: str
    claims: list[Claim]
    abstain: bool
    context_ids: list[str]       # turn ids that were visible to the reader
    context_tokens: int
    usage: Usage
    latency_ms: float
    notes: list[dict] = field(default_factory=list)
    invalid_cites: int = 0
    debug: dict = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["usage"] = self.usage.to_dict()
        return d


def session_ids(sessions: list[Session]) -> list[tuple[str, Session]]:
    """Assign short, stable ids (s1, s2, ...) in date order.

    Short ids keep citations cheap and hard to garble ("s12:t4"); the mapping to
    the original source id is stored alongside, so evaluation can compare against
    the benchmark's gold session ids.
    """
    order = sorted(range(len(sessions)), key=lambda i: (sessions[i].date, i))
    return [(f"s{rank + 1}", sessions[i]) for rank, i in enumerate(order)]


def turn_id(sid: str, idx: int) -> str:
    return f"{sid}:t{idx}"


def strip_labels(sessions: list[Session]) -> list[Session]:
    """Copy sessions without evaluation labels, so systems cannot peek."""
    return [
        Session(s.source_id, s.date, [Turn(t.role, t.content) for t in s.turns])
        for s in sessions
    ]
