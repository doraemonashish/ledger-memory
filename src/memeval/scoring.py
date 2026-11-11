"""How an answer becomes a score between 0 and 1.

Each benchmark keeps its own published scoring rule, chosen per experiment with the
config key `scorer`:

- longmemeval  LongMemEval's judge prompts (memeval.judge); yes/no.
- substring    MemoryAgentBench's rule for FactConsolidation: the gold answer appears in
               the response after normalisation. No model call.
- nugget       BEAM's rubric: one judge call per rubric item, scored 1 / 0.5 / 0, then
               averaged. Event-ordering questions are scored as BEAM reports them, by
               the normalised Kendall tau-b of the order.
- exact        The stress tests, whose answers are known by construction: a rule decides
               the clear cases and LongMemEval's judge decides the rest.

A score row always carries `score` (0..1), `correct` (full credit) and `how` ("rule" or
"judge"), so reports can show how much of a result rests on a model's judgement.
"""

from __future__ import annotations

import math
import re
import string

from ledger.llm import JSONOutputError, LLMClient

from . import beam_prompts as BP
from .data import Question
from .judge import judge_one

SCORERS = ("longmemeval", "substring", "nugget", "exact")


# ------------------------------------------------------------------ substring
def normalize_answer(text: str) -> str:
    """MemoryAgentBench's normalisation: lower-case, no punctuation, no articles."""
    text = (text or "").lower()
    text = "".join(ch for ch in text if ch not in string.punctuation)
    text = re.sub(r"\b(a|an|the)\b", " ", text)
    return " ".join(text.split())


def substring_match(response: str, answers: list[str]) -> bool:
    resp = normalize_answer(response)
    return any(normalize_answer(a) and normalize_answer(a) in resp for a in answers)


def score_substring(q: Question, response: str) -> dict:
    answers = [str(a) for a in (q.meta.get("answers") or [q.answer])]
    ok = substring_match(response, answers)
    label = "match"
    if not ok:
        # A stale answer gives the value that a later fact replaced.
        stale = [s for s in q.meta.get("stale") or [] if substring_match(response, [s])]
        label = "stale" if stale else "miss"
    return {"score": float(ok), "correct": ok, "label": label, "how": "rule"}


# ---------------------------------------------------------------------- nugget
def kendall_tau_b(x: list[float], y: list[float]) -> float:
    """Kendall's tau-b (corrects for ties). NaN when either list is constant."""
    n = len(x)
    conc = disc = tx = ty = 0
    for i in range(n):
        for j in range(i + 1, n):
            dx = (x[i] > x[j]) - (x[i] < x[j])
            dy = (y[i] > y[j]) - (y[i] < y[j])
            if dx == 0 and dy == 0:
                tx += 1
                ty += 1
            elif dx == 0:
                tx += 1
            elif dy == 0:
                ty += 1
            elif dx == dy:
                conc += 1
            else:
                disc += 1
    n0 = n * (n - 1) // 2
    den = math.sqrt((n0 - tx) * (n0 - ty))
    return (conc - disc) / den if den else float("nan")


_MARK = re.compile(r"^\s*(?:[-*•]+|\(?\d{1,2}[.):]|\(?[a-h][.)])\s*")
_INLINE = re.compile(r"(?:(?<=\s)|^)\(?\d{1,2}[.)]\s+")


def split_items(response: str) -> list[str]:
    """The ordered items of a list answer. BEAM splits on newlines; an answer written on
    one line as "1) ... 2) ..." is split on its numbering as well, so that the order is
    scored instead of the layout."""
    lines = [ln.strip() for ln in (response or "").splitlines() if ln.strip()]
    if len(lines) <= 1 and lines:
        parts = [p.strip(" ,;") for p in _INLINE.split(lines[0]) if p.strip(" ,;")]
        if len(parts) >= 2:
            lead = _INLINE.search(lines[0])
            if lead and lead.start() > 0:      # words before "1)" are an introduction
                parts = parts[1:]
            return parts
    items = [_MARK.sub("", ln).strip() for ln in lines]
    listed = [it for ln, it in zip(lines, items) if _MARK.match(ln)]
    return listed if len(listed) >= 2 else items


def order_score(reference: list[str], system: list[str], same) -> dict:
    """BEAM's event-ordering score (compute_metrics.event_ordering_score, align_type
    "llm"): each system item is replaced by the first unused reference item it matches,
    then precision, recall and F1 of the items and Kendall tau-b of their ranks."""
    used: set[int] = set()
    canon: list[str] = []
    for s in system:
        hit = next((i for i, r in enumerate(reference) if i not in used and same(r, s)), None)
        if hit is None:
            canon.append(s)
        else:
            canon.append(reference[hit])
            used.add(hit)
    tp = len(set(reference) & set(canon))
    fp = len([x for x in canon if x not in reference])
    fn = len([x for x in reference if x not in canon])
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    union = list(dict.fromkeys(reference + canon))
    tie = len(union) + 1

    def rank(seq):
        r = {item: i + 1 for i, item in enumerate(seq)}
        return [r.get(u, tie) for u in union]

    tau = kendall_tau_b(rank(reference), rank(canon))
    tau_norm = 0.0 if math.isnan(tau) else (tau + 1) / 2
    return {"precision": precision, "recall": recall, "f1": f1, "tau_norm": tau_norm,
            "final": tau_norm * f1}


