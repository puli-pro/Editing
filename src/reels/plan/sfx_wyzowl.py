"""wyzowl/sfx-kit (CC0) as an SFX kit: 320 sounds with their sync points, ready for `plan/sfx.py`.

The WAVs live in sfx/wyzowl/sounds/ (gitignored, 66 MB, installed with `reels setup --sfx-kit PATH`); sounds.json
(the kit's own catalogue, with a sha256 per file) and kit.lock.json (our aliases and the pinned source commit) are
committed. The loader turns the catalogue into the same `{"dir", "roles"}` shape the Earshot `crisp` kit uses:

- every sound is a role under its own id (`whoosh-fast-soft`, `pop-small-in`, `data-number-land` ...), so a plan cue
  can name any of the 320 sounds directly;
- our older role names (`tick`, `pop`, `whoosh.short`, `hit` ...) are aliases, so presets and moments keep working
  when a preset says `sfx: {kit: wyzowl}`;
- placement uses the sound's own `sync.at`: the take starts `sync.at` seconds before the moment it must land on.
  `sync.meets` decides how QA measures the landing: `move-peak` and `arrival` land on the loudest point (peak),
  `instant`, `action-start` and `release` on the first rise (onset);
- `under_voiceover_db` (the level the kit recommends when a sound overlaps speech) is kept per role and applied
  only when the preset opts in with `sfx.under_voice: true`. The stem is already sidechain-ducked under the voice,
  so applying it by default would duck twice.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

KIT = "wyzowl"
SOURCE_URL = "https://github.com/wyzowl/sfx-kit"
PEAK_MEETS = {"move-peak", "arrival"}

# Our role names (used by presets, moments and plans) -> the kit's sound ids.
ALIASES = {
    "tick": "click-tap-soft", "tick.crisp": "click-button-firm", "tock": "click-clip-soft",
    "hit": "impact-medium-firm", "land": "impact-heavy-soft", "land.light": "impact-light-soft",
    "pop": "pop-small-in", "whoosh.short": "whoosh-fast-soft", "whoosh.long": "whoosh-medium-soft",
    "suck": "reverse-whoosh-short-soft", "riser": "riser-2s-soft", "drop": "bass-sub-drop-short",
    "key": "keyboard-letter-soft", "key.space": "keyboard-space-soft", "key.return": "keyboard-return-soft",
    "click": "click-mouse-medium", "click.confirm": "click-toggle-on-soft", "snap": "click-snap-medium",
    "swell": "riser-1s-soft", "bell": "tone-ding-mid", "text": "keyboard-typing-quick-short",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def role_from_sound(s: dict) -> dict:
    """One catalogue entry as a kit role. The sync point is both onset and peak: whichever `align` names lands on it."""
    at = float((s.get("sync") or {}).get("at") or 0.0)
    meets = (s.get("sync") or {}).get("meets") or "instant"
    return {
        "align": "peak" if meets in PEAK_MEETS else "onset",
        "meets": meets,
        "level_db": float((s.get("level") or {}).get("lufs") or 0.0),
        "under_voiceover_db": s.get("under_voiceover_db"),
        "fits_seconds": s.get("fits_seconds"),
        "takes": [{"file": s["file"], "onset_s": at, "peak_s": at, "duration_s": float(s.get("duration") or 0.0)}],
    }


def build_roles(catalog: dict, aliases: dict[str, str]) -> dict[str, dict]:
    roles = {s["id"]: role_from_sound(s) for s in catalog["sounds"]}
    for name, target in aliases.items():
        if target in roles:
            roles[name] = roles[target]
    return roles


def load(lock_path: Path, lock: dict) -> dict:
    """The kit dict for plan/sfx.py: {"dir", "roles"}; raises FileNotFoundError when files are missing."""
    base = lock_path.parent
    catalog_path = base / lock.get("catalog", "sounds.json")
    if not catalog_path.exists():
        raise FileNotFoundError(f"sfx/{KIT}/{catalog_path.name} is missing: `reels setup --sfx-kit <path to a "
                                f"clone of {SOURCE_URL}>`")
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    roles = build_roles(catalog, lock.get("aliases") or ALIASES)
    missing = sorted({t["file"] for r in roles.values() for t in r["takes"] if not (base / t["file"]).exists()})
    if missing:
        raise FileNotFoundError(f"sfx/{KIT}/ is missing {len(missing)} sound(s) (e.g. {missing[0]}); "
                                f"`reels setup --sfx-kit <path to a clone of {SOURCE_URL}>`")
    return {"dir": base, "roles": roles}


def install(src: Path, repo: Path, commit: str | None = None, log=print) -> Path:
    """Copy a clone of wyzowl/sfx-kit into sfx/wyzowl/, check every WAV against the catalogue's sha256, write the lock."""
    src = Path(src)
    catalog_path = src / "sounds.json"
    if not catalog_path.exists():
        raise FileNotFoundError(f"{src} is not a clone of {SOURCE_URL} (no sounds.json)")
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    if catalog.get("license") != "CC0-1.0":
        raise ValueError(f"sounds.json says licence {catalog.get('license')!r}, expected CC0-1.0; not installing")
    dest = repo / "sfx" / KIT
    bad: list[str] = []
    for s in catalog["sounds"]:
        f = src / s["file"]
        if not f.exists() or sha256_file(f) != s["sha256"]:
            bad.append(s["id"])
    if bad:
        raise ValueError(f"{len(bad)} sound(s) missing or failing their sha256 (e.g. {bad[0]}); nothing installed")
    dest.mkdir(parents=True, exist_ok=True)
    for name in ("sounds.json", "sounds.schema.json", "LICENSE", "GUIDE.md", "catalogue.md"):
        if (src / name).exists():
            shutil.copy2(src / name, dest / name)
    for s in catalog["sounds"]:
        target = dest / s["file"]
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / s["file"], target)
    lock = {"kit": KIT, "version": catalog.get("version"), "source": SOURCE_URL, "source_commit": commit,
            "licence": "CC0-1.0", "catalog": "sounds.json", "catalog_sha256": sha256_file(dest / "sounds.json"),
            "sounds": len(catalog["sounds"]), "aliases": ALIASES}
    (dest / "kit.lock.json").write_text(json.dumps(lock, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    log(f"installed {len(catalog['sounds'])} sounds into {dest}")
    return dest
