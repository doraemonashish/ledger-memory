"""Token counting. Uses tiktoken's o200k_base (gpt-4o family) when available and
falls back to a 4-characters-per-token estimate when the encoding can't be loaded
(e.g. in a sandbox without network access)."""

from __future__ import annotations

import threading

_lock = threading.Lock()
_enc = None  # None = not tried yet, False = unavailable


def _encoder():
    global _enc
    if _enc is None:
        with _lock:
            if _enc is None:
                try:
                    import tiktoken

                    _enc = tiktoken.get_encoding("o200k_base")
                except Exception:
                    _enc = False
    return _enc


def count_tokens(text: str) -> int:
    if not text:
        return 0
    enc = _encoder()
    if enc:
        return len(enc.encode(text, disallowed_special=()))
    return max(1, (len(text) + 3) // 4)


def truncate_tokens(text: str, max_tokens: int, marker: str = " …[truncated]") -> str:
    """Cut text to at most max_tokens tokens, appending a visible marker."""
    if max_tokens <= 0:
        return ""
    if count_tokens(text) <= max_tokens:
        return text
    enc = _encoder()
    if enc:
        ids = enc.encode(text, disallowed_special=())
        return enc.decode(ids[:max_tokens]) + marker
    return text[: max_tokens * 4] + marker
