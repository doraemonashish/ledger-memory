import json
from pathlib import Path

import pytest

from ledger.config import load_profile
from ledger.llm import LLMClient
from ledger.memory import Ledger
from ledger.store import Store
from ledger.types import Session, Turn, session_ids

ROOT = Path(__file__).resolve().parents[1]


def load_demo_sessions() -> list[Session]:
    out = []
    for name in ["asha_s1.json", "asha_s2.json"]:
        j = json.loads((ROOT / "demo" / name).read_text(encoding="utf-8"))
        out.append(Session(j["source_id"], j["date"],
                           [Turn(t["role"], t["content"]) for t in j["turns"]]))
    return out


@pytest.fixture
def stub_ledger(tmp_path):
    llm = LLMClient(load_profile("stub"), tmp_path / "cache.db")
    store = Store(tmp_path / "ledger.db")
    return Ledger(store, llm), store, llm


@pytest.fixture
def demo_sessions():
    return session_ids(load_demo_sessions())
