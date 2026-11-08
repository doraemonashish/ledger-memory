"""Decide which Ledger components to keep, from the dev leave-one-out run.

    uv run python scripts/keep_plan.py runs/keep_dev
    uv run python scripts/keep_plan.py runs/keep_dev --scenarios out/scenarios/openai/report.json
    uv run python scripts/keep_plan.py runs/keep_dev --dry-run      # report only

Each variant L-<x> is the full system with one component switched off. For every
component we count, on the same dev questions:
    b = questions L gets right and L-<x> gets wrong   (the component helped)
    c = questions L-<x> gets right and L gets wrong   (the component hurt)
    net = b - c
and apply this rule, fixed before the run (dev has 50 questions, so one question is two
points; the rule asks for a clear signal before adding complexity or removing a core
part):

    new features (answer programs):  keep if net >= 1, or net == 0 and it gains on the
                                     question types it targets; otherwise drop
    safety (provenance):             keep if net >= -1; its benefit is measured on the
                                     injection scenarios, which LongMemEval does not test
    cost (lexical verifier check):   keep if net >= 0 (it saves verifier calls)
    core components:                 keep unless net <= -2

The decisions are written to configs/experiments/keep.yaml, which every test-split
experiment reads. This happens before freezing, on dev only; the test-split ablations
then measure each kept component with confidence intervals. Leave-one-out does not test
combinations, so the script also prints a one-line dev run to confirm the kept set is not
worse than everything on.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import yaml  # noqa: E402

from ledger.config import repo_root  # noqa: E402
from memeval.data import load_longmemeval  # noqa: E402
from memeval.results import load_judged, run_meta  # noqa: E402
from memeval.stats import mcnemar_exact, paired_diff_ci  # noqa: E402

# component -> (rule, variant name, flag when dropped, target question types, scenarios)
COMPONENTS = {
    "programs":     ("new", "L-programs", {"use_programs": False},
                     ["temporal-reasoning", "multi-session"], ["temporal", "aggregation"]),
    "provenance":   ("safety", "L-provenance", {"use_provenance": False}, [],
                     ["injection", "injection_forwarded", "injection_document"]),
    "lexical":      ("cost", "L-lexical", {"verify_lexical": False}, [], []),
    "verifier":     ("core", "L-verifier", {"use_verifier": False}, [], []),
    "analysis":     ("core", "L-analysis", {"use_query_analysis": False}, [], []),
    "time":         ("core", "L-time", {"use_time": False}, ["temporal-reasoning"], ["temporal"]),
    "supersession": ("core", "L-supersession", {"use_supersession": False},
                     ["knowledge-update"], ["knowledge_update", "plan_change"]),
    "facts":        ("core", "L-facts", {"use_facts": False}, [], []),
    "notes":        ("core", "L-notes", {"reader_mode": "direct"}, [], []),
}
DEFAULTS = {"use_facts": True, "use_time": True, "use_supersession": True, "use_verifier": True,
            "verify_lexical": True, "use_query_analysis": True, "use_programs": True,
            "use_provenance": True, "reader_mode": "cn"}


def decide(rule: str, net: int, target_net: int) -> tuple[bool, str]:
    if rule == "new":
        if net >= 1:
            return True, f"gains {net} question(s)"
        if net == 0 and target_net >= 1:
            return True, f"tie overall, +{target_net} on its target types"
        return False, "no clear gain: simpler system wins"
    if rule == "safety":
        if net >= 1:
            return True, f"safety feature that also gains {net} question(s)"
        return (True, "within the 1-question price of a safety feature") if net >= -1 else \
            (False, f"costs {-net} questions")
    if rule == "cost":
        return (True, "no accuracy loss (its cost effect is in the $/query column)") \
            if net >= 0 else (False, f"costs {-net} question(s)")
    return (False, f"removing it gains {-net} questions") if net <= -2 else \
        (True, "core component, no clear harm")


def scenario_delta(paths: list[str], variant: str, names: list[str]) -> str:
    rows = []
    for p in paths:
        rows += json.loads(Path(p).read_text(encoding="utf-8"))
    out = []
    for v in ("L", variant):
        rs = [r for r in rows if r["variant"] == v and (not names or r["scenario"] in names)]
        if rs:
            out.append(f"{v} {sum(r['pass'] for r in rs)}/{len(rs)}")
    return ", ".join(out) if len(out) == 2 else "not run"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--scenarios", nargs="*", default=[],
                    help="scenario report.json files that include the L-<x> variants")
    ap.add_argument("--dry-run", action="store_true", help="do not write keep.yaml")
    args = ap.parse_args()
    root = repo_root()
    run_dir = Path(args.run_dir)
    meta = run_meta(run_dir)
    cfg = meta["config"]
    budget = cfg.get("main_budget", 8000)
    judged = load_judged(run_dir)
    qtypes = {q.qid: q.stratum for q in load_longmemeval(root / cfg["dataset"])}

    ref = judged.get(("L", budget), {})
    if not ref:
        sys.exit(f"no judged answers for L@{budget} in {run_dir}")

    from ledger.config import load_profile
    from memeval.metrics import answer_cost
    price = load_profile(meta["profile"]).role("reader").cost

    def cost(system):        # what the system costs per question, whether or not cached
        rows = judged.get((system, budget), {})
        return sum(answer_cost(j.answer, price) for j in rows.values()) / max(1, len(rows))

    lines = [f"# Keep-or-drop decisions ({meta['name']})", "",
             f"Dev questions with every variant judged; budget {budget}; profile "
             f"{meta['profile']}; git {meta['git_sha'][:8]}. Rule: see scripts/keep_plan.py.", "",
             "| Component | Rule | L acc % | without % | helped (b) | hurt (c) | net | "
             "diff, points [95% CI] | McNemar p | target types net | scenarios | $/query change "
             "| Decision |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    flags = dict(DEFAULTS)
    summary = []
    for comp, (rule, variant, drop_flags, targets, scen) in COMPONENTS.items():
        var = judged.get((variant, budget), {})
        qids = sorted(set(ref) & set(var))
        if not qids:
            lines.append(f"| {comp} | {rule} | | | | | | | | | | | not run |")
            continue
        a = [ref[q].correct for q in qids]
        b_ = [var[q].correct for q in qids]
        b, c, p = mcnemar_exact(a, b_)
        net = b - c
        d, lo, hi = paired_diff_ci([float(x) for x in a], [float(x) for x in b_])
        tq = [q for q in qids if qtypes.get(q) in targets]
        target_net = sum(ref[q].correct and not var[q].correct for q in tq) - \
            sum(var[q].correct and not ref[q].correct for q in tq)
        keep, why = decide(rule, net, target_net)
        if not keep:
            flags.update(drop_flags)
        sc = scenario_delta(args.scenarios, variant, scen) if args.scenarios else "-"
        dcost = cost("L") - cost(variant)
        lines.append(
            f"| {comp} | {rule} | {100 * sum(a) / len(a):.1f} | {100 * sum(b_) / len(b_):.1f} | "
            f"{b} | {c} | {net:+d} | {100 * d:+.1f} [{100 * lo:+.1f}, {100 * hi:+.1f}] | "
            f"{p:.3g} | {f'{target_net:+d} ({len(tq)} q)' if targets else '-'} | {sc} | "
            f"{dcost:+.5f} | **{'keep' if keep else 'drop'}**: {why} |")
        summary.append(f"{comp:<13} {'KEEP' if keep else 'DROP'}  net {net:+d}  ({why})")

    core = judged.get(("L-core", budget), {})
    if core:
        qids = sorted(set(ref) & set(core))
        b, c, p = mcnemar_exact([ref[q].correct for q in qids], [core[q].correct for q in qids])
        lines += ["", f"All three new components together (L vs L-core): helped {b}, hurt {c}, "
                      f"net {b - c:+d}, McNemar p = {p:.3g}."]
    for base, plus in (("B4", "B4P"),):
        x, y = judged.get((base, budget), {}), judged.get((plus, budget), {})
        qids = sorted(set(x) & set(y))
        if qids:
            b, c, p = mcnemar_exact([y[q].correct for q in qids], [x[q].correct for q in qids])
            lines.append(f"Answer programs on the baseline reader ({plus} vs {base}): helped {b}, "
                         f"hurt {c}, net {b - c:+d}. Ledger's gain over {plus} is the part that "
                         "comes from memory rather than arithmetic.")

    changed = {k: v for k, v in flags.items() if v != DEFAULTS[k]}
    lines += ["", "## Result", "", "Ledger settings for test-split runs (configs/experiments/keep.yaml):",
              "", "```yaml", yaml.safe_dump({"ledger": flags}, sort_keys=False).strip(), "```", "",
              "Confirm the kept combination on dev before freezing (L-kept should not be worse "
              "than L):", "", "```", "uv run python -m memeval.run configs/experiments/dev.yaml "
              "--systems L", "```"]
    out_dir = root / "results" / meta["name"]
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "keep_plan.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(summary))
    print(f"\nchanged from all-on: {changed or 'nothing'}")
    print(f"report: {(out_dir / 'keep_plan.md').relative_to(root)}")
    if not args.dry_run:
        kp = root / "configs" / "experiments" / "keep.yaml"
        header = (f"# Written by scripts/keep_plan.py from {run_dir.as_posix()} on "
                  f"{time.strftime('%Y-%m-%d %H:%M')}. Decided on dev only, before freezing.\n")
        kp.write_text(header + yaml.safe_dump(
            {"decided_by": f"{meta['name']} @ {meta['git_sha'][:8]} ({meta['profile']})",
             "ledger": flags}, sort_keys=False), encoding="utf-8", newline="\n")
        print(f"wrote {kp.relative_to(root)}")


if __name__ == "__main__":
    main()
