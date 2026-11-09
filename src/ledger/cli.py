"""`mem`: the command-line interface to Ledger.

Every command opens the SQLite store fresh, so running two commands in a row *is* a
restart: whatever the second command remembers came from disk.
"""

from __future__ import annotations

import json
import os
from dataclasses import fields, replace
from datetime import datetime
from pathlib import Path

import typer
import yaml
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from .config import load_dotenv, load_profile
from .llm import LLMClient
from .memory import Ledger, LedgerConfig
from .store import Store
from .temporal import fmt_day, parse_date
from .types import Session, Turn

app = typer.Typer(add_completion=False, help="Ledger: provenance-first agent memory.")
console = Console()

HOME = Path(os.environ.get("LEDGER_HOME", Path.home() / ".ledger"))
# The component settings the evaluation decided on (scripts/keep_plan.py, dev only). The CLI
# reads the same file as every test experiment, so `mem` runs the system that was measured.
KEEP = Path(__file__).resolve().parents[2] / "configs" / "experiments" / "keep.yaml"


def cli_config() -> LedgerConfig:
    """LedgerConfig from keep.yaml (or $LEDGER_CONFIG); the built-in defaults if neither exists."""
    path = Path(os.environ.get("LEDGER_CONFIG", KEEP))
    if not path.exists():
        return LedgerConfig()
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    known = {f.name for f in fields(LedgerConfig)}
    return replace(LedgerConfig(), **{k: v for k, v in (data.get("ledger") or {}).items() if k in known})


def _open(profile: str | None, db: Path | None) -> tuple[Ledger, Store]:
    load_dotenv()
    store = Store(db or Path(os.environ.get("LEDGER_DB", HOME / "ledger.db")))
    prof = load_profile(profile)
    llm = LLMClient(prof, Path(os.environ.get("LEDGER_CACHE", HOME / "llm_cache.db")))
    return Ledger(store, llm, cli_config()), store



def _now() -> str:
    return datetime.now().strftime("%Y-%m-%dT%H:%M")


def _read_sessions(paths: list[Path]) -> list[Session]:
    out = []
    for p in paths:
        data = json.loads(p.read_text(encoding="utf-8"))
        for j in data if isinstance(data, list) else [data]:
            out.append(Session(source_id=j.get("source_id") or f"{p.stem}-{len(out)}",
                               date=parse_date(j["date"]),
                               turns=[Turn(t["role"], t["content"]) for t in j["turns"]]))
    return out


def _ingest(led: Ledger, store: Store, user: str, sessions: list[Session]):
    new = [s for s in sorted(sessions, key=lambda s: s.date) if not store.has_source(user, s.source_id)]
    n0 = store.session_count(user)
    pairs = [(f"s{n0 + i + 1}", s) for i, s in enumerate(new)]
    return led.ingest(user, pairs)


def _show_answer(store: Store, user: str, a) -> None:
    console.print(f"\n[bold]{escape(a.text)}[/bold]" + ("  [dim](abstained)[/dim]" if a.abstain else ""))
    rows = store.turns_by_id(user, [c for cl in a.claims for c in cl.cites])
    smap = store.session_map(user)
    for i, c in enumerate(a.claims, 1):
        mark = {"supported": "green", "repaired": "yellow", "dropped": "red"}.get(c.verdict, "white")
        console.print(f"  [{mark}]{i}. {escape(c.text)}[/{mark}]  [dim]{c.verdict}[/dim]")
        for tid in c.cites:
            r = rows.get(tid)
            if r:
                text = " ".join(r["content"].split())
                console.print(f"     [cyan]{tid}[/cyan] [dim]{fmt_day(smap[r['sid']]['started_at'])} "
                              f"{r['role']}:[/dim] {escape(text[:160])}{'…' if len(text) > 160 else ''}")
    uncited = a.debug.get("uncited") or []
    if uncited:
        console.print(f"  [yellow]Not backed by a cited claim:[/yellow] {escape(', '.join(uncited))} "
                      "[dim](new suggestions or unchecked detail; not memory)[/dim]")
    console.print(f"[dim]{a.context_tokens} context tokens · {a.usage.calls} model calls "
                  f"({a.usage.cached_calls} cached) · ${a.usage.usd:.4f} · "
                  f"{a.latency_ms / 1000:.1f}s · trace id {a.debug.get('aid', '-')}[/dim]")


@app.command()
def ingest(files: list[Path], user: str = typer.Option(..., help="whose memory"),
           profile: str | None = None, db: Path | None = None):
    """Ingest past sessions (JSON: {date, turns:[{role, content}]} or a list of them)."""
    led, store = _open(profile, db)
    st = _ingest(led, store, user, _read_sessions(files))
    console.print(f"ingested {st.sessions} session(s), skipped {st.skipped} already present; "
                  f"{st.facts} facts, {st.updates} updates, {st.same} repeats; "
                  f"${st.usage.usd:.4f}, {st.seconds:.1f}s", markup=False)
    if st.invalid_facts or st.extraction_failures:
        console.print(f"warning: {st.invalid_facts} extracted facts rejected (no valid source turn), "
                      f"{st.extraction_failures} session(s) failed extraction; raw turns are still "
                      "stored and searchable.", markup=False, style="yellow")
        for e in st.errors:
            console.print("  " + e, markup=False, style="yellow")


