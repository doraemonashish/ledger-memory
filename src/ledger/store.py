"""SQLite store. One file holds the immutable turn log plus every derived layer.

Design rules:
- `turns` are never updated or deleted by the system (only by an explicit
  user-requested `forget`).
- Facts are append-only; supersession closes a validity window and sets a
  pointer, it never deletes.
- A whole session (turns, rounds, facts, digest, links, embeddings) is written in
  ONE transaction, so a crash leaves it either fully present or fully absent.
"""

from __future__ import annotations

import json
import re
import sqlite3
import threading
import time
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import numpy as np

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS sessions (
  ns TEXT, sid TEXT, source_id TEXT, started_at TEXT, ingested_at REAL,
  PRIMARY KEY (ns, sid));
CREATE UNIQUE INDEX IF NOT EXISTS sessions_src ON sessions (ns, source_id);
CREATE TABLE IF NOT EXISTS turns (
  ns TEXT, tid TEXT, sid TEXT, idx INTEGER, role TEXT, content TEXT, ts TEXT,
  PRIMARY KEY (ns, tid));
CREATE TABLE IF NOT EXISTS rounds (
  ns TEXT, rid TEXT, sid TEXT, turn_ids TEXT, text TEXT, key_text TEXT, ts TEXT,
  PRIMARY KEY (ns, rid));
CREATE TABLE IF NOT EXISTS facts (
  ns TEXT, fid TEXT, sid TEXT, text TEXT, kind TEXT, speaker TEXT, entities TEXT,
  mentioned_at TEXT, event_date TEXT, valid_from TEXT, valid_to TEXT,
  superseded_by TEXT, source_turn_ids TEXT, extractor_version TEXT, source_method TEXT,
  origin TEXT, PRIMARY KEY (ns, fid));
CREATE TABLE IF NOT EXISTS fact_links (
  ns TEXT, new_fid TEXT, old_fid TEXT, label TEXT, PRIMARY KEY (ns, new_fid, old_fid));
CREATE TABLE IF NOT EXISTS digests (
  ns TEXT, sid TEXT, text TEXT, ts TEXT, PRIMARY KEY (ns, sid));
CREATE TABLE IF NOT EXISTS embeddings (
  ns TEXT, item_type TEXT, item_id TEXT, model TEXT, vec BLOB,
  PRIMARY KEY (ns, item_type, item_id, model));
CREATE TABLE IF NOT EXISTS sleeps (
  ns TEXT, proj TEXT, sleep_no INTEGER, created_at REAL, sessions INTEGER,
  committed INTEGER, report TEXT, PRIMARY KEY (ns, proj, sleep_no));
CREATE TABLE IF NOT EXISTS sleep_blobs (
  ns TEXT, proj TEXT, sleep_no INTEGER, name TEXT, value BLOB,
  PRIMARY KEY (ns, proj, sleep_no, name));
