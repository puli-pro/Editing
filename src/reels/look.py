"""`reels look <slug>`: an adaptive look measured from the footage (analysis/look.json), so colours suit this video.

A fixed accent fails somewhere: yellow vanished on the creator's cream shirt, cream vanished beside white text. An
editor picks colours against what is actually behind the words. Measured on frames sampled across the reel:
- the caption band (lower third of the frame as rendered): its colours and brightness
- the whole frame: brightness, saturation, warmth (red vs blue balance)
Decided from that:
- accent: the candidate with the best contrast against every caption-band colour, kept away from the band's own hue
  (a shirt-coloured highlight disappears), preferring the brand purple family when it reads
- halo: on from the first draft when white text would fall under 4.5:1 against the band (no QA round trip)
- paper: card paper warm, cool or neutral to sit with the footage's temperature
- grade: a gentle, bounded correction (lift dark footage, calm oversaturation); never a "look" filter
"""

from __future__ import annotations

import colorsys
import json
from pathlib import Path

import numpy as np

BRAND_FAMILY = ("#AE95FF", "#B9A6FF", "#9F87FF", "#C7B8FF")   # #AE95FF: saturated enough (0.42) to read as a colour beside white, light enough for 4.5:1 on the halo
CANDIDATES = (*BRAND_FAMILY, "#FFD400", "#B6FF00", "#7FE7E0", "#FF9B71", "#FFC2D6")
OFFWHITE = (244, 244, 245)
HALO_OPACITY = 0.75          # the soft caption halo (&H50 outline): how dark the band gets behind the words
PAPERS = {"warm": "#ECE6DC", "neutral": "#E6E6E3", "cool": "#E2E6EA"}


def _lum(rgb) -> float:
    def ch(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def hexrgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _hue(rgb) -> float:
    return colorsys.rgb_to_hsv(*(c / 255 for c in rgb))[0]


def _kmeans(px: np.ndarray, k: int = 3, seed: int = 3) -> list[tuple[tuple[int, int, int], float]]:
    rng = np.random.default_rng(seed)
    c = px[rng.choice(len(px), k, replace=False)].astype(np.float32)
    for _ in range(10):
        lab = np.argmin(((px[:, None, :] - c[None]) ** 2).sum(-1), axis=1)
        c = np.array([px[lab == i].mean(0) if np.any(lab == i) else c[i] for i in range(k)])
    share = np.bincount(lab, minlength=k) / len(px)
    return [(tuple(int(v) for v in c[i]), float(share[i])) for i in np.argsort(-share)]


def decide(band: list[tuple[tuple[int, int, int], float]], frame: np.ndarray) -> dict:
    """Pure decision from measured colours (testable without footage)."""
    colours = [c for c, share in band if share >= 0.08] or [band[0][0]]
    main_hue = _hue(band[0][0])
    sat_band = colorsys.rgb_to_hsv(*(v / 255 for v in band[0][0]))[1]
    text_contrast = min(contrast(OFFWHITE, c) for c in colours)
    halo = text_contrast < 4.5
    # With the halo on, the accent sits on the dark halo (about 69% black over the band), not on the shirt.
    behind = [tuple(int(v * (1 - HALO_OPACITY)) for v in c) for c in colours] if halo else colours
    scored = []
    for cand in CANDIDATES:
        rgb = hexrgb(cand)
        worst = min(contrast(rgb, c) for c in behind)
        sat = colorsys.rgb_to_hsv(*(v / 255 for v in rgb))[1]
        dh = abs(_hue(rgb) - main_hue)
        dh = min(dh, 1 - dh)
        same_hue = sat_band > 0.15 and dh < 0.08                      # a highlight in the shirt's own colour vanishes
        # Readability is a bar (4.5:1), not a race: above it contrast only breaks ties. Saturation keeps the accent
        # distinct from the white words; the brand purple wins whenever it reads, off-brand only when it cannot
        # (first version: lime won everywhere because raw contrast and saturation outweighed the brand).
        readable = min(worst, 4.5) + 0.1 * max(0.0, worst - 4.5)
        brand = 3.0 if cand in BRAND_FAMILY and worst >= 4.5 else 0.0
        # The tint must read as a different colour from the white words, not a paler white: saturation below 0.4
        # failed that in review (#B9A6FF "barely distinguishable from white").
        distinct = -2.0 if sat < 0.4 else 0.0
        score = readable + 1.5 * sat + brand + distinct - (3.0 if same_hue else 0.0)
        scored.append((score, worst, cand))
    scored.sort(reverse=True)
    _, accent_contrast, accent = scored[0]
    px = frame.reshape(-1, 3).astype(np.float32) / 255
    luma = float((0.2126 * px[:, 0] + 0.7152 * px[:, 1] + 0.0722 * px[:, 2]).mean())
    mx, mn = px.max(1), px.min(1)
    sat = float(np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0).mean())
    warmth = float(px[:, 0].mean() - px[:, 2].mean())
    tone = "warm" if warmth > 0.04 else "cool" if warmth < -0.03 else "neutral"
    grade = {}
    if luma < 0.36:
        grade["brightness"] = round(min(0.06, (0.42 - luma) * 0.5), 3)
        grade["gamma"] = round(min(1.12, 1 + (0.42 - luma)), 3)
    if sat > 0.42:
        grade["saturation"] = round(max(0.85, 1 - (sat - 0.42)), 3)
    elif sat < 0.12:
        grade["saturation"] = 1.08
    return {"accent": accent, "accent_contrast": round(accent_contrast, 2), "text_contrast": round(text_contrast, 2),
            "halo": halo, "paper": PAPERS[tone], "tone": tone, "luma": round(luma, 3),
            "saturation": round(sat, 3), "warmth": round(warmth, 3), "grade": grade,
            "band": [{"rgb": "#%02X%02X%02X" % c, "share": round(s, 3)} for c, s in band]}


