import os
import subprocess
import sys
import textwrap
import time

import pytest

from ledger.store import Store

INGEST = textwrap.dedent("""
    import sys
    sys.path.insert(0, {tests!r})
    from conftest import load_demo_sessions
    from ledger.config import load_profile
    from ledger.llm import LLMClient
    from ledger.memory import Ledger
    from ledger.store import Store
    from ledger.types import session_ids
    led = Ledger(Store({db!r}), LLMClient(load_profile('stub'), {cache!r}))
    led.ingest('asha', session_ids(load_demo_sessions()))
    print('done')
""")

ASK = textwrap.dedent("""
    from ledger.config import load_profile
    from ledger.llm import LLMClient
    from ledger.memory import Ledger
    from ledger.store import Store
    led = Ledger(Store({db!r}), LLMClient(load_profile('stub'), {cache!r}))
    a = led.answer('asha', 'Which running shoes did you recommend for the half marathon?',
                   '2026-11-07T10:00')
    print('|'.join(c for cl in a.claims for c in cl.cites))
""")


def _run(code, env=None, timeout=60):
    return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                          env={**os.environ, **(env or {})}, timeout=timeout)


def test_memory_survives_restart(tmp_path):
    tests = os.path.dirname(__file__)
    db, cache = str(tmp_path / "l.db"), str(tmp_path / "c.db")
    p1 = _run(INGEST.format(tests=tests, db=db, cache=cache))
    assert p1.returncode == 0, p1.stderr
    p2 = _run(ASK.format(db=db, cache=cache))          # a brand-new process
    assert p2.returncode == 0, p2.stderr
    cites = p2.stdout.strip().split("|")
    assert any(c.startswith("s2:") for c in cites), p2.stdout


def test_kill_mid_ingest_leaves_no_partial_session(tmp_path):
    tests = os.path.dirname(__file__)
    db, cache = str(tmp_path / "l.db"), str(tmp_path / "c.db")
    proc = subprocess.Popen([sys.executable, "-c", INGEST.format(tests=tests, db=db, cache=cache)],
                            env={**os.environ, "LEDGER_STUB_SLEEP": "30"})
    time.sleep(2.0)
    proc.kill()                      # SIGKILL on POSIX, TerminateProcess on Windows
    proc.wait()
    s = Store(db)
    assert s.session_count("asha") == 0 and s.stats("asha")["turns"] == 0
    s.close()
    p = _run(INGEST.format(tests=tests, db=db, cache=cache))   # resume
    assert p.returncode == 0, p.stderr
    s = Store(db)
    assert s.session_count("asha") == 2


def test_failed_write_rolls_back(tmp_path):
    s = Store(tmp_path / "l.db")
    with pytest.raises(Exception):
        s.write_session("u", "s1", "src", "2026-01-01T00:00",
                        turns=[{"tid": "s1:t0", "idx": 0, "role": "user", "content": "hi"}],
                        rounds=[{"rid": "s1:r0", "turn_ids": ["s1:t0"], "text": "hi"}],
                        facts=[{"fid": "bad"}])            # missing keys -> error mid-transaction
    assert s.session_count("u") == 0 and s.stats("u")["turns"] == 0
