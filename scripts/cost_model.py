"""What Ledger Sleeps would cost to run as a product, from the measured runs in this repo.

    uv run python scripts/cost_model.py              # prints the tables, writes results/cost_model.md

Every count comes from a stored run, with no model call and no network:

- reading: tokens per question and calls per question for each system on the two held-out
  end-to-end tests (runs/sleep_fresh_stress__e5, runs/sleep_fc_sample__e5), current config
  hashes only. Those runs used the local 7B reader; the prompts would be the same for
  gpt-4o-mini, so the token counts carry over (tokenizers differ by a few percent).
- ingestion: the extraction and linking calls of the main LongMemEval test ingest
  (runs/main_test/usage.jsonl, 7,093 sessions), priced with gpt-4o-mini.
- sleep: CPU seconds of the Ledger Sleeps pass (proj "main") over the 300 held-out
  LongMemEval histories (runs/sleep_heldout_lme_*/sleep.jsonl).
- storage: the median store size, printed (not written) when stores/stress exists.

Prices are USD per million tokens from configs/models.yaml (gpt-4o-mini and the gpt-4o
reader profile) and, for the CPU, an on-demand c7i.large (2 vCPU, $0.0892 an hour in
us-east-1); all are arguments. The usage scenarios at the end are assumptions, stated in
the table, not measurements.
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SYSTEMS = {"B4": "Hybrid retrieval", "L+": "Ledger", "LS": "Ledger Sleeps",
           "LS-recall": "LS-recall"}
RUNS = {"sleep_fresh_stress__e5": "stress fresh2 (84)",
        "sleep_fc_sample__e5": "FactConsolidation (100)"}
SLEEP_RUNS = ["sleep_heldout_lme_test__e5", "sleep_heldout_lme_test2__e5"]


def prices() -> dict:
    cfg = yaml.safe_load((ROOT / "configs/models.yaml").read_text(encoding="utf-8"))["profiles"]
    mini, big = cfg["openai"]["roles"]["reader"], cfg["openai_4o_reader"]["roles"]["reader"]
    return {"gpt-4o-mini": (mini["price_in"], mini["price_out"]),
            "gpt-4o": (big["price_in"], big["price_out"])}


def answers(run: str) -> dict[str, list[dict]]:
    """The current answer of each system to each question (latest row with the run's hash)."""
    run_dir = ROOT / "runs" / run
    hashes = json.loads((run_dir / "run.json").read_text(encoding="utf-8")).get(
        "system_hashes", {})
    rows: dict[tuple[str, str], dict] = {}
    with (run_dir / "answers.jsonl").open(encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if hashes.get(r["system"]) and r.get("config_hash") != hashes[r["system"]]:
                continue
            rows[(r["system"], r["qid"])] = r["answer"]
    out: dict[str, list[dict]] = defaultdict(list)
    for (system, _), a in rows.items():
        out[system].append(a)
    return out


def path(a: dict) -> str:
    d = a.get("debug") or {}
    if d.get("speculation"):
        return "draft"
    return "graph" if d.get("fast_path") else "read"


def reading(price: dict) -> list[dict]:
    rows = []
    for run, label in RUNS.items():
        got = answers(run)
        for system, name in SYSTEMS.items():
            a = got.get(system)
            if not a:
                continue
            tin = st.mean(x["usage"]["tokens_in"] for x in a)
            tout = st.mean(x["usage"]["tokens_out"] for x in a)
            calls = st.mean(x["usage"]["calls"] for x in a)
            graph = sum(path(x) == "graph" for x in a) / len(a)
            per_k = {m: 1000 * (tin * p_in + tout * p_out) / 1e6
                     for m, (p_in, p_out) in price.items()}
            rows.append({"test": label, "system": name, "n": len(a), "tokens_in": tin,
                         "tokens_out": tout, "calls": calls, "no_model_call": graph,
                         "usd_per_1k": per_k})
    return rows


def ingestion(price: dict) -> dict:
    tin = tout = n = 0
    with (ROOT / "runs/main_test/usage.jsonl").open(encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r["role"] != "extractor":
                continue
            tin += r["tokens_in"]
            tout += r["tokens_out"]
            n += r.get("tag") == "extract"
    p_in, p_out = price["gpt-4o-mini"]
    usd = (tin * p_in + tout * p_out) / 1e6
    return {"sessions": n, "tokens_in": tin / n, "tokens_out": tout / n, "usd": usd / n,
            "output_share": tout * p_out / (tin * p_in + tout * p_out)}


def sleep_seconds() -> list[float]:
    secs = []
    for run in SLEEP_RUNS:
        with (ROOT / "runs" / run / "sleep.jsonl").open(encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                if r.get("proj") == "main":
                    secs.append(r["seconds"])
    return secs


def store_mb() -> float | None:
    sizes = [p.stat().st_size for p in (ROOT / "stores/stress").glob("large-*.db")]
    return st.median(sizes) / 1e6 if sizes else None


def money(x: float) -> str:
    return f"${x:.4f}" if x < 0.1 else f"${x:.2f}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cpu-hour", type=float, default=0.0892,
                    help="USD an hour for the machine a sleep runs on (c7i.large on demand)")
    ap.add_argument("--out", default=str(ROOT / "results/cost_model.md"))
    args = ap.parse_args()
    price = prices()
    read = reading(price)
    ing = ingestion(price)
    secs = sleep_seconds()
    sleep_usd = st.median(secs) / 3600 * args.cpu_hour
    mb = store_mb()
    lines = ["# Cost model", "",
             "Written by `scripts/cost_model.py` from stored runs; see its docstring for the "
             "sources. Reader prices per million tokens in/out: gpt-4o-mini "
             f"${price['gpt-4o-mini'][0]:.2f}/${price['gpt-4o-mini'][1]:.2f}, gpt-4o "
             f"${price['gpt-4o'][0]:.2f}/${price['gpt-4o'][1]:.2f}.", "",
             "## Reading, per question", "",
             "| Test | System | Tokens in | Tokens out | Model calls | Answered with no model "
             "call | $ per 1,000 questions, gpt-4o-mini | $ per 1,000, gpt-4o |",
             "|---|---|---|---|---|---|---|---|"]
    for r in read:
        lines.append(f"| {r['test']} | {r['system']} | {r['tokens_in']:,.0f} | "
                     f"{r['tokens_out']:,.0f} | {r['calls']:.2f} | {r['no_model_call']:.0%} | "
                     f"{money(r['usd_per_1k']['gpt-4o-mini'])} | "
                     f"{money(r['usd_per_1k']['gpt-4o'])} |")
    lines += ["", "## Writing and sleeping", "",
              f"- Extraction at ingest (gpt-4o-mini, {ing['sessions']:,} LongMemEval sessions): "
              f"{ing['tokens_in']:,.0f} tokens in and {ing['tokens_out']:,.0f} out per session, "
              f"{money(ing['usd'])} per session, of which output is {ing['output_share']:.0%}; "
              f"{money(ing['usd'] * 47)} for a 47-session history.",
              f"- Sleep (no model call): median {st.median(secs):.0f} s, at most "
              f"{max(secs):.0f} s over {len(secs)} held-out 115k-token histories; "
              f"{money(sleep_usd)} per median sleep at ${args.cpu_hour}/hour."]
    by = {(r["test"], r["system"]): r["usd_per_1k"] for r in read}
    lines += ["", "## When the sleep pays for itself", "",
              "Questions per sleep at which the reader tokens Ledger Sleeps saves cover "
              "the CPU cost of one median sleep.", "",
              "| Test | Against | gpt-4o-mini reader | gpt-4o reader |", "|---|---|---|---|"]
    for test in RUNS.values():
        for other in ("Ledger", "Hybrid retrieval"):
            cells = []
            for m in ("gpt-4o-mini", "gpt-4o"):
                saved = (by[(test, other)][m] - by[(test, "Ledger Sleeps")][m]) / 1000
                cells.append(f"{sleep_usd / saved:.1f}" if saved > 0 else "never")
            lines.append(f"| {test} | {other} | {cells[0]} | {cells[1]} |")
    q = {s: by[("stress fresh2 (84)", s)]["gpt-4o-mini"] / 1000
         for s in ("Hybrid retrieval", "Ledger", "Ledger Sleeps")}
    lines += ["", "## A month per user (assumed usage, gpt-4o-mini, fresh2 reading costs)", "",
              "| User | Sessions | Memory questions | Sleeps | Hybrid retrieval | Ledger | "
              "Ledger Sleeps |", "|---|---|---|---|---|---|---|"]
    for name, sess, qs, sleeps in (("light", 8, 10, 8), ("regular", 30, 60, 30),
                                   ("heavy", 60, 300, 30)):
        write = sess * ing["usd"]
        cells = [qs * q["Hybrid retrieval"], write + qs * q["Ledger"],
                 write + qs * q["Ledger Sleeps"] + sleeps * sleep_usd]
        lines.append(f"| {name} | {sess} | {qs} | {sleeps} | "
                     + " | ".join(f"${c:.3f}" if c < 0.1 else f"${c:.2f}" for c in cells)
                     + " |")
    text = "\n".join(lines) + "\n"
    Path(args.out).write_text(text, encoding="utf-8", newline="\n")  # LF on every OS
    sys.stdout.write(text)
    if mb is not None:  # local stores differ by machine, so this stays out of the file
        print(f"\nStorage here: median {mb:.1f} MB per fresh2 store (stores/stress/large-*.db).")


if __name__ == "__main__":
    main()