def measure(slug: str, samples: int = 10) -> Path:
    """Sample frames across the reel exactly as framed, measure, decide, write analysis/look.json."""
    import subprocess

    from reels.ff import tool
    from reels.plan.load import load_and_validate
    from reels.project import Project
    from reels.render.run import framing_for

    project = Project.open(slug)
    _, result, platform, _ = load_and_validate(project)
    probes = project.read_json(project.analysis / "probe.json")
    faces = project.read_json(project.analysis / "faces.json") if (project.analysis / "faces.json").exists() else {}
    crops, _ = framing_for(result.segments, probes, faces)
    zone = platform.get("safe_zone") or {"y": [270, 1250]}
    frames, bands = [], []
    picks = np.linspace(0, len(result.segments) - 1, min(samples, len(result.segments))).round().astype(int)
    for k in picks:
        s, c = result.segments[k], crops[k]
        t = s.start + s.duration / 2
        raw = subprocess.run([tool("ffmpeg"), "-v", "error", "-ss", f"{t:.3f}", "-i", str(project.raw / s.source),
                              "-frames:v", "1", "-vf", f"crop={c.w}:{c.h}:{c.x}:{c.y},scale=108:192",
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        if len(raw) < 108 * 192 * 3:
            continue
        img = np.frombuffer(raw[:108 * 192 * 3], np.uint8).reshape(192, 108, 3)
        frames.append(img)
        y1 = int(zone["y"][1] / 10)
        bands.append(img[max(0, y1 - 22):y1, 10:98].reshape(-1, 3))     # the caption band: ~220 px above the zone floor
    look = decide(_kmeans(np.concatenate(bands).astype(np.float32)), np.stack(frames))
    look["measured_on"] = len(frames)
    out = project.analysis / "look.json"
    out.write_text(json.dumps(look, indent=2) + "\n", encoding="utf-8")
    return out


def load(project_root: Path) -> dict | None:
    p = project_root / "analysis" / "look.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def grade_filter(look: dict | None) -> str:
    g = (look or {}).get("grade") or {}
    if not g:
        return ""
    parts = [f"{k}={v}" for k, v in g.items()]
    return ",eq=" + ":".join(parts)
