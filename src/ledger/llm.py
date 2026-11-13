"""The one model client every module uses.

- Works with any OpenAI-compatible endpoint (OpenAI, Ollama, Sarvam) plus an
  offline `stub` provider for tests.
- Caches every request/response in SQLite, keyed by a hash of everything that
  can change the output. Reruns are free and reproducible.
- Offline mode (LEDGER_OFFLINE=1) turns a cache miss into an error, which is how
  `make results` proves numbers come from stored outputs.
- A spending guard stops paid calls once recorded spend passes the cap.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import re
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import Profile, RoleModel
from .tokens import count_tokens
from .types import Usage


class CacheMiss(RuntimeError):
    pass


class BudgetExceeded(RuntimeError):
    pass


class JSONOutputError(RuntimeError):
    pass


@dataclass
class LLMResult:
    text: str
    data: Any
    usage: Usage
    cached: bool
    model: str


def strictify(schema: dict) -> dict:
    """Make a JSON schema acceptable to OpenAI strict mode: every object lists all
    its properties as required and forbids extra keys."""
    s = json.loads(json.dumps(schema))

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("type") == "object" or "properties" in node:
                props = node.get("properties", {})
                node["required"] = list(props.keys())
                node["additionalProperties"] = False
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(s)
    return s


# Keywords OpenAI strict mode has rejected at some point. Avoiding all of them keeps the
# schemas valid across model snapshots.
_STRICT_UNSUPPORTED = {"minLength", "maxLength", "pattern", "format", "minimum", "maximum",
                       "exclusiveMinimum", "exclusiveMaximum", "multipleOf", "minItems",
                       "maxItems", "uniqueItems", "patternProperties", "default",
                       "minProperties", "maxProperties", "oneOf", "allOf", "not", "if"}


def check_openai_strict(schema: dict) -> list[str]:
    """Problems OpenAI strict structured outputs would reject, found without an API call.
    Checks the schema as it is sent (after strictify)."""
    s = strictify(schema)
    errs: list[str] = []
    if s.get("type") != "object":
        errs.append("$: root must be an object")
    n_props = 0

    def walk(node: Any, path: str, depth: int) -> None:
        nonlocal n_props
        if not isinstance(node, dict):
            return
        if depth > 10:
            errs.append(f"{path}: nested deeper than 10 levels")
        for k in node:
            if k in _STRICT_UNSUPPORTED:
                errs.append(f"{path}: keyword '{k}' is not supported in strict mode")
        t = node.get("type")
        types = t if isinstance(t, list) else [t]
        if "object" in types or "properties" in node:
            props = node.get("properties", {})
            n_props += len(props)
            if node.get("additionalProperties") is not False:
                errs.append(f"{path}: additionalProperties must be false")
            if sorted(node.get("required", [])) != sorted(props):
                errs.append(f"{path}: every property must be required")
            for k, v in props.items():
                walk(v, f"{path}.{k}", depth + 1)
        if "array" in types:
            if "items" not in node:
                errs.append(f"{path}: array needs items")
            walk(node.get("items"), f"{path}[]", depth + 1)
        if t is None and "anyOf" not in node and "enum" not in node and "$ref" not in node:
            errs.append(f"{path}: missing type")
        for i, sub in enumerate(node.get("anyOf", [])):
            walk(sub, f"{path}.anyOf[{i}]", depth + 1)
        if "enum" in node and "type" in node:
            allowed = {"string": str, "integer": int, "number": (int, float), "boolean": bool,
                       "null": type(None)}
            for v in node["enum"]:
                if not any(isinstance(v, allowed.get(tt, object)) for tt in types):
                    errs.append(f"{path}: enum value {v!r} does not match type {t}")

    walk(s, "$", 0)
    if n_props > 5000:
        errs.append(f"$: {n_props} properties (limit 5000)")
    return errs


def _check_required(schema: dict, data: Any, path: str = "$") -> list[str]:
    """Minimal structural validation: required keys present, arrays are lists."""
    errs: list[str] = []
    t = schema.get("type")
    types = t if isinstance(t, list) else [t]
    if data is None and "null" in types:
        return errs
    if "object" in types or "properties" in schema:
        if not isinstance(data, dict):
            return [f"{path}: expected object"]
        for k in schema.get("required", schema.get("properties", {}).keys()):
            if k not in data:
                errs.append(f"{path}.{k}: missing")
        for k, sub in schema.get("properties", {}).items():
            if k in data:
                errs += _check_required(sub, data[k], f"{path}.{k}")
    elif "array" in types:
        if not isinstance(data, list):
            return [f"{path}: expected array"]
        items = schema.get("items")
        if isinstance(items, dict):
            for i, v in enumerate(data):
                errs += _check_required(items, v, f"{path}[{i}]")
    return errs


def parse_json(text: str) -> Any:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.DOTALL)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if m:
            return json.loads(m.group(0))
        raise


class LLMClient:
    def __init__(
        self,
        profile: Profile,
        cache_path: str | Path,
        *,
        offline: bool | None = None,
        usage_log: str | Path | None = None,
        max_retries: int = 9,
    ) -> None:
        self.profile = profile
        self.cache_path = Path(cache_path)
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.offline = (
            offline if offline is not None else os.environ.get("LEDGER_OFFLINE") == "1"
        )
        self.usage_log = Path(usage_log) if usage_log else None
        self.max_retries = max_retries
        self.forbid_calls: str | None = None   # set: any model call that misses the cache fails
        self._lock = threading.Lock()
        self._db = sqlite3.connect(self.cache_path, check_same_thread=False, timeout=60)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, provider TEXT, model TEXT,"
            " request TEXT, response TEXT, tokens_in INTEGER, tokens_out INTEGER,"
            " created_at REAL)"
        )
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS spend (id INTEGER PRIMARY KEY, ts REAL, model TEXT,"
            " usd REAL)"
        )
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS emb_cache (key TEXT PRIMARY KEY, dim INTEGER, vec BLOB)"
        )
        self._db.commit()
        self._clients: dict[str, Any] = {}

    # ------------------------------------------------------------------ public
    def complete(
        self,
        role: str,
        messages: list[dict[str, str]],
        *,
        schema: dict | None = None,
        schema_name: str = "output",
        tag: str = "",
        temperature: float = 0.0,
        max_tokens: int = 1024,
        stub_input: Any = None,
    ) -> LLMResult:
        rm = self.profile.role(role)
        req = {
            "provider": rm.provider,
            "model": rm.model,
            "messages": messages,
            "schema": schema,
            "json_mode": rm.json_mode if schema else None,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        key = hashlib.sha256(
            json.dumps(req, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()

        hit = self._get(key)
        if hit is not None:
            text, tin, tout = hit
            data = parse_json(text) if schema else None
            # usd = what this call costs (a property of the system); real spend is the
            # spend table, which a cache hit does not touch.
            usage = Usage(calls=1, cached_calls=1, tokens_in=tin, tokens_out=tout,
                          usd=rm.cost(tin, tout))
            self._log(role, rm, tag, usage, cached=True)
            return LLMResult(text, data, usage, True, rm.model)

        if self.offline and rm.provider != "stub":
            raise CacheMiss(f"offline mode: no cached response for {tag or role} ({key[:12]})")
        if self.forbid_calls and rm.provider != "stub":     # the stub is not a model
            raise CacheMiss(f"{self.forbid_calls} (asked for {tag or role})")

        cost_guarded = (rm.price_in + rm.price_out) > 0
        if cost_guarded and self.total_spend() >= self.profile.spend_cap_usd:
            raise BudgetExceeded(
                f"recorded spend ${self.total_spend():.2f} >= cap "
                f"${self.profile.spend_cap_usd:.2f}; raise spend_cap_usd to continue"
            )

        text, tin, tout, data = self._call_validated(rm, messages, schema, schema_name, tag,
                                                     temperature, max_tokens, stub_input)
        usd = rm.cost(tin, tout)
        self._put(key, rm, req, text, tin, tout, usd if cost_guarded else 0.0)
        usage = Usage(calls=1, tokens_in=tin, tokens_out=tout, usd=usd)
        self._log(role, rm, tag, usage, cached=False)
        return LLMResult(text, data, usage, False, rm.model)

    def total_spend(self) -> float:
        with self._lock:
            row = self._db.execute("SELECT COALESCE(SUM(usd), 0) FROM spend").fetchone()
        return float(row[0])

    # Embedding cache lives in the same file so every store shares it.
    def emb_get(self, key: str) -> bytes | None:
        with self._lock:
            row = self._db.execute("SELECT vec FROM emb_cache WHERE key=?", (key,)).fetchone()
        return row[0] if row else None

    def emb_put_many(self, rows: list[tuple[str, int, bytes]]) -> None:
        with self._lock:
            self._db.executemany(
                "INSERT OR REPLACE INTO emb_cache (key, dim, vec) VALUES (?,?,?)", rows
            )
            self._db.commit()

    # ----------------------------------------------------------------- private
    def _get(self, key: str) -> tuple[str, int, int] | None:
        with self._lock:
            row = self._db.execute(
                "SELECT response, tokens_in, tokens_out FROM cache WHERE key=?", (key,)
            ).fetchone()
        return (row[0], row[1], row[2]) if row else None

    def _put(self, key, rm: RoleModel, req, text, tin, tout, usd) -> None:
        with self._lock:
            self._db.execute(
                "INSERT OR REPLACE INTO cache VALUES (?,?,?,?,?,?,?,?)",
                (key, rm.provider, rm.model, json.dumps(req, ensure_ascii=False), text, tin,
                 tout, time.time()),
            )
            if usd:
                self._db.execute(
                    "INSERT INTO spend (ts, model, usd) VALUES (?,?,?)", (time.time(), rm.model, usd)
                )
            self._db.commit()

    def _log(self, role: str, rm: RoleModel, tag: str, usage: Usage, cached: bool) -> None:
        if not self.usage_log:
            return
        rec = {"ts": time.time(), "role": role, "model": rm.model, "tag": tag,
               "tokens_in": usage.tokens_in, "tokens_out": usage.tokens_out,
               "usd": usage.usd, "cached": cached}
        with self._lock:
            self.usage_log.parent.mkdir(parents=True, exist_ok=True)
            with self.usage_log.open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(rec) + "\n")

    def _call_validated(self, rm, messages, schema, schema_name, tag, temperature, max_tokens,
                        stub_input):
        msgs = list(messages)
        if schema and rm.json_mode in ("object", "prompt"):
            msgs = self._with_schema_prompt(msgs, schema)
        last_err = ""
        tin_total = tout_total = 0
        for attempt in range(3):
            text, tin, tout, finish = self._call(rm, msgs, schema, schema_name, tag,
                                                 temperature, max_tokens, stub_input)
            tin_total += tin
            tout_total += tout
            if not schema:
                return text, tin_total, tout_total, None
            if finish == "length":
                # Output hit max_tokens mid-JSON. Ask again with room to finish, rather
                # than asking the model to "fix" a truncated object.
                last_err = f"output cut off at max_tokens={max_tokens}"
                max_tokens = min(max_tokens * 2, 8000)
                continue
            try:
                data = parse_json(text)
                # Strict providers guarantee the schema; for JSON-mode providers (Ollama,
                # Sarvam) only top-level keys are enforced here and callers coerce the rest.
                # A missing list-valued key (e.g. an empty "calc") just means an empty list.
                if rm.json_mode != "schema" and isinstance(data, dict):
                    for k, sub in schema.get("properties", {}).items():
                        if k not in data and sub.get("type") == "array":
                            data[k] = []
                errs = (_check_required(schema, data) if rm.json_mode == "schema" else
                        [f"$.{k}: missing" for k in schema.get("required", [])
                         if not isinstance(data, dict) or k not in data])
                if not errs:
                    return text, tin_total, tout_total, data
                last_err = "; ".join(errs[:5])
            except (json.JSONDecodeError, ValueError) as e:
                last_err = f"invalid JSON: {e}"
            if attempt == 2:
                break
            msgs = msgs + [
                {"role": "assistant", "content": text},
                {"role": "user", "content": f"That output was not valid ({last_err}). "
                                            "Reply again with only the corrected JSON object."},
            ]
        raise JSONOutputError(f"{tag or rm.role}: {last_err}; last output: {text[:300]!r}")

    @staticmethod
    def _with_schema_prompt(messages, schema):
        note = ("\n\nRespond with a single JSON object that matches this JSON schema "
                "exactly, with no other text:\n" + json.dumps(schema))
        out = [dict(m) for m in messages]
        if out and out[0]["role"] == "system":
            out[0]["content"] += note
        else:
            out.insert(0, {"role": "system", "content": note.strip()})
        return out

    _truncation_warned = False
    truncated_calls = 0

    def _warn_truncated(self, sent: int, seen: int) -> None:
        import sys

        LLMClient.truncated_calls += 1
        if not LLMClient._truncation_warned:
            LLMClient._truncation_warned = True
            print(f"\nWARNING: Ollama cut a prompt short: ~{sent} tokens sent, the model saw "
                  f"{seen}. Its context window is too small, so answers are being made from "
                  "partial context. Set OLLAMA_CONTEXT_LENGTH (e.g. 16384), fully quit and "
                  "restart Ollama, and run `uv run python scripts/preflight.py --profile "
                  "ollama` to confirm.\n", file=sys.stderr, flush=True)

    def _client(self, rm: RoleModel):
        if rm.provider in self._clients:
            return self._clients[rm.provider]
        from openai import OpenAI

        key = os.environ.get(rm.api_key_env, "") if rm.api_key_env else "not-needed"
        if rm.api_key_env and not key:
            raise RuntimeError(f"{rm.api_key_env} is not set (provider {rm.provider})")
        headers = {rm.auth_header: key} if rm.auth_header else None
        client = OpenAI(base_url=rm.base_url, api_key=key or "not-needed",
                        default_headers=headers, timeout=rm.timeout, max_retries=0)
        self._clients[rm.provider] = client
        return client

    def _call(self, rm, messages, schema, schema_name, tag, temperature, max_tokens, stub_input):
        if rm.provider == "stub":
            from .stub import respond

            out = respond(tag, messages, schema, stub_input)
            text = out if isinstance(out, str) else json.dumps(out, ensure_ascii=False)
            tin = sum(count_tokens(m["content"]) for m in messages)
            return text, tin, count_tokens(text), "stop"

        import openai

        kwargs: dict[str, Any] = {
            "model": rm.model, "messages": messages, "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if schema and rm.json_mode == "schema":
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": schema_name, "schema": strictify(schema), "strict": True},
            }
        elif schema and rm.json_mode == "object":
            kwargs["response_format"] = {"type": "json_object"}
        if rm.extra_body:
            kwargs["extra_body"] = rm.extra_body

        retryable = (openai.RateLimitError, openai.APITimeoutError, openai.APIConnectionError,
                     openai.InternalServerError)
        for attempt in range(self.max_retries):
            try:
                resp = self._client(rm).chat.completions.create(**kwargs)
                choice = resp.choices[0]
                text = choice.message.content or ""
                refusal = getattr(choice.message, "refusal", None)
                if refusal and not text:
                    text = json.dumps({"refusal": refusal})
                u = resp.usage
                sent = sum(count_tokens(m["content"]) for m in messages)
                tin = u.prompt_tokens if u else sent
                tout = u.completion_tokens if u else count_tokens(text)
                if rm.provider == "ollama" and u and sent > 2000 and tin < 0.8 * sent:
                    self._warn_truncated(sent, tin)
                return text, tin, tout, choice.finish_reason
            except retryable as e:
                if attempt == self.max_retries - 1:
                    raise
                wait = min(60.0, 2 ** attempt + random.random())
                hdr = getattr(getattr(e, "response", None), "headers", None) or {}
                try:
                    wait = max(wait, float(hdr.get("retry-after", 0)))
                except (TypeError, ValueError):
                    pass
                time.sleep(wait)
        raise RuntimeError("unreachable")
