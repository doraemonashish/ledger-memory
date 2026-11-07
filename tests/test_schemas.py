"""Every schema we send must be accepted by OpenAI strict structured outputs. Checked
offline, so a bad schema costs a test failure instead of a failed paid run."""

import pytest

from ledger import prompts as P
from ledger.llm import check_openai_strict, strictify

SCHEMAS = {name: getattr(P, name) for name in dir(P) if name.endswith("_SCHEMA")}


def test_found_all_schemas():
    assert {"EXTRACT_SCHEMA", "LINK_SCHEMA", "ANALYZE_SCHEMA", "READER_SCHEMA",
            "VERIFY_SCHEMA", "REWRITE_SCHEMA"} <= set(SCHEMAS)


@pytest.mark.parametrize("name", sorted(SCHEMAS))
def test_schema_is_openai_strict_compatible(name):
    assert check_openai_strict(SCHEMAS[name]) == []


def test_checker_catches_problems():
    bad = {"type": "object", "properties": {
        "a": {"type": "string", "minLength": 2},
        "b": {"type": "array"},
        "c": {"type": "string", "enum": [1]}}}
    errs = check_openai_strict(bad)
    assert any("minLength" in e for e in errs)
    assert any("array needs items" in e for e in errs)
    assert any("enum value" in e for e in errs)
    assert check_openai_strict({"type": "array", "items": {"type": "string"}})  # root


def test_strictify_does_not_mutate():
    s = {"type": "object", "properties": {"x": {"type": "string"}}}
    strictify(s)
    assert "additionalProperties" not in s
