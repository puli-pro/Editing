"""Locate the repository and per-project folders."""

from __future__ import annotations

from pathlib import Path


def find_repo_root(start: Path | None = None) -> Path:
    """Walk up from `start` to the folder holding this project's pyproject.toml.

    Falls back to `start` itself, so commands still work from an unpacked copy.
    """
    here = (start or Path.cwd()).resolve()
    for folder in (here, *here.parents):
        pyproject = folder / "pyproject.toml"
        if pyproject.is_file() and 'name = "reels"' in pyproject.read_text(encoding="utf-8"):
            return folder
    return here


def project_dir(slug: str, root: Path | None = None) -> Path:
    """Folder for one video: projects/<slug>/."""
    return (root or find_repo_root()) / "projects" / slug
