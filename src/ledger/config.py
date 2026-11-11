"""Loads configs/models.yaml and resolves a model profile."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

DOTENV_LOADED: set[str] = set()     # keys taken from .env
DOTENV_SHADOWED: set[str] = set()   # keys in .env ignored because the environment already had them


def load_dotenv(path: Path | None = None) -> None:
    """Load KEY=VALUE lines from .env (cwd, then repo root) without overriding real env vars.
    Tolerates a byte-order mark (some Notepad versions write one) and quoted values."""
    for p in [path] if path else [Path.cwd() / ".env", repo_root() / ".env"]:
        if p and p.exists():
            for line in p.read_text(encoding="utf-8-sig").splitlines():
                if "=" in line and not line.lstrip().startswith("#"):
                    k, v = line.split("=", 1)
                    k, v = k.strip().lstrip("\ufeff"), v.strip().strip('"').strip("'")
                    if not v:
                        continue
                    if k in os.environ and os.environ[k] != v and k not in DOTENV_LOADED:
                        DOTENV_SHADOWED.add(k)
                    else:
                        os.environ.setdefault(k, v)
                        DOTENV_LOADED.add(k)
            return


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _models_config_path() -> Path:
    env = os.environ.get("LEDGER_MODELS_CONFIG")
    if env:
        return Path(env)
    cwd = Path.cwd() / "configs" / "models.yaml"
    if cwd.exists():
        return cwd
    return repo_root() / "configs" / "models.yaml"


@dataclass(frozen=True)
class RoleModel:
    role: str
    provider: str
    model: str
    price_in: float
    price_out: float
    base_url: str | None
    api_key_env: str | None
    auth_header: str | None
    json_mode: str           # schema | object | prompt
    extra_body: dict | None
    timeout: float = 180.0   # seconds per request; local CPU models need far longer

    def cost(self, tokens_in: int, tokens_out: int) -> float:
        return (tokens_in * self.price_in + tokens_out * self.price_out) / 1_000_000


@dataclass(frozen=True)
class Profile:
    name: str
    embedder: str
    roles: dict[str, RoleModel]
    spend_cap_usd: float

    def role(self, role: str) -> RoleModel:
        if role not in self.roles:
            raise KeyError(f"profile {self.name!r} has no role {role!r}")
        return self.roles[role]


def load_profile(name: str | None = None, path: Path | None = None) -> Profile:
    name = name or os.environ.get("LEDGER_PROFILE", "openai")
    cfg: dict[str, Any] = yaml.safe_load((path or _models_config_path()).read_text(encoding="utf-8"))
    if name not in cfg["profiles"]:
        raise KeyError(f"unknown profile {name!r}; known: {sorted(cfg['profiles'])}")
    prof = cfg["profiles"][name]
    roles = {}
    for role, spec in prof["roles"].items():
        prov = cfg["providers"][spec["provider"]]
        roles[role] = RoleModel(
            role=role,
            provider=spec["provider"],
            model=spec["model"],
            price_in=float(spec.get("price_in", 0.0)),
            price_out=float(spec.get("price_out", 0.0)),
            base_url=prov.get("base_url"),
            api_key_env=prov.get("api_key_env"),
            auth_header=prov.get("auth_header"),
            json_mode=prov.get("json_mode", "object"),
            extra_body=prov.get("extra_body"),
            timeout=float(prov.get("timeout", 180)),
        )
    return Profile(
        name=name,
        embedder=os.environ.get("LEDGER_EMBEDDER", prof.get("embedder", "hash")),
        roles=roles,
        # LEDGER_SPEND_CAP (environment or .env) replaces the file's cap, e.g. for a new key.
        spend_cap_usd=float(os.environ.get("LEDGER_SPEND_CAP") or cfg.get("spend_cap_usd", 90.0)),
    )
