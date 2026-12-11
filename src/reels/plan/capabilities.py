"""The capability registry (library/capabilities.yaml): what the pipeline can show, and which need each thing serves.

Single source of truth for matching a detected need to a picture. `check_registry()` fails when a drawn primitive has no
entry (or an entry has no primitive), so the registry cannot drift from the code.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[3]
NEEDS = ("key_term", "energy_peak", "attention_reset", "question", "emphasis", "quantity", "comparison", "proof", "demonstration",
         "sequence", "lookup", "definition", "alert", "pointing", "state_change", "level", "sound", "recap", "call_to_action",
         "promise", "illustration", "topic_shift")


@lru_cache(maxsize=1)
def load() -> dict[str, dict]:
    doc = yaml.safe_load((REPO / "library" / "capabilities.yaml").read_text(encoding="utf-8")) or {}
    return {k: {"fill": "assist", "min_s": 2.0, "kind": "primitive", **v} for k, v in doc.items()}


def serving(need: str, kinds: tuple[str, ...] = ("primitive",)) -> list[str]:
    """Capabilities that answer `need`, in registry order."""
    return [n for n, c in load().items() if need in c.get("serves", []) and c["kind"] in kinds]


def serves(name: str, need: str) -> bool:
    return need in (load().get(name) or {}).get("serves", [])


def check_registry(primitives: dict[str, str]) -> list[str]:
    """Problems between the registry and the drawn primitives (name -> template dir)."""
    reg, out = load(), []
    for name, tpl in primitives.items():
        if name not in reg:
            out.append(f"primitive {name} has no capability entry")
        elif reg[name].get("template") != tpl:
            out.append(f"{name}: registry template {reg[name].get('template')} != code template {tpl}")
    for name, c in reg.items():
        if c["kind"] == "primitive" and name not in primitives:
            out.append(f"capability {name} has no primitive in the code")
        for need in c.get("serves", []):
            if need not in NEEDS:
                out.append(f"{name} serves unknown need {need}")
    return out
