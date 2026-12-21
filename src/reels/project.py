"""One video project: projects/<slug>/ and everything inside it."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import yaml

from reels.paths import find_repo_root

VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".mkv"}


class ProjectError(RuntimeError):
    pass


@dataclass
class Project:
    slug: str
    root: Path

    @classmethod
    def open(cls, slug: str, repo: Path | None = None) -> "Project":
        repo = repo or find_repo_root()
        root = repo / "projects" / slug
        if not root.is_dir():
            raise ProjectError(f"No project at {root}. Copy projects/_template/ to projects/{slug}/ "
                               "and put your takes in raw/.")
        return cls(slug, root)

    # --- paths ---
    @property
    def raw(self) -> Path: return self.root / "raw"
    @property
    def analysis(self) -> Path: return self.root / "analysis"
    @property
    def words_path(self) -> Path: return self.analysis / "words.json"
    @property
    def plan_path(self) -> Path: return self.root / "edit_plan.json"
    @property
    def approved_path(self) -> Path: return self.root / "approved.json"
    @property
    def renders(self) -> Path: return self.root / "renders"

    def sources(self) -> list[Path]:
        files = sorted(p for p in self.raw.glob("*") if p.suffix.lower() in VIDEO_EXTS)
        if not files:
            raise ProjectError(f"No takes in {self.raw}. Supported: {', '.join(sorted(VIDEO_EXTS))}")
        return files

    def brief(self) -> dict:
        path = self.root / "brief.yaml"
        return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}) if path.exists() else {}

    def speech_language(self) -> str:
        """The reel's speech language: brief.yaml if set (and not 'auto'), else what ingest detected
        (diagnostics.json language_probe.chosen), else the transcript's language (words.json)."""
        raw = str(self.brief().get("speech_language") or "").strip()
        if raw and raw.lower() != "auto":
            return raw
        diag_p = self.analysis / "diagnostics.json"
        if diag_p.exists():
            try:
                chosen = str(((self.read_json(diag_p).get("language_probe") or {}).get("chosen")) or "").strip()
                if chosen:
                    return chosen
            except (OSError, ValueError):
                pass
        if self.words_path.exists():
            try:
                lang = str((self.read_json(self.words_path).get("language")) or "").strip()
                if lang:
                    return lang
            except (OSError, ValueError):
                pass
        return ""

    def read_json(self, path: Path) -> dict:
        return json.loads(path.read_text(encoding="utf-8"))

    def write_json(self, path: Path, data: dict) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return path


def sha256_file(path: Path, chunk: int = 1 << 22) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while block := f.read(chunk):
            h.update(block)
    return h.hexdigest()


def load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
