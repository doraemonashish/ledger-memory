"""Download the benchmark files used beyond LongMemEval and check them against their pins.

    uv run python scripts/download_hard.py                 # FactConsolidation + BEAM 100K (7 MB)
    uv run python scripts/download_hard.py beam_500k beam_1m
    uv run python scripts/download_hard.py --all           # everything, about 450 MB

Every file is pinned in data/hard_sources.json by dataset revision, size and sha256. A file
that is already present and matches is not downloaded again.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from memeval.data import file_sha256

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "data" / "hard_sources.json"
DEFAULT = ["mab_cr", "beam_100k"]


def fetch(url: str, dest: Path, size: int) -> None:
    tmp = dest.with_name(dest.name + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "ledger-memory/0.1"})
    with urllib.request.urlopen(req, timeout=120) as r, tmp.open("wb") as f:
        done = 0
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            print(f"\r  {done / 1e6:7.1f} / {size / 1e6:.1f} MB", end="", flush=True)
    print()
    tmp.replace(dest)


def main() -> None:
    files = json.loads(SOURCES.read_text(encoding="utf-8"))["files"]
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*", help=f"any of: {', '.join(files)}")
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    names = list(files) if args.all else (args.names or DEFAULT)
    unknown = [n for n in names if n not in files]
    if unknown:
        sys.exit(f"unknown file name(s): {', '.join(unknown)}; known: {', '.join(files)}")
    for name in names:
        spec = files[name]
        dest = ROOT / spec["file"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not (dest.exists() and dest.stat().st_size == spec["bytes"]):
            print(f"downloading {name} ({spec['bytes'] / 1e6:.1f} MB) ...", flush=True)
            fetch(spec["url"], dest, spec["bytes"])
        sha = file_sha256(dest)
        if sha != spec["sha256"] or dest.stat().st_size != spec["bytes"]:
            sys.exit(f"{name}: the file does not match its pin (sha256 {sha[:12]}..., "
                     f"{dest.stat().st_size} bytes). Delete {spec['file']} and run again.")
        print(f"ok  {name}  {spec['file']}  sha256={sha[:16]}...")


if __name__ == "__main__":
    main()
