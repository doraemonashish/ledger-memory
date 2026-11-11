"""Build every results table and plot from raw outputs, with no model calls.

    uv run python -m memeval.report runs/<name>

Writes results/<name>/: README.md (all tables), metrics.json, per-question.csv,
failures.md, hyp/*.jsonl (LongMemEval-format hypotheses for the official scorer),
and plots when an experiment has several budgets.
"""

from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

from ledger.config import repo_root

from .data import TYPES, cap_haystack, load_longmemeval
from .metrics import aggregate, build_rows
from .run import read_jsonl
from .stats import bootstrap_ci, holm, mcnemar_exact, paired_diff_ci

# Reference categorical palette (light surface), fixed order, never cycled.
PALETTE = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6",
           "#e34948"]
INK, INK2, MUTED, GRID, AXIS, SURFACE = ("#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7",
                                         "#fcfcfb")


def _fmt(x, pct=False, nd=1):
    if x is None:
        return "–"
    return f"{100 * x:.{nd}f}" if pct else (f"{x:,.0f}" if abs(x) >= 100 else f"{x:.{nd}f}")


def _budget_label(b) -> str:
    return "full" if b is None else f"{b // 1000}k" if b % 1000 == 0 else str(b)


def build_report(run_dir: str | Path) -> Path:
    run_dir = Path(run_dir)
    meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    cfg = meta["config"]
    root = repo_root()
    import os
    out = Path(os.environ.get("LEDGER_RESULTS_DIR", root / "results")) / meta["name"]
    out.mkdir(parents=True, exist_ok=True)
    questions = {q.qid: q for q in load_longmemeval(root / cfg["dataset"])}
    if cfg.get("haystack_fillers") is not None:   # same reduced haystacks the run used
        questions = {k: cap_haystack(q, int(cfg["haystack_fillers"]), cfg.get("seed", 2026))
                     for k, q in questions.items()}
    answers = read_jsonl(run_dir / "answers.jsonl")
    judgments = read_jsonl(run_dir / "judge.jsonl")
    try:
        from ledger.config import load_profile
        price = load_profile(meta["profile"]).role("reader").cost
    except Exception:
        price = None
    groups = build_rows(questions, answers, judgments, price)
    if not groups:
        (out / "README.md").write_text("No judged answers yet.\n", encoding="utf-8", newline="\n")
        return out

    metrics = {f"{s}@{_budget_label(b)}": aggregate(rows) for (s, b), rows in groups.items()}
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8", newline="\n")
    order = [s["name"] for s in cfg["systems"]]
    keys = sorted(groups, key=lambda k: (order.index(k[0]) if k[0] in order else 99,
                                         -1 if k[1] is None else k[1]))
    ref = cfg.get("reference", "L")
    main_b = cfg.get("main_budget", (cfg.get("budgets") or [8000])[0])

    md = [f"# Results: {meta['name']}", "",
          f"Split `{cfg.get('split')}` · {meta['n_questions']} questions · profile "
          f"`{meta['profile']}` · git `{meta['git_sha'][:8]}` · frozen: {meta['frozen']}", ""]

    # ---------------------------------------------------------------- main table
    md += ["## Main results", "",
           "| System | Budget | n | Accuracy % [95% CI] | Task-avg % | Abstention % | "
           "Evidence session recall % | Citation coverage % | Gold citation precision % | "
           "Context tokens | Total tokens in | $/query | p50 latency s |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k in keys:
        rows = groups[k]
        m = aggregate(rows)
        acc, lo, hi = bootstrap_ci([r["correct"] for r in rows])
        md.append(f"| {k[0]} | {_budget_label(k[1])} | {m['n']} | {_fmt(acc, True)} "
                  f"[{_fmt(lo, True)}–{_fmt(hi, True)}] | {_fmt(m['task_avg_accuracy'], True)} | "
                  f"{_fmt(m['abstention_accuracy'], True)} | {_fmt(m['ev_session_recall'], True)} | "
                  f"{_fmt(m['citation_coverage'], True)} | {_fmt(m['cite_prec_session'], True)} | "
                  f"{_fmt(m['context_tokens'])} | {_fmt(m['tokens_in'])} | "
                  f"{m['usd']:.4f} | {_fmt((m['latency_p50'] or 0) / 1000, nd=2)} |")

    # ------------------------------------------------------------- per type
    md += ["", "## Accuracy by question type (%)", "",
           "| System | Budget | " + " | ".join(TYPES) + " | abstention |",
           "|---|---|" + "---|" * (len(TYPES) + 1)]
    for k in keys:
        m = aggregate(groups[k])
        md.append(f"| {k[0]} | {_budget_label(k[1])} | "
                  + " | ".join(_fmt(m["per_type"][t], True) for t in TYPES)
                  + f" | {_fmt(m['abstention_accuracy'], True)} |")

    # ------------------------------------------------------------ significance
    ref_key = (ref, main_b)
    if ref_key in groups:
        ref_rows = {r["qid"]: r for r in groups[ref_key]}
        comps, raw_p = {}, {}
        for k in keys:
            if k == ref_key or k[0] == "O":
                continue
            other = {r["qid"]: r for r in groups[k]}
            common = sorted(set(ref_rows) & set(other))
            if not common:
                continue
            a = [ref_rows[q]["correct"] for q in common]
            b = [other[q]["correct"] for q in common]
            n10, n01, p = mcnemar_exact(a, b)
            d, dlo, dhi = paired_diff_ci([float(x) for x in a], [float(x) for x in b])
            label = f"{k[0]}@{_budget_label(k[1])}"
            comps[label] = (len(common), n10, n01, d, dlo, dhi)
            raw_p[label] = p
        adj = holm(raw_p)
        md += ["", f"## {ref}@{_budget_label(main_b)} vs each system (paired, same questions)", "",
               "| Compared with | n | Ledger right, other wrong | Other right, Ledger wrong | "
               "Accuracy difference, points [95% CI] | McNemar p | Holm-adjusted p |",
               "|---|---|---|---|---|---|---|"]
        for label, (n, n10, n01, d, dlo, dhi) in comps.items():
            md.append(f"| {label} | {n} | {n10} | {n01} | {100 * d:+.1f} "
                      f"[{100 * dlo:+.1f}, {100 * dhi:+.1f}] | {raw_p[label]:.3g} | "
                      f"{adj[label]:.3g} |")

    # ---------------------------------------------------------------- failures
    if ref_key in groups:
        stages = defaultdict(list)
        for r in groups[ref_key]:
            if r["correct"]:
                continue
            rec = r.get("ev_session_recall")
            if r["abstention"]:
                stage = "answered an unanswerable question"
            elif r["abstain"] and (rec or 0) > 0:
                stage = "abstained although evidence was in context"
            elif rec is None:
                stage = "no gold evidence labels"
            elif rec == 0:
                stage = "retrieval: no gold session reached the context"
            elif rec < 1:
                stage = "partial retrieval: some gold sessions missing"
            elif r["debug"].get("verify", {}).get("dropped"):
                stage = "reading/verification: evidence present, claims dropped"
            else:
                stage = "reading: evidence present, answer wrong"
            stages[stage].append(r)
        fl = [f"# Failure attribution: {ref}@{_budget_label(main_b)}", "",
              "| Stage | Count | Question ids |", "|---|---|---|"]
        for st, rs in sorted(stages.items(), key=lambda kv: -len(kv[1])):
            fl.append(f"| {st} | {len(rs)} | {', '.join(r['qid'] for r in rs[:12])}"
                      f"{' …' if len(rs) > 12 else ''} |")
        (out / "failures.md").write_text("\n".join(fl) + "\n", encoding="utf-8", newline="\n")
        md += ["", "## Where the reference system fails", ""] + fl[2:]

    # ------------------------------------------------------- budget sweep plot
    by_sys = defaultdict(dict)
    for (s, b), rows in groups.items():
        if b is not None:
            by_sys[s][b] = aggregate(rows)
    sweep = {s: v for s, v in by_sys.items() if len(v) >= 2}
    if sweep:
        _plot_sweep(sweep, groups, out / "accuracy_vs_budget.png", order)
        md += ["", "## Accuracy vs context budget", "", "![accuracy vs budget](accuracy_vs_budget.png)"]

    # ------------------------------------------------------- selective answering
    try:
        from .results import load_judged
        from .selective import section

        ref_sys = [s for s in order if s == cfg.get("reference", "L") or s.startswith("L")]
        sel_md, curves = section(load_judged(run_dir), ref_sys, cfg.get("main_budget"))
        if sel_md:
            md += sel_md
            _plot_risk(curves, out / "risk_coverage.png")
            md += ["", "![risk-coverage](risk_coverage.png)"]
    except Exception as e:  # analysis must never block the main report
        md += ["", f"(selective-answering analysis skipped: {e!r})"]

    (out / "README.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")

    # ------------------------------------------------- per-question CSV + hyps
    with (out / "per_question.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["system", "budget", "qid", "qtype", "abstention", "correct", "abstain",
                    "ev_session_recall", "cite_prec_session", "context_tokens", "usd"])
        for (s, b), rows in sorted(groups.items(), key=lambda kv: str(kv[0])):
            for r in rows:
                w.writerow([s, b, r["qid"], r["qtype"], r["abstention"], r["correct"],
                            r["abstain"], r.get("ev_session_recall"), r.get("cite_prec_session"),
                            r["context_tokens"], r["usd"]])
    hyp = out / "hyp"
    hyp.mkdir(exist_ok=True)
    for (s, b), rows in groups.items():
        with (hyp / f"{s}_{_budget_label(b)}.jsonl").open("w", encoding="utf-8", newline="\n") as f:
            for r in rows:
                f.write(json.dumps({"question_id": r["qid"], "hypothesis": r["text"]}) + "\n")
    print(f"report: {out}/README.md")
    return out