@app.command()
def ask(question: str, user: str = typer.Option(...), budget: int = 8000,
        date: str | None = typer.Option(None, help="question date, default now"),
        as_json: bool = typer.Option(False, "--json"), profile: str | None = None,
        db: Path | None = None,
        as_of: str | None = typer.Option(None, "--as-of",
                                         help="answer as memory stood on this date (YYYY-MM-DD)")):
    """Answer a question from memory, with claim-level citations."""
    led, store = _open(profile, db)
    a = led.answer(user, question, parse_date(date) if date else _now(), budget=budget,
                   save_trace=True, as_of=parse_date(as_of) if as_of else None)
    if as_json:
        print(json.dumps(a.to_dict(), indent=2, ensure_ascii=False))
    else:
        _show_answer(store, user, a)


@app.command()
def chat(user: str = typer.Option(...), budget: int = 8000, profile: str | None = None,
         db: Path | None = None, save: bool = typer.Option(True, help="remember this session")):
    """Chat with memory. The session is remembered when you type /exit (or press Ctrl-D)."""
    led, store = _open(profile, db)
    started, history = _now(), []
    console.print(f"[dim]Memory for '{user}': {store.session_count(user)} past session(s). "
                  "Type /exit to end and save.[/dim]")
    while True:
        try:
            msg = console.input("[bold cyan]you> [/bold cyan]").strip()
        except (EOFError, KeyboardInterrupt):
            msg = "/exit"
        if msg in ("/exit", "/quit"):
            break
        if not msg:
            continue
        a = led.answer(user, msg, _now(), budget=budget, history=history, mode="chat",
                       save_trace=True)
        _show_answer(store, user, a)
        history += [{"role": "user", "content": msg}, {"role": "assistant", "content": a.text}]
    if save and history:
        s = Session(f"chat-{started}", started,
                    [Turn(m["role"], m["content"]) for m in history])
        st = _ingest(led, store, user, [s])
        console.print(f"[dim]session saved: {st.facts} facts, {st.updates} updates[/dim]")


@app.command()
def trace(answer_id: str = typer.Argument("last"), user: str = typer.Option(...),
          html: Path | None = typer.Option(None, help="write an HTML report here"),
          db: Path | None = None):
    """Show which turns each claim in an answer cites, and the verifier's verdicts."""
    from . import trace as tr

    store = Store(db or Path(os.environ.get("LEDGER_DB", HOME / "ledger.db")))
    rec = store.last_answer(user) if answer_id == "last" else store.get_answer(answer_id)
    if not rec:
        raise typer.Exit(code=1)
    t = tr.collect(store, user, rec)
    if html:
        html.parent.mkdir(parents=True, exist_ok=True)
        html.write_text(tr.to_html(t), encoding="utf-8", newline="\n")
        console.print(f"wrote {html}")
    else:
        console.print(tr.to_text(t), markup=False)


@app.command()
def facts(user: str = typer.Option(...), entity: str | None = None,
          all_: bool = typer.Option(False, "--all", help="include superseded facts"),
          db: Path | None = None):
    """List extracted facts (current only unless --all)."""
    store = Store(db or Path(os.environ.get("LEDGER_DB", HOME / "ledger.db")))
    t = Table("id", "learned", "kind", "status", "fact", "source turns")
    for r in store.facts(user, current_only=not all_):
        ents = json.loads(r["entities"] or "[]")
        if entity and not any(entity.lower() in e for e in ents):
            continue
        status = f"superseded {r['valid_to']}" if r["superseded_by"] else "current"
        t.add_row(r["fid"], r["mentioned_at"], r["kind"], status, escape(r["text"]),
                  ", ".join(json.loads(r["source_turn_ids"])))
    console.print(t)


@app.command()
def history(fact_id: str, user: str = typer.Option(...), db: Path | None = None):
    """Show every version of a fact, oldest first (the supersession chain)."""
    store = Store(db or Path(os.environ.get("LEDGER_DB", HOME / "ledger.db")))
    for r in store.fact_chain(user, fact_id):
        status = f"superseded on {r['valid_to']} by {r['superseded_by']}" if r["superseded_by"] \
            else "current"
        console.print(f"{r['fid']}  learned {r['mentioned_at']}  ({status})  {r['text']}  "
                      f"(src: {', '.join(json.loads(r['source_turn_ids']))})", markup=False)


@app.command()
def stats(user: str = typer.Option(...), profile: str | None = None,
          db: Path | None = None):
    """Counts of what is stored for a user, plus recorded model spend."""
    led, store = _open(profile, db)
    console.print(store.stats(user))
    console.print(f"recorded model spend (all users): ${led.llm.total_spend():.4f}")


@app.command()
def forget(user: str = typer.Option(...), yes: bool = typer.Option(False, "--yes"),
           db: Path | None = None):
    """Permanently delete everything stored for a user (an erasure request)."""
    if not yes:
        typer.confirm(f"Permanently delete all memory for '{user}'?", abort=True)
    store = Store(db or Path(os.environ.get("LEDGER_DB", HOME / "ledger.db")))
    n = store.forget(user)
    console.print(f"deleted {n} turns and everything derived from them for '{user}'")


if __name__ == "__main__":
    app()
