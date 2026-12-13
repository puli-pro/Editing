"""What a render reads besides the plan, as hashes: so a change to any of it is seen, never silently rendered.

Audit 2026-12-13: a re-transcription renumbered the words and the unchanged plan still validated; a graphic kept its old
text after the plan changed; a glossary or brief edit after approval changed the final's captions.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from reels.project import Project

# The plan fields that change a graphic's pixels. Position (x, y, scale) does not: the file is the same.
INSERT_FIELDS = ("template", "text", "data", "number", "emph", "accent", "compact", "pip", "from_word", "to_word")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _file(path: Path) -> str | None:
    if not path.is_file():
        return None
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def glossary_terms(project: Project) -> list[str]:
    from reels.learn.glossary import english_terms

    return sorted({*(str(g) for g in project.brief().get("glossary") or []), *english_terms()})


def render_inputs(project: Project, plan: dict) -> dict[str, str | None]:
    """{label: hash} of the transcript, the brief, the caption glossary and every graphic file the plan uses."""
    out = {"transcript (words.json)": _file(project.words_path),
           "brief.yaml": _file(project.root / "brief.yaml"),
           "caption glossary": _sha(json.dumps(glossary_terms(project), ensure_ascii=False).encode("utf-8"))}
    for ins in plan.get("inserts") or []:
        if ins.get("file"):
            out[f"graphic {ins.get('id')}"] = _file(project.root / ins["file"])
    return out


def insert_fingerprint(entry: dict) -> str:
    return _sha(json.dumps({k: entry.get(k) for k in INSERT_FIELDS}, sort_keys=True, ensure_ascii=False).encode("utf-8"))


def _sidecar(project_root: Path, entry: dict) -> Path:
    return (project_root / entry["file"]).with_suffix(".src.json")


def stamp_insert(project_root: Path, entry: dict) -> None:
    """Written by `reels insert` beside the graphic: what the plan asked for when it was drawn."""
    _sidecar(project_root, entry).write_text(json.dumps({"fingerprint": insert_fingerprint(entry)}) + "\n",
                                             encoding="utf-8")


def stale_inserts(project_root: Path, plan: dict) -> list[str]:
    """Graphics whose plan entry changed since they were drawn. Files drawn before stamps existed are not judged."""
    out = []
    for e in plan.get("inserts") or []:
        if not (e.get("template") and e.get("file") and (project_root / e["file"]).is_file()):
            continue
        side = _sidecar(project_root, e)
        if side.is_file() and json.loads(side.read_text(encoding="utf-8")).get("fingerprint") != insert_fingerprint(e):
            out.append(e["id"])
    return out
