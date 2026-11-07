"""Turning a session into turns and rounds (the retrieval unit)."""

from __future__ import annotations

from .types import Session, turn_id


def build_turns(sid: str, session: Session) -> list[dict]:
    return [{"tid": turn_id(sid, i), "idx": i, "role": t.role, "content": t.content}
            for i, t in enumerate(session.turns)]


def build_rounds(sid: str, turns: list[dict]) -> list[dict]:
    """A round is one user turn plus the assistant turns that follow it.
    Assistant turns before the first user turn form their own round."""
    groups: list[list[dict]] = []
    for t in turns:
        if t["role"] == "user" or not groups:
            groups.append([t])
        else:
            groups[-1].append(t)
    rounds = []
    for k, g in enumerate(groups):
        rounds.append({
            "rid": f"{sid}:r{k}",
            "turn_ids": [t["tid"] for t in g],
            "text": "\n".join(f"{t['role']}: {t['content']}" for t in g),
        })
    return rounds
