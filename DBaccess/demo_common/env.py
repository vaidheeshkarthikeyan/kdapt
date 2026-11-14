"""Load KEY=VALUE settings from docker/.env and the repo-root .env.

Variables already set in the process environment win, so any setting can be
overridden per run (e.g. DEMO_DB_HOST=remote-server python build_demo.py).
"""

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ENV_FILES = (REPO_ROOT / "docker" / ".env", REPO_ROOT / ".env")

_loaded = False


def load_env() -> None:
    global _loaded
    if _loaded:
        return
    for path in ENV_FILES:
        if not path.exists():
            continue
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            value = value.strip().strip('"').strip("'")
            os.environ.setdefault(key.strip(), value)
    _loaded = True


def setting(name: str, default: str | None = None, required: bool = False) -> str | None:
    load_env()
    value = os.environ.get(name, default)
    if required and not value:
        raise SystemExit(f"Missing setting {name} (set it in docker/.env or the environment)")
    return value
