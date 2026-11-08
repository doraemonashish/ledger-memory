"""Behaviour tests: small hand-written histories, each aimed at one memory skill, checked
automatically (expected words in the answer, abstention, and which session is cited).

    uv run python scripts/scenario_check.py --profile ollama            # Ledger only
    uv run python scripts/scenario_check.py --profile ollama --variants all
    uv run python scripts/scenario_check.py --only injection,temporal

Variants: L = full Ledger; L-A1 = no extracted facts (rounds only); raw = every Ledger
component off (plain hybrid retrieval + the same reader), i.e. what the memory layer adds.
Each scenario gets a fresh store; model calls are cached, so reruns are fast and free.
Writes out/scenarios/<profile>/report.md and report.json.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rich.console import Console
from rich.markup import escape
from rich.table import Table

from ledger.config import load_dotenv, load_profile, repo_root
from ledger.llm import LLMClient
from ledger.memory import ABLATIONS, Ledger, LedgerConfig
from ledger.store import Store
from ledger.temporal import parse_date
from ledger.types import Session, Turn

VARIANTS = {
    "L": {},
    **ABLATIONS,
    "raw": {"use_facts": False, "use_time": False, "use_supersession": False,
            "use_verifier": False, "use_query_analysis": False, "use_programs": False,
            "use_provenance": False},
}
console = Console()


def load_scenarios(only: set[str] | None) -> list[dict]:
    out = []
    for p in sorted((repo_root() / "demo" / "scenarios").glob("*.json")):
        sc = json.loads(p.read_text(encoding="utf-8"))
        if not only or sc["name"] in only:
            out.append(sc)
    return out


def check(q: dict, a) -> dict:
    text = a.text.lower()
    kept = [c for c in a.claims if c.verdict != "dropped"]
    cited_sessions = {c.split(":")[0] for cl in kept for c in cl.cites}
    problems = []
    if q.get("any") and not any(w in text for w in q["any"]):
        problems.append(f"expected one of {q['any']}")
    for w in q.get("all", []):
        if w not in text:
            problems.append(f"missing '{w}'")
    for w in q.get("none", []):
        if w in text:
            problems.append(f"must not say '{w}'")
    if "abstain" in q and bool(a.abstain) != q["abstain"]:
        problems.append("should abstain" if q["abstain"] else "abstained wrongly")
    answer_ok = not problems
    cite_ok = None
    if q.get("cite"):
        cite_ok = all(s in cited_sessions for s in q["cite"])
        if not cite_ok:
            problems.append(f"should cite {q['cite']}, cited {sorted(cited_sessions) or 'nothing'}")
    return {"pass": answer_ok and cite_ok is not False, "answer_ok": answer_ok,
            "cite_ok": cite_ok, "problems": problems, "cited_sessions": sorted(cited_sessions)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default=None)
    ap.add_argument("--only", help="comma-separated scenario names")
    ap.add_argument("--variants", default="L",  # 'targeted': L everywhere + each scenario's "ablate"
                    help="comma-separated (L, raw, or any of " + ", ".join(ABLATIONS) + "); "
                         "'all' = L, L-facts, raw; 'new' = L and the three new features off")
    ap.add_argument("--budget", type=int, default=8000)
    args = ap.parse_args()
    load_dotenv()
    prof = load_profile(args.profile)
    targeted = args.variants == "targeted"
    variants = {"all": ["L", "L-facts", "raw"],
                "new": ["L", "L-programs", "L-provenance", "L-lexical"],
                "targeted": ["L"] + sorted(ABLATIONS)}.get(args.variants, args.variants.split(","))
    unknown = [v for v in variants if v not in VARIANTS]
    if unknown:
        sys.exit(f"unknown variants {unknown}; choose from {list(VARIANTS)}")
    root = repo_root()
    out_dir = root / "out" / "scenarios" / prof.name
    out_dir.mkdir(parents=True, exist_ok=True)
    llm = LLMClient(prof, root / "cache" / "llm_cache.db")
    scenarios = load_scenarios(set(args.only.split(",")) if args.only else None)
    rows, t_start = [], time.time()

    for sc in scenarios:
        db = out_dir / f"{sc['name']}.db"
        for suffix in ("", "-wal", "-shm"):
            Path(str(db) + suffix).unlink(missing_ok=True)
        store = Store(db)
        led = Ledger(store, llm, LedgerConfig())
        sessions = [(f"s{i + 1}", Session(f"{sc['name']}-s{i + 1}", parse_date(s["date"]),
                                          [Turn(t["role"], t["content"]) for t in s["turns"]]))
                    for i, s in enumerate(sc["sessions"])]
        console.print(f"[dim]{sc['name']}: building memory for {len(sessions)} sessions ...[/dim]")
        workers = 1 if prof.role("extractor").provider == "ollama" else 6
        st = led.ingest(sc["name"], sessions, workers=workers)
        if sc.get("other_user_sessions"):          # isolation: same store, another user
            other = [(f"s{i + 1}", Session(f"{sc['name']}-o{i + 1}", parse_date(s["date"]),
                                           [Turn(t["role"], t["content"]) for t in s["turns"]]))
                     for i, s in enumerate(sc["other_user_sessions"])]
            led.ingest(sc["name"] + "-other-user", other, workers=workers)
        console.print(f"[bold]{sc['name']}[/bold]: {len(sessions)} sessions, {st.facts} facts, "
                      f"{st.updates} updates, {st.seconds:.0f}s"
                      + (f"  [red]{len(st.errors)} extraction problems[/red]" if st.errors else ""))
        mine = ["L"] + [v for v in sc.get("ablate", []) if v in VARIANTS] if targeted else variants
        for q in sc["questions"]:
            for v in mine:
                cfg = replace(LedgerConfig(), **VARIANTS[v])
                t0 = time.time()
                try:
                    a = led.answer(sc["name"], q["q"], parse_date(q["date"]), budget=args.budget,
                                   config=cfg,
                                   as_of=parse_date(q["as_of"]) if q.get("as_of") else None)
                    res = check(q, a)
                    rec = {"scenario": sc["name"], "variant": v, "question": q["q"], **res,
                           "answer": a.text, "abstain": a.abstain,
                           "claims": [{"text": c.text, "cites": c.cites, "verdict": c.verdict}
                                      for c in a.claims],
                           "debug": {k: (a.debug or {}).get(k) for k in
                                     ("draft", "verify", "provenance_retry", "calc")},
                           "seconds": round(time.time() - t0, 1)}
                except Exception as e:  # keep going; a crash is a failure to report
                    rec = {"scenario": sc["name"], "variant": v, "question": q["q"],
                           "pass": False, "answer_ok": False, "cite_ok": None,
                           "problems": [f"error: {e!r}"[:200]], "answer": "", "claims": [],
                           "seconds": round(time.time() - t0, 1)}
                rows.append(rec)
                mark = "[green]PASS[/green]" if rec["pass"] else "[red]FAIL[/red]"
                console.print(f"  {mark} {escape('[' + v + ']')} {escape(q['q'])}\n      -> {escape(rec['answer'][:150])}"
                              + (f"\n      [yellow]{escape('; '.join(rec['problems']))}[/yellow]"
                                 if rec["problems"] else ""))
        store.close()

    variants = [v for v in variants if any(r["variant"] == v for r in rows)]
    table = Table(title=f"Scenario results ({prof.name})")
    table.add_column("scenario")
    for v in variants:
        table.add_column(v, justify="right")
    md = [f"# Scenario results ({prof.name})", "", "| scenario | " + " | ".join(variants) + " |",
          "|---|" + "---:|" * len(variants)]
    for sc in scenarios:
        cells = []
        for v in variants:
            rs = [r for r in rows if r["scenario"] == sc["name"] and r["variant"] == v]
            cells.append(f"{sum(r['pass'] for r in rs)}/{len(rs)}" if rs else "-")
        table.add_row(sc["name"], *cells)
        md.append(f"| {sc['name']} | " + " | ".join(cells) + " |")
    totals = []
    for v in variants:
        rs = [r for r in rows if r["variant"] == v]
        totals.append(f"{sum(r['pass'] for r in rs)}/{len(rs)}")
    table.add_row("[bold]total[/bold]", *totals)
    md.append("| **total** | " + " | ".join(totals) + " |")
    console.print(table)
    md += ["", "## Failures", ""]
    for r in rows:
        if not r["pass"]:
            md.append(f"- **{r['scenario']} [{r['variant']}]** {r['question']}  \n"
                      f"  answer: {r['answer'][:300]}  \n  problems: {'; '.join(r['problems'])}")
    (out_dir / "report.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    (out_dir / "report.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False),
                                         encoding="utf-8", newline="\n")
    console.print(f"{time.time() - t_start:.0f}s · report: {(out_dir / 'report.md').relative_to(root)}")


if __name__ == "__main__":
    main()
