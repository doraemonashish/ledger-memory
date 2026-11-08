"""Run the whole local test suite unattended (overnight on a laptop), then summarise.

    uv run python scripts/local_suite.py                  # everything, Ollama
    uv run python scripts/local_suite.py --only tests,scenarios
    uv run python scripts/local_suite.py --profile ollama_small

Each step runs as its own process; a failing step is recorded and the suite carries on.
Logs: out/local_suite/<step>.log. Summary: out/local_suite/SUMMARY.md (status, minutes,
and the key lines of each step). On Windows the machine is kept awake while it runs.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable


QUICK_SCENARIOS = "temporal,injection,injection_document,injection_forwarded,aggregation," \
                  "aggregation_money"


def steps(profile: str, quick: bool = False) -> list[tuple[str, list[str], str]]:
    """(name, command, what it shows). quick: only the scenarios touched by the latest
    fixes, and the keep-or-drop pipeline on one question (about 1h45 on a laptop CPU)."""
    run_name = "local_keep" if profile == "ollama" else f"local_keep_{profile}"
    run_dir = f"runs/{run_name}"
    prof = [] if profile == "ollama" else ["--profile", profile]
    only = ["--only", QUICK_SCENARIOS] if quick else []
    limit = ["--limit", "1"] if quick else []
    return [
        ("tests", [PY, "-m", "pytest", "-q"], "offline unit and integration tests"),
        ("preflight", [PY, "scripts/preflight.py", "--profile", profile],
         "model, schemas, context window, speed"),
        ("scenarios", [PY, "scripts/scenario_check.py", "--profile", profile,
                       "--variants", "targeted", *only],
         "13 behaviour scenarios; each new feature also switched off where it matters"),
        ("keep_run", [PY, "-m", "memeval.run", "configs/experiments/local_keep.yaml", *prof,
                      *limit],
         "real LongMemEval questions, every leave-one-out variant, judge, report"),
        ("keep_plan", [PY, "scripts/keep_plan.py", run_dir, "--dry-run", "--scenarios",
                       f"out/scenarios/{profile}/report.json"],
         "keep-or-drop decisions from the run (dry run: keep.yaml untouched)"),
        ("citation_audit", [PY, "scripts/citation_audit.py", run_dir, "--system", "L",
                            "--workers", "1"],
         "erase-and-re-ask audit of Ledger's citations"),
        ("judge_adversarial", [PY, "scripts/judge_validation.py", "adversarial", run_dir,
                               "--n", "18"],
         "judge on answers with known labels"),
        ("judge_sheet", [PY, "scripts/judge_validation.py", "sheet", run_dir, "--n", "10"],
         "blind labelling sheet (to try the workflow)"),
        ("estimate", [PY, "scripts/estimate_cost.py"], "projected cost and time of the paid plan"),
    ]


def keep_awake() -> None:
    """Block sleep while the suite runs. The display must stay on too: on laptops with
    Modern Standby, Windows suspends everything when the screen turns off, even when
    system sleep is blocked."""
    if os.name == "nt":
        try:
            import ctypes
            ES_CONTINUOUS, ES_SYSTEM, ES_DISPLAY = 0x80000000, 0x00000001, 0x00000002
            ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM | ES_DISPLAY)
        except Exception:
            pass


def heartbeat(stop, started: float) -> None:
    """Every 5 minutes: how long the step has run and when the last model call finished
    (the LLM cache is written after every call), so a stall is visible."""
    import threading  # noqa: F401
    cache = [ROOT / "cache" / "llm_cache.db-wal", ROOT / "cache" / "llm_cache.db"]
    while not stop.wait(300):
        last = max((f.stat().st_mtime for f in cache if f.exists()), default=0)
        ago = (time.time() - last) / 60 if last else float("nan")
        msg = (f"   [still running: step {(time.time() - started) / 60:.0f} min, last model "
               f"call finished {ago:.0f} min ago]")
        if ago > 15:
            msg += ("  <- no model call for 15+ min: the laptop may have slept, or Ollama "
                    "stopped. Check `ollama ps` in another window.")
        print(msg, flush=True)


def key_lines(log: str, name: str) -> list[str]:
    lines = [ln.rstrip() for ln in log.splitlines() if ln.strip()]
    marks = {"tests": ("passed", "failed", "error"),
             "preflight": ("[PASS]", "[FAIL]", "[WARN]", "passed,", "~"),
             "scenarios": ("│", "|", "s ·"), "keep_run": ("questions", "judged", "WARNING", "report"),
             "keep_plan": ("KEEP", "DROP", "changed"), "citation_audit": ("|", "report"),
             "judge_adversarial": ("|", "Overall"), "judge_sheet": ("wrote",),
             "estimate": ("total", "dev", "main_test", "keep_dev", "ablations", "budget")}
    picked = [ln for ln in lines if any(m in ln for m in marks.get(name, ()))]
    return (picked or lines)[-25:]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default="ollama")
    ap.add_argument("--only", help="comma-separated step names")
    ap.add_argument("--quick", action="store_true",
                    help="skip tests/preflight/estimate; rerun only the scenarios the latest fixes "
                         "touch, and the keep pipeline on one question")
    args = ap.parse_args()
    keep_awake()
    out = ROOT / "out" / "local_suite"
    out.mkdir(parents=True, exist_ok=True)
    todo = steps(args.profile, args.quick)
    if args.quick and not args.only:
        todo = [t for t in todo if t[0] not in ("tests", "preflight", "estimate")]
    if args.only:
        want = set(args.only.split(","))
        todo = [s for s in todo if s[0] in want]
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "NO_COLOR": "1",
           "TERM": "dumb", "COLUMNS": "140"}
    summary = [f"# Local test suite ({args.profile})", "",
               f"Started {time.strftime('%Y-%m-%d %H:%M')}.", "",
               "| Step | Status | Minutes | What it shows |", "|---|---|---|---|"]
    details = []
    t_all = time.time()
    for name, cmd, what in todo:
        t0 = time.time()
        print(f"\n=== {name}: {what}", flush=True)
        log_path = out / f"{name}.log"
        import threading
        stop = threading.Event()
        threading.Thread(target=heartbeat, args=(stop, t0), daemon=True).start()
        with open(log_path, "w", encoding="utf-8", newline="\n") as log:
            p = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                 errors="replace")
            for line in p.stdout:
                log.write(line)
                log.flush()
                if not line.startswith(("Loading weights", "warning: The `UV_")):
                    print("   " + line.rstrip(), flush=True)
            code = p.wait()
        stop.set()
        mins = (time.time() - t0) / 60
        status = "ok" if code == 0 else f"FAILED (exit {code})"
        summary.append(f"| {name} | {status} | {mins:.0f} | {what} |")
        text = log_path.read_text(encoding="utf-8", errors="replace")
        details += ["", f"## {name} ({status}, {mins:.0f} min)", "", "```"]
        details += key_lines(text, name) + ["```"]
        (out / "SUMMARY.md").write_text("\n".join(summary + details) + "\n", encoding="utf-8",
                                        newline="\n")
    summary.insert(3, f"Finished after {(time.time() - t_all) / 60:.0f} minutes.")
    (out / "SUMMARY.md").write_text("\n".join(summary + details) + "\n", encoding="utf-8",
                                    newline="\n")
    print(f"\nsummary: {out / 'SUMMARY.md'}")


if __name__ == "__main__":
    main()