def _save_png(fig, path: Path) -> None:
    """Write the figure unless the file already holds the same picture. PNG compression
    differs between platforms, so a rebuild would otherwise rewrite identical plots."""
    import io

    from PIL import Image, ImageChops

    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=SURFACE)
    if path.exists():
        with Image.open(path) as old, Image.open(io.BytesIO(buf.getvalue())) as new:
            a, b = old.convert("RGBA"), new.convert("RGBA")
            if a.size == b.size and ImageChops.difference(a, b).getbbox() is None:
                return
    path.write_bytes(buf.getvalue())


def _plot_risk(curves: dict, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(7.2, 4.2), dpi=160)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    for i, (s, r) in enumerate(curves.items()):
        n = r["n"]
        xs = [100 * k / n for k in range(1, n + 1)]
        ax.plot(xs, [100 * (1 - x) for x in r["risks"]], color=PALETTE[i % len(PALETTE)],
                lw=2, label=f"{s} (AURC {r['aurc']:.3f})")
    ax.set_xlabel("Coverage: share of answered questions kept (%)", color=INK2, fontsize=9.5)
    ax.set_ylabel("Accuracy of kept answers (%)", color=INK2, fontsize=9.5)
    ax.set_xlim(0, 100)
    ax.grid(color=GRID, lw=0.8)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color(AXIS)
    ax.tick_params(colors=INK2, labelsize=8.5)
    ax.legend(frameon=False, fontsize=8.5, labelcolor=INK2)
    ax.set_title("Most confident answers first", color=INK, fontsize=11, loc="left")
    fig.tight_layout()
    _save_png(fig, path)
    plt.close(fig)