CREATE TABLE IF NOT EXISTS answers (
  aid TEXT PRIMARY KEY, ns TEXT, created_at REAL, question TEXT, question_date TEXT,
  system TEXT, record TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS rounds_fts USING fts5(key_text, ns UNINDEXED, rid UNINDEXED, tokenize={tok});
CREATE VIRTUAL TABLE IF NOT EXISTS rounds_raw_fts USING fts5(text, ns UNINDEXED, rid UNINDEXED, tokenize={tok});
CREATE VIRTUAL TABLE IF NOT EXISTS facts_fts USING fts5(text, ns UNINDEXED, fid UNINDEXED, tokenize={tok});
CREATE VIRTUAL TABLE IF NOT EXISTS turns_fts USING fts5(content, ns UNINDEXED, tid UNINDEXED, tokenize={tok});
"""

# SQLite's default tokenizer (unicode61) treats the vowel signs and other combining marks of
# Indic scripts as separators, so "गाड़ी" is indexed as "ग" + "ड" and keyword search over
# Hindi, Tamil, Bengali and the rest ranks on fragments shared by thousands of words. Listing
# those marks as token characters keeps words whole. Latin text tokenizes exactly as before.
# Stores created before this change keep their original index (CREATE ... IF NOT EXISTS).
_INDIC_BLOCKS = [(0x0900, 0x0D7F)]   # Devanagari through Malayalam, incl. Odia and Gurmukhi


def _indic_marks() -> str:
    import unicodedata
    chars = [chr(c) for lo, hi in _INDIC_BLOCKS for c in range(lo, hi + 1)
             if unicodedata.category(chr(c)) in ("Mn", "Mc", "Me")]
    return "".join(chars) + "\u200c\u200d"   # ZWNJ / ZWJ occur inside Indic words


TOKENIZER = "\"unicode61 tokenchars '" + _indic_marks() + "'\""
SCHEMA = _SCHEMA.replace("{tok}", TOKENIZER)

_STOP = set(
    ["a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "could", "did", "do", "does", "for", "from", "had", "has", "have", "how", "i", "if", "in", "into", "is", "it", "its", "me", "my", "of", "on", "or", "our", "so", "than", "that", "the", "their", "them", "then", "there", "these", "they", "this", "to", "was", "we", "were", "what", "when", "where", "which", "who", "why", "will", "with", "would", "you", "your", "about", "any", "been", "being", "both", "each", "few", "more", "most", "other", "some", "such", "only", "own", "same", "too", "very", "just", "also", "should", "now"]
)


_INDIC_WORD = re.compile(r"[\u0900-\u0963\u0966-\u0D7F\u200c\u200d]+")   # no danda (U+0964/5)


def fts_query(text: str, max_terms: int = 32) -> str | None:
    """Turn free text into a safe FTS5 OR-query of quoted terms."""
    toks = [t.lower() for t in re.findall(r"[A-Za-z0-9][A-Za-z0-9'_-]*", text)]
    # Indic-script words (letters with their vowel signs), which the pattern above skips
    # entirely. Text without Indic characters gives exactly the same query as before.
    toks += _INDIC_WORD.findall(text)
    seen, terms = set(), []
    for t in toks:
        t = t.strip("'_-")
        if len(t) < 2 or t in _STOP or t in seen:
            continue
        seen.add(t)
        terms.append('"' + t.replace('"', "") + '"')
        if len(terms) >= max_terms:
            break
    return " OR ".join(terms) if terms else None


class Store:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.db = sqlite3.connect(self.path, check_same_thread=False, timeout=60,
                                  isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.executescript(SCHEMA)
        cols = {r[1] for r in self.db.execute("PRAGMA table_info(facts)")}
        if "source_method" not in cols:   # migrate stores created before this column existed
            self.db.execute("ALTER TABLE facts ADD COLUMN source_method TEXT")
        if "origin" not in cols:
            self.db.execute("ALTER TABLE facts ADD COLUMN origin TEXT")
        self._vec_cache: dict[tuple, tuple[list[str], np.ndarray]] = {}

    def close(self) -> None:
        self.db.close()

    # ------------------------------------------------------------------ writes
    def write_session(
        self,
        ns: str,
        sid: str,
        source_id: str,
        started_at: str,
        turns: list[dict],
        rounds: list[dict],
        facts: list[dict] | None = None,
        digest: str | None = None,
        links: list[dict] | None = None,
        supersede: list[dict] | None = None,
        embeddings: list[tuple[str, str, str, np.ndarray]] | None = None,
    ) -> None:
        """Write everything about one session atomically."""
        with self._lock:
            cur = self.db.cursor()
            cur.execute("BEGIN IMMEDIATE")
            try:
                cur.execute("INSERT INTO sessions VALUES (?,?,?,?,?)",
                            (ns, sid, source_id, started_at, time.time()))
                for t in turns:
                    cur.execute("INSERT INTO turns VALUES (?,?,?,?,?,?,?)",
                                (ns, t["tid"], sid, t["idx"], t["role"], t["content"], started_at))
                    cur.execute("INSERT INTO turns_fts VALUES (?,?,?)", (t["content"], ns, t["tid"]))
                for r in rounds:
                    cur.execute("INSERT INTO rounds VALUES (?,?,?,?,?,?,?)",
                                (ns, r["rid"], sid, json.dumps(r["turn_ids"]), r["text"],
                                 r.get("key_text", r["text"]), started_at))
                    cur.execute("INSERT INTO rounds_fts VALUES (?,?,?)",
                                (r.get("key_text", r["text"]), ns, r["rid"]))
                    cur.execute("INSERT INTO rounds_raw_fts VALUES (?,?,?)", (r["text"], ns, r["rid"]))
                for f in facts or []:
                    cur.execute(
                        "INSERT INTO facts (ns, fid, sid, text, kind, speaker, entities, "
                        "mentioned_at, event_date, valid_from, valid_to, superseded_by, "
                        "source_turn_ids, extractor_version, source_method, origin) "
                        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (ns, f["fid"], sid, f["text"], f["kind"], f["speaker"],
                         json.dumps(f.get("entities", [])), f["mentioned_at"], f.get("event_date"),
                         f["valid_from"], None, None, json.dumps(f["source_turn_ids"]),
                         f.get("extractor_version", ""), f.get("source_method", "extractor"),
                         f.get("origin", f["speaker"])))
                    cur.execute("INSERT INTO facts_fts VALUES (?,?,?)", (f["text"], ns, f["fid"]))
                if digest:
                    cur.execute("INSERT INTO digests VALUES (?,?,?,?)", (ns, sid, digest, started_at))
                for link in links or []:
                    cur.execute("INSERT OR REPLACE INTO fact_links VALUES (?,?,?,?)",
                                (ns, link["new_fid"], link["old_fid"], link["label"]))
                for s in supersede or []:
                    cur.execute(
                        "UPDATE facts SET valid_to=?, superseded_by=? WHERE ns=? AND fid=?"
                        " AND superseded_by IS NULL",
                        (s["valid_to"], s["new_fid"], ns, s["old_fid"]))
                for item_type, item_id, model, vec in embeddings or []:
                    cur.execute("INSERT OR REPLACE INTO embeddings VALUES (?,?,?,?,?)",
                                (ns, item_type, item_id, model,
                                 np.asarray(vec, dtype=np.float32).tobytes()))
                cur.execute("COMMIT")
            except BaseException:
                cur.execute("ROLLBACK")
                raise
            self._vec_cache.clear()

    def save_answer(self, aid: str, ns: str, question: str, question_date: str, system: str,
                    record: dict) -> None:
        with self._lock:
            self.db.execute("INSERT OR REPLACE INTO answers VALUES (?,?,?,?,?,?,?)",
                            (aid, ns, time.time(), question, question_date, system,
                             json.dumps(record, ensure_ascii=False)))

    def forget(self, ns: str) -> int:
        """Physically delete everything stored for a user (a user's erasure request)."""
        tables = ["sessions", "turns", "rounds", "facts", "fact_links", "digests", "embeddings",
                  "answers", "rounds_fts", "rounds_raw_fts", "facts_fts", "turns_fts",
                  "sleeps", "sleep_blobs"]
        with self._lock:
            n = self.db.execute("SELECT COUNT(*) FROM turns WHERE ns=?", (ns,)).fetchone()[0]
            self.db.execute("BEGIN IMMEDIATE")
            for t in tables:
                self.db.execute(f"DELETE FROM {t} WHERE ns=?", (ns,))
            self.db.execute("COMMIT")
            self._vec_cache.clear()
        return n

    def put_embeddings(self, ns: str, rows: list[tuple[str, str, str, np.ndarray]]) -> None:
        """Add vectors outside a session write (a new embedding model for stored items)."""
        if not rows:
            return
        with self._lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                for item_type, item_id, model, vec in rows:
                    self.db.execute("INSERT OR REPLACE INTO embeddings VALUES (?,?,?,?,?)",
                                    (ns, item_type, item_id, model,
                                     np.asarray(vec, dtype=np.float32).tobytes()))
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            self._vec_cache.clear()

    def embedded_ids(self, ns: str, item_type: str, model: str) -> set[str]:
        return {r[0] for r in self.db.execute(
            "SELECT item_id FROM embeddings WHERE ns=? AND item_type=? AND model=?",
            (ns, item_type, model))}

    # ------------------------------------------------------------------ sleeps
    def write_sleep(self, ns: str, proj: str, report: dict, committed: bool,
                    blobs: dict[str, bytes], sessions: int) -> int:
        """Record one sleep (its report and, if committed, the state it produced)."""
        with self._lock:
            row = self.db.execute("SELECT MAX(sleep_no) FROM sleeps WHERE ns=? AND proj=?",
                                  (ns, proj)).fetchone()
            no = (row[0] or 0) + 1
            self.db.execute("BEGIN IMMEDIATE")
            try:
                self.db.execute("INSERT INTO sleeps VALUES (?,?,?,?,?,?,?)",
                                (ns, proj, no, time.time(), sessions, int(committed),
                                 json.dumps(report, ensure_ascii=False, default=str)))
                for name, value in blobs.items():
                    self.db.execute("INSERT INTO sleep_blobs VALUES (?,?,?,?,?)",
                                    (ns, proj, no, name, value))
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
        return no

    def sleeps(self, ns: str, proj: str) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM sleeps WHERE ns=? AND proj=? ORDER BY sleep_no",
                               (ns, proj)).fetchall()

    def sleep_blob(self, ns: str, proj: str, name: str, committed_only: bool = True,
                   sleep_no: int | None = None) -> bytes | None:
        """The named state of the latest committed sleep that wrote it (or of sleep_no)."""
        if sleep_no is not None:
            row = self.db.execute("SELECT value FROM sleep_blobs WHERE ns=? AND proj=? AND "
                                  "sleep_no=? AND name=?", (ns, proj, sleep_no, name)).fetchone()
            return row[0] if row else None
        q = ("SELECT b.value FROM sleep_blobs b JOIN sleeps s ON s.ns=b.ns AND s.proj=b.proj "
             "AND s.sleep_no=b.sleep_no WHERE b.ns=? AND b.proj=? AND b.name=?"
             + (" AND s.committed=1" if committed_only else "")
             + " ORDER BY b.sleep_no DESC LIMIT 1")
        row = self.db.execute(q, (ns, proj, name)).fetchone()
        return row[0] if row else None

    # ------------------------------------------------------------------- reads
    def has_source(self, ns: str, source_id: str) -> bool:
        row = self.db.execute("SELECT 1 FROM sessions WHERE ns=? AND source_id=?",
                              (ns, source_id)).fetchone()
        return row is not None

    def session_count(self, ns: str) -> int:
        return self.db.execute("SELECT COUNT(*) FROM sessions WHERE ns=?", (ns,)).fetchone()[0]

    def sessions(self, ns: str) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM sessions WHERE ns=? ORDER BY started_at, sid", (ns,)).fetchall()

    def session_map(self, ns: str) -> dict[str, sqlite3.Row]:
        return {r["sid"]: r for r in self.sessions(ns)}

    def turns_by_id(self, ns: str, tids: Iterable[str]) -> dict[str, sqlite3.Row]:
        tids = list(dict.fromkeys(tids))
        out: dict[str, sqlite3.Row] = {}
        for i in range(0, len(tids), 500):
            chunk = tids[i:i + 500]
            q = ",".join("?" * len(chunk))
            for r in self.db.execute(f"SELECT * FROM turns WHERE ns=? AND tid IN ({q})",
                                     (ns, *chunk)):
                out[r["tid"]] = r
        return out

    def rounds(self, ns: str) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM rounds WHERE ns=? ORDER BY ts, sid, rid",
                               (ns,)).fetchall()

    def rounds_by_id(self, ns: str, rids: Iterable[str]) -> dict[str, sqlite3.Row]:
        rids = list(dict.fromkeys(rids))
        out: dict[str, sqlite3.Row] = {}
        for i in range(0, len(rids), 500):
            chunk = rids[i:i + 500]
            q = ",".join("?" * len(chunk))
            for r in self.db.execute(f"SELECT * FROM rounds WHERE ns=? AND rid IN ({q})",
                                     (ns, *chunk)):
                out[r["rid"]] = r
        return out

    def facts(self, ns: str, current_only: bool = False) -> list[sqlite3.Row]:
        q = "SELECT * FROM facts WHERE ns=?" + (" AND superseded_by IS NULL" if current_only else "")
        return self.db.execute(q + " ORDER BY mentioned_at, fid", (ns,)).fetchall()

    def fact_chain(self, ns: str, fid: str) -> list[sqlite3.Row]:
        """All versions of a fact, oldest first, following supersession both ways."""
        by_id = {r["fid"]: r for r in self.facts(ns)}
        if fid not in by_id:
            return []
        prev = {r["superseded_by"]: r["fid"] for r in by_id.values() if r["superseded_by"]}
        start = fid
        while start in prev:
            start = prev[start]
        chain, cur, seen = [], start, set()
        while cur and cur in by_id and cur not in seen:
            seen.add(cur)
            chain.append(by_id[cur])
            cur = by_id[cur]["superseded_by"]
        return chain

    def digests(self, ns: str) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM digests WHERE ns=? ORDER BY ts, sid", (ns,)).fetchall()

    def fts(self, ns: str, table: str, text: str, k: int) -> list[tuple[str, float]]:
        """BM25 search. table in {rounds, rounds_raw, facts, turns}."""
        q = fts_query(text)
        if not q:
            return []
        col_id = {"rounds": "rid", "rounds_raw": "rid", "facts": "fid", "turns": "tid"}[table]
        sql = (f"SELECT {col_id} AS id, bm25({table}_fts) AS s FROM {table}_fts "
               f"WHERE {table}_fts MATCH ? AND ns=? ORDER BY s LIMIT ?")
        try:
            rows = self.db.execute(sql, (q, ns, k)).fetchall()
        except sqlite3.OperationalError:
            return []
        return [(r["id"], -float(r["s"])) for r in rows]

    def vectors(self, ns: str, item_type: str, model: str) -> tuple[list[str], np.ndarray]:
        key = (ns, item_type, model)
        if key not in self._vec_cache:
            rows = self.db.execute(
                "SELECT item_id, vec FROM embeddings WHERE ns=? AND item_type=? AND model=?",
                (ns, item_type, model)).fetchall()
            ids = [r["item_id"] for r in rows]
            mat = (np.vstack([np.frombuffer(r["vec"], dtype=np.float32) for r in rows])
                   if rows else np.zeros((0, 1), dtype=np.float32))
            self._vec_cache[key] = (ids, mat)
        return self._vec_cache[key]

    def get_answer(self, aid: str) -> dict | None:
        row = self.db.execute("SELECT * FROM answers WHERE aid=?", (aid,)).fetchone()
        return self._answer_row(row) if row else None

    def last_answer(self, ns: str) -> dict | None:
        row = self.db.execute("SELECT * FROM answers WHERE ns=? ORDER BY created_at DESC LIMIT 1",
                              (ns,)).fetchone()
        return self._answer_row(row) if row else None

    @staticmethod
    def _answer_row(row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        d["record"] = json.loads(d["record"])
        return d

    def stats(self, ns: str) -> dict[str, int]:
        out = {}
        for t in ["sessions", "turns", "rounds", "facts", "digests", "answers"]:
            out[t] = self.db.execute(f"SELECT COUNT(*) FROM {t} WHERE ns=?", (ns,)).fetchone()[0]
        out["superseded_facts"] = self.db.execute(
            "SELECT COUNT(*) FROM facts WHERE ns=? AND superseded_by IS NOT NULL", (ns,)
        ).fetchone()[0]
        return out
