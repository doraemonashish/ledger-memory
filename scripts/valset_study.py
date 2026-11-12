"""What the runs already made say about validation sets and about choosing questions.

    uv run python scripts/valset_study.py        # writes results/valset/README.md, $0

Everything here is recomputed from the raw outputs committed under runs/; no model is
called. Five questions:
  1. How much of the LongMemEval-S test set still separates good systems?
  2. Did decisions taken on the development questions hold on the test questions?
  3. Does the judge model used during development change the conclusions?
  4. Can a small subset chosen from earlier results stand in for the full test set?
  5. How many paired questions does a difference of a given size need?
"""

from __future__ import annotations

import json
import math
import os
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from ledger.config import repo_root
from memeval.data import load_longmemeval
from memeval.stats import mcnemar_exact

ROOT = repo_root()
RUNS = Path(os.environ.get("LEDGER_RUNS_DIR", ROOT / "runs"))
OUT = Path(os.environ.get("LEDGER_RESULTS_DIR", ROOT / "results")) / "valset"
BUDGET = 8000
STRONG = 0.59          # accuracy at or above which a system counts as strong (B6 and up)
SEED = 2026
DRAWS = 300


def correct(run: str, judge: str | None = None) -> dict[str, dict[str, bool]]:
    """{system: {qid: correct}} at the main budget (or unbudgeted), latest configuration of
    each system, scored by `judge` when given."""
    d = RUNS / run
    answers = [json.loads(x) for x in (d / "answers.jsonl").read_text(encoding="utf-8").splitlines()
               if x.strip()]
    latest = {a["system"]: a["config_hash"] for a in answers}
    out: dict[str, dict[str, bool]] = defaultdict(dict)
    for line in (d / "judge.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        j = json.loads(line)
        if j["budget"] not in (BUDGET, None) or j["config_hash"] != latest.get(j["system"]):
            continue
        if judge and j["judge_model"] != judge:
            continue
        out[j["system"]][j["qid"]] = bool(j["correct"])
    return dict(out)


def acc(x: dict[str, bool], ids=None) -> float:
    ids = list(x) if ids is None else ids
    return float(np.mean([x[i] for i in ids]))


def paired(a: dict[str, bool], b: dict[str, bool]) -> dict:
    ids = sorted(set(a) & set(b))
    n10, n01, p = mcnemar_exact([a[i] for i in ids], [b[i] for i in ids])
    return {"n": len(ids), "diff": 100 * (n10 - n01) / len(ids), "won": n10, "lost": n01, "p": p}


def _rounded(x):
    """Floats to 6 decimals: the least-squares fits differ in the last digits between
    machines, and the file should not."""
    if isinstance(x, float):
        return round(x, 6)
    if isinstance(x, dict):
        return {k: _rounded(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_rounded(v) for v in x]
    if isinstance(x, np.generic):
        return _rounded(x.item())
    return x


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    qtype = {q.qid: q.stratum for q in load_longmemeval(ROOT / "data/raw/longmemeval_s_cleaned.json")}
    md = ["# Validation sets and choosing questions: what the existing runs say", "",
          "Recomputed from the committed raw outputs in `runs/` by `scripts/valset_study.py`; "
          "no model calls. Accuracy is at the 8k budget (B1 and O unbudgeted).", ""]
    metrics: dict = {}

    # ---------------------------------------------------------------- 1. saturation
    test = {}
    for s, x in correct("main_test").items():
        test[s] = x
    for s, x in correct("ablations").items():
        if s != "L":
            test[s] = x
    for s, x in correct("reader_gpt4o").items():
        test[f"{s} (gpt-4o reader)"] = x
    ids = sorted(test["L"])
    strong = sorted(s for s in test if acc(test[s], ids) >= STRONG)
    n_right = {i: sum(test[s][i] for s in strong) for i in ids}
    every = [i for i in ids if n_right[i] == len(strong)]
    none = [i for i in ids if n_right[i] == 0]
    by_type = defaultdict(Counter)
    for i in ids:
        k = "all" if n_right[i] == len(strong) else "none" if n_right[i] == 0 else "split"
        by_type[qtype[i]][k] += 1
    lb4 = paired(test["L"], test["B4"])
    metrics["saturation"] = {"systems": len(test), "strong": strong, "questions": len(ids),
                             "all_right": len(every), "none_right": len(none),
                             "by_type": {t: dict(c) for t, c in by_type.items()},
                             "L_vs_B4": lb4}
    md += ["## 1. How much of the test set still separates good systems", "",
           f"{len(test)} system variants were scored on the same {len(ids)} test questions. "
           f"{len(strong)} of them reach {STRONG:.0%} or more (B6 and up). "
           f"**{len(every)} questions ({len(every) / len(ids):.0%}) are answered right by every "
           f"one of these {len(strong)}**, and {len(none)} by none of them, so "
           f"{len(ids) - len(every) - len(none)} questions carry all the information about "
           "how strong systems differ.", "",
           "| Question type | Right for all | Split | Right for none |", "|---|---|---|---|"]
    for t in sorted(by_type):
        c = by_type[t]
        md.append(f"| {t} | {c['all']} | {c['split']} | {c['none']} |")
    md += ["", f"Ledger and hybrid retrieval (B4), the two best systems with an 8k budget, give "
               f"different verdicts on only **{lb4['won'] + lb4['lost']} of {lb4['n']}** "
               f"questions (Ledger right {lb4['won']}, B4 right {lb4['lost']}); the paired test "
               "reads nothing else.", ""]

    # --------------------------------------------------------- 2. dev -> test transfer
    dev = correct("keep_dev")
    rows = []
    for s in sorted(dev):
        if s.startswith("L-") and s in test:
            d_eff = 100 * (acc(dev[s]) - acc(dev["L"]))
            t_eff = 100 * (acc(test[s], ids) - acc(test["L"], ids))
            rows.append((s, d_eff, t_eff))
    agree = sum(1 for _, a, b in rows if np.sign(a) == np.sign(b))
    r = float(np.corrcoef([a for _, a, _ in rows], [b for _, _, b in rows])[0, 1])
    without = [(a, b) for s, a, b in rows if s != "L-facts"]
    r_wo = float(np.corrcoef(*zip(*without))[0, 1]) if len(without) > 2 else float("nan")
    metrics["ablation_transfer"] = {"rows": rows, "sign_agree": agree, "corr": r,
                                    "corr_without_facts": r_wo}
    md += ["## 2. Did decisions taken on development questions hold on test?", "",
           "Each Ledger component was switched off in turn, first on the 50 development "
           "questions (gpt-4o-mini judge), later on the 150 test questions (gpt-4o judge). "
           "Effect = accuracy without the component minus full Ledger, in points.", "",
           "| Switched off | Dev (50) | Test (150) | Same sign |", "|---|---|---|---|"]
    for s, a, b in rows:
        md.append(f"| {s} | {a:+.1f} | {b:+.1f} | {'yes' if np.sign(a) == np.sign(b) else 'no'} |")
    md += ["", f"The signs agree for {agree} of {len(rows)} components. The correlation is "
               f"{r:.2f}, but it comes from the one large effect (facts): without it, "
               f"{r_wo:.2f}. Only effects of about ten points or more were visible on 50 "
               "questions; everything smaller was noise there.", ""]

    ch = correct("changes_dev")
    ch2 = correct("changes_dev2")
    dev_pool = {"L": {**ch["L"], **ch2["L"]}, "L+dates": {**ch["L+dates"], **ch2["L+dates"]}}
    t2 = correct("test2")
    ct = correct("changes_test")
    seen = [("development pool (dev + dev2)", paired(dev_pool["L+dates"], dev_pool["L"])),
            ("test2 (frozen, run once)", paired(t2["L+dates"], t2["L"])),
            ("first test set", paired(ct["L+dates"], ct["L"]))]
    metrics["dates_change"] = {k: v for k, v in seen}
    md += ["The later change kept on development (dates shown with their distance from the "
           "question date, `L+dates`), checked on two test sets:", "",
           "| Questions | n | L+dates right, L wrong | L right, L+dates wrong | Net, points | p |",
           "|---|---|---|---|---|---|"]
    for name, p in seen:
        md.append(f"| {name} | {p['n']} | {p['won']} | {p['lost']} | {p['diff']:+.1f} | "
                  f"{p['p']:.2f} |")
    md += ["", "A gain that looked real on development (p = "
               f"{seen[0][1]['p']:.2f}) did not reproduce. Small changes need far more "
               "questions than a 50- or 100-question development set has (section 5).", ""]

    # ---------------------------------------------------------------- 3. the judge
    mini = correct("changes_dev2")
    big = correct("dev2_gpt4o_judge")
    common = sorted(set(mini["L"]) & set(big["L"]))
    agree_j = np.mean([mini[s][i] == big[s][i] for s in ("L", "B4") for i in common
                       if i in mini[s] and i in big[s]])
    gap_mini = 100 * (acc(mini["L"], common) - acc(mini["B4"], common))
    gap_big = 100 * (acc(big["L"], common) - acc(big["B4"], common))
    metrics["judge"] = {"n": len(common), "agreement": float(agree_j),
                        "gap_mini": gap_mini, "gap_4o": gap_big}
    md += ["## 3. Does the development judge change the conclusion?", "",
           f"The same dev2 answers ({len(common)} questions, L and B4) were scored by both "
           f"judges. They agree on {agree_j:.0%} of verdicts, yet the gap between the two "
           f"systems moves from {gap_mini:+.1f} points (gpt-4o-mini) to {gap_big:+.1f} "
           "(gpt-4o). A cheaper judge on the validation set is a different measuring "
           "instrument, not a noisier copy of the test judge.", ""]

    # ------------------------------------------------------- 4. choosing questions
    names = strong
    M = np.array([[test[s][i] for i in ids] for s in names], dtype=float)
    full = M.mean(axis=1)
    strata = np.array([qtype[i] for i in ids])
    family = ["ledger" if s.startswith("L") else "other" for s in names]
    rng = np.random.default_rng(SEED)

    def stratified(k: int) -> np.ndarray:
        picks = []
        for t in sorted(set(strata)):
            where = np.flatnonzero(strata == t)
            n = max(1, round(k * len(where) / len(ids)))
            picks += list(rng.choice(where, size=min(n, len(where)), replace=False))
        return np.array(picks[:k])

    def predict(sub: np.ndarray, train: list[int], held: int) -> float:
        x = M[train][:, sub].mean(axis=1)
        y = full[train]
        if np.ptp(x) == 0:
            return float(y.mean())
        a, b = np.polyfit(x, y, 1)
        return float(a * M[held, sub].mean() + b)

    def splits(kind: str):
        """(systems used to choose and calibrate, systems estimated)"""
        if kind == "system":
            return [([j for j in range(len(names)) if j != h], [h]) for h in range(len(names))]
        return [([j for j in range(len(names)) if family[j] != f],
                 [j for j in range(len(names)) if family[j] == f]) for f in ("ledger", "other")]

    def order_kept(est: dict[int, float], min_gap: float = 0.03) -> float:
        pairs = [(a, b) for a in est for b in est if a < b and abs(full[a] - full[b]) >= min_gap]
        return float(np.mean([np.sign(est[a] - est[b]) == np.sign(full[a] - full[b])
                              for a, b in pairs])) if pairs else float("nan")

    table4 = []
    for kind in ("system", "family"):
        for k in (20, 30, 50, 80):
            e_d, e_r, e_raw, est_d, est_r = [], [], [], {}, defaultdict(list)
            for train, held in splits(kind):
                disc = np.argsort(-M[train].var(axis=0), kind="stable")[:k]
                draws = [stratified(k) for _ in range(DRAWS // 10)]
                for h in held:
                    est_d[h] = predict(disc, train, h)
                    e_d.append(abs(est_d[h] - full[h]))
                    e_raw.append(abs(M[h, disc].mean() - full[h]))
                    rs = [predict(d, train, h) for d in draws]
                    e_r.append(float(np.mean([abs(x - full[h]) for x in rs])))
                    est_r[h] = rs
            keep_r = float(np.mean([order_kept({h: v[t] for h, v in est_r.items()})
                                    for t in range(DRAWS // 10)]))
            table4.append({"held_out": kind, "k": k, "chosen": 100 * float(np.mean(e_d)),
                           "random": 100 * float(np.mean(e_r)),
                           "chosen_raw": 100 * float(np.mean(e_raw)),
                           "order_chosen": order_kept(est_d), "order_random": keep_r})
    metrics["subset_choice"] = table4
    md += ["## 4. Can a subset chosen from earlier results stand in for the test set?", "",
           f"The {len(names)} strong systems were scored on all {len(ids)} questions. Hide "
           "some systems; choose k questions using only the visible ones; estimate each "
           "hidden system's full accuracy from its score on those k, through a line fitted on "
           "the visible systems (subset score to full score). Two ways of hiding: one system "
           "at a time (the others include near-copies of it), or a whole family at a time "
           "(all Ledger variants, or all the other systems), which is closer to meeting a "
           "new kind of system. \"Chosen\" = the k questions with the largest spread of "
           "results among the visible systems; \"random\" = stratified by question type, "
           f"averaged over {DRAWS // 10} draws. Errors are mean absolute errors in points; "
           "\"order kept\" = share of hidden-system pairs at least 3 points apart whose "
           "order the estimates get right.", "",
           "| Hidden | k | Chosen | Random | Chosen, raw score | Order kept, chosen | "
           "Order kept, random |", "|---|---|---|---|---|---|---|"]
    for r in table4:
        md.append(f"| one {r['held_out']} | {r['k']} | {r['chosen']:.1f} | {r['random']:.1f} | "
                  f"{r['chosen_raw']:.1f} | {r['order_chosen']:.0%} | {r['order_random']:.0%} |")
    fam50 = next(r for r in table4 if r["held_out"] == "family" and r["k"] == 50)
    md += ["", "Choosing questions from earlier results does help, under one condition: the "
               "subset's score has to be mapped back through systems that were scored on the "
               "full set. With that mapping, 50 chosen questions estimate a hidden family's "
               f"accuracy to {fam50['chosen']:.1f} points against {fam50['random']:.1f} for a "
               "random stratified 50. Read raw, the same questions are "
               f"{fam50['chosen_raw']:.0f} points off, because they are the hard ones. So a "
               "chosen subset is a good *validation* instrument (cheap, calibrated against "
               "the full set) and a poor *test* (its raw score means little on its own).",
           "",
           "Two limits. All these systems share one reader model and one retrieval stack, so "
           "\"a new family\" here is still close kin; and the subset can only reflect "
           "failures the earlier systems already showed. Failure modes nobody has hit yet "
           "need questions designed for them, which is what the stress tests are.", ""]

    # ----------------------------------------------------------------- 5. power
    psi = (lb4["won"] + lb4["lost"]) / lb4["n"]
    pw = []
    for d in (3, 5, 8, 10, 15):
        dd = d / 100
        n = ((1.96 * math.sqrt(psi) + 0.84 * math.sqrt(max(psi - dd * dd, 1e-9))) / dd) ** 2
        pw.append((d, math.ceil(n)))
    metrics["power"] = {"discordant_share": psi, "n_for_points": pw}
    md += ["## 5. How many questions a difference needs", "",
           f"For a paired comparison with the discordance seen between L and B4 "
           f"({psi:.2f} of questions), the number of questions for 80% power at a two-sided "
           "5% level (McNemar, normal approximation):", "",
           "| Difference, points | Questions needed |", "|---|---|"]
    md += [f"| {d} | {n:,} |" for d, n in pw]
    md += ["", "LongMemEval-S has 500 questions and 450 of them are already used by the two "
               "splits here. A three-point difference cannot be settled on it at all.", "",
           "## What the new evaluation does with this", "",
           "- **Build set, then a frozen test, per benchmark.** Build sets (`*_build` configs) "
           "are for reading items and checking adapters; nothing is tuned on them. Test "
           "configs refuse to run until the tag `hard-frozen` exists.",
           "- **Chosen subsets are calibrated, never read raw.** For the external benchmarks no "
           "earlier results exist to choose from, so their subsets are chosen by design (one "
           "BEAM conversation per subject category) and checked against the rest of the "
           "pool, scored cheaply with retrieval only.",
           "- **New failure modes get designed questions.** Stress tests vary one factor at a "
           "time on the same history (paired levels), so a level effect is measured within "
           "a history and needs far fewer questions than a between-question comparison.",
           "- **Predictions written before the run** sit in each test config, and the report "
           "states which held.",
           "- **The benchmark's own judge** is used for BEAM (as in its released code), and "
           "most stress answers are scored by rule, so the judge's influence is reported "
           "(`Scored by rule %`)."]
    (OUT / "README.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    (OUT / "metrics.json").write_text(json.dumps(_rounded(metrics), indent=2, default=float)
                                      + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {OUT / 'README.md'}")


if __name__ == "__main__":
    main()
