"""readcheck: can a viewer read what is on screen, and does the reel open on a picture? (Phase 14.5)

Three deterministic checks, no tokens:

1. Reading hold. A text insert (card, chip, kinetic line) must stay up long enough to read:
   `READ_BASE_S + READ_PER_WORD_S * words`, never under `READ_MIN_S` for a card of two or more words
   (`READ_MIN_ONE_WORD_S` for a single word). The words counted are the insert's primary text only (`text`,
   `data.text/label/title/headline`), because a UI mockup's rows are decoration the speaker names aloud.
   Below the need is a warning (the cut is the creator's call); below `FAIL_SHARE` of it is a fail.
2. Opening frame. Frame 0 must not be blank (flat black or white): the first thing a viewer sees decides the swipe.
3. Overlay clipping. An overlay's own canvas is a box; painted pixels touching its edge mean a template drew
   outside it and the text is cut off. Read from the insert's alpha channel, not from the finished video.

Phrases the creator can tune live at the top of the file; sources: docs/plan.md Revision 7 section 7.6.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from reels.qa.checks import Finding

READ_BASE_S = 0.5
READ_PER_WORD_S = 0.35
READ_MIN_S = 1.4
READ_MIN_ONE_WORD_S = 1.0
FAIL_SHARE = 0.6              # a hold under 60% of the need cannot be read
BLANK_STD = 3.0               # luma standard deviation of a frame with nothing in it
BLANK_LOW, BLANK_HIGH = 12.0, 243.0   # mean luma of flat black / flat white
EDGE_PX = 2
EDGE_ALPHA = 48               # of 255: a visible pixel on the canvas edge
EDGE_MIN_PIXELS = 6           # a lone antialiased corner pixel is not clipping

_TEXT_KEYS = ("text", "label", "title", "headline")
_WORD_ID = re.compile(r"^w_\d+$")


def need_seconds(words: int) -> float:
    """Seconds a card of `words` words must stay on screen to be read."""
    if words <= 0:
        return 0.0
    floor = READ_MIN_ONE_WORD_S if words == 1 else READ_MIN_S
    return max(floor, READ_BASE_S + READ_PER_WORD_S * words)


def primary_text(entry: dict) -> str:
    """The text a viewer is meant to read on an insert: its `text` and the headline-like fields of its data."""
    parts = [str(entry.get("text") or "")]
    data = entry.get("data") or {}
    for key in _TEXT_KEYS:
        v = data.get(key)
        if isinstance(v, str) and not _WORD_ID.match(v):
            parts.append(v)
    return " ".join(p for p in parts if p).strip()


def count_words(text: str) -> int:
    return len([w for w in re.split(r"\s+", text.strip()) if w])


def check_reading_hold(render_info: dict, plan_inserts: list[dict]) -> list[Finding]:
    by_id = {i.get("id"): i for i in plan_inserts}
    found: list[Finding] = []
    for ins in render_info.get("inserts") or []:
        entry = by_id.get(ins["id"], {})
        if ins.get("mode") == "behind":
            continue                                  # text behind the head is read as a word, not a sentence
        words = count_words(primary_text(entry))
        if words == 0:
            continue
        hold = round(ins["end"] - ins["start"], 2)
        need = round(need_seconds(words), 2)
        data = {"insert": ins["id"], "words": words, "hold_s": hold, "need_s": need}
        if hold + 1e-6 >= need:
            found.append(Finding("reading time", "pass", f"{ins['id']}: {words} word(s) held {hold:g} s (needs {need:g} s)", data))
        elif hold < FAIL_SHARE * need:
            found.append(Finding("reading time", "fail", f"{ins['id']}: {words} word(s) held only {hold:g} s, needs about "
                                 f"{need:g} s to be read; lengthen its word window or shorten the text", data))
        else:
            found.append(Finding("reading time", "warn", f"{ins['id']}: {words} word(s) held {hold:g} s, "
                                 f"{need:g} s would read comfortably", data))
    return found


def frame_stats(frame) -> tuple[float, float]:
    """(mean, std) of the luma of an RGB frame (rec.709 weights)."""
    import numpy as np

    f = np.asarray(frame, dtype=np.float32)
    luma = 0.2126 * f[..., 0] + 0.7152 * f[..., 1] + 0.0722 * f[..., 2]
    return float(luma.mean()), float(luma.std())


def is_blank(mean: float, std: float) -> bool:
    return std < BLANK_STD and (mean < BLANK_LOW or mean > BLANK_HIGH)


def check_opening_frame(render: Path) -> list[Finding]:
    from reels.qa.checks import _frames_rgb

    frame = _frames_rgb(render, [0.0])[0]
    if frame is None:
        return [Finding("opening frame", "warn", "could not decode the first frame")]
    mean, std = frame_stats(frame)
    data = {"mean_luma": round(mean, 1), "std_luma": round(std, 1)}
    if is_blank(mean, std):
        return [Finding("opening frame", "fail", f"frame 0 is blank (luma {mean:.0f}, spread {std:.1f}): open on the "
                        "speaker or a card, not a flat colour", data)]
    return [Finding("opening frame", "pass", f"frame 0 has a picture (luma {mean:.0f}, spread {std:.1f})", data)]


def edge_pixels(alpha) -> int:
    """How many pixels with a visible alpha sit in the outer EDGE_PX band of an alpha plane (H x W)."""
    import numpy as np

    a = np.asarray(alpha)
    band = np.zeros(a.shape, dtype=bool)
    band[:EDGE_PX, :] = band[-EDGE_PX:, :] = True
    band[:, :EDGE_PX] = band[:, -EDGE_PX:] = True
    return int(((a > EDGE_ALPHA) & band).sum())


def overlay_alpha(path: Path, at_s: float):
    """The alpha plane of one frame of an overlay .mov (H x W uint8), or None."""
    import numpy as np

    from reels.ff import ffprobe_json, tool

    try:
        v = next(s for s in ffprobe_json(path)["streams"] if s.get("codec_type") == "video")
    except (StopIteration, Exception):
        return None
    w, h = int(v["width"]), int(v["height"])
    proc = subprocess.run([tool("ffmpeg"), "-v", "error", "-ss", f"{at_s:.3f}", "-i", str(path), "-frames:v", "1",
                           "-vf", "format=rgba", "-f", "rawvideo", "-"], capture_output=True)
    if len(proc.stdout) < w * h * 4:
        return None
    return np.frombuffer(proc.stdout[:w * h * 4], dtype=np.uint8).reshape(h, w, 4)[..., 3]


def check_overlay_clipping(render_info: dict, project_root: Path) -> list[Finding]:
    found: list[Finding] = []
    for ins in render_info.get("inserts") or []:
        if ins.get("mode") in ("card", "behind"):
            continue                                  # cards are opaque; behind-text is matted, not boxed
        path = project_root / ins["file"]
        if not path.exists():
            continue
        hold = ins["end"] - ins["start"]
        # Sample the settled middle of the hold and a moment before the end: entrances and exits move through the edge.
        worst = 0
        for frac in (0.5, 0.75):
            a = overlay_alpha(path, hold * frac)
            if a is not None:
                worst = max(worst, edge_pixels(a))
        if worst >= EDGE_MIN_PIXELS:
            found.append(Finding("insert clipping", "warn", f"{ins['id']}: {worst} painted pixels touch the edge of its "
                                 "canvas, so text or shapes may be cut off; widen the template or shorten the text",
                                 {"insert": ins["id"], "edge_pixels": worst}))
        else:
            found.append(Finding("insert clipping", "pass", f"{ins['id']}: nothing painted on its canvas edge",
                                 {"insert": ins["id"], "edge_pixels": worst}))
    return found
