"""Fix the sleep thresholds on the build sets only (EVAL.md section 15): no model call.

    uv run python scripts/sleep_calibrate.py                      # stress and FC build sets
    uv run python scripts/sleep_calibrate.py configs/experiments/sleep_build_stress.yaml

For each build set it reads the stores earlier runs built and, for a grid of thresholds:
  slot tau     how similar two cloze keys must be to count as one slot: the graph's size,
               its conflict states and the exam it gives (held-out MRR with no adapter)
  fast tau, margin
               how close a question must be to a slot's question form (and how far ahead of
               the next slot) for the graph to answer it without the reader: coverage (share
               of questions answered that way) and precision (share of those right, by the
               set's own rule: stress accept/reject strings, FactConsolidation substring)

It recommends the setting with the most fast-path coverage at precision >= 0.9 (see
recommend) and writes results/sleep_calibration/. The exam column is shown for reading,
not used to choose. The choice is
copied into configs/experiments/sleep_systems.yaml by hand, before any development run.
The embedder is the profile's (LEDGER_EMBEDDER overrides it), so run it once per model.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ledger import graph as G  # noqa: E402
from ledger.config import load_dotenv, load_profile  # noqa: E402
from ledger.embed import make_embedder  # noqa: E402
from ledger.exam import RoundIndex, make_tests, run_exam, summarize  # noqa: E402
from ledger.llm import LLMClient  # noqa: E402
from ledger.memory import graph_answer  # noqa: E402
from ledger.sleep import SleepSpec, build  # noqa: E402
from ledger.store import Store  # noqa: E402
from memeval.data import load_dataset, select  # noqa: E402
from memeval.run import load_config  # noqa: E402
from memeval.scoring import _mentions, substring_match  # noqa: E402

DEFAULT_SETS = ["configs/experiments/sleep_build_stress.yaml",
                "configs/experiments/sleep_build_fc.yaml"]
SLOT_TAUS = {"e5": [0.86, 0.88, 0.90, 0.92],
             "api": [0.62, 0.67, 0.72, 0.77]}
FAST_TAUS = {"e5": [0.80, 0.84, 0.86, 0.88, 0.90, 0.92], "api": [0.45, 0.5, 0.55, 0.6, 0.65]}
MARGINS = [0.0, 0.01, 0.02, 0.05]


def rule_correct(q, text: str) -> bool | None:
    """True/False by the set's own rule; None when the rule cannot tell."""
    if q.meta.get("accept") is not None:
        hit = any(_mentions(text, a) for a in q.meta.get("accept") or [])
        bad = any(_mentions(text, str(r["value"])) for r in q.meta.get("reject") or [])
        if hit and not bad:
            return True
        if bad and not hit:
            return False
        return None
    answers = [str(a) for a in (q.meta.get("answers") or [q.answer])]
    return substring_match(text, answers)


