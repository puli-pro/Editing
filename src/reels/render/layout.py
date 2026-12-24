"""Compositor layouts (Phase 17): where the speaker sits when a graphic needs room.

A segment's picture is the usual 1080x1920 crop. A layout turns it into a WINDOW (a rounded rectangle of that
picture) over a calm BACKGROUND in the footage's own wall colour (never a blurred copy of the frame: that showed the
speaker twice).
The free space above or beside the window is the STAGE: the planner and the insert placer put graphics there.

    full_bleed    nothing changes (the default; a plan without `layout` renders exactly as before)
    lower_stage   speaker window in the lower part, a tall stage above it (B-roll, a diagram, a chapter title)
    split_50_50   the top half is the stage, the bottom half is a crop of the speaker at full width
    blur_chapter  the speaker shrinks to a corner pip over a blurred full-frame stage (a chapter card)
    cutout_foreground  the person matte (RVM, windowed, GPU one step at a time) over a clean background taken from the
                  wall colour of the footage, scaled and placed with `speaker`; graphics sit around the silhouette
    framed        the WHOLE source picture in its own shape (a square or landscape film clip, never cropped to 9:16) as a
                  rounded card over a soft gradient of the clip's own colours; `speaker.scale` is the card's width share,
                  the stage is above it and the captions sit below it (2026-12-20, first movie clip: a 9:16 crop of a
                  720 px square cut the torch out of the frame and upscaled 2.7x)

Between two contiguous segments with different layouts the window GLIDES from one geometry to the other (the speaker
slides aside to make room, and returns on the next idea): `layout.ease` is on by default, the glide is the segment's
`ramp_ms` (400 ms when not set). Modes that crop the picture (split_50_50) cut instead of gliding.

`speaker` overrides the window: {"scale": 0.5, "x": 0.5, "y": 0.62} (centre as fractions of the frame), so the speaker
is never locked to one spot. The face rule holds in every mode: `to_output` maps a face box through the window, so the
face-overlap, insert and caption checks all see where the face really is.
"""
from __future__ import annotations

from dataclasses import dataclass

W, H = 1080, 1920
MODES = ("full_bleed", "lower_stage", "split_50_50", "blur_chapter", "cutout_foreground", "framed")
# A framed card fills the available safe width above the caption band (platforms/*.yaml: top UI 0-270, caption_band
# starts at 1340). Wide/landscape sources run edge-to-edge (1.0 width, square edges) so no side gutter wastes canvas;
# square/near-square sources fit cleanly inside [FRAMED_TOP, FRAMED_BOTTOM] (1050 px tall) with minimal margins.
FRAMED_TOP = 270
FRAMED_BOTTOM = 1320
TYPE_STAGE = 170                                             # px of that height a framed card gives up when Speech Design sets the words
FRAMED_SCALE = round((FRAMED_BOTTOM - FRAMED_TOP) / W, 4)   # 0.9722 -> 1048x1048 for 1:1
FRAMED_WIDE_SCALE = 1.0                                      # edge-to-edge 1080 wide for 4:3, 16:9, ultrawide
FRAMED_UPSCALE_LIMIT = 2.0
FRAMED_PORTRAIT_ASPECT = 1.2                                 # h/w >= 1.2: fill 9:16 natively
FRAMED_BG_BRIGHTNESS = -0.18                                 # keep bright footage (white shirts) calm behind white text
FRAMED_BG_SATURATION = 0.95
ENGINES = ("rvm", "mediapipe")
EASE_MS = 400
DEFAULT_BAND_Y = 288             # split_50_50 without face data: the band that centres a face sitting 40% down the picture
SILHOUETTE_BG = "#E9E4DA"        # a light paper tone: the dark shape reads against it
REVEAL_S = 0.5                   # the colour comes back over this long
MIN_SCALE, MAX_SCALE = 0.25, 1.0
CUTOUT_HANG = 0.18               # share of a cut-out's width that may leave the frame (empty wall beside the speaker)


