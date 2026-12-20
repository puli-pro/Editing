"""Insert render cache: one HyperFrames render per distinct insert, reused until something it depends on changes.

An insert costs 25-45 s to render (HyperFrames + headless Chrome) and most iterations change one insert of
several. The cache key is a sha256 over everything that can change the pixels:

- the template's source files (every file in hyperframes/templates/<name>/, so a shared style or icon file added
  next to index.html is covered) and the bundled fonts;
- the Python that writes the page (render/insert.py, devices_html.py, icons.py): a change there changes the HTML;
- the insert's own inputs: template, text, data, number, emphasis, accent, compact, pip;
- the look / theme tokens measured from the footage (reels look), not only the accent;
- duration, fps, canvas size, mode and output format;
- the HyperFrames version actually installed (a bump must never serve a render from the old engine);
- for inserts that embed the speaker (pip, kinetic cards): the clip window and the source file's size and mtime;
- the filled page itself, as a last guard against any input this list misses.

Cached files live in projects/<slug>/inserts/.cache/<key>.<ext> next to a <key>.json that records the inputs, so a
miss is explainable. Files are copied in and out (no hard links: Windows and cloud-synced folders). The cache is
bounded (oldest-used files go first) and `reels insert --no-cache` / `reels clean --cache` bypass or empty it.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path
from typing import Callable

SCHEMA = 1                    # bump when the key's recipe changes, so old entries are never matched
MAX_BYTES = 2 * 1024 ** 3     # ProRes 4444 overlays are tens of MB each
MAX_FILES = 80
# The modules that turn plan data into a page. A change in any of them can change the pixels.
PAGE_SOURCES = ("insert.py", "devices_html.py", "icons.py", "beats_html.py", "lockup_html.py")


def _sha(*parts: bytes) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(len(p).to_bytes(8, "big"))
        h.update(p)
    return h.hexdigest()


def hash_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def hash_tree(root: Path) -> str:
    """sha256 over every file under root: relative path and bytes, sorted so the order never matters."""
    parts: list[bytes] = []
    for p in sorted(q for q in root.rglob("*") if q.is_file()):
        parts += [p.relative_to(root).as_posix().encode("utf-8"), hash_file(p).encode("ascii")]
    return _sha(*parts)


def hyperframes_version(repo: Path) -> dict:
    """The pin in hyperframes/package.json and the version really installed in node_modules."""
    out = {"pin": None, "installed": None}
    for key, rel in (("pin", "package.json"), ("installed", "node_modules/hyperframes/package.json")):
        p = repo / "hyperframes" / rel
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        out[key] = (data.get("dependencies") or {}).get("hyperframes") if key == "pin" else data.get("version")
    return out


def source_fingerprint(repo: Path, template_dir: Path, fonts: tuple[str, ...]) -> dict:
    render_dir = Path(__file__).resolve().parent
    fonts_dir = repo / "fonts"
    return {
        "template": hash_tree(template_dir),
        "fonts": _sha(*[f.encode("utf-8") + hash_file(fonts_dir / f).encode("ascii")
                        for f in fonts if (fonts_dir / f).exists()]),
        "page_code": _sha(*[hash_file(render_dir / n).encode("ascii") for n in PAGE_SOURCES
                            if (render_dir / n).exists()]),
    }


def file_stamp(path: Path) -> dict:
    """Identity of a source video without hashing gigabytes: name, size, mtime in ns."""
    st = path.stat()
    return {"name": path.name, "size": st.st_size, "mtime_ns": st.st_mtime_ns}


def make_key(inputs: dict) -> str:
    """sha256 of the canonical JSON of the inputs (sorted keys, no whitespace)."""
    blob = json.dumps({"schema": SCHEMA, **inputs}, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def cache_dir(project_root: Path) -> Path:
    return project_root / "inserts" / ".cache"


def lookup(project_root: Path, key: str, ext: str) -> Path | None:
    path = cache_dir(project_root) / f"{key}.{ext}"
    if path.exists() and path.stat().st_size > 0:
        os.utime(path)            # mark as recently used for pruning
        return path
    return None


def store(project_root: Path, key: str, ext: str, built: Path, inputs: dict) -> Path:
    d = cache_dir(project_root)
    d.mkdir(parents=True, exist_ok=True)
    dest = d / f"{key}.{ext}"
    tmp = d / f"{key}.{ext}.tmp"
    shutil.copy2(built, tmp)
    os.replace(tmp, dest)        # atomic: a crash never leaves a half-written entry that looks valid
    (d / f"{key}.json").write_text(json.dumps({"schema": SCHEMA, **inputs}, indent=1, sort_keys=True,
                                              ensure_ascii=False, default=str), encoding="utf-8")
    prune(project_root)
    return dest


def prune(project_root: Path, max_bytes: int = MAX_BYTES, max_files: int = MAX_FILES) -> list[Path]:
    """Delete the least recently used entries until the cache fits."""
    d = cache_dir(project_root)
    if not d.exists():
        return []
    media = sorted((p for p in d.iterdir() if p.suffix in (".mov", ".mp4")), key=lambda p: p.stat().st_mtime)
    total = sum(p.stat().st_size for p in media)
    gone: list[Path] = []
    while media and (total > max_bytes or len(media) > max_files):
        victim = media.pop(0)
        total -= victim.stat().st_size
        for f in (victim, victim.with_suffix(".json")):
            f.unlink(missing_ok=True)
        gone.append(victim)
    return gone


def clear(project_root: Path) -> tuple[int, int]:
    """Empty the cache. Returns (entries removed, bytes freed)."""
    d = cache_dir(project_root)
    if not d.exists():
        return 0, 0
    n = freed = 0
    for p in d.iterdir():
        if p.is_file():
            freed += p.stat().st_size
            n += p.suffix in (".mov", ".mp4")
            p.unlink()
    return n, freed


def render_cached(project_root: Path, inputs: dict, ext: str, out: Path, render: Callable[[], None],
                  use_cache: bool = True, before_render: Callable[[], None] | None = None) -> bool:
    """Put the insert at `out`: a copy of the cached render on a hit, else render() it and cache the result.
    Returns True on a hit. `render` must write `out`; neither it nor `before_render` (the free-space guard) is
    called on a hit."""
    key = make_key(inputs)
    hit = lookup(project_root, key, ext) if use_cache else None
    if hit is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(hit, out)
        return True
    if before_render is not None:
        before_render()
    render()
    if use_cache and out.exists() and out.stat().st_size > 0:
        store(project_root, key, ext, out, inputs)
    return False
