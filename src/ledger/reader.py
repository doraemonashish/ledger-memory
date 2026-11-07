"""The shared reader: Chain-of-Note reading with a JSON answer and claim-level
citations. Every system (Ledger and all baselines) answers through this function,
so differences in results come from memory, not from the prompt."""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import prompts as P
from .llm import LLMClient
from .temporal import fmt_day
from .types import Claim, Usage

_CITE = re.compile(r"s(\d+)\s*[:_\- ]?\s*t(\d+)", re.IGNORECASE)


def normalize_cite(c: str) -> str | None:
    m = _CITE.search(c or "")
    return f"s{int(m.group(1))}:t{int(m.group(2))}" if m else None


@dataclass
class ReadResult:
    text: str
    claims: list[Claim]
    abstain: bool
    notes: list[dict]
    invalid_cites: int
    usage: Usage


# OpenAI counts prompt + max_tokens against the tokens-per-minute limit, so keep the
# reserve near real output size (~450); a cut-off answer is retried with twice the room.
READ_MAX_TOKENS = 1200


def read(
    llm: LLMClient,
    question: str,
    question_date: str,
    context: str,
    context_ids: set[str],
    *,
    mode: str = "cn",            # cn (Chain-of-Note) | direct | chat
    history: list[dict] | None = None,
    stub_input: dict | None = None,
    max_tokens: int | None = None,
) -> ReadResult:
    max_tokens = max_tokens or READ_MAX_TOKENS
    instructions = {"cn": P.READER_INSTRUCTIONS, "direct": P.READER_INSTRUCTIONS_DIRECT,
                    "chat": P.CHAT_INSTRUCTIONS}[mode]
    label = "User's latest message" if mode == "chat" else "Question"
    convo = ""
    if history:
        convo = "## Current conversation so far\n" + "\n".join(
            f"{m['role']}: {m['content']}" for m in history[-8:]) + "\n\n"
    user = (f"Question date: {fmt_day(question_date)}\n\n{context}\n\n{convo}"
            f"{label}: {question}\n\n{instructions}")
    res = llm.complete(
        "reader",
        [{"role": "system", "content": P.READER_SYSTEM}, {"role": "user", "content": user}],
        schema=P.READER_SCHEMA, schema_name="answer", tag="read", max_tokens=max_tokens,
        stub_input={**(stub_input or {}), "question": question},
    )
    data = res.data if isinstance(res.data, dict) else {}
    claims, invalid = [], 0
    raw_claims = data.get("claims") or []
    for c in raw_claims if isinstance(raw_claims, list) else []:
        if isinstance(c, str):
            c = {"text": c, "cites": []}
        if not isinstance(c, dict):
            continue
        raw_cites = c.get("cites") or []
        if isinstance(raw_cites, str):
            raw_cites = re.split(r"[,;\s]+(?=s\d)", raw_cites)
        cites = []
        for raw in raw_cites:
            n = normalize_cite(raw)
            if n and n in context_ids:
                cites.append(n)
            else:
                invalid += 1          # fabricated or unseen id: rejected
        claims.append(Claim(text=str(c.get("text", "")).strip(), cites=list(dict.fromkeys(cites))))
    return ReadResult(
        text=str(data.get("answer", "")).strip(),
        claims=[c for c in claims if c.text],
        abstain=data.get("abstain") is True or str(data.get("abstain")).lower() == "true",
        notes=[n for n in (data.get("notes") or []) if isinstance(n, dict)]
        if isinstance(data.get("notes"), list) else [],
        invalid_cites=invalid,
        usage=res.usage,
    )
