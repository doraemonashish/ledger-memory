"""Save an API key to .env without it appearing on screen or in shell history.

    uv run python scripts/set_key.py                 # OPENAI_API_KEY
    uv run python scripts/set_key.py SARVAM_API_KEY

Paste the key when asked (nothing is shown while you type or paste) and press Enter.
The key is written to .env in the repo folder, which git ignores. Other lines in .env
are kept.
"""

from __future__ import annotations

import getpass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    name = sys.argv[1] if len(sys.argv) > 1 else "OPENAI_API_KEY"
    key = getpass.getpass(f"Paste your {name} (hidden) and press Enter: ").strip().strip('"\'')
    if not key:
        sys.exit("nothing entered; .env unchanged")
    if name == "OPENAI_API_KEY" and not key.startswith("sk-"):
        sys.exit("that does not look like an OpenAI key (they start with sk-); .env unchanged")
    env = ROOT / ".env"
    lines = []
    if env.exists():
        lines = [ln for ln in env.read_text(encoding="utf-8-sig").splitlines()
                 if not ln.strip().startswith(name + "=")]
    lines.append(f"{name}={key}")
    env.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    ignored = ".env" in (ROOT / ".gitignore").read_text(encoding="utf-8").split()
    print(f"saved {name} to {env} ({len(key)} characters, ends with ...{key[-4:]}); "
          f"git ignores .env: {'yes' if ignored else 'NO - do not commit it'}")


if __name__ == "__main__":
    main()