@dataclass(frozen=True)
class Layout:
    mode: str = "full_bleed"
    src: tuple[int, int, int, int] = (0, 0, W, H)        # the part of the picture shown (x, y, w, h)
    dst: tuple[int, int, int, int] = (0, 0, W, H)        # where it lands in the output (x, y, w, h)
    radius: int = 0
    background: str = "wall"                              # wall | #RRGGBB | blur (a ghost of the speaker: by name only)
    engine: str = "rvm"                                   # cutout_foreground: matte engine
    ease: bool = True
    silhouette_s: float = 0.0        # cutout_foreground: the speaker is a flat dark shape for this long, then reveals

    @property
    def identity(self) -> bool:
        return self.mode == "full_bleed"

    @property
    def matte(self) -> bool:
        return self.mode == "cutout_foreground"

    @property
    def src_full(self) -> bool:
        """The whole picture is shown (so the window can glide to or from another geometry)."""
        return self.src == (0, 0, W, H)

    @property
    def stage(self) -> tuple[int, int, int, int]:
        """The free rectangle for graphics (x, y, w, h), kept clear of the platform's top UI."""
        x, y, w, h = self.dst
        if self.mode == "lower_stage":
            return (60, 230, W - 120, max(y - 230 - 30, 0))
        if self.mode == "split_50_50":
            return (0, 0, W, y)
        if self.mode == "blur_chapter":
            return (60, 230, W - 120, 900)
        if self.mode in ("cutout_foreground", "framed"):
            return (60, 230, W - 120, max(y - 230 - 20, 0))
        return (0, 0, 0, 0)


