"""Text embedders behind one interface, with a shared content-hash cache.

- e5:     intfloat/e5-small-v2 via sentence-transformers (local, free, the default
          for real runs). Uses the "query: " / "passage: " prefixes E5 expects.
- openai: an OpenAI-compatible embeddings API (text-embedding-3-small by default; any
          model with "openai:<model>[@<size>]").
- hash:   deterministic feature-hashing embedding with no model download, used by
          tests and in sandboxes without network access. Not for reported results.
"""

from __future__ import annotations

import hashlib
import os
import re
import threading
from typing import TYPE_CHECKING

import numpy as np

from .tokens import count_tokens, truncate_tokens

if TYPE_CHECKING:
    from .llm import LLMClient


def _normalize(m: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(m, axis=1, keepdims=True)
    n[n == 0] = 1.0
    return (m / n).astype(np.float32)


class HashEmbedder:
    name = "hash-512"
    dim = 512

    def _vec(self, text: str) -> np.ndarray:
        toks = re.findall(r"[a-z0-9]+", text.lower())
        feats = toks + [a + "_" + b for a, b in zip(toks, toks[1:])]
        v = np.zeros(self.dim, dtype=np.float32)
        for f in feats:
            h = int.from_bytes(hashlib.md5(f.encode()).digest()[:8], "little")
            v[h % self.dim] += 1.0 if (h >> 63) & 1 else -1.0
        return np.sign(v) * np.log1p(np.abs(v))

    def embed(self, texts: list[str], kind: str = "passage") -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        return _normalize(np.vstack([self._vec(t) for t in texts]))


class E5Embedder:
    name = "e5-small-v2"
    dim = 384

    def __init__(self, model_id: str = "intfloat/e5-small-v2") -> None:
        self.model_id = model_id
        self._model = None
        self._lock = threading.Lock()

    def _load(self):
        if self._model is None:
            os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")   # Windows noise
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_id, device=os.environ.get(
                "LEDGER_EMBED_DEVICE", "cpu"))
        return self._model

    def embed(self, texts: list[str], kind: str = "passage") -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        prefix = "query: " if kind == "query" else "passage: "
        with self._lock:   # one encode at a time; the model is loaded once
            m = self._load().encode([prefix + t for t in texts], batch_size=64,
                                    normalize_embeddings=True, show_progress_bar=False)
        return np.asarray(m, dtype=np.float32)


class OpenAIEmbedder:
    """An OpenAI-compatible embeddings API. `model` may carry a size, as in
    "text-embedding-3-large@1024" (the API shortens the vector; storage drops with it).
    LEDGER_EMBED_BASE_URL and LEDGER_EMBED_KEY_ENV point it at another provider that speaks
    the same API; by default it uses OpenAI with OPENAI_API_KEY."""

    KNOWN_DIMS = {"text-embedding-3-small": 1536, "text-embedding-3-large": 3072,
                  "text-embedding-ada-002": 1536}

    def __init__(self, model: str = "text-embedding-3-small") -> None:
        from openai import OpenAI

        base, _, size = model.partition("@")
        self.model = base
        self.dimensions = int(size) if size else None
        self.dim = self.dimensions or self.KNOWN_DIMS.get(base, 1536)
        # The size is part of the name, so vectors of different sizes never mix in a store.
        self.name = base if not size else f"{base}-{size}"
        key_env = os.environ.get("LEDGER_EMBED_KEY_ENV", "OPENAI_API_KEY")
        kwargs = {"api_key": os.environ.get(key_env)} if os.environ.get(key_env) else {}
        if os.environ.get("LEDGER_EMBED_BASE_URL"):
            kwargs["base_url"] = os.environ["LEDGER_EMBED_BASE_URL"]
        self._client = OpenAI(**kwargs)

    def embed(self, texts: list[str], kind: str = "passage") -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        out = []
        extra = {"dimensions": self.dimensions} if self.dimensions else {}
        # At most 256 inputs and about 250k tokens a request (the API caps a request at
        # 300k tokens and an input at 8,191).
        batch, used = [], 0
        for t in texts:
            t = truncate_tokens(t, 8000, marker="") or " "
            n = count_tokens(t)
            if batch and (len(batch) == 256 or used + n > 250_000):
                out.extend(self._call(batch, extra))
                batch, used = [], 0
            batch.append(t)
            used += n
        if batch:
            out.extend(self._call(batch, extra))
        return _normalize(np.asarray(out, dtype=np.float32))

    def _call(self, batch: list[str], extra: dict) -> list[list[float]]:
        resp = self._client.embeddings.create(model=self.model, input=batch, **extra)
        return [d.embedding for d in resp.data]


class CachedEmbedder:
    """Wraps an embedder with the LLM cache db, so identical text is embedded once
    across every namespace and run."""

    def __init__(self, inner, llm: LLMClient | None) -> None:
        self.inner = inner
        self.llm = llm
        self.name = inner.name
        self.dim = inner.dim

    def embed(self, texts: list[str], kind: str = "passage") -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        if self.llm is None:
            return self.inner.embed(texts, kind)
        keys = [hashlib.sha256(f"{self.name}|{kind}|{t}".encode()).hexdigest() for t in texts]
        out: list[np.ndarray | None] = []
        missing: list[int] = []
        for i, k in enumerate(keys):
            blob = self.llm.emb_get(k)
            if blob is None:
                out.append(None)
                missing.append(i)
            else:
                out.append(np.frombuffer(blob, dtype=np.float32))
        if missing:
            uniq = list(dict.fromkeys(texts[i] for i in missing))
            vecs = self.inner.embed(uniq, kind)
            by_text = dict(zip(uniq, vecs))
            rows = []
            for i in missing:
                v = by_text[texts[i]]
                out[i] = v
                rows.append((keys[i], len(v), np.asarray(v, dtype=np.float32).tobytes()))
            self.llm.emb_put_many(rows)
        return np.vstack(out).astype(np.float32)


def make_embedder(name: str, llm: LLMClient | None = None):
    """name: "hash", "e5", "openai" (text-embedding-3-small) or "openai:<model>[@<size>]",
    e.g. "openai:text-embedding-3-large@1024"."""
    kind, _, model = name.partition(":")
    if kind == "openai":
        inner = OpenAIEmbedder(model or "text-embedding-3-small")
    else:
        inner = {"hash": HashEmbedder, "e5": E5Embedder}[name]()
    return CachedEmbedder(inner, llm)
