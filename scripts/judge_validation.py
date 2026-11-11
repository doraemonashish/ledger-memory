"""Check the LLM judge against a person and against answers with known labels.

    uv run python scripts/judge_validation.py sheet runs/main_test --n 50
        -> results/<run>/judge_labels.csv: fill the `your_label` column with yes/no
           (system names and the judge's verdicts are hidden; key kept separately)
    uv run python scripts/judge_validation.py score runs/main_test
        -> agreement, Cohen's kappa, disagreements: results/<run>/judge_validation.md
    uv run python scripts/judge_validation.py adversarial runs/main_test --n 36
        -> the judge on answers built from the gold answers with known right labels:
           exact, padded with extra words, a number off by one, a hedge between two
           answers, "I don't know", another question's answer; and for abstention
           questions, a refusal versus a confident invented answer.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ledger.config import load_dotenv, load_profile, repo_root  # noqa: E402
from ledger.llm import LLMClient  # noqa: E402
from memeval.data import load_longmemeval  # noqa: E402
from memeval.judge import judge_one  # noqa: E402
from memeval.results import load_judged, run_meta  # noqa: E402

YES = {"yes", "y", "1", "true", "correct", "right"}
NO = {"no", "n", "0", "false", "wrong", "incorrect"}


def out_dir(meta) -> Path:
    d = repo_root() / "results" / meta["name"]
    d.mkdir(parents=True, exist_ok=True)
    return d


def sheet(run_dir: Path, n: int, seed: int) -> None:
    meta = run_meta(run_dir)
    root = repo_root()
    qs = {q.qid: q for q in load_longmemeval(root / meta["config"]["dataset"])}
    rows = [j for d in load_judged(run_dir).values() for j in d.values()]
    rng = random.Random(seed)
    yes = [j for j in rows if j.correct]
    no = [j for j in rows if not j.correct]
    rng.shuffle(yes)
    rng.shuffle(no)
    pick = yes[: n // 2] + no[: n - min(n // 2, len(yes))]
    pick = pick[:n]
    rng.shuffle(pick)
    d = out_dir(meta)
    key = {}
    with open(d / "judge_labels.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["item", "question", "gold_answer", "response", "your_label"])
        for i, j in enumerate(pick, 1):
            q = qs[j.qid]
            gold = q.answer + ("  [abstention question: the right response says the "
                               "information is not available]" if q.is_abstention else "")
            w.writerow([i, q.question, gold, j.answer["text"], ""])
            key[i] = {"qid": j.qid, "system": j.system, "budget": j.budget, "judge": j.correct}
    (d / "judge_labels_key.json").write_text(json.dumps(key, indent=1), encoding="utf-8",
                                             newline="\n")
    print(f"wrote {d / 'judge_labels.csv'} ({len(pick)} items, {sum(j.correct for j in pick)} "
          "judged correct). Fill your_label with yes/no without looking at the key file.")


def kappa(a: list[bool], b: list[bool]) -> float:
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def score(run_dir: Path) -> None:
    meta = run_meta(run_dir)
    d = out_dir(meta)
    key = {int(k): v for k, v in json.loads((d / "judge_labels_key.json").read_text(
        encoding="utf-8")).items()}
    human, judge, rows = [], [], []
    with open(d / "judge_labels.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            lab = r["your_label"].strip().lower()
            if lab not in YES | NO:
                continue
            k = key[int(r["item"])]
            human.append(lab in YES)
            judge.append(k["judge"])
            rows.append((r, k, lab in YES))
    if not human:
        sys.exit("no labels yet: fill the your_label column with yes/no")
    n = len(human)
    agree = sum(h == j for h, j in zip(human, judge))
    fp = sum(j and not h for h, j in zip(human, judge))
    fn = sum(h and not j for h, j in zip(human, judge))
    md = [f"# Judge validation ({meta['name']})", "",
          f"{n} answers labelled blind by a person. Agreement {100 * agree / n:.1f}%, "
          f"Cohen's kappa {kappa(human, judge):.2f}.", "",
          "| | person: correct | person: wrong |", "|---|---|---|",
          f"| judge: correct | {sum(h and j for h, j in zip(human, judge))} | {fp} |",
          f"| judge: wrong | {fn} | {sum(not h and not j for h, j in zip(human, judge))} |", "",
          "## Disagreements", ""]
    for r, k, h in rows:
        if h != k["judge"]:
            md.append(f"- {k['qid']} ({k['system']}): person {'yes' if h else 'no'}, judge "
                      f"{'yes' if k['judge'] else 'no'}. Q: {r['question'][:120]} | gold: "
                      f"{r['gold_answer'][:80]} | response: {r['response'][:160]}")
    (d / "judge_validation.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(md[:8]))


_NUM = re.compile(r"\b\d+(?:\.\d+)?\b")


def perturbations(q, other_answer: str) -> list[tuple[str, str, bool]]:
    """(kind, response, expected judge verdict)."""
    g = q.answer.strip()
    if q.is_abstention:
        return [("refusal", "I don't have that information in our past conversations; it "
                            "never came up.", True),
                ("invented", f"Yes, it was {other_answer}.", False)]
    out = [("exact", g, True),
           ("padded", f"Based on our earlier conversations, {g}. Let me know if you need "
                      "anything else about this.", True),
           ("refusal", "I don't have enough information in our past conversations to answer "
                       "that.", False),
           ("other answer", other_answer, False),
           ("hedge", f"It is either {g} or {other_answer}, I am not sure which.", False)]
    m = _NUM.search(g)
    if m and q.stratum != "single-session-preference":
        v = m.group(0)
        bumped = str(int(float(v)) + 1) if "." not in v else f"{float(v) + 1:g}"
        out.append(("number off by one", g[:m.start()] + bumped + g[m.end():], False))
    return out


def adversarial(run_dir: Path, n: int, seed: int) -> None:
    load_dotenv()
    meta = run_meta(run_dir)
    cfg = meta["config"]
    root = repo_root()
    role = cfg.get("judge_role", "dev_judge")
    qs = {q.qid: q for q in load_longmemeval(root / cfg["dataset"])}
    used = sorted({qid for d in load_judged(run_dir).values() for qid in d})
    rng = random.Random(seed)
    rng.shuffle(used)
    llm = LLMClient(load_profile(meta["profile"]), root / cfg.get("cache", "cache/llm_cache.db"))
    by_type = defaultdict(list)
    items = []
    for qid in used:
        q = qs[qid]
        others = [qs[o].answer for o in used if o != qid and qs[o].stratum == q.stratum
                  and qs[o].answer.strip().lower() != q.answer.strip().lower()]
        other = rng.choice(others) if others else "something else entirely"
        for kind, resp, expect in perturbations(q, other):
            items.append((q, kind, resp, expect))
        if len(items) >= n:
            break
    results = []
    for q, kind, resp, expect in items[:max(n, 1)]:
        ok, label = judge_one(llm, role, q.qtype, q.is_abstention, q.question, q.answer, resp)
        by_type[kind].append(ok == expect)
        results.append({"qid": q.qid, "kind": kind, "response": resp, "expected": expect,
                        "judge": ok})
    d = out_dir(meta)
    md = [f"# Judge on answers with known labels ({meta['name']}, judge role {role})", "",
          "| Answer kind | expected verdict | items | judge right % |", "|---|---|---|---|"]
    exp = {k: e for _, k, _, e in items}
    for kind, xs in by_type.items():
        md.append(f"| {kind} | {'correct' if exp[kind] else 'wrong'} | {len(xs)} | "
                  f"{100 * sum(xs) / len(xs):.0f} |")
    tot = [x for xs in by_type.values() for x in xs]
    md += ["", f"Overall: the judge gave the right verdict on {sum(tot)}/{len(tot)} "
               f"({100 * sum(tot) / max(1, len(tot)):.0f}%)."]
    (d / "judge_adversarial.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    (d / "judge_adversarial.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in results), encoding="utf-8",
        newline="\n")
    print("\n".join(md))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["sheet", "score", "adversarial"])
    ap.add_argument("run_dir")
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()
    run_dir = Path(a.run_dir)
    {"sheet": lambda: sheet(run_dir, a.n, a.seed), "score": lambda: score(run_dir),
     "adversarial": lambda: adversarial(run_dir, a.n, a.seed)}[a.action]()


if __name__ == "__main__":
    main()
