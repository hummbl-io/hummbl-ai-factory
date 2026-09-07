"""Machine identity resolver for cross-host bus messages."""
from __future__ import annotations

import os
import platform


def current_machine_name(
    env_vars: tuple[str, ...] = ("MACHINE_ID", "COMPUTERNAME", "HOSTNAME"),
    default: str = "unknown",
) -> str:
    """Return a canonical machine name for this host.

    Checks the given environment variables in order, then falls back to
    ``platform.node()``, and finally ``default``.
    """
    for var in env_vars:
        value = os.environ.get(var, "").strip()
        if value:
            return value
    node = platform.node()
    if node:
        return node
    return default
