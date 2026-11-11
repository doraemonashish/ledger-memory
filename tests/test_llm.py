import dataclasses

import pytest

from ledger.config import load_profile
from ledger.llm import BudgetExceeded, CacheMiss, LLMClient, strictify


def test_cache_hit_on_identical_call(tmp_path):
    llm = LLMClient(load_profile("stub"), tmp_path / "c.db")
    msgs = [{"role": "user", "content": "hello"}]
    a = llm.complete("reader", msgs, tag="other")
    b = llm.complete("reader", msgs, tag="other")
    assert not a.cached and b.cached and a.text == b.text


def _paid_profile():
    p = load_profile("stub")
    role = dataclasses.replace(p.roles["reader"], provider="openai", price_in=1.0, price_out=1.0)
    return dataclasses.replace(p, roles={**p.roles, "reader": role}, spend_cap_usd=1.0)


def test_offline_mode_raises_on_cache_miss(tmp_path):
    llm = LLMClient(_paid_profile(), tmp_path / "c.db", offline=True)
    with pytest.raises(CacheMiss):
        llm.complete("reader", [{"role": "user", "content": "never seen"}])


def test_spend_guard_blocks_paid_calls(tmp_path):
    llm = LLMClient(_paid_profile(), tmp_path / "c.db", offline=False)
    llm._db.execute("INSERT INTO spend (ts, model, usd) VALUES (0, 'x', 5.0)")
    llm._db.commit()
    with pytest.raises(BudgetExceeded):
        llm.complete("reader", [{"role": "user", "content": "costly"}])


def test_strictify_requires_all_keys():
    s = strictify({"type": "object", "properties": {"a": {"type": "string"},
                   "b": {"type": "object", "properties": {"c": {"type": "integer"}}}}})
    assert s["required"] == ["a", "b"] and s["additionalProperties"] is False
    assert s["properties"]["b"]["required"] == ["c"]


def test_dotenv_tolerates_bom_and_reports_shadowed_keys(tmp_path, monkeypatch):
    import ledger.config as C
    env = tmp_path / ".env"
    env.write_bytes("﻿OPENAI_API_KEY=sk-from-file\nOTHER='x'\n".encode("utf-8"))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OTHER", raising=False)
    C.DOTENV_LOADED.clear()
    C.DOTENV_SHADOWED.clear()
    C.load_dotenv(env)
    import os
    assert os.environ["OPENAI_API_KEY"] == "sk-from-file" and os.environ["OTHER"] == "x"
    monkeypatch.setenv("OPENAI_API_KEY", "sk-old-windows-key")
    C.DOTENV_LOADED.clear()
    C.DOTENV_SHADOWED.clear()
    C.load_dotenv(env)
    assert os.environ["OPENAI_API_KEY"] == "sk-old-windows-key"
    assert "OPENAI_API_KEY" in C.DOTENV_SHADOWED
