"""`reels look <slug>`: an adaptive look measured from the footage (analysis/look.json), so colours suit this video.

A fixed palette fails somewhere: yellow vanished on the creator's cream shirt, cream vanished beside white text, a
brand purple fought a warm room. An editor picks the theme against what is actually in the frame. Measured on frames
sampled across the reel, exactly as framed:
- the caption band (lower third of the frame as rendered): its colours and brightness
- the backdrop (the wall beside and above the head): its hue, saturation and temperature
- the whole frame: brightness, saturation, warmth, and how much brighter the subject is than the edges
Decided from that (nothing here is a constant colour; every choice is scored):
- accent: hues around the whole wheel, scored for contrast on what is behind the captions, distance from the band's
  own hue (a shirt-coloured highlight disappears) and harmony with the backdrop (cool grey wall -> warm accent, warm
  room -> cool accent, a saturated wall -> its complement). Brand colours from the brief are a preference, never an
  override
- theme: the accent's hue carried through a deep tone (numerals, chips, toggles), a two-stop card surface, the ink
  that reads on it, and a panel white tinted to the footage temperature: one hue across everything (the creator's
  own edit carried one orange through header, chips, toggles and the card surface)
- halo: on from the first draft when white text would fall under 4.5:1 against the band (no QA round trip)
- paper: card paper warm, cool or neutral to sit with the footage's temperature
- grade: a gentle, bounded correction (lift dark footage, calm oversaturation); never a "look" filter
- vignette: only when the frame edges are about as bright as the subject (flat light leads the eye nowhere)
"""

from __future__ import annotations

import colorsys
import json
from pathlib import Path

import numpy as np

# The creative reference's purple family: used as a preference only when a project asks for it (brief brand_colors:
# purple, or these hexes), and by the tests that pin the scoring.
BRAND_FAMILY = ("#AE95FF", "#B9A6FF", "#9F87FF", "#C7B8FF")
OFFWHITE = (244, 244, 245)
INK = "#0B0B0C"
HALO_OPACITY = 0.75          # the soft caption halo (&H40 outline): how dark the band gets behind the words
PAPERS = {"warm": "#ECE6DC", "neutral": "#E6E6E3", "cool": "#E2E6EA"}
PANELS = {"warm": "#FBF8F3", "neutral": "#F8F8F7", "cool": "#F5F8FB"}    # UI panels on themed cards: near white
HUE_STEP = 15                # degrees between candidate hues
SATURATIONS = (0.45, 0.6, 0.75, 0.9)
VALUES = (1.0, 0.94)
VIGNETTE_EDGE_RATIO = 0.8    # edges brighter than this share of the centre: add a vignette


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


def rgbhex(rgb) -> str:
    return "#%02X%02X%02X" % tuple(int(round(v)) for v in rgb)


def hsv_hex(h: float, s: float, v: float) -> str:
    return rgbhex(c * 255 for c in colorsys.hsv_to_rgb(h % 1.0, s, v))


def _hsv(rgb) -> tuple[float, float, float]:
    return colorsys.rgb_to_hsv(*(c / 255 for c in rgb))


def _hue(rgb) -> float:
    return _hsv(rgb)[0]


def _hue_dist(a: float, b: float) -> float:
    d = abs(a - b) % 1.0
    return min(d, 1 - d)


def candidates() -> list[str]:
    """Every hue around the wheel at caption-friendly saturations and values: the accent is chosen, not listed."""
    out = [hsv_hex(h / 360, s, v) for h in range(0, 360, HUE_STEP) for s in SATURATIONS for v in VALUES]
    return list(dict.fromkeys([*out, *BRAND_FAMILY]))


def _kmeans(px: np.ndarray, k: int = 3, seed: int = 3) -> list[tuple[tuple[int, int, int], float]]:
    rng = np.random.default_rng(seed)
    c = px[rng.choice(len(px), k, replace=False)].astype(np.float32)
    for _ in range(10):
        lab = np.argmin(((px[:, None, :] - c[None]) ** 2).sum(-1), axis=1)
        c = np.array([px[lab == i].mean(0) if np.any(lab == i) else c[i] for i in range(k)])
    share = np.bincount(lab, minlength=k) / len(px)
    return [(tuple(int(v) for v in c[i]), float(share[i])) for i in np.argsort(-share)]


def harmony_target(backdrop: tuple[int, int, int] | None) -> tuple[float, float]:
    """(target hue, weight) for the accent from the backdrop: a neutral wall asks for the opposite temperature, a
    saturated wall for its complement. Weight is how strongly the backdrop speaks (0 when unknown)."""
    if backdrop is None:
        return 0.0, 0.0
    h, s, v = _hsv(backdrop)
    if s >= 0.18:
        return (h + 0.5) % 1.0, 1.8                       # a coloured wall: the complement sings against it
    warmth = (backdrop[0] - backdrop[2]) / 255
    return (210 / 360, 1.5) if warmth > 0.03 else (24 / 360, 1.5)   # warm room -> cool accent; grey/cool -> warm