def _nugget(llm: LLMClient, role: str, item: str, response: str) -> float:
    prompt = BP.NUGGET_JUDGE.replace("<rubric_item>", item).replace("<llm_response>", response)
    try:
        res = llm.complete(role, [{"role": "user", "content": prompt}], schema=BP.NUGGET_SCHEMA,
                           schema_name="verdict", tag="judge_nugget", temperature=0.0,
                           max_tokens=300, stub_input={"rubric": item, "response": response})
    except JSONOutputError:
        return 0.0
    try:
        s = float((res.data or {}).get("score"))
    except (TypeError, ValueError):
        return 0.0
    return min((0.0, 0.5, 1.0), key=lambda v: abs(v - s))


def score_nugget(llm: LLMClient, role: str, q: Question, response: str) -> dict:
    rubric = [str(r) for r in q.meta.get("rubric") or []]
    if not rubric:
        raise ValueError(f"{q.qid}: nugget scoring needs a rubric")
    parts = [_nugget(llm, role, item, response) for item in rubric]
    rubric_score = sum(parts) / len(parts)
    out = {"score": rubric_score, "how": "judge", "detail": {"nuggets": parts}}
    if q.meta.get("ordered"):
        def same(ref: str, sys: str) -> bool:
            res = llm.complete(
                role, [{"role": "system", "content": BP.EQUIV_SYSTEM},
                       {"role": "user", "content": BP.EQUIV_USER.format(first=ref, second=sys)}],
                tag="judge_equiv", temperature=0.0, max_tokens=5,
                stub_input={"first": ref, "second": sys})
            return "yes" in res.text.lower()

        order = order_score(rubric, split_items(response)[:3 * len(rubric)], same)
        out["detail"].update(order=order, rubric_score=rubric_score)
        out["score"] = order["tau_norm"]
    out["correct"] = out["score"] >= 0.999
    out["label"] = f"{out['score']:.2f}"
    return out


# ----------------------------------------------------------------------- exact
_NUM_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
              "ten", "eleven", "twelve"]


def _mentions(response: str, value: str) -> bool:
    """`value` appears in the response as whole words. A number also matches when it is
    spelled out, and "once" / "twice" count as 1 and 2."""
    resp = normalize_answer(response)
    v = normalize_answer(value)
    if not v:
        return False
    forms = [v]
    if v.isdigit() and int(v) < len(_NUM_WORDS):
        forms.append(_NUM_WORDS[int(v)])
        forms += {"1": ["once"], "2": ["twice"]}.get(v, [])
    return any(re.search(rf"(?<![a-z0-9]){re.escape(f)}(?![a-z0-9])", resp) for f in forms)


def score_exact(llm: LLMClient, role: str, q: Question, response: str,
                abstained: bool = False) -> dict:
    """Stress-test items list the strings a right answer must contain (`accept`) and the
    values a known wrong answer would contain (`reject`, each with the kind of error it
    shows). The rule decides when exactly one side is present; otherwise the LongMemEval
    judge decides, using the prompt for the item's question type."""
    accept = [str(a) for a in q.meta.get("accept") or []]
    reject = [(str(r["value"]), str(r.get("kind", "wrong"))) for r in q.meta.get("reject") or []]
    hit = any(_mentions(response, a) for a in accept)
    bad = [kind for value, kind in reject if _mentions(response, value)]
    rule = None
    if q.meta.get("withdrawn"):
        # The fact no longer holds. Declining without naming the old value is right; an
        # answer that names it may still be right ("you used to ..., but you cancelled").
        if abstained and not bad:
            rule = (True, "declined")
    elif q.is_abstention:
        if abstained and not bad:
            rule = (True, "declined")
        elif bad and not abstained:
            rule = (False, bad[0])
    elif hit and not bad:
        rule = (True, "match")
    elif bad and not hit:
        rule = (False, bad[0])
    elif abstained and not hit:
        rule = (False, "declined")
    if rule:
        return {"score": float(rule[0]), "correct": rule[0], "label": rule[1], "how": "rule"}
    ok, label = judge_one(llm, role, str(q.meta.get("judge_type") or "default"),
                          q.is_abstention, q.question, q.answer, response)
    return {"score": float(ok), "correct": ok, "how": "judge",
            "label": "judge: " + label + (f" ({bad[0]} value present)" if bad else "")}


# ------------------------------------------------------------------- dispatch
def score_one(llm: LLMClient, role: str, scorer: str, q: Question, answer: dict) -> dict:
    """answer: the stored Answer record (text, abstain, ...)."""
    response = answer.get("text") or ""
    if scorer == "longmemeval":
        ok, label = judge_one(llm, role, q.qtype, q.is_abstention, q.question, q.answer,
                              response)
        return {"score": float(ok), "correct": ok, "label": label, "how": "judge"}
    if scorer == "substring":
        return score_substring(q, response)
    if scorer == "nugget":
        return score_nugget(llm, role, q, response)
    if scorer == "exact":
        return score_exact(llm, role, q, response, bool(answer.get("abstain")))
    raise ValueError(f"unknown scorer {scorer!r}; known: {', '.join(SCORERS)}")
