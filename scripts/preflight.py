"""Check that a model profile works end to end before spending time or money on it.

    uv run python scripts/preflight.py --profile ollama     # today, free
    uv run python scripts/preflight.py --profile openai     # after adding the key (< $0.01)

Checks, in order: API key present (never printed), every JSON schema valid for OpenAI
strict mode (offline), embedder loads, one real call per distinct model through the exact
production code path (schema mode, parsing, validation), speed, and:
  - openai: your account's rate limits per model, read from the response headers and
    saved to out/preflight_<profile>.json for scripts/estimate_cost.py
  - ollama: whether the context window really holds a long prompt (Ollama silently drops
    the start of prompts that do not fit)
Calls bypass the cache, so the check is real every time.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ledger import prompts as P
from ledger.config import DOTENV_LOADED, DOTENV_SHADOWED, load_dotenv, load_profile, repo_root
from ledger.embed import make_embedder
from ledger.llm import LLMClient, check_openai_strict
from ledger.tokens import count_tokens

OK, BAD, WARN = "PASS", "FAIL", "WARN"
results: list[tuple[str, str, str]] = []


def report(status: str, check: str, detail: str = "") -> None:
    results.append((status, check, detail))
    print(f"[{status}] {check}" + (f": {detail}" if detail else ""), flush=True)


READ_CONTEXT = """## Conversation excerpts
### Session s1 (2026-10-03, Saturday)
[s1:t0] user: I just moved to Pune for a new job at a bakery.
[s1:t1] assistant: Congratulations on the move and the new job!"""


def live_call(llm: LLMClient, role: str) -> dict:
    """One reader-style structured call through LLMClient's validated path (no cache)."""
    rm = llm.profile.role(role)
    msgs = [{"role": "system", "content": P.READER_SYSTEM},
            {"role": "user", "content": f"{READ_CONTEXT}\n\n## Question (asked 2026-11-07)\n"
                                        f"Where does the user work?\n\n{P.READER_INSTRUCTIONS}"}]
    t0 = time.time()
    text, tin, tout, data = llm._call_validated(rm, msgs, P.READER_SCHEMA, "answer",
                                                "preflight", 0.0, 800, None)
    dt = time.time() - t0
    return {"model": rm.model, "seconds": round(dt, 2), "tokens_in": tin, "tokens_out": tout,
            "out_tok_per_s": round(tout / dt, 1) if dt else None, "data": data,
            "usd": rm.cost(tin, tout)}


def openai_limits(llm: LLMClient, role: str) -> dict:
    rm = llm.profile.role(role)
    client = llm._client(rm)
    raw = client.chat.completions.with_raw_response.create(
        model=rm.model, messages=[{"role": "user", "content": "Reply with: ok"}],
        max_tokens=3, temperature=0)
    h = raw.headers
    resp = raw.parse()
    u = resp.usage
    return {"model": rm.model,
            "tpm": int(h.get("x-ratelimit-limit-tokens", 0) or 0),
            "rpm": int(h.get("x-ratelimit-limit-requests", 0) or 0),
            "usd": rm.cost(u.prompt_tokens, u.completion_tokens) if u else 0.0}


