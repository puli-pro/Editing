"""Housekeeping and measurement: `reels clean` and `reels reference`.

clean       Every draft and its work folder were kept forever. Keeps the newest N drafts (and the
            final), deletes older drafts, their reports, work folders and QA test variants.
reference   The only real accuracy number comes from what was actually said. `init` writes the
            current transcript, one line per segment, for the user to correct; `score` compares
            the transcript with that corrected text (WER and CER). Corrected references become the
            regression set for every future speech-to-text change.
"""

from __future__ import annotations

import json
import shutil
import unicodedata
from pathlib import Path

from reels.project import Project


def _size(path: Path) -> int:
    if path.is_file():
        return path.stat().st_size
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def clean(slug: str, keep: int = 2, dry_run: bool = False) -> tuple[list[Path], int]:
    project = Project.open(slug)
    import re

    drafts_dir = project.renders / "draft"
    files = sorted(drafts_dir.glob("*.mp4")) if drafts_dir.exists() else []
    stamp = re.compile(rf"^{re.escape(slug)}-\d{{8}}-\d{{6}}$")
    plain = [p for p in files if stamp.match(p.stem)]                 # real drafts, oldest first
    variants = [p for p in files if p not in plain]                   # QA self-test files (...-25fps)
    doomed: list[Path] = []
    for p in plain[:-keep] if keep else plain:
        doomed += [p, p.with_name(p.stem + ".render.json")]
    for p in variants:
        doomed += [p, p.with_name(p.stem + ".render.json")]
    work = project.renders / "work"
    if work.exists():
        doomed += [d for d in work.iterdir() if d.is_dir()]
    doomed = [p for p in doomed if p.exists()]
    freed = sum(_size(p) for p in doomed)
    if not dry_run:
        for p in doomed:
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    return doomed, freed


def reference_init(slug: str) -> Path:
    project = Project.open(slug)
    data = json.loads(project.words_path.read_text(encoding="utf-8"))
    out = project.root / "reference.txt"
    if out.exists():
        raise FileExistsError(f"{out} already exists; edit it, or delete it to start again")
    lines = ["# Correct each line to exactly what was said, then run: uv run reels reference score " + slug,
             "# Keep one line per segment. Lines starting with # are ignored.", ""]
    lines += [f"{s['text']}" for s in data["segments"]]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFC", text).lower()
    kept = [" " if unicodedata.category(ch).startswith(("P", "S")) else ch for ch in text]
    return " ".join("".join(kept).split())


def _distance(a: list, b: list) -> int:
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, d[0] = d[0], i
        for j, y in enumerate(b, 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (x != y))
    return d[-1]


def score_text(reference: str, hypothesis: str) -> dict:
    ref, hyp = _norm(reference), _norm(hypothesis)
    wer = _distance(ref.split(), hyp.split()) / max(len(ref.split()), 1)
    rc, hc = ref.replace(" ", ""), hyp.replace(" ", "")
    cer = _distance(list(rc), list(hc)) / max(len(rc), 1)
    return {"reference_words": len(ref.split()), "transcript_words": len(hyp.split()),
            "wer": round(wer, 4), "cer": round(cer, 4)}


def reference_score(slug: str) -> dict:
    project = Project.open(slug)
    ref_path = project.root / "reference.txt"
    if not ref_path.exists():
        raise FileNotFoundError(f"No reference.txt. Run `uv run reels reference init {slug}` and correct it.")
    reference = " ".join(l for l in ref_path.read_text(encoding="utf-8").splitlines() if not l.startswith("#"))
    data = json.loads(project.words_path.read_text(encoding="utf-8"))
    result = score_text(reference, " ".join(w["text"] for w in data["words"]))
    result.update({"engine": data.get("engine"), "model": data.get("model"),
                   "mode": (data.get("meta") or {}).get("mode")})
    return result