def _even(v: float) -> int:
    return max(2, int(round(v)) // 2 * 2)


def adapt_frame(src_w: float, src_h: float, out_w: int = W, out_h: int = H,
                film: bool = False, type_stage: bool = False) -> dict:
    """Choose how a source of shape (src_w, src_h) fits an output canvas (out_w, out_h).

    Returns {"strategy": "full_bleed" | "framed", "src_aspect": h/w, "dst": (x, y, w, h),
    "scale": float, "radius": int, "coverage": float}. Preserves source aspect ratio with zero stretching:
    portrait/near-portrait (h/w >= 1.2) and high-res non-film sources fill the canvas natively; wide or low-res
    framed cards expand edge-to-edge (wide) or fit the full safe height above captions (square), centred
    between FRAMED_TOP and FRAMED_BOTTOM to avoid dead voids. `type_stage` keeps TYPE_STAGE px of that height for the
    words when Speech Design sets them (a card that fills everything leaves no place for type at all: 2026-12-24).
    """
    src_w, src_h = max(float(src_w), 1.0), max(float(src_h), 1.0)
    aspect = src_h / src_w
    upscale = out_h / src_h
    if aspect >= FRAMED_PORTRAIT_ASPECT or (not film and upscale <= FRAMED_UPSCALE_LIMIT):
        return {"strategy": "full_bleed", "src_aspect": round(aspect, 4), "dst": (0, 0, out_w, out_h),
                "scale": 1.0, "radius": 0, "coverage": 1.0}
    avail_h = max(FRAMED_BOTTOM - FRAMED_TOP - (TYPE_STAGE if type_stage else 0), 2)
    if aspect >= 0.9:
        scale = min(1.0, avail_h / (out_w * aspect))
    else:
        scale = FRAMED_WIDE_SCALE
    ww = _even(out_w * scale)
    wh = _even(ww * aspect)
    if wh > avail_h:
        wh = _even(avail_h)
        ww = _even(wh / aspect)
    x = round((out_w - ww) / 2)
    # With a type stage the card hangs from the top of the safe zone when it is tall, so the words get one real stage under
    # it; a wide card keeps the middle, which leaves a stage above and below.
    y = (FRAMED_TOP if type_stage and aspect >= 0.9
         else max(FRAMED_TOP, round((FRAMED_TOP + FRAMED_BOTTOM - wh) / 2)) // 2 * 2)
    y = min(max(y, 0), out_h - wh)
    radius = 0 if ww >= out_w else 32
    return {"strategy": "framed", "src_aspect": round(aspect, 4), "dst": (x, y, ww, wh),
            "scale": round(ww / out_w, 4), "radius": radius, "coverage": round((ww * wh) / (out_w * out_h), 4)}


def resolve(spec: dict | None) -> Layout:
    """Layout from a plan segment's `layout` ({"mode": ..., "speaker": {scale, x, y}}); None means full_bleed."""
    if not spec:
        return Layout()
    mode = spec.get("mode", "full_bleed")
    if mode == "full_bleed":
        return Layout()
    sp = spec.get("speaker") or {}
    if mode == "lower_stage":
        scale = float(sp.get("scale", 0.56))
        ww, wh = _even(W * scale), _even(H * scale)
        cx, cy = float(sp.get("x", 0.5)), sp.get("y")
        x = round(cx * W - ww / 2)
        y = round(float(cy) * H - wh / 2) if cy is not None else 1780 - wh
        radius = 44
        src = (0, 0, W, H)
    elif mode == "split_50_50":
        ww, wh = W, 960
        x, y = 0, 960
        band = int(spec["band_y"]) if spec.get("band_y") is not None else DEFAULT_BAND_Y
        src = (0, min(max(band, 0), H - 960), W, 960)   # the band around the face; `band_y` is set from the detected face
        radius = 0
    elif mode == "blur_chapter":
        scale = float(sp.get("scale", 0.36))
        ww, wh = _even(W * scale), _even(H * scale)
        x = round(float(sp.get("x", 0.80)) * W - ww / 2)
        y = round(float(sp.get("y", 0.62)) * H - wh / 2)
        radius = 36
        src = (0, 0, W, H)
    elif mode == "cutout_foreground":
        scale = float(sp.get("scale", 0.7))
        ww, wh = _even(W * scale), _even(H * scale)
        x = round(float(sp.get("x", 0.5)) * W - ww / 2)
        y = round(float(sp["y"]) * H - wh / 2) if sp.get("y") is not None else H - wh        # standing on the bottom edge
        radius = 0
        src = (0, 0, W, H)
    elif mode == "framed":
        # The picture arrives letterboxed in 1080x1920 (render: the crop is the whole source, fitted, not filled), so
        # the source region is the band the source fills. `aspect` (height / width) is set by the plan loader from
        # the probe; 1.0 (a square clip) until then.
        aspect = float(spec.get("aspect") or 1.0)
        bh = _even(min(W * aspect, H))
        bw = _even(min(W, H / aspect))
        src = ((W - bw) // 2 // 2 * 2, (H - bh) // 2 // 2 * 2, bw, bh)
        avail_h = FRAMED_BOTTOM - FRAMED_TOP
        default_scale = min(1.0, avail_h / (W * aspect)) if aspect >= 0.9 else FRAMED_WIDE_SCALE
        scale = float(sp.get("scale", default_scale))
        ww = _even(W * scale)
        wh = _even(ww * bh / bw)
        if wh > H * 0.8:
            wh = _even(H * 0.8)
            ww = _even(wh * bw / bh)
        x = round(float(sp.get("x", 0.5)) * W - ww / 2)
        default_y = max(FRAMED_TOP, round((FRAMED_TOP + FRAMED_BOTTOM - wh) / 2)) // 2 * 2
        y = round(float(sp["y"]) * H - wh / 2) if sp.get("y") is not None else default_y
        radius = 0 if ww >= W else 32
    else:
        raise ValueError(f"layout mode {mode!r} is not one of {', '.join(MODES)}")
    # A cut-out has no window edge to show, so it may lean past the frame to step aside; a window stays inside it.
    hang = _even(ww * CUTOUT_HANG) if mode == "cutout_foreground" else 0
    x = min(max(x, -hang), W - ww + hang)
    y = min(max(y, 0), H - wh)
    sil = float(spec.get("silhouette_s") or 0.0) if mode == "cutout_foreground" else 0.0
    # The default ground is the wall colour of the footage, never the footage itself: a blurred copy of the frame put a
    # second, ghostly speaker behind the window (creator, 2026-12-14). `blur` stays available when asked for by name.
    bg = str(spec.get("background") or (SILHOUETTE_BG if sil else "wall"))
    return Layout(mode, src, (x, y, ww, wh), radius, bg, str(spec.get("engine", "rvm")), spec.get("ease", True) is not False, sil)


def to_output(layout: Layout, box: tuple[float, float, float, float]) -> tuple[float, float, float, float] | None:
    """A box in the full 1080x1920 picture -> the same box in the output frame (None when it is cropped away)."""
    if layout.identity:
        return box
    sx, sy, sw, sh = layout.src
    dx, dy, dw, dh = layout.dst
    kx, ky = dw / sw, dh / sh
    x0, y0, x1, y1 = (dx + (box[0] - sx) * kx, dy + (box[1] - sy) * ky, dx + (box[2] - sx) * kx, dy + (box[3] - sy) * ky)
    x0, y0, x1, y1 = max(x0, dx), max(y0, dy), min(x1, dx + dw), min(y1, dy + dh)
    return None if x1 <= x0 or y1 <= y0 else (x0, y0, x1, y1)


def _mask(dw: int, dh: int, r: int, d: float) -> str:
    """One rounded-rectangle alpha frame, looped for the segment's length (anti-aliased by one pixel)."""
    inside = (f"pow(max(abs(X-{dw / 2})-{dw / 2 - r},0),2)+pow(max(abs(Y-{dh / 2})-{dh / 2 - r},0),2)")
    return (f"color=c=white:s={dw}x{dh}:r=30,format=gray,"
            f"geq=lum='clip(255*({r}-sqrt({inside}))+128,0,255)',"
            f"trim=end_frame=1,loop=loop=-1:size=1,fps=30,trim=duration={d:.4f},setpts=PTS-STARTPTS")


def _bg(k: int, layout: Layout, d: float) -> list[str]:
    """The background layer `[lbgb{k}]` from picture split `[lbg{k}]` (or a flat colour)."""
    if layout.mode == "framed" and not layout.background.startswith("#"):
        # The clip's own colours, averaged to a 4x7 grid and spread into a soft gradient that follows the scene (a torch
        # flares, the ground warms): never a ghost of the picture. `blur` keeps more of the shapes, dimmer.
        sx, sy, sw, sh = layout.src
        if layout.background == "blur":
            return [f"[lbg{k}]crop={sw}:{sh}:{sx}:{sy},scale=108:192:flags=bilinear,gblur=sigma=6,"
                    f"scale={W}:{H}:flags=bicubic,eq=brightness=-0.12:saturation=0.8[lbgb{k}]"]
        return [f"[lbg{k}]crop={sw}:{sh}:{sx}:{sy},scale=4:7:flags=area,scale={W}:{H}:flags=bicubic,gblur=sigma=60,"
                f"eq=brightness={FRAMED_BG_BRIGHTNESS}:saturation={FRAMED_BG_SATURATION}[lbgb{k}]"]
    if layout.background.startswith("#"):
        return [f"color=c=0x{layout.background[1:]}:s={W}x{H}:r=30,trim=duration={d:.4f},setpts=PTS-STARTPTS,format=yuv420p[lbgb{k}]"]
    if layout.background == "wall":
        # the wall beside the speaker: a side strip averaged to a few pixels and spread into a soft gradient, so the
        # clean background is the footage's own colour with no ghost of the person in it
        return [f"[lbg{k}]crop=90:{int(H * 0.52)}:0:0,scale=6:12:flags=area,scale={W}:{H}:flags=bicubic,gblur=sigma=30,"
                f"eq=brightness=-0.05[lbgb{k}]"]
    # the background is the footage itself, small, blurred and dimmed: its colour is the video's colour
    return [f"[lbg{k}]scale=216:384:flags=bilinear,gblur=sigma=5,scale={W}:{H}:flags=bilinear,"
            f"eq=brightness=-0.2:saturation=0.75[lbgb{k}]"]


def _reveal(layout: Layout) -> str:
    """Silhouette opener: the speaker is a dark, colourless shape until `silhouette_s`, then the picture fades back in."""
    if layout.silhouette_s <= 0:
        return ""
    s = layout.silhouette_s
    k = f"min(max((t-{s:.3f})/{REVEAL_S},0),1)"
    return (f",eq=brightness='-0.93*(1-{k})':contrast='0.6+0.4*{k}':saturation='{k}':eval=frame")


def _ease(var: str, secs: float) -> str:
    p = f"min(max({var}/{secs:.4f},0),1)"
    return f"({p}*{p}*(3-2*{p}))"


def _matte(k: int, idx: int, d: float, label: str) -> str:
    return f"[{idx}:v]format=gray,scale={W}:{H},trim=duration={d:.4f},setpts=PTS-STARTPTS[{label}]"


def chains(k: int, layout: Layout, d: float, src_label: str, out_label: str,
           matte_idx: int | None = None, ease: tuple | None = None) -> list[str]:
    """Filtergraph pieces that turn picture `src_label` (1080x1920) into `out_label` with this layout.

    `matte_idx`: input index of this segment's person matte (cutout_foreground).
    `ease`: (from layout, seconds): the window glides from the previous layout's geometry for the first `seconds`,
    then the settled layout takes over. Needs the whole picture on both sides (no crop) and no matte on the way in.
    """
    if layout.identity and not ease:
        return [f"[{src_label}]null[{out_label}]"]
    if layout.matte and matte_idx is None:
        raise ValueError("cutout_foreground needs its person matte")
    dx, dy, dw, dh = layout.dst
    sx, sy, sw, sh = layout.src
    use_ease = ease is not None and ease[1] * 30 < d * 30 - 2
    split = 3 if use_ease else 2
    hex_bg = layout.background.startswith("#")
    out = ([f"[{src_label}]split={split - 1}" + "".join(f"[lw{k}{n}]" for n in range(split - 1))] if hex_bg else
           [f"[{src_label}]split={split}[lbg{k}]" + "".join(f"[lw{k}{n}]" for n in range(split - 1))])
    out += _bg(k, layout, d)
    # --- the settled layer (what the segment looks like after the glide)
    if layout.identity:
        settled = f"lw{k}0"
    else:
        win = f"[lw{k}0]crop={sw}:{sh}:{sx}:{sy},scale={dw}:{dh}:flags=lanczos,format=yuva420p" if not layout.matte else \
              f"[lw{k}0]format=yuva420p,scale={dw}:{dh}:flags=lanczos" + _reveal(layout)
        if layout.matte:
            out += [f"{win}[lws{k}]", _matte(k, matte_idx, d, f"lmr{k}"), f"[lmr{k}]scale={dw}:{dh}[lm{k}]", f"[lws{k}][lm{k}]alphamerge[lwm{k}]"]
            settled = f"lwm{k}"
        elif layout.radius:
            out += [f"{win}[lws{k}]", f"{_mask(dw, dh, layout.radius, d)}[lm{k}]", f"[lws{k}][lm{k}]alphamerge[lwm{k}]"]
            settled = f"lwm{k}"
        else:
            out.append(f"{win}[lws{k}]")
            settled = f"lws{k}"
    if not use_ease:
        out.append(f"[lbgb{k}][{settled}]overlay=x={dx}:y={dy}:format=auto,format=yuv420p,setsar=1[{out_label}]")
        return out
    # --- the glide layer: the full-resolution picture, masked, scaled down or up frame by frame
    prev, secs = ease
    px, py, pw, ph = prev.dst
    e_t, e_T = _ease("t", secs), _ease("T", secs)
    w_t = f"({pw}+({dw}-{pw})*{e_t})"
    h_t = f"({ph}+({dh}-{ph})*{e_t})"
    rv = f"({prev.radius}+({layout.radius}-{prev.radius})*{e_T})"
    w_T = f"({pw}+({dw}-{pw})*{e_T})"
    R = f"({rv}*{W}/{w_T}+0.5)"
    inside = f"pow(max(abs(X-{W / 2})-({W / 2}-{R}),0),2)+pow(max(abs(Y-{H / 2})-({H / 2}-{R}),0),2)"
    out.append(f"[lw{k}1]trim=duration={secs:.4f},setpts=PTS-STARTPTS,format=yuva420p[lge{k}]")
    if layout.matte:
        out += [_matte(k, matte_idx, secs, f"lga{k}")]
    else:
        out.append(f"color=c=white:s={W}x{H}:r=30:d={secs:.4f},format=gray,geq=lum='clip(255*({R}-sqrt({inside}))+128,0,255)'[lga{k}]")
    out += [f"[lge{k}][lga{k}]alphamerge[lgm{k}]",
            f"[lgm{k}]scale=w='trunc({w_t}/2)*2':h='trunc({h_t}/2)*2':eval=frame:flags=bilinear,format=yuva420p[lgs{k}]",
            f"[lbgb{k}][lgs{k}]overlay=x='{px}+({dx}-{px})*{e_t}':y='{py}+({dy}-{py})*{e_t}':eval=frame:format=auto:"
            f"enable='lt(t,{secs:.4f})'[lgo{k}]"]
    if layout.identity:
        out.append(f"[lgo{k}][{settled}]overlay=x=0:y=0:enable='gte(t,{secs:.4f})',format=yuv420p,setsar=1[{out_label}]")
    else:
        out.append(f"[lgo{k}][{settled}]overlay=x={dx}:y={dy}:format=auto:enable='gte(t,{secs:.4f})',format=yuv420p,setsar=1[{out_label}]")
    return out


def check(spec: dict | None) -> list[str]:
    """Problems with a plan segment's `layout` value (empty = fine)."""
    if spec is None:
        return []
    if not isinstance(spec, dict):
        return ["layout must be an object like {\"mode\": \"lower_stage\"}"]
    errs = []
    mode = spec.get("mode", "full_bleed")
    if mode not in MODES:
        errs.append(f"layout mode {mode!r} must be one of {', '.join(MODES)}")
    if spec.get("engine", "rvm") not in ENGINES:
        errs.append(f"layout.engine must be one of {', '.join(ENGINES)}")
    bgc = spec.get("background")
    if bgc is not None and not (bgc in ("blur", "wall") or (isinstance(bgc, str) and len(bgc) == 7 and bgc[0] == "#")):
        errs.append("layout.background must be blur, wall or a colour like #101820")
    if spec.get("silhouette_s") is not None and (mode != "cutout_foreground" or not isinstance(spec["silhouette_s"], (int, float))
                                                 or not 0 < spec["silhouette_s"] <= 3):
        errs.append("layout.silhouette_s (0-3 seconds) belongs to cutout_foreground")
    if spec.get("band_y") is not None and not (isinstance(spec["band_y"], int) and 0 <= spec["band_y"] <= H - 960):
        errs.append(f"layout.band_y must be a whole number of pixels, 0-{H - 960} (where the cropped band starts)")
    sp = spec.get("speaker")
    if sp is not None:
        if not isinstance(sp, dict):
            errs.append("layout.speaker must be {scale, x, y}")
        else:
            sc = sp.get("scale", 0.5)
            if not isinstance(sc, (int, float)) or not MIN_SCALE <= sc <= MAX_SCALE:
                errs.append(f"layout.speaker.scale must be {MIN_SCALE}-{MAX_SCALE}")
            for key in ("x", "y"):
                if key in sp and (not isinstance(sp[key], (int, float)) or not 0 <= sp[key] <= 1):
                    errs.append(f"layout.speaker.{key} must be a fraction 0-1")
    return errs