def calibrate(cfg_path: str, embedder, grid: str) -> dict:
    cfg = load_config(cfg_path)
    data = load_dataset(ROOT / cfg["dataset"])
    if cfg.get("where"):
        data = [q for q in data if all(str(q.meta.get(k)) == str(v)
                                       for k, v in cfg["where"].items())]
    subset = json.loads((ROOT / cfg["subset"]).read_text()) if cfg.get("subset") else None
    qs = select(data, subset, cfg.get("split", "dev"))
    store_dir = ROOT / cfg.get("store_dir", "stores/default")
    by_store = defaultdict(list)
    for q in qs:
        by_store[q.store].append(q)
    out = {"set": cfg["name"], "questions": len(qs), "slot": {}, "fast": {}, "missing": []}
    fast_rows = defaultdict(lambda: {"fired": 0, "right": 0, "wrong": 0, "unknown": 0, "n": 0})
    groups = defaultdict(lambda: {"fired": 0, "right": 0, "wrong": 0, "unknown": 0, "n": 0})
    examples = defaultdict(list)
    for store_key, sq in sorted(by_store.items()):
        path = store_dir / f"{store_key}.db"
        if not path.exists():
            out["missing"].append(store_key)
            continue
        store = Store(path)
        try:
            ns = sq[0].namespace
            index = RoundIndex(store, ns, embedder.name)
            for tau in SLOT_TAUS[grid]:
                g = build(store, ns, embedder, SleepSpec(tau=tau))
                sids = sorted(g["slots"])
                kv = dict(zip(sids, embedder.embed([g["slots"][s]["key"] for s in sids]))) \
                    if sids else {}
                tests = [t for t in make_tests(g, kv) if index.rounds_of(t.pos_turns)]
                qv = embedder.embed([t.query for t in tests], kind="query") if tests else []
                ex = summarize(run_exam(index, tests, qv), tests) if tests else {}
                acc = out["slot"].setdefault(str(tau), defaultdict(float))
                for k, v in g["stats"].items():
                    acc[k] += v
                acc["tests"] += ex.get("tests", 0)
                acc["held_out"] += ex.get("held_out", 0)
                acc["mrr_held_out_sum"] += (ex.get("mrr_held_out") or 0) * ex.get("held_out", 0)
                acc["stores"] += 1
                if not g["slots"]:
                    continue
                for q in sq:
                    qvec = embedder.embed([q.question], kind="query")[0]
                    for ft in FAST_TAUS[grid]:
                        for m in MARGINS:
                            grp = str(q.meta.get("family") or q.meta.get("hop") or "all")
                            rows = (fast_rows[(tau, ft, m)], groups[(tau, ft, m, grp)])
                            for row in rows:
                                row["n"] += 1
                            hit = graph_answer(store, ns, g, q.question, q.question_date,
                                               qvec, lambda t: embedder.embed(t, kind="query"),
                                               ft, m)
                            if hit is None:
                                continue
                            ok = rule_correct(q, hit["surface"])
                            for row in rows:
                                row["fired"] += 1
                                row["right" if ok else "unknown" if ok is None else "wrong"] += 1
                            if not ok:
                                examples[(tau, ft, m)].append(
                                    {"question": q.question, "gold": q.answer,
                                     "graph": hit["surface"], "group": grp,
                                     "path": [p["value"] for p in hit["path"]]})
        finally:
            store.close()
    for tau, acc in out["slot"].items():
        acc["mrr_held_out"] = (acc.pop("mrr_held_out_sum") / acc["held_out"]
                               if acc["held_out"] else None)
        out["slot"][tau] = dict(acc)
    for (tau, ft, m), r in fast_rows.items():
        judged = r["right"] + r["wrong"]
        out["fast"][f"{tau}|{ft}|{m}"] = {
            **r, "coverage": r["fired"] / r["n"] if r["n"] else 0.0,
            "precision": r["right"] / judged if judged else None}
    out["groups"] = {f"{t}|{ft}|{m}|{g}": dict(r) for (t, ft, m, g), r in groups.items()}
    out["wrong"] = {f"{t}|{ft}|{m}": ex[:30] for (t, ft, m), ex in examples.items()}
    return out