def _plot_sweep(sweep: dict, groups: dict, path: Path, order: list[str]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(7.2, 4.2), dpi=160)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    names = sorted(sweep, key=lambda s: order.index(s) if s in order else 99)
    for i, s in enumerate(names):
        pts = sorted(sweep[s].items())
        xs = [b for b, _ in pts]
        ys = [100 * m["accuracy"] for _, m in pts]
        color = PALETTE[i % len(PALETTE)]
        ax.plot(xs, ys, color=color, lw=2, marker="o", ms=5, label=s,
                markeredgecolor=SURFACE, markeredgewidth=1.5)
        ax.annotate(s, (xs[-1], ys[-1]), xytext=(6, 0), textcoords="offset points",
                    va="center", fontsize=9, color=INK2)
    full = [(s, rows) for (s, b), rows in groups.items() if b is None and s != "O"]
    for s, rows in full:
        acc = 100 * sum(r["correct"] for r in rows) / len(rows)
        ax.axhline(acc, color=MUTED, lw=1, ls=(0, (4, 3)))
        ax.annotate(f"{s} full context", (ax.get_xlim()[0], acc), xytext=(4, 4),
                    textcoords="offset points", fontsize=8.5, color=INK2)
    ax.set_xscale("log", base=2)
    ax.set_xlabel("Context budget (tokens)", color=INK2, fontsize=9.5)
    ax.set_ylabel("Accuracy (%)", color=INK2, fontsize=9.5)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.tick_params(colors=MUTED, labelsize=8.5)
    for sp in ["top", "right"]:
        ax.spines[sp].set_visible(False)
    for sp in ["left", "bottom"]:
        ax.spines[sp].set_color(AXIS)
    ax.legend(frameon=False, fontsize=8.5, labelcolor=INK2, loc="lower right")
    ax.set_title("Accuracy at each context budget", loc="left", fontsize=11, color=INK)
    fig.tight_layout()
    _save_png(fig, path)
    plt.close(fig)


if __name__ == "__main__":
    from .run import build_any_report  # grouped runs (BEAM, FactConsolidation, stress) too
    build_any_report(Path(sys.argv[1]))
