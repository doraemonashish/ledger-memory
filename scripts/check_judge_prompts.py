"""Check that the judge prompts use the benchmarks' official wording.

LongMemEval: downloads src/evaluation/evaluate_qa.py and checks that every sentence of
each prompt in memeval/judge.py appears in it. BEAM: downloads src/prompts.py and
src/evaluation/compute_metrics.py at the pinned commit and does the same for
memeval/beam_prompts.py. Run before a test run (`make check-judge`); fix the prompt file
if anything is reported missing.

    uv run python scripts/check_judge_prompts.py
    uv run python scripts/check_judge_prompts.py evaluate_qa.py prompts.py compute_metrics.py
"""

from __future__ import annotations

import re
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from memeval import beam_prompts as BP
from memeval.judge import PROMPTS

URL = "https://raw.githubusercontent.com/xiaowu0162/LongMemEval/main/src/evaluation/evaluate_qa.py"
BEAM = "https://raw.githubusercontent.com/mohammadtavakoli78/BEAM/b2da22eac88bb0874c64665f13457eb99835774a/"
BEAM_FILES = ["src/prompts.py", "src/evaluation/compute_metrics.py"]


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("\\n", " ")).strip()


def _read(local: str | None, url: str) -> str:
    if local:
        return Path(local).read_text(encoding="utf-8")
    return urllib.request.urlopen(url, timeout=30).read().decode()


def compare(prompts: dict[str, str], upstream_text: str) -> int:
    upstream = norm(re.sub(r"\{[a-z_]*\}", " ", upstream_text))
    missing = 0
    for key, prompt in prompts.items():
        text = re.sub(r"\{[a-z_]*\}", " ", prompt)
        for sent in re.split(r"(?<=[.?:])\s+", norm(text)):
            sent = sent.strip()
            if len(sent) > 25 and sent not in upstream:
                missing += 1
                print(f"[{key}] not found upstream: {sent[:110]}")
    return missing


def main() -> None:
    local = sys.argv[1:]
    lme = _read(local[0] if local else None, URL)
    beam = "\n".join(_read(local[1 + i] if len(local) > 1 + i else None, BEAM + f)
                      for i, f in enumerate(BEAM_FILES))
    missing = compare(PROMPTS, lme.replace("{}", " "))
    print("LongMemEval judge prompts match upstream" if not missing else
          f"LongMemEval: {missing} sentence(s) differ")
    m2 = compare({"beam nugget": BP.NUGGET_JUDGE, "beam equivalence": BP.EQUIV_SYSTEM,
                  "beam equivalence (user)": BP.EQUIV_USER}, beam)
    print("BEAM judge prompts match upstream" if not m2 else f"BEAM: {m2} sentence(s) differ")
    sys.exit(1 if missing or m2 else 0)


if __name__ == "__main__":
    main()
