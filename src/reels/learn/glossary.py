"""learnings/glossary.yaml: caption fixes the creator confirmed, gathered across projects.

    - was: బ్రూత్
      text: Bluetooth
      count: 2
      projects: [my-first-reel]

Used on the next reel, never silently:
- `reels captions` marks a transcript word that matches a learned `was` with KNOWN and the fix to propose
  (the creator still confirms; overrides are written only with their OK);
- learned English terms join the loanword list (te-mixed / tenglish) and the key-word picker.
Never fed to the ASR as hotwords: a hint once made the engine insert a word that was never spoken (measured, Phase 0).
"""

from __future__ import annotations

from pathlib import Path

import yaml

from reels.paths import find_repo_root
from reels.render.translit import is_telugu


def path(repo: Path | None = None) -> Path:
    return (repo or find_repo_root()) / "learnings" / "glossary.yaml"


def load(repo: Path | None = None) -> list[dict]:
    p = path(repo)
    if not p.exists():
        return []
    return yaml.safe_load(p.read_text(encoding="utf-8")) or []


def merge(fixes: list[dict], project: str, repo: Path | None = None) -> tuple[int, int]:
    """Add confirmed fixes; returns (new entries, updated entries). Re-running for the same project is a no-op."""
    entries = load(repo)
    index = {(e["was"], e["text"]): e for e in entries}
    new = updated = 0
    for f in fixes:
        key = (f["was"], f["text"])
        if key in index:
            e = index[key]
            if project not in e.get("projects", []):
                e["projects"] = sorted({*e.get("projects", []), project})
                e["count"] = int(e.get("count", 1)) + 1
                updated += 1
        else:
            e = {"was": f["was"], "text": f["text"], "count": 1, "projects": [project]}
            entries.append(e)
            index[key] = e
            new += 1
    entries.sort(key=lambda e: (-int(e.get("count", 1)), e["was"]))
    p = path(repo)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("# Caption fixes the creator confirmed, across projects. Written by `reels learn`.\n"
                 + yaml.safe_dump(entries, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return new, updated


def known_fixes(repo: Path | None = None) -> dict[str, dict]:
    """transcript text -> the most confirmed fix for it."""
    out: dict[str, dict] = {}
    for e in load(repo):
        if e["was"] not in out or e.get("count", 1) > out[e["was"]].get("count", 1):
            out[e["was"]] = e
    return out


def english_terms(repo: Path | None = None) -> tuple[str, ...]:
    """Learned fixes that are single English words (Bluetooth, mono, shortcuts): loanword and key-word candidates."""
    terms = {e["text"] for e in load(repo)
             if e.get("text") and not is_telugu(e["text"]) and " " not in e["text"].strip() and e["text"].isascii()}
    return tuple(sorted(terms))