def recommend(results: list[dict], default: dict) -> dict:
    """The (slot tau, fast tau, margin) with the most fast-path coverage among settings whose
    rule-scored answers are at least 90% right (at least 5 of them), over all build sets.
    Slot tau is chosen with the fast path because that is where a wrong slot shows: two
    people's facts merged, or one attribute split, gives wrong or missing answers. With no
    setting that precise, the fast path stays off and the model's defaults stay."""
    fast = defaultdict(lambda: {"fired": 0, "right": 0, "wrong": 0, "n": 0})
    for r in results:
        for k, f in r["fast"].items():
            for x in ("fired", "right", "wrong", "n"):
                fast[k][x] += f[x]
    ok = []
    for k, f in fast.items():
        judged = f["right"] + f["wrong"]
        prec = f["right"] / judged if judged else 0.0
        if judged >= 5 and prec >= 0.9:
            ok.append((f["fired"] / max(1, f["n"]), prec, k))
    if not ok:
        return {"slot_tau": default["slot"], "fast_tau": None, "fast_margin": None,
                "fast_path": False,
                "note": "no setting reached precision 0.9 on at least 5 rule-scored answers: "
                        "keep the fast path off and the default slot tau"}
    cov, prec, k = max(ok)
    t, ft, m = (float(x) for x in k.split("|"))
    return {"slot_tau": t, "fast_tau": ft, "fast_margin": m, "fast_path": True,
            "coverage": round(cov, 4), "precision": round(prec, 4)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("configs", nargs="*", default=DEFAULT_SETS)
    ap.add_argument("--profile", default="openai")
    args = ap.parse_args()
    load_dotenv()
    prof = load_profile(args.profile)
    llm = LLMClient(prof, ROOT / "cache" / "llm_cache.db")
    llm.forbid_calls = "calibration makes no model call"
    embedder = make_embedder(prof.embedder, llm)
    grid = "e5" if embedder.name.startswith("e5") else "api"
    results = [calibrate(c, embedder, grid) for c in args.configs]
    rec = recommend(results, G.default_taus(embedder.name))
    out = ROOT / "results" / "sleep_calibration"
    out.mkdir(parents=True, exist_ok=True)
    tag = embedder.name
    (out / f"{tag}.json").write_text(json.dumps({"embedder": tag, "sets": results,
                                                 "recommended": rec}, indent=2),
                                     encoding="utf-8", newline="\n")
    md = [f"# Sleep calibration ({tag})", "", "Build sets only. No model call.", ""]
    for r in results:
        md += [f"## {r['set']} ({r['questions']} questions"
               f"{', missing stores: ' + str(len(r['missing'])) if r['missing'] else ''})", "",
               "| Slot tau | Slots | Updates | Corrections | Outside claims | Unresolved | "
               "Vetoed links | Tests | Held-out MRR (no adapter) |", "|---|---|---|---|---|---|---|---|---|"]
        for tau, s in sorted(r["slot"].items()):
            mrr = "–" if s.get("mrr_held_out") is None else f"{s['mrr_held_out']:.3f}"
            md.append(f"| {tau} | {s.get('slots', 0):.0f} | {s.get('update', 0):.0f} | "
                      f"{s.get('correction', 0):.0f} | {s.get('outside-claim', 0):.0f} | "
                      f"{s.get('unresolved', 0):.0f} | {s.get('vetoes', 0):.0f} | "
                      f"{s.get('tests', 0):.0f} | {mrr} |")
        md += ["", "| Slot tau | Fast tau | Margin | Coverage % | Right | Wrong | "
               "Rule cannot tell | Precision % |", "|---|---|---|---|---|---|---|---|"]
        for k, f in sorted(r["fast"].items()):
            if not f["fired"]:
                continue
            t, ft, m = k.split("|")
            p = "–" if f["precision"] is None else f"{100 * f['precision']:.0f}"
            md.append(f"| {t} | {ft} | {m} | {100 * f['coverage']:.1f} | {f['right']} | "
                      f"{f['wrong']} | {f['unknown']} | {p} |")
        md.append("")
    md += ["## Recommended", "", "```", json.dumps(rec, indent=2), "```", ""]
    if rec.get("fast_tau") is not None:
        k = f"{rec['slot_tau']}|{rec['fast_tau']}|{rec['fast_margin']}"
        md += ["### By question type, at the recommended setting", "",
               "| Set | Type | Questions | Answered from the graph | Right | Wrong | "
               "Rule cannot tell |", "|---|---|---|---|---|---|---|"]
        for r in results:
            for gk, g in sorted(r.get("groups", {}).items()):
                if gk.rsplit("|", 1)[0] == k:
                    md.append(f"| {r['set']} | {gk.rsplit('|', 1)[1]} | {g['n']} | {g['fired']} | "
                              f"{g['right']} | {g['wrong']} | {g['unknown']} |")
        wrong = [w for r in results for w in r.get("wrong", {}).get(k, [])]
        if wrong:
            md += ["", "Wrong answers at that setting:", ""]
            md += [f"- {w['question']} (gold: {w['gold']}; graph: {w['graph']}, via "
                   f"{' → '.join(w['path'])})" for w in wrong[:20]]
        md.append("")
    (out / f"{tag}.md").write_text("\n".join(md), encoding="utf-8", newline="\n")
    print("\n".join(md[-6:]))
    print(f"written: {out / (tag + '.md')}")


if __name__ == "__main__":
    main()
