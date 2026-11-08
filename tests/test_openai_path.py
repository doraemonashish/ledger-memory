"""The code that only runs against real APIs, exercised offline against a fake server."""

from dataclasses import replace

import pytest
from fake_openai import FakeOpenAI

from ledger import prompts as P
from ledger.config import load_profile
from ledger.llm import JSONOutputError, LLMClient


def client(tmp_path, fake, provider="openai", monkeypatch=None):
    prof = load_profile("openai" if provider == "openai" else "ollama")
    roles = {k: replace(v, base_url=fake.url) for k, v in prof.roles.items()}
    prof = replace(prof, roles=roles)
    return LLMClient(prof, tmp_path / "c.db", max_retries=1)


MSGS = [{"role": "user", "content": "Where does the user work? " * 5}]


@pytest.fixture
def key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")


def test_strict_schema_request_and_cache(tmp_path, key):
    fake = FakeOpenAI()
    llm = client(tmp_path, fake)
    r = llm.complete("reader", MSGS, schema=P.READER_SCHEMA, schema_name="answer", tag="read")
    rf = fake.requests[0]["response_format"]
    assert rf["type"] == "json_schema" and rf["json_schema"]["strict"] is True
    assert rf["json_schema"]["schema"]["properties"]["claims"]["items"]["additionalProperties"] is False
    assert r.data["answer"].startswith("The user works")
    assert r.usage.usd > 0 and llm.total_spend() > 0
    r2 = llm.complete("reader", MSGS, schema=P.READER_SCHEMA, schema_name="answer", tag="read")
    assert r2.cached and len(fake.requests) == 1
    fake.close()


def test_cut_off_output_is_retried_with_more_room(tmp_path, key):
    fake = FakeOpenAI("length")
    llm = client(tmp_path, fake)
    r = llm.complete("reader", MSGS, schema=P.READER_SCHEMA, tag="read", max_tokens=600)
    assert [q["max_tokens"] for q in fake.requests] == [600, 1200]
    assert r.data["abstain"] is False
    assert r.usage.tokens_out == 40          # both attempts are paid for and counted
    fake.close()


def test_refusal_is_an_error_not_a_crash(tmp_path, key):
    fake = FakeOpenAI("refuse")
    llm = client(tmp_path, fake)
    with pytest.raises(JSONOutputError):
        llm.complete("reader", MSGS, schema=P.READER_SCHEMA, tag="read")
    assert llm.total_spend() == 0            # nothing cached or charged on failure
    fake.close()


def test_ollama_truncation_is_detected(tmp_path, capsys):
    fake = FakeOpenAI(context=1000)
    llm = client(tmp_path, fake, provider="ollama")
    LLMClient.truncated_calls = 0
    LLMClient._truncation_warned = False
    llm.complete("reader", [{"role": "user", "content": "word " * 6000}], tag="x")
    assert LLMClient.truncated_calls == 1
    assert "Ollama cut a prompt short" in capsys.readouterr().err
    fake.close()


def test_local_models_get_a_long_timeout_and_apis_a_short_one():
    assert load_profile("ollama").role("extractor").timeout >= 1800
    assert load_profile("openai").role("reader").timeout == 180


def test_cached_call_reports_its_cost_but_spends_nothing(tmp_path, key):
    fake = FakeOpenAI()
    llm = client(tmp_path, fake)
    a = llm.complete("reader", MSGS, schema=P.READER_SCHEMA, tag="read")
    spent = llm.total_spend()
    b = llm.complete("reader", MSGS, schema=P.READER_SCHEMA, tag="read")
    assert b.cached and b.usage.usd == a.usage.usd > 0
    assert llm.total_spend() == spent            # real spend unchanged by a cache hit
    fake.close()


def test_old_answers_get_their_cost_recomputed():
    from memeval.metrics import answer_cost
    price = load_profile("openai").role("reader").cost
    old = {"usage": {"tokens_in": 10000, "tokens_out": 500, "usd": 0.0, "cached_calls": 2}}
    assert abs(answer_cost(old, price) - price(10000, 500)) < 1e-12
    fresh = {"usage": {"tokens_in": 10, "tokens_out": 5, "usd": 0.123, "cached_calls": 0}}
    assert answer_cost(fresh, price) == 0.123
