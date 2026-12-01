"""Music bed with a licence gate.

Default is no baked-in music (add it in the Instagram or YouTube app). A track baked into the export must sit in
music/ and have a row in music/LICENSES.csv that allows commercial use on this platform; otherwise validation
fails, so neither a draft nor a final renders with it.

    "music": {"file": "music/lofi-01.mp3", "gain_db": -18, "duck": true, "reason": "calm bed under the tips"}

gain_db: the bed's loudness relative to the voice target (the creative reference: "music 18 dB under the voice").
duck: dip the music a further few dB while words are spoken (sidechain on the voice).
"""

from __future__ import annotations

import csv
from pathlib import Path

GAIN_RANGE = (-30.0, -8.0)
YES = {"yes", "true", "y", "1"}


def licence_row(repo: Path, file_name: str) -> dict | None:
    path = repo / "music" / "LICENSES.csv"
    if not path.exists():
        return None
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if (row.get("file") or "").strip() == file_name:
                return row
    return None


def resolve(plan: dict, platform: dict, duration: float, repo: Path) -> tuple[dict | None, list[str], list[str]]:
    """The music settings to mix, or None. Returns (music, errors, warnings)."""
    m = plan.get("music")
    if not m:
        return None, [], []
    errors: list[str] = []
    warnings: list[str] = []
    f = str(m.get("file", ""))
    name = Path(f).name
    if not f.startswith("music/") or ".." in f:
        return None, [f"music: file must be inside music/ (got {f!r})"], []
    if not (repo / f).is_file():
        return None, [f"music: {f} not found"], []
    row = licence_row(repo, name)
    plat = str(platform.get("platform") or plan.get("platform") or "")
    if row is None:
        errors.append(f"music: {name} has no row in music/LICENSES.csv; a track without a licence record "
                      "cannot be exported (add the row with its source and licence, or drop the music)")
    else:
        if (row.get("commercial_use") or "").strip().lower() not in YES:
            errors.append(f"music: {name} is not cleared for commercial use (music/LICENSES.csv)")
        allowed = {p.strip().lower() for p in (row.get("platforms_allowed") or "").replace(";", ",").split(",") if p.strip()}
        if plat and not ({plat, "all"} & allowed):
            errors.append(f"music: {name} is not licensed for {plat} (allowed: {', '.join(sorted(allowed)) or 'none'})")
    gain = m.get("gain_db", -18)
    if not isinstance(gain, (int, float)) or not GAIN_RANGE[0] <= gain <= GAIN_RANGE[1]:
        errors.append(f"music: gain_db must be {GAIN_RANGE[0]:g} to {GAIN_RANGE[1]:g} (relative to the voice)")
    limit = platform.get("warn_music_over") or (platform.get("length_seconds") or {}).get("warn_music_over")
    if limit and duration > float(limit):
        warnings.append(f"music: a {plat} over {limit} s with third-party music can be blocked worldwide on one claim")
    if errors:
        return None, errors, warnings
    return {"file": f, "gain_db": float(gain), "duck": bool(m.get("duck", True))}, [], warnings