def ollama_context_probe(llm: LLMClient, role: str, target_tokens: int) -> tuple[bool, str]:
    """Put a secret word at the very start of a long prompt. Ollama truncates from the
    start, so if the window is too small the model cannot know the word."""
    rm = llm.profile.role(role)
    word = "ZEBRA-" + secrets.token_hex(3).upper()
    filler_line = "The quick brown fox jumps over the lazy dog near the quiet river bank. "
    n = max(1, target_tokens // count_tokens(filler_line))
    prompt = (f"The secret code is {word}. Remember it.\n\n" + filler_line * n +
              "\n\nWhat is the secret code given at the very start? Reply with the code only.")
    sent = count_tokens(prompt)
    t0 = time.time()
    text, tin, tout, _ = llm._call(rm, [{"role": "user", "content": prompt}], None, "x",
                                   "probe", 0.0, 20, None)
    dt = time.time() - t0
    ok = word.lower() in text.lower()
    return ok, f"sent ~{sent} tokens, model saw {tin}; answered {text.strip()[:40]!r}", tin / dt


def local_projections(prefill: float, decode: float) -> list[tuple[str, float]]:
    """Rough minutes for the local test steps, from measured speeds. Workloads are
    (calls, prompt tokens, output tokens) per unit, measured on the real inputs."""
    def mins(calls):
        return sum(n * (tin / prefill + tout / decode) for n, tin, tout in calls) / 60

    ledger_extra = [(1, 900, 90), (1.3, 1800, 150), (0.2, 900, 120)]   # analyze, verify, rewrite
    scen_ingest = [(20, 1900, 350), (12, 700, 80)]                      # 9 scenarios, 20 sessions
    scen_q = [(22, 2600, 400)]
    dev_ingest = [(5.6, 4000, 700), (3.4, 700, 80)]                     # per question
    dev_reads = [(10, 4800, 450), (10, 400, 2)]                         # 10 systems + judge
    small_reads = [(4, 4800, 450), (4, 400, 2)]                         # B0, B4, L, O + judge
    return [
        ("scenarios, Ledger only (--variants L)",
         mins(scen_ingest + scen_q + [(n * 22, a, b) for n, a, b in ledger_extra])),
        ("scenarios, all 3 variants (--variants all)",
         mins(scen_ingest + [(66, 2600, 400)] + [(n * 33, a, b) for n, a, b in ledger_extra])),
        ("local_dev: 7 questions, all 10 systems",
         7 * mins(dev_ingest + dev_reads + ledger_extra)),
        ("local_dev: 3 questions, 4 systems (--limit 3 --systems B0,B4,L,O)",
         3 * mins(dev_ingest + small_reads + ledger_extra)),
    ]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default=os.environ.get("LEDGER_PROFILE", "openai"))
    ap.add_argument("--context", type=int, default=12000,
                    help="tokens for the Ollama context probe (default 12000; local runs "
                         "need about 12k)")
    args = ap.parse_args()
    load_dotenv()
    prof = load_profile(args.profile)
    llm = LLMClient(prof, repo_root() / "cache" / "preflight_cache.db")
    roles = ["reader", "extractor", "judge", "dev_judge"]
    print(f"profile {prof.name}: " + ", ".join(f"{r}={prof.role(r).provider}/{prof.role(r).model}"
                                               for r in roles) + f", embedder={prof.embedder}\n")

    # 1. keys
    for prov in sorted({prof.role(r).provider for r in roles}):
        rm = next(prof.role(r) for r in roles if prof.role(r).provider == prov)
        if not rm.api_key_env:
            report(OK, f"{prov}: no API key needed")
            continue
        val = os.environ.get(rm.api_key_env, "")
        if rm.api_key_env in DOTENV_SHADOWED:
            report(BAD, f"{prov}: {rm.api_key_env} is set in Windows AND in .env, with different "
                        "values; the Windows one wins",
                   "remove it from Windows (Settings > System > About > Advanced system settings "
                   "> Environment Variables) or run: [Environment]::SetEnvironmentVariable("
                   f"'{rm.api_key_env}', $null, 'User') and open a new PowerShell window")
        elif val:
            src = ".env" if rm.api_key_env in DOTENV_LOADED else "the environment"
            looks = "looks like an OpenAI key" if val.startswith("sk-") else "does not start with sk-"
            report(OK if val.startswith("sk-") or prov != "openai" else WARN,
                   f"{prov}: {rm.api_key_env} is set (from {src})",
                   f"{len(val)} characters, {looks} (value not shown)")
        else:
            report(BAD, f"{prov}: {rm.api_key_env} is not set",
                   "add it to .env in the repo folder (never paste keys into chat)")

    # 2. schemas
    bad = {n: check_openai_strict(getattr(P, n)) for n in dir(P) if n.endswith("_SCHEMA")}
    bad = {n: e for n, e in bad.items() if e}
    report(OK if not bad else BAD, "all JSON schemas valid for OpenAI strict mode",
           "; ".join(f"{n}: {e[0]}" for n, e in bad.items()))

    # 3. embedder
    try:
        t0 = time.time()
        emb = make_embedder(prof.embedder, llm)
        v = emb.embed(["I moved to Pune.", "Where do I live?"], kind="passage")
        report(OK, f"embedder {emb.name} loads", f"dim {v.shape[1]}, {time.time() - t0:.1f}s")
    except Exception as e:
        report(BAD, f"embedder {prof.embedder}", repr(e)[:200])

    # 4. one live structured call per distinct model
    out: dict = {"profile": prof.name, "calls": {}, "limits": {}}
    seen = {}
    total_usd = 0.0
    for r in roles:
        rm = prof.role(r)
        key = (rm.provider, rm.model, rm.json_mode)
        if key in seen:
            continue
        seen[key] = r
        if rm.provider == "stub":
            continue
        try:
            if rm.provider == "ollama":   # first request loads the model; keep it out of timings
                t0 = time.time()
                llm._call(rm, [{"role": "user", "content": "Say ok."}], None, "x", "warmup",
                          0.0, 2, None)
                report(OK, f"{rm.model} loaded", f"{time.time() - t0:.1f}s (first call only)")
            res = live_call(llm, r)
            total_usd += res["usd"]
            ans = (res["data"] or {}).get("answer", "")
            cites = [c for cl in (res["data"] or {}).get("claims", []) for c in cl.get("cites", [])]
            good = "bakery" in ans.lower()
            report(OK if good else WARN, f"{r} call ({rm.provider}/{rm.model}, json_mode={rm.json_mode})",
                   f"{res['seconds']}s, {res['tokens_in']} in / {res['tokens_out']} out, "
                   f"{res['out_tok_per_s']} out tok/s; answer {ans[:60]!r}; cites {cites}")
            out["calls"][r] = {k: v for k, v in res.items() if k != "data"}
        except Exception as e:
            report(BAD, f"{r} call ({rm.provider}/{rm.model})", repr(e)[:300])

    # 5. provider specifics
    for r in ("reader", "judge"):
        rm = prof.role(r)
        if rm.provider == "openai":
            try:
                lim = openai_limits(llm, r)
                total_usd += lim["usd"]
                out["limits"][rm.model] = lim
                report(OK, f"rate limits for {rm.model}",
                       f"{lim['tpm']:,} tokens/min, {lim['rpm']:,} requests/min")
            except Exception as e:
                report(BAD, f"rate limits for {rm.model}", repr(e)[:200])
        elif rm.provider == "ollama" and r == "reader":
            try:
                ok, detail, prefill = ollama_context_probe(llm, r, args.context)
                out["prefill_tok_per_s"] = round(prefill, 1)
                report(OK if ok else BAD, f"Ollama context holds a {args.context}-token prompt",
                       detail + ("" if ok else " -> set OLLAMA_CONTEXT_LENGTH=16384, fully quit "
                                                "Ollama (tray icon > Quit) and start it again"))
            except Exception as e:
                report(BAD, "Ollama context probe", repr(e)[:200])

    rc = out["calls"].get("reader") or {}
    prefill = out.get("prefill_tok_per_s")
    decode = None
    if rc and prefill:   # the timed call includes reading its prompt; take that out
        decode = rc["tokens_out"] / max(rc["seconds"] - rc["tokens_in"] / prefill, 0.05)
    if prof.role("reader").provider == "ollama" and decode and prefill:
        print(f"\nLocal speed: reading prompts at ~{prefill:.0f} tokens/s, writing at "
              f"~{decode:.1f} tokens/s. Projected times on this machine:")
        for label, minutes in local_projections(prefill, decode):
            print(f"  {label:<58} ~{minutes:>4.0f} min")

    path = repo_root() / "out" / f"preflight_{prof.name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=2), encoding="utf-8", newline="\n")
    n_bad = sum(s == BAD for s, _, _ in results)
    n_warn = sum(s == WARN for s, _, _ in results)
    print(f"\n{len(results) - n_bad - n_warn} passed, {n_warn} warnings, {n_bad} failed"
          f"  ·  cost of this check ${total_usd:.4f}  ·  details in {path.relative_to(repo_root())}")
    sys.exit(1 if n_bad else 0)


if __name__ == "__main__":
    main()
