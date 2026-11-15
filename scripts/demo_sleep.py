"""Ledger Sleeps, shown on a few stress-test histories (for the walkthrough video).

For each question: the memory it sits on, what one sleep pass builds from it (no model
call), and how the question is answered: by a certified belief on its own, by a draft the
reader checks, or by a full read. With --reader the local reader (qwen2.5:7b through
Ollama) answers too; without it nothing calls a model and the run takes about a minute.

    uv run python scripts/demo_sleep.py                  # the four default questions
    uv run python scripts/demo_sleep.py --reader         # and the reader's answers
    uv run python scripts/demo_sleep.py --qids test-lk00-lookalike-2
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ledger import graph as G  # noqa: E402
from ledger.cli import cli_config  # noqa: E402
from ledger.config import load_profile  # noqa: E402
from ledger.embed import make_embedder  # noqa: E402
from ledger.llm import LLMClient  # noqa: E402
from ledger.memory import Ledger, graph_answer  # noqa: E402
from ledger.sleep import SleepSpec, build  # noqa: E402
from ledger.store import Store  # noqa: E402
from ledger.temporal import dates_in  # noqa: E402

DEFAULT = ["test-ch05-chain-k8-asof",          # a dated value, answered by the graph alone
           "test-ct00-count-8",                # a count across sessions, from the graph
           "test-cr05-correction-withdrawn",   # a fact that ended: an absence draft
           "test-ch04-chain-k2-asof"]          # one attribute in two slots: a reconstruction
LS_RECALL = dict(asof_markers=True, subject_guard=True, slot_timelines=True, graph_vetoes=True,
                 fast_path=True, speculate=True, recall=True, chain_support=True,
                 rank_route=True)


def rule(title: str) -> None:
    print("\n" + "=" * 88 + f"\n{title}\n" + "=" * 88)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--qids", nargs="*", default=DEFAULT)
    ap.add_argument("--data", default=str(ROOT / "data/stress/test.json"))
    ap.add_argument("--stores", default=str(ROOT / "stores/stress"))
    ap.add_argument("--reader", action="store_true", help="also ask the local reader (Ollama)")
    args = ap.parse_args()
    items = {q["question_id"]: q for q in json.loads(Path(args.data).read_text())["items"]}
    emb = make_embedder("e5")
    llm = LLMClient(load_profile("local_sleep"), ROOT / "cache" / "llm_cache.db")
    cfg = replace(cli_config(), **LS_RECALL)
    tau = G.default_taus(emb.name)["fast"]
    for qid in args.qids:
        q = items[qid]
        path = Path(args.stores) / f"{q['store']}.db"
        if not path.exists():
            sys.exit(f"No store for {qid} at {path}. The stress stores are built by extraction "
                     "(gpt-4o-mini): uv run python -m memeval.run "
                     "configs/experiments/stress_test.yaml --ingest-only")
        store = Store(path)
        ns = store.db.execute("select distinct ns from sessions").fetchone()[0]
        led = Ledger(store, llm, cfg, embedder=emb)
        n_sess = store.db.execute("select count(*) from sessions where ns = ?", (ns,)).fetchone()[0]
        n_fact = store.db.execute("select count(*) from facts where ns = ?", (ns,)).fetchone()[0]
        rule(f"{qid}\nQ ({q['question_date'][:10]}): {q['question']}\nexpected: {q['answer']}")
        print(f"memory: {n_sess} sessions, {n_fact} extracted facts")

        t0 = time.time()
        g = build(store, ns, emb, SleepSpec())
        st = g.get("stats", {})
        print(f"sleep ({time.time() - t0:.0f}s, no model call): {len(g['slots'])} slots, "
              f"{st.get('update', 0)} updates, {st.get('ended', 0)} ended by maintenance, "
              f"audit {st.get('audit_audited', 0)} audited / {st.get('audit_contested', 0)} "
              f"contested / {st.get('audit_unsupported', 0)} unsupported")

        qv = emb.embed([q["question"]], kind="query")[0]
        eq = lambda t: emb.embed(t, kind="query")  # noqa: E731
        hit = graph_answer(store, ns, g, q["question"], q["question_date"], qv, eq, tau,
                           cfg.fast_margin, chain_support=True)
        if hit is not None:
            how = "a count across sessions" if hit.get("count") is not None else "a belief"
            print(f"\n-> answered by the graph alone ({how}, certified setting):")
            print(f"   {hit['surface']}")
            for t, row in store.turns_by_id(ns, hit["src"][:3]).items():
                print(f"   cites [{t}] {row['content'][:110]}")
            sl = g["slots"].get(hit.get("slot", ""), {})
            if sl.get("versions"):
                # one entry per (day, value): a value restated the same day shows once
                shown = list(dict.fromkeys(f"{v['date'][:10]} {v['value'] or '(ended)'}"
                                           for v in sl["versions"]))
                print("   timeline: " + " -> ".join(shown[-4:]))
        else:
            draft = graph_answer(store, ns, g, q["question"], q["question_date"], qv, eq,
                                 tau - 0.04, cfg.fast_margin, draft=True, chain_support=True)
            draft = led._recall_draft(ns, g, q["question"], q["question_date"], qv, eq,
                                      tau - 0.04, cfg.fast_margin, draft)
            if draft is None:
                print("\n-> no belief to draft from: the reader reads the context in full")
            else:
                kind = draft.get("kind", "lookup")
                print(f"\n-> not certified, so the graph drafts ({kind}) and the reader "
                      f"checks it on a short prompt:")
                if kind == "absence":
                    print(f"   none now: '{draft['ended']}' ended on {draft['date']} "
                          f"({draft['statement']})")
                else:
                    print(f"   {draft['surface']}")
                    for p in draft.get("timeline", [])[:6]:
                        print(f"   {p['date']} {p['value'] or '(ended)'}"
                              + ("   (raw sentence)" if p.get("raw") else ""))
            named = dates_in(q["question"], q["question_date"])
            if named:
                print(f"   (the question asks about {named[0]})")
        if args.reader:
            t0 = time.time()
            ans = led.answer(ns, q["question"], q["question_date"], budget=8000)
            dbg = ans.debug or {}
            via = ("graph" if dbg.get("fast_path") else "full read")
            if dbg.get("speculation"):
                via += f", draft {dbg['speculation'].get('verdict')}"
            print(f"\nLS-recall answers ({via}, {time.time() - t0:.0f}s): {ans.text[:200]}")
        store.close()


if __name__ == "__main__":
    main()
