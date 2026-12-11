"""Free-space guard: refuse to start a render that would fill the disk halfway through.

A HyperFrames insert writes Chrome frames and a ProRes 4444 file (tens of MB, more with a long card); a final render
writes a temp file plus the encode. A full drive mid-render leaves a truncated file that looks like a result, so the
renders check first and say which drive is short. Thresholds are deliberately modest: this stops "disk full", not
"disk getting tight" (doctor warns earlier).
"""

from __future__ import annotations

import shutil
from pathlib import Path

from reels.project import ProjectError

GB = 1024 ** 3


def free_gb(path: Path) -> float:
    """Free space, in GB, on the drive that holds `path` (the nearest folder that exists)."""
    p = Path(path)
    while not p.exists() and p != p.parent:
        p = p.parent
    return shutil.disk_usage(p).free / GB


def drive_key(path: Path) -> str:
    """One drive counted once: Windows drive letter, else the mount's device id."""
    p = Path(path).resolve()
    return p.drive.lower() or str(p.anchor)


def short_drives(paths: list[Path], need_gb: float) -> list[tuple[Path, float]]:
    """(path, free GB) for each distinct drive with less than need_gb free."""
    seen: set[str] = set()
    short = []
    for path in paths:
        key = drive_key(path)
        if key in seen:
            continue
        seen.add(key)
        free = free_gb(path)
        if free < need_gb:
            short.append((Path(path), free))
    return short


def free_space_guard(paths: list[Path], need_gb: float, what: str = "render") -> None:
    """Raise ProjectError naming the short drive when any of the paths' drives has less than need_gb free."""
    short = short_drives(paths, need_gb)
    if short:
        listing = "; ".join(f"{p} has {free:.1f} GB free" for p, free in short)
        raise ProjectError(f"not enough disk space for the {what}: {listing} (needs {need_gb:g} GB). "
                           "Free space (`reels clean <slug>`, then empty the insert cache with `reels clean <slug> --cache`) and retry.")
