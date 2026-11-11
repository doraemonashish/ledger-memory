"""Check that memeval/judge.py uses the official LongMemEval judge wording.

Downloads src/evaluation/evaluate_qa.py from the LongMemEval repository and checks
that every sentence of each of our prompts appears in it. Run before the final test
run (`make check-judge`); fix judge.py if anything is reported missing.
"""

from __future__ import annotations

import re
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from memeval.judge import PROMPTS

URL = "https://raw.githubusercontent.com/xiaowu0162/LongMemEval/main/src/evaluation/evaluate_qa.py"


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("\\n", " ")).strip()


def main() -> None:
    src = sys.argv[1] if len(sys.argv) > 1 else None
    text = Path(src).read_text(encoding="utf-8") if src else urllib.request.urlopen(URL, timeout=30).read().decode()
    upstream = norm(text.replace("{}", " "))
    missing = 0
    for key, prompt in PROMPTS.items():
        for sent in re.split(r"(?<=[.?])\s+", norm(prompt.replace("{}", " "))):
            sent = sent.strip()
            if len(sent) > 25 and sent not in upstream:
                missing += 1
                print(f"[{key}] not found upstream: {sent[:110]}")
    print("judge prompts match upstream" if not missing else f"{missing} sentence(s) differ")
    sys.exit(1 if missing else 0)


if __name__ == "__main__":
    main()