def theme_for(accent: str, tone: str) -> dict:
    """One hue through every graphic: deep tone for numerals and chips, a two-stop surface for full cards, the ink
    that reads on it, a panel white for UI mock-ups, the light accent for captions."""
    h, s, _ = _hsv(hexrgb(accent))
    ds = max(0.78, min(0.95, s + 0.3))
    # White type on the theme reads warmer and more editorial than black: darken the deep tone just enough for
    # 3:1 (large type), but never past 0.72 value, where the hue turns muddy; light hues (yellow, lime) keep ink.
    dv = next((v / 100 for v in range(92, 71, -2) if contrast((255, 255, 255), hexrgb(hsv_hex(h, ds, v / 100))) >= 3.0),
              0.92)
    deep = hsv_hex(h, ds, dv)
    deep_2 = hsv_hex(h + 0.015, min(1.0, ds + 0.05), max(0.5, dv - 0.18))   # the surface's darker stop: depth
    on_deep = "#FFFFFF" if contrast((255, 255, 255), hexrgb(deep)) >= 3.0 else INK
    return {"hue": round(h * 360), "accent": accent, "deep": deep, "deep_2": deep_2, "on_deep": on_deep,
            "panel": PANELS[tone], "ink": INK}


def _vignette(frame: np.ndarray) -> float | None:
    """Edge-to-centre brightness ratio; None when the frames are too small to tell."""
    f = frame if frame.ndim == 4 else frame[None]
    _, h, w, _ = f.shape
    if h < 8 or w < 8:
        return None
    luma = (0.2126 * f[..., 0] + 0.7152 * f[..., 1] + 0.0722 * f[..., 2]).astype(np.float32)
    cy, cx = slice(int(h * 0.3), int(h * 0.7)), slice(int(w * 0.3), int(w * 0.7))
    centre = float(luma[:, cy, cx].mean())
    eh, ew = max(1, h // 8), max(1, w // 8)
    edges = np.concatenate([luma[:, :eh, :].ravel(), luma[:, -eh:, :].ravel(),
                            luma[:, :, :ew].ravel(), luma[:, :, -ew:].ravel()])
    return round(float(edges.mean()) / max(centre, 1.0), 3)


def accent_for(band: list[tuple[tuple[int, int, int], float]], brand: tuple[str, ...] = (),
               backdrop: tuple[int, int, int] | None = None, halo: bool | None = None,
               pull: list[tuple[float, float, float]] | None = None, weight: float = 0.0) -> tuple[str, float, float, bool]:
    """(accent, its worst contrast, white text's worst contrast, halo) for measured band colours. `pull` is where the
    video's mood wants the hue: [(hue, saturation, strength)] (plan/art_direction.colour_pull), `weight` how loudly it
    speaks. Without it the footage alone decides, as before."""
    colours = [c for c, share in band if share >= 0.08] or [band[0][0]]
    # Every big band colour counts, pale ones too: a yellow highlight vanished on a cream shirt only 15% saturated.
    tints = [_hue(c) for c, share in band if share >= 0.2 and _hsv(c)[1] > 0.08]
    text_contrast = min(contrast(OFFWHITE, c) for c in colours)
    halo = text_contrast < 4.5 if halo is None else bool(halo)
    # With the halo on, the accent sits on the dark halo (about 75% black over the band), not on the shirt.
    behind = [tuple(int(v * (1 - HALO_OPACITY)) for v in c) for c in colours] if halo else colours
    target, hweight = harmony_target(backdrop)
    if pull:
        hweight *= 0.4                   # a wall is a hint: at full strength every neutral room asked for the same orange
    brand_hues = [_hue(hexrgb(b)) for b in brand]
    scored = []
    for cand in candidates():
        rgb = hexrgb(cand)
        worst = min(contrast(rgb, c) for c in behind)
        h, sat, _ = _hsv(rgb)
        same_hue = any(_hue_dist(h, th) < 0.08 for th in tints)             # a highlight in the shirt's colour vanishes
        # Readability is a bar (4.5:1), not a race: above it contrast only breaks ties, and stops counting at 7:1.
        readable = min(worst, 4.5) + 0.05 * max(0.0, min(worst, 7.0) - 4.5)
        # The tint must read as a colour beside the white words, not a paler white (review: #B9A6FF at 0.35
        # saturation was "barely distinguishable from white").
        distinct = -2.0 if sat < 0.4 else 0.0
        harmony = hweight * max(0.0, 1 - _hue_dist(h, target) / 0.12)
        prefer = 2.5 if worst >= 4.5 and any(_hue_dist(h, bh) < 0.03 for bh in brand_hues) else 0.0
        if cand in BRAND_FAMILY and cand not in brand:
            prefer -= 0.01                                                  # family members only win when asked
        # On the halo the accent sits on near-black, so sharing the shirt's hue costs little; without it, it vanishes.
        clash = (0.6 if halo else 3.0) if same_hue else 0.0
        # Rich, not neon: saturation reads best around 0.7 (0.9 at full value looked like a highlighter).
        ideal = 0.7
        mood = 0.0
        if pull:
            near = [(st * max(0.0, 1 - _hue_dist(h, ph) / 0.09), ps) for ph, ps, st in pull]
            best = max(near)
            mood = weight * best[0]
            ideal = best[1] if best[0] > 0 else ideal
        richness = 1.0 - abs(sat - ideal) * 1.5
        score = readable + richness + distinct + harmony + prefer + mood - clash
        scored.append((round(score, 6), worst, cand))
    scored.sort(key=lambda t: (-t[0], t[2]))
    _, accent_contrast, accent = scored[0]
    return accent, accent_contrast, text_contrast, halo


def decide(band: list[tuple[tuple[int, int, int], float]], frame: np.ndarray, brand: tuple[str, ...] = (),
           backdrop: tuple[int, int, int] | None = None) -> dict:
    """Pure decision from measured colours (testable without footage)."""
    accent, accent_contrast, text_contrast, halo = accent_for(band, brand, backdrop)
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
    edge_ratio = _vignette(frame)
    # Flat light (edges as bright as the face) gets a gentle vignette so the eye goes to the speaker; footage that
    # already falls off at the edges is left alone. Strength scales with how flat it is, capped (PI/6 ... PI/4).
    vignette = None
    if edge_ratio is not None and edge_ratio >= VIGNETTE_EDGE_RATIO:
        vignette = round(min(0.785, 0.524 + (edge_ratio - VIGNETTE_EDGE_RATIO) * 1.3), 3)
    return {"accent": accent, "accent_contrast": round(accent_contrast, 2), "text_contrast": round(text_contrast, 2),
            "halo": halo, "paper": PAPERS[tone], "tone": tone, "luma": round(luma, 3),
            "saturation": round(sat, 3), "warmth": round(warmth, 3), "grade": grade,
            "vignette": vignette, "edge_ratio": edge_ratio, "theme": theme_for(accent, tone),
            "backdrop": rgbhex(backdrop) if backdrop else None, "brand": list(brand),
            "band": [{"rgb": rgbhex(c), "share": round(s, 3)} for c, s in band]}


def brand_preference(project) -> tuple[str, ...]:
    """Brand colours a project asks for: brief `brand_colors` (hex list). Empty = fully adaptive."""
    raw = project.brief().get("brand_colors") or []
    return tuple(str(c).upper() for c in raw if isinstance(c, str) and len(c) == 7 and c.startswith("#"))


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
    frames, bands, walls = [], [], []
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
        from reels.render.captions_ass import caption_zone

        y1 = int(caption_zone(platform)["y"][1] / 10)
        bands.append(img[max(0, y1 - 22):y1, 10:98].reshape(-1, 3))     # the caption band: ~220 px above the zone floor
        # The backdrop: the top strip and the outer columns beside the head (the wall, not the speaker).
        walls.append(np.concatenate([img[:24, :, :].reshape(-1, 3), img[24:110, :16].reshape(-1, 3),
                                     img[24:110, -16:].reshape(-1, 3)]))
    wall = tuple(int(v) for v in np.median(np.concatenate(walls), axis=0))
    look = decide(_kmeans(np.concatenate(bands).astype(np.float32)), np.stack(frames),
                  brand=brand_preference(project), backdrop=wall)
    look["measured_on"] = len(frames)
    # How light the backdrop is (0-1, Rec.709 luma): picks a UI demo's surface (light room -> clean_light).
    look["wall_luma"] = round((0.2126 * wall[0] + 0.7152 * wall[1] + 0.0722 * wall[2]) / 255, 3)
    out = project.analysis / "look.json"
    out.write_text(json.dumps(look, indent=2) + "\n", encoding="utf-8")
    return out


def load(project_root: Path) -> dict | None:
    p = project_root / "analysis" / "look.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def grade_filter(look: dict | None) -> str:
    """Colour correction, applied before the zoom (it is part of the picture)."""
    g = (look or {}).get("grade") or {}
    if not g:
        return ""
    parts = [f"{k}={v}" for k, v in g.items()]
    return ",eq=" + ":".join(parts)


def finish_filter(look: dict | None) -> str:
    """Lens finish, applied after the zoom so the falloff stays at the frame edges whatever the framing."""
    v = (look or {}).get("vignette")
    return f",vignette=angle={v}" if v else ""


def theme(look: dict | None, fallback_accent: str = "#AE95FF", chosen: str | None = None) -> dict:
    """The look's theme, or one derived from a fallback accent for projects measured before themes existed."""
    t = (look or {}).get("theme")
    if chosen and chosen.startswith("#") and len(chosen) == 7 and chosen != (look or {}).get("accent"):
        t = None                             # the plan chose its own accent: every graphic follows it, one hue in the reel
        fallback_accent, look = chosen, {**(look or {}), "accent": chosen}
    return t or theme_for((look or {}).get("accent") or fallback_accent, (look or {}).get("tone") or "neutral")
