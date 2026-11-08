"""Metrics computed from raw outputs only (answers.jsonl + judge.jsonl + dataset)."""

from __future__ import annotations

from collections import defaultdict

import numpy as np

from .data import TYPES, Question


def _session_of(tid: str) -> str:
    return tid.split(":")[0]


def per_question(q: Question, ans: dict, price=None) -> dict:
    """Retrieval and provenance measurements for one answer."""
    sid2src, gold_turns = q.id_maps()
    gold_sessions = set(q.answer_session_ids)
    ctx = set(ans["context_ids"])
    ctx_sessions = {sid2src.get(_session_of(t)) for t in ctx}
    claims = ans["claims"]
    cited = [c for cl in claims for c in cl["cites"]]
    out = {
        "abstain": ans["abstain"],
        "context_tokens": ans["context_tokens"],
        "tokens_in": ans["usage"]["tokens_in"], "tokens_out": ans["usage"]["tokens_out"],
        "usd": answer_cost(ans, price), "latency_ms": ans["latency_ms"],
        "n_claims": len(claims), "n_cited_claims": sum(1 for c in claims if c["cites"]),
        "invalid_cites": ans.get("invalid_cites", 0),
    }
    if not q.is_abstention and gold_sessions:
        out["ev_session_recall"] = len(gold_sessions & ctx_sessions) / len(gold_sessions)
        if gold_turns:
            out["ev_turn_recall"] = len(gold_turns & ctx) / len(gold_turns)
        if cited:
            out["cite_prec_session"] = sum(sid2src.get(_session_of(c)) in gold_sessions
                                           for c in cited) / len(cited)
            if gold_turns:
                out["cite_prec_turn"] = sum(c in gold_turns for c in cited) / len(cited)
    return out


def aggregate(rows: list[dict]) -> dict:
    """rows: per-question dicts with 'correct', 'qtype', 'abstention' plus per_question()."""
    def mean(key, filt=lambda r: True):
        v = [r[key] for r in rows if key in r and filt(r)]
        return float(np.mean(v)) if v else None

    def pct(key, p):
        v = [r[key] for r in rows if key in r]
        return float(np.percentile(v, p)) if v else None

    out = {"n": len(rows), "accuracy": mean("correct")}
    type_acc = {}
    for t in TYPES:
        v = [r["correct"] for r in rows if r["qtype"] == t and not r["abstention"]]
        type_acc[t] = float(np.mean(v)) if v else None
    out["per_type"] = type_acc
    vals = [v for v in type_acc.values() if v is not None]
    out["task_avg_accuracy"] = float(np.mean(vals)) if vals else None
    out["abstention_accuracy"] = mean("correct", lambda r: r["abstention"])
    out["false_abstain_rate"] = mean("abstain", lambda r: not r["abstention"])
    answered = [r for r in rows if not r["abstain"] and not r["abstention"]]
    claims = sum(r["n_claims"] for r in answered)
    out["citation_coverage"] = (sum(r["n_cited_claims"] for r in answered) / claims
                                if claims else None)
    for k in ["ev_session_recall", "ev_turn_recall", "cite_prec_session", "cite_prec_turn",
              "context_tokens", "tokens_in", "tokens_out", "usd", "latency_ms"]:
        out[k] = mean(k)
    out["context_tokens_p95"] = pct("context_tokens", 95)
    out["latency_p50"] = pct("latency_ms", 50)
    out["latency_p95"] = pct("latency_ms", 95)
    out["invalid_cites_per_answer"] = mean("invalid_cites")
    return out


def answer_cost(ans: dict, price=None) -> float:
    """What answering cost, cache or not. Answers recorded before cached calls were priced
    carry usd=0 for them; recompute from tokens with the reader's price (every answer-time
    call uses the reader model)."""
    u = ans["usage"]
    if price and u.get("cached_calls"):
        return price(u["tokens_in"], u["tokens_out"])
    return u["usd"]


def build_rows(questions: dict[str, Question], answers: list[dict],
               judgments: list[dict], price=None) -> dict[tuple, list[dict]]:
    """Join answers with their judgments; keep the latest config_hash per system.
    Returns {(system, budget): [row, ...]}."""
    jkey = {(j["qid"], j["system"], j["budget"], j["config_hash"]): j for j in judgments}
    latest_hash: dict[str, str] = {}
    for a in answers:
        latest_hash[a["system"]] = a["config_hash"]
    groups: dict[tuple, dict[str, dict]] = defaultdict(dict)
    for a in answers:
        if a["config_hash"] != latest_hash[a["system"]] or a["qid"] not in questions:
            continue
        j = jkey.get((a["qid"], a["system"], a["budget"], a["config_hash"]))
        if j is None:
            continue
        q = questions[a["qid"]]
        row = {"qid": q.qid, "qtype": q.qtype, "abstention": q.is_abstention,
               "correct": bool(j["correct"]), **per_question(q, a["answer"], price),
               "debug": a["answer"].get("debug", {}), "text": a["answer"]["text"]}
        groups[(a["system"], a["budget"])][q.qid] = row
    return {k: [v[q] for q in sorted(v)] for k, v in groups.items()}
