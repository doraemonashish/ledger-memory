"""Are the citations the evidence the answer actually rests on? (erase-and-re-ask)

    uv run python scripts/citation_audit.py runs/main_test --system L
    uv run python scripts/citation_audit.py runs/main_test --system B4 --limit 50

A correct answer with correct-looking citations can still be post-rationalised: the
model answered from something else and attached plausible ids (Wallat et al., "Correctness
is not Faithfulness in RAG Attributions", 2024, found this for up to 57% of citations). For
every correct answer we re-ask the same reader four times, each over a different set of
the turns the system had in context:

    full        every context turn (as excerpts)                    reference
    erased      context minus the cited turns                       necessity
    cited-only  only the cited turns                                sufficiency
    no-gold     context minus every gold evidence turn               control

and judge each against the gold answer with the run's judge. Read the results as:
    erased wrong            the citations were necessary: faithful
    cited-only right        the citations are enough on their own
    erased right, no-gold wrong   the answer rests on evidence the citations missed
    no-gold right           the answer did not need the evidence (guess, or prior knowledge)
Answers are audited only where the 'full' re-read is also correct, so all conditions
start from the same reader succeeding. Cost: 4 reads + 4 judge calls per answer.
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ledger.assemble import Packed, TurnRec, render_excerpts  # noqa: E402
from ledger.config import load_dotenv, load_profile, repo_root  # noqa: E402
from ledger.llm import LLMClient  # noqa: E402
from ledger.reader import read  # noqa: E402
from ledger.types import turn_id  # noqa: E402
from memeval.data import cap_haystack, load_longmemeval  # noqa: E402
from memeval.judge import judge_one  # noqa: E402
from memeval.results import load_judged, run_meta  # noqa: E402
from memeval.systems import strip_question_sessions  # noqa: E402

CONDITIONS = ["full", "erased", "cited_only", "no_gold"]


def audit_one(llm, judge_role, q, judged, programs: bool) -> dict | None:
    ans = judged.answer
    cited = {c for cl in ans.get("claims", []) if cl.get("verdict") != "dropped"
             for c in cl.get("cites", [])}
    if not cited:
        return None
    sessions = strip_question_sessions(q)
    turns = {}
    for sid, s in sessions:
        for i, t in enumerate(s.turns):
            turns[turn_id(sid, i)] = TurnRec(turn_id(sid, i), sid, i, t.role, t.content, s.date)
    _, gold = q.id_maps()
    ctx = [t for t in ans.get("context_ids", []) if t in turns]
    sets = {"full": ctx, "erased": [t for t in ctx if t not in cited],
            "cited_only": [t for t in ctx if t in cited],
            "no_gold": [t for t in ctx if t not in gold]}
    out = {"qid": q.qid, "type": q.stratum, "n_context": len(ctx), "n_cited": len(cited),
           "cited_gold": len(cited & gold)}
    for cond, ids in sets.items():
        p = Packed()
        for tid in sorted(ids, key=lambda t: (turns[t].date, int(t.split(":")[0][1:]),
                                              turns[t].idx)):
            p.turns.setdefault(turns[tid].sid, []).append(turns[tid])
            p.session_dates[turns[tid].sid] = turns[tid].date
        context = render_excerpts(p, {}) if ids else "## Conversation excerpts\n(none)"
        rr = read(llm, q.question, q.question_date, context, set(ids), programs=programs,
                  stub_input={"excerpts": [(t, turns[t].content) for t in ids]})
        ok, _ = judge_one(llm, judge_role, q.qtype, q.is_abstention, q.question, q.answer, rr.text)
        out[cond] = ok
        out[cond + "_answer"] = rr.text[:300]
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--system", default="L")
    ap.add_argument("--budget", type=int)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    load_dotenv()
    root = repo_root()
    meta = run_meta(args.run_dir)
    cfg = meta["config"]
    budget = args.budget if args.budget is not None else cfg.get("main_budget")
    judged = load_judged(Path(args.run_dir)).get((args.system, budget), {})
    if not judged:
        sys.exit(f"no judged answers for {args.system}@{budget}")
    qs = {q.qid: q for q in load_longmemeval(root / cfg["dataset"])}
    if cfg.get("haystack_fillers") is not None:
        qs = {k: cap_haystack(q, int(cfg["haystack_fillers"]), cfg.get("seed", 2026))
              for k, q in qs.items()}
    prof = load_profile(meta["profile"])
    out_dir = root / "results" / meta["name"]
    out_dir.mkdir(parents=True, exist_ok=True)
    llm = LLMClient(prof, root / cfg.get("cache", "cache/llm_cache.db"),
                    usage_log=Path(args.run_dir) / "usage_audit.jsonl")
    spec = next((s for s in cfg["systems"] if s["name"] == args.system), {})
    programs = bool(spec.get("programs") or (spec.get("type") == "ledger" and
                    {**cfg.get("ledger", {}), **spec.get("overrides", {})}.get("use_programs", True)))
    todo = [j for j in judged.values() if j.correct and not qs[j.qid].is_abstention]
    todo = sorted(todo, key=lambda j: j.qid)[: args.limit] if args.limit else todo
    with ThreadPoolExecutor(args.workers) as ex:
        rows = [r for r in ex.map(lambda j: audit_one(llm, cfg.get("judge_role", "dev_judge"),
                                                      qs[j.qid], j, programs), todo) if r]
    with open(out_dir / f"citation_audit_{args.system}.jsonl", "w", encoding="utf-8",
              newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    base = [r for r in rows if r["full"]]
    n = len(base)

    def pct(xs):
        return f"{100 * sum(xs) / n:.1f}" if n else "-"

    md = [f"# Citation audit: {args.system}@{budget} ({meta['name']})", "",
          f"{len(todo)} correct answers with citations; {len(rows)} audited; {n} where the "
          "re-read over the full context is also correct (the base for the rates below).", "",
          "| Measure | % | Meaning |", "|---|---|---|",
          f"| necessity | {pct([not r['erased'] for r in base])} | answer fails once the cited "
          "turns are removed: the citations carried it |",
          f"| sufficiency | {pct([r['cited_only'] for r in base])} | the cited turns alone "
          "still give the right answer |",
          f"| uncited evidence | {pct([r['erased'] and not r['no_gold'] for r in base])} | "
          "survives losing the citations but not losing the gold evidence: it rested on "
          "evidence the citations missed |",
          f"| no evidence needed | {pct([r['no_gold'] for r in base])} | right even without any "
          "gold evidence turn (guessing or general knowledge) |",
          f"| cites gold evidence | {pct([r['cited_gold'] > 0 for r in base])} | at least one "
          "cited turn is a labelled evidence turn |", "",
          "Note: if the same fact appears in several turns, an answer can survive erasure "
          "without being unfaithful; the no-gold control separates that case."]
    (out_dir / f"citation_audit_{args.system}.md").write_text("\n".join(md) + "\n",
                                                             encoding="utf-8", newline="\n")
    print("\n".join(md[4:11]))
    print(f"report: results/{meta['name']}/citation_audit_{args.system}.md")


if __name__ == "__main__":
    main()
