"""Turn two public benchmarks into the harness's shared-history format.

- FactConsolidation (MemoryAgentBench, split Conflict_Resolution): a numbered list of
  facts in which later facts contradict earlier ones, with single-hop and multi-hop
  questions about the final state.
- BEAM: long user-assistant conversations with 20 probing questions each, covering ten
  memory abilities, scored against a rubric.

Both functions take rows as plain dicts (what `pyarrow.Table.to_pylist()` returns for the
published parquet files) and return a "shared-histories" dict: histories stored once, questions
pointing at them. Nothing here calls a model.
"""

from __future__ import annotations

import ast
import re
from collections import OrderedDict
from datetime import datetime, timedelta

from ledger.tokens import count_tokens


def approx_tokens(text: str) -> int:
    """Token estimate used to SIZE data (4 characters per token). The converted files must
    come out byte for byte the same on every machine, and the exact tokenizer is not
    always available (count_tokens falls back to this same estimate without it)."""
    return max(1, (len(text) + 3) // 4) if text else 0

# ===================================================================== FactConsolidation
# The facts are MQuAKE sentence templates. A fact is prefix + subject + middle + value.
_FC_PRE = [
    ("The author of ", " is "), ("The capital of ", " is "), ("The chairperson of ", " is "),
    ("The chief executive officer of ", " is "), ("The director of ", " is "),
    ("The head coach of ", " is "),
    ("The headquarters of ", " is located in the city of "),
    ("The name of the current head of state in ", " is "),
    ("The name of the current head of the ", " government is "),
    ("The official language of ", " is "), ("The origianl broadcaster of ", " is "),
    ("The original broadcaster of ", " is "), ("The original language of ", " is "),
    ("The type of music that ", " plays is "), ("The univeristy where ", " was educated is "),
    ("The university where ", " was educated is "), ("The company that produced ", " is "),
]
_FC_MID = [
    " is a citizen of ", " was born in the city of ", " died in the city of ", " is married to ",
    " plays the position of ", " is associated with the sport of ",
    " is affiliated with the religion of ", " was founded by ", " was developed by ",
    " was created by ", " was created in the country of ", " is located in the continent of ",
    " is located in the country of ", " is located in the city of ", " worked in the city of ",
    " works in the field of ", " is employed by ", " speaks the language of ",
    " was written in the language of ", " is famous for ", " was performed by ", "'s child is ",
    " was founded in the city of ",
]
FC_NOTE = (
    "The records are numbered facts the user asked you to remember. A fact with a larger "
    "number is newer: when two facts disagree, the one with the larger number is true. "
    "Answer only from these facts, even where they differ from the real world, and keep "
    "the answer very short."
)
FC_USER = "The following context is the facts I have learned:\n"
FC_ASSISTANT = "I have learned the facts and I will answer the question you ask."


def fc_parse(fact: str) -> tuple[str, str, str] | None:
    """(template, subject, value) of one fact sentence, or None."""
    s = fact[:-1] if fact.endswith(".") else fact
    for pre, mid in _FC_PRE:
        if s.startswith(pre):
            i = s.find(mid, len(pre)) if mid == " is " else s.rfind(mid)
            if i > len(pre):
                return pre + "{}" + mid, s[len(pre):i], s[i + len(mid):]
    best = None
    for mid in _FC_MID:
        i = s.find(mid)
        if i > 0 and (best is None or i < best[0]):
            best = (i, mid)
    if best:
        i, mid = best
        return "{}" + mid, s[:i], s[i + len(mid):]
    if s.startswith("The ") and " is " in s:      # "The Prime Minister of Sweden is ..."
        i = s.rfind(" is ")
        return "The {} is ", s[4:i], s[i + 4:]
    return None


def fc_facts(context: str) -> list[tuple[int, str]]:
    out = []
    for line in context.split("\n"):
        m = re.match(r"(\d+)\. (.*)$", line)
        if m:
            out.append((int(m.group(1)), m.group(2)))
    return out


def fc_keys(facts: list[tuple[int, str]]) -> "OrderedDict[tuple[str, str], list[tuple[int, str]]]":
    """(template, subject) -> [(fact number, value), ...] in the order stated."""
    keys: OrderedDict = OrderedDict()
    for n, text in facts:
        p = fc_parse(text)
        if p:
            keys.setdefault((p[0], p[1]), []).append((n, p[2]))
    return keys


def fc_convert(rows: list[dict], chunk_tokens: int = 512, start: str = "2024-01-01") -> dict:
    """rows: the eight Conflict_Resolution rows. One history per length (the single-hop
    and multi-hop rows of a length hold the same facts). The facts are cut into chunks of
    about `chunk_tokens` tokens (estimated as 4 characters per token, so the file is the
    same on every machine), the chunk size MemoryAgentBench uses for this task; each
    chunk is one session, one session per day, so dates rise with the fact numbers."""
    histories: dict[str, dict] = {}
    questions: list[dict] = []
    contexts: dict[str, str] = {}
    day0 = datetime.fromisoformat(start)
    for row in rows:
        m = re.fullmatch(r"factconsolidation_(sh|mh)_(\d+k)", row["metadata"]["source"])
        if not m:
            continue
        hop, length = m.group(1), m.group(2)
        hid = f"fc-{length}"
        facts = fc_facts(row["context"])
        if hid in contexts:
            if contexts[hid] != row["context"]:
                raise ValueError(f"{hid}: single-hop and multi-hop contexts differ")
        else:
            contexts[hid] = row["context"]
            chunks, cur, cur_tok = [], [], 0
            for n, text in facts:
                line = f"{n}. {text}"
                t = approx_tokens(line) + 1
                if cur and cur_tok + t > chunk_tokens:
                    chunks.append(cur)
                    cur, cur_tok = [], 0
                cur.append((n, line))
                cur_tok += t
            if cur:
                chunks.append(cur)
            histories[hid] = {
                "session_ids": [f"{hid}-c{i:04d}" for i in range(len(chunks))],
                "dates": [(day0 + timedelta(days=i)).strftime("%Y-%m-%dT09:00")
                          for i in range(len(chunks))],
                "sessions": [[{"role": "user",
                               "content": FC_USER + "\n".join(line for _, line in c)},
                              {"role": "assistant", "content": FC_ASSISTANT}] for c in chunks],
                "fact_session": {str(n): f"{hid}-c{i:04d}" for i, c in enumerate(chunks)
                                 for n, _ in c},
            }
        h = histories[hid]
        keys = fc_keys(facts)
        last_day = datetime.fromisoformat(h["dates"][-1]) + timedelta(days=1)
        ids = row["metadata"].get("qa_pair_ids") or []
        for i, (q, answers) in enumerate(zip(row["questions"], row["answers"])):
            answers = [str(a) for a in answers]
            meta = {"benchmark": "factconsolidation", "hop": {"sh": "single", "mh": "multi"}[hop],
                    "length": length, "answers": answers, "reader_note": FC_NOTE,
                    "stratum": f"{hop}-{length}"}
            evidence = []
            if hop == "sh":
                # The key whose final value is the answer and whose subject is in the question.
                hit = [(k, v) for k, v in keys.items()
                       if v[-1][1] in answers and k[1].lower() in q.lower()]
                if len(hit) == 1:
                    (_, _), versions = hit[0]
                    meta["stale"] = [val for _, val in versions[:-1] if val not in answers]
                    meta["versions"] = len(versions)
                    evidence = [[h["fact_session"][str(versions[-1][0])], 0]]
            questions.append({
                "question_id": str(ids[i]) if i < len(ids) else f"{hid}-{hop}-{i}",
                "question_type": f"{meta['hop']}-hop", "question": q, "answer": answers[0],
                "question_date": last_day.strftime("%Y-%m-%dT09:00"), "history_id": hid,
                "answer_session_ids": [e[0] for e in evidence], "evidence": evidence,
                "meta": meta})
    for h in histories.values():
        del h["fact_session"]
    return {"format": "shared-histories", "source": "MemoryAgentBench Conflict_Resolution",
            "histories": histories, "questions": questions}


# ================================================================================== BEAM
BEAM_NOTE = "If the answer is a list or a sequence, put each item on its own line."
ABILITIES = ["abstention", "contradiction_resolution", "event_ordering",
             "information_extraction", "instruction_following", "knowledge_update",
             "multi_session_reasoning", "preference_following", "summarization",
             "temporal_reasoning"]
_GOLD = ["answer", "ideal_answer", "ideal_response", "ideal_summary", "expected_compliance"]
_MARKER = re.compile(r"\s*->->\s*[\w,/() ]*\s*$")


def beam_anchor(text: str | None) -> datetime | None:
    """BEAM writes dates as "March-15-2024"."""
    if not text:
        return None
    for fmt in ("%B-%d-%Y", "%B %d, %Y", "%Y-%m-%d", "%b-%d-%Y"):
        try:
            return datetime.strptime(text.strip(), fmt)
        except ValueError:
            continue
    return None


def _flat_ids(src) -> list[int]:
    """The field is a list, a list with nested lists, or a dict of lists; absent for
    questions that have no source."""
    if src is None:
        return []
    if isinstance(src, dict):
        return [i for v in src.values() for i in _flat_ids(v)]
    if isinstance(src, (list, tuple)):
        return [i for v in src for i in _flat_ids(v)]
    return [int(src)]


def beam_batches(row: dict) -> list[list[dict]]:
    """The conversation as a list of batches of messages, ids unique across the whole
    conversation. The 10M files nest the same batches inside ten "plans" whose message ids
    restart; they are shifted the way BEAM's own loader does it."""
    chat = row["chat"]
    if chat and isinstance(chat[0], dict):                      # BEAM-10M
        out, last = [], -1
        for plan in chat:
            batches = next(v for v in plan.values() if v is not None)
            shift = last + 1 if out else 0
            for b in batches:
                msgs = [dict(m, id=m["id"] + shift) for turn in b["turns"] for m in turn]
                out.append(msgs)
            last = out[-1][-1]["id"]
        return out
    return [list(b) for b in chat]


def beam_convert(rows: list[dict], size: str) -> dict:
    """rows: conversations of one BEAM split; size: its label ("100k", "1m", ...).
    A session is one thread of the conversation: a main question and the messages after it
    up to the next main question (the unit BEAM's own code calls a turn). Sessions carry
    the date of their batch's time anchor, a minute apart, in the original order."""
    histories: dict[str, dict] = {}
    questions: list[dict] = []
    for row in rows:
        cid = str(row["conversation_id"])
        hid = f"beam-{size}-c{cid}"
        sids, dates, sessions = [], [], []
        where: dict[int, tuple[str, int]] = {}
        day = datetime(2024, 1, 1)
        for b, batch in enumerate(beam_batches(row), 1):
            anchor = next((beam_anchor(m.get("time_anchor")) for m in batch
                           if beam_anchor(m.get("time_anchor"))), None)
            day = max(anchor, day + timedelta(days=1)) if anchor else day + timedelta(days=30)
            threads: list[list[dict]] = []
            for m in batch:
                if m.get("question_type") == "main_question" or not threads:
                    threads.append([])
                threads[-1].append(m)
            for j, th in enumerate(threads, 1):
                sid = f"{hid}-b{b}-q{j}"
                turns = []
                for k, m in enumerate(th):
                    # Generation left a marker like " ->-> 3,8" at the end of user messages
                    # (and of a few assistant messages that echoed it).
                    text = _MARKER.sub("", m["content"] or "")
                    turns.append({"role": m["role"], "content": text})
                    where[int(m["id"])] = (sid, k)
                sids.append(sid)
                dates.append((day + timedelta(hours=9, minutes=j)).strftime("%Y-%m-%dT%H:%M"))
                sessions.append(turns)
        histories[hid] = {"session_ids": sids, "dates": dates, "sessions": sessions}
        asked = (day + timedelta(days=1)).strftime("%Y-%m-%dT09:00")
        probes = row["probing_questions"]
        if isinstance(probes, str):
            probes = ast.literal_eval(probes)
        category = (row.get("conversation_seed") or {}).get("category") or "unknown"
        for ability in ABILITIES:
            for i, p in enumerate(probes.get(ability) or []):
                rubric = [str(r) for r in p.get("rubric") or []]
                if not rubric:
                    raise ValueError(f"{hid} {ability} #{i}: no rubric")
                src = _flat_ids(p.get("source_chat_ids"))
                unknown = [s for s in src if s not in where]
                if unknown:
                    raise ValueError(f"{hid} {ability} #{i}: source ids {unknown[:5]} are not "
                                     "messages of this conversation")
                evidence = [list(where[s]) for s in dict.fromkeys(src)]
                gold = next((str(p[k]) for k in _GOLD if p.get(k)), "; ".join(rubric))
                questions.append({
                    "question_id": f"{hid}-{ability}-{i}", "question_type": ability,
                    "question": p["question"], "answer": gold, "question_date": asked,
                    "history_id": hid,
                    "answer_session_ids": list(dict.fromkeys(e[0] for e in evidence)),
                    "evidence": evidence,
                    "meta": {"benchmark": "beam", "size": size, "conversation": cid,
                             "category": category, "ability": ability,
                             "difficulty": p.get("difficulty"), "rubric": rubric,
                             "ordered": ability == "event_ordering",
                             "abstention": ability == "abstention",
                             "reader_note": BEAM_NOTE, "stratum": ability}})
    return {"format": "shared-histories", "source": f"BEAM {size}", "histories": histories,
            "questions": questions}


def history_tokens(history: dict) -> int:
    return sum(count_tokens(t["content"]) for s in history["sessions"] for t in s)


# ============================================================================== subsets
def fc_split(data: dict, seed: int = 2028, n_build: int = 30) -> dict[str, list[str]]:
    """build: `n_build` single-hop and `n_build` multi-hop questions on the shortest
    history. test: every question on the 32K history. long: the 64K and 262K histories."""
    import numpy as np

    rng = np.random.default_rng(seed)
    by: dict[tuple[str, str], list[str]] = {}
    for q in data["questions"]:
        by.setdefault((q["meta"]["length"], q["meta"]["hop"]), []).append(q["question_id"])
    build: list[str] = []
    for hop in ("single", "multi"):
        ids = sorted(by.get(("6k", hop), []))
        build += [ids[i] for i in rng.permutation(len(ids))[:n_build]]
    return {"fc_build": sorted(build),
            "fc_test": sorted(by.get(("32k", "single"), []) + by.get(("32k", "multi"), [])),
            "fc_long": sorted(i for (length, _), ids in by.items()
                              if length in ("64k", "262k") for i in ids)}


def beam_split(data: dict, size: str, seed: int = 2028, with_build: bool = True,
               n_test: int | None = None) -> dict[str, list[str]]:
    """test: one conversation per subject category, drawn at random, with all of its
    questions, so the ten abilities stay balanced and no category dominates. build: one
    more conversation from the category that has the most. pool: every other conversation
    (used to check that the test conversations are not unusual). With `n_test`, only that
    many conversations are drawn, from different categories."""
    import numpy as np

    rng = np.random.default_rng(seed)
    cat: dict[str, str] = {}
    qids: dict[str, list[str]] = {}
    for q in data["questions"]:
        cat[q["history_id"]] = q["meta"]["category"]
        qids.setdefault(q["history_id"], []).append(q["question_id"])
    by_cat: dict[str, list[str]] = {}
    for h in sorted(cat, key=lambda h: int(h.rsplit("-c", 1)[1])):
        by_cat.setdefault(cat[h], []).append(h)
    test = []
    for c in sorted(by_cat):
        test.append(by_cat[c][int(rng.integers(len(by_cat[c])))])
    if n_test is not None:
        test = [test[i] for i in sorted(rng.permutation(len(test))[:n_test])]
    build = []
    if with_build:
        rest = {c: [h for h in hs if h not in test] for c, hs in by_cat.items()}
        c = max(sorted(rest), key=lambda c: len(rest[c]))
        if rest[c]:
            build = [rest[c][int(rng.integers(len(rest[c])))]]
    pool = [h for h in cat if h not in test and h not in build]
    out = {f"beam_{size}_test": sorted(i for h in test for i in qids[h]),
           f"beam_{size}_pool": sorted(i for h in pool for i in qids[h])}
    if with_build:
        out[f"beam_{size}_build"] = sorted(i for h in build for i in qids[h])
        # Two pool conversations kept for a later fresh test (drawn with a second seed, so
        # the draws above are unchanged).
        r2 = np.random.default_rng(seed + 1)
        spool = sorted(pool, key=lambda h: int(h.rsplit("-c", 1)[1]))
        fresh = [spool[i] for i in sorted(r2.permutation(len(spool))[:2])]
        out[f"beam_{size}_fresh"] = sorted(i for h in fresh for i in qids[h])
        out[f"beam_{size}_fresh_conversations"] = fresh
        # The rest of the pool: the fresh test of the read-time changes (EVAL section 14).
        rest2 = [h for h in spool if h not in fresh]
        out[f"beam_{size}_fresh2"] = sorted(i for h in rest2 for i in qids[h])
        out[f"beam_{size}_fresh2_conversations"] = rest2
    out[f"beam_{size}_conversations"] = {"test": test, "build": build, "pool": sorted(pool)}
    return out
