"""Portable filesystem roots for the AI Factory.

Hardcoded Anvil home paths are not part of the public contract. Callers
override with HUMMBL_PROJECTS_DIR / HUMMBL_AGENTS_DIR.
"""

from __future__ import annotations

import os
from pathlib import Path


def projects_root() -> Path:
    raw = os.environ.get("HUMMBL_PROJECTS_DIR") or os.environ.get("PROJECTS_DIR")
    if raw:
        return Path(raw).expanduser()
    return Path.home() / "PROJECTS"


def agents_root() -> Path:
    raw = os.environ.get("HUMMBL_AGENTS_DIR")
    if raw:
        return Path(raw).expanduser()
    return Path.home() / ".agents"


def schema_dir() -> Path:
    here = Path(__file__).resolve().parent
    candidates = (
        here.parent / "schemas" / "ai_factory",
        here / "schemas",
    )
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    return candidates[0]
