"""Glyph coverage: every character a caption shows must exist in a bundled font (knowledge base 14.2, 28.2, 29).

libass quietly falls back to a system font, or draws an empty box, when the styled font lacks a character. On the
creator's Windows machine that fallback is not the font we tested, so a Telugu vowel sign, a rupee sign or an emoji
can come out wrong without any error. This reads each font's character map (the `cmap` table) directly, so it needs
no extra dependency, and checks the caption text against the fonts in `fonts/`.
"""

from __future__ import annotations

import re
import struct
import unicodedata
from pathlib import Path

from reels.qa.checks import Finding

FONT_EXTS = (".ttf", ".otf")
_TAG = re.compile(r"\{[^}]*\}")


def cmap(path: Path) -> set[int]:
    """Code points a TrueType/OpenType font maps to a glyph (formats 4 and 12; others are skipped)."""
    data = Path(path).read_bytes()
    if len(data) < 12:
        return set()
    num_tables = struct.unpack(">H", data[4:6])[0]
    off = None
    for k in range(num_tables):
        tag, _, offset, _ = struct.unpack(">4sIII", data[12 + 16 * k: 28 + 16 * k])
        if tag == b"cmap":
            off = offset
            break
    if off is None:
        return set()
    n = struct.unpack(">H", data[off + 2: off + 4])[0]
    points: set[int] = set()
    for k in range(n):
        pid, eid, sub = struct.unpack(">HHI", data[off + 4 + 8 * k: off + 12 + 8 * k])
        if pid not in (0, 3):                                   # Unicode or Windows Unicode subtables only
            continue
        s = off + sub
        fmt = struct.unpack(">H", data[s: s + 2])[0]
        if fmt == 4:
            seg2 = struct.unpack(">H", data[s + 6: s + 8])[0]
            segs = seg2 // 2
            ends = struct.unpack(f">{segs}H", data[s + 14: s + 14 + seg2])
            starts = struct.unpack(f">{segs}H", data[s + 16 + seg2: s + 16 + 2 * seg2])
            deltas = struct.unpack(f">{segs}h", data[s + 16 + 2 * seg2: s + 16 + 3 * seg2])
            ro_at = s + 16 + 3 * seg2
            ranges = struct.unpack(f">{segs}H", data[ro_at: ro_at + seg2])
            for i in range(segs):
                for c in range(starts[i], ends[i] + 1):
                    if c == 0xFFFF:
                        continue
                    if ranges[i] == 0:
                        gid = (c + deltas[i]) & 0xFFFF
                    else:
                        at = ro_at + 2 * i + ranges[i] + 2 * (c - starts[i])
                        gid = struct.unpack(">H", data[at: at + 2])[0] if at + 2 <= len(data) else 0
                        gid = (gid + deltas[i]) & 0xFFFF if gid else 0
                    if gid:
                        points.add(c)
        elif fmt == 12:
            groups = struct.unpack(">I", data[s + 12: s + 16])[0]
            for g in range(groups):
                a, b, first = struct.unpack(">III", data[s + 16 + 12 * g: s + 28 + 12 * g])
                if first or a:                                   # glyph 0 is .notdef
                    points.update(range(a, b + 1))
    return points


def coverage(fonts_dir: Path) -> set[int]:
    """Union of the code points of every bundled font."""
    out: set[int] = set()
    for p in sorted(Path(fonts_dir).iterdir()) if Path(fonts_dir).is_dir() else []:
        if p.suffix.lower() in FONT_EXTS:
            try:
                out |= cmap(p)
            except (OSError, struct.error):
                continue
    return out


def _needs_glyph(ch: str) -> bool:
    if ch.isspace():
        return False
    cat = unicodedata.category(ch)
    return cat not in ("Cc", "Cf")                      # zero-width joiners and controls draw nothing


# What a symbol becomes when no bundled font can draw it (the fontsource Latin subsets carry no rupee sign).
# Readable text beats a tofu box; a font with the glyph (an OFL download, ask first) removes the need.
FALLBACK = {"₹": "Rs ", "→": "->", "←": "<-", "✓": "", "✔": "", "✗": "x", "•": "·", "…": "..."}


def safe_text(text: str, covered: set[int]) -> str:
    """`text` with every symbol no bundled font has replaced by its FALLBACK (unknown symbols stay: QA reports them)."""
    if not text or not covered:
        return text
    out = []
    for ch in text:
        if ch in FALLBACK and ord(ch) not in covered:
            out.append(FALLBACK[ch])
        else:
            out.append(ch)
    return "".join(out).replace("Rs  ", "Rs ")


_COVERED: dict[str, set[int]] = {}


def bundled_coverage(fonts_dir: Path | None = None) -> set[int]:
    """coverage() of the repo's fonts/, read once per process."""
    if fonts_dir is None:
        from reels.paths import find_repo_root

        fonts_dir = find_repo_root() / "fonts"
    key = str(fonts_dir)
    if key not in _COVERED:
        _COVERED[key] = coverage(Path(fonts_dir))
    return _COVERED[key]


def missing(text: str, covered: set[int]) -> list[str]:
    """Characters in `text` that no bundled font has, in order of first appearance."""
    seen: list[str] = []
    for ch in text:
        if _needs_glyph(ch) and ord(ch) not in covered and ch not in seen:
            seen.append(ch)
    return seen


def ass_texts(ass_path: Path) -> list[tuple[float, str]]:
    """(start seconds, visible text) of each Dialogue event, override tags and \\N line breaks removed."""
    out = []
    for line in Path(ass_path).read_text(encoding="utf-8").splitlines():
        if line.startswith("Dialogue:"):
            parts = line.split(",", 9)
            h, m, s = parts[1].split(":")
            text = _TAG.sub("", parts[9] if len(parts) > 9 else "").replace("\\N", " ").replace("\\n", " ").replace("\\h", " ")
            out.append((int(h) * 3600 + int(m) * 60 + float(s), text))
    return out


def check_glyph_coverage(ass_path: str | Path | None, fonts_dir: str | Path) -> list[Finding]:
    if not ass_path or not Path(ass_path).exists():
        return []
    covered = coverage(Path(fonts_dir))
    if not covered:
        return [Finding("glyph coverage", "warn", f"no readable fonts in {fonts_dir}; glyphs not checked")]
    bad: dict[str, float] = {}
    for t, text in ass_texts(Path(ass_path)):
        for ch in missing(text, covered):
            bad.setdefault(ch, t)
    if bad:
        first = ", ".join(f"{ch!r} (U+{ord(ch):04X}, first at {t:.1f} s)" for ch, t in list(bad.items())[:6])
        return [Finding("glyph coverage", "fail", f"{len(bad)} character(s) in the captions are in no bundled font: "
                        f"{first}. Replace them in word_overrides, or add a font that has them to fonts/",
                        {"missing": [f"U+{ord(c):04X}" for c in bad]})]
    return [Finding("glyph coverage", "pass", "every caption character is in a bundled font")]
