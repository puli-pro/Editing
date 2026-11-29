"""Load KEY=VALUE pairs from the repo's .env into os.environ (standard library only).

Rules: variables already set in the shell win; empty values are skipped, so an unfilled
template line never masks a real setting; values are never printed or logged.
"""

from __future__ import annotations

import os
from pathlib import Path


def parse_env(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):]
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        elif " #" in value:  # inline comment after an unquoted value
            value = value.split(" #", 1)[0].rstrip()
        if key and value:
            values[key] = value
    return values


def load_env(path: Path) -> list[str]:
    """Apply `path` to os.environ. Returns the names set (never the values)."""
    if not path.is_file():
        return []
    applied = []
    for key, value in parse_env(path.read_text(encoding="utf-8")).items():
        if key not in os.environ:
            os.environ[key] = value
            applied.append(key)
    return applied
