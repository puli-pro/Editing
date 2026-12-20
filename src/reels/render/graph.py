"""Build the single FFmpeg command for one render.

Each segment is its own input, seeked with -ss/-t, so FFmpeg decodes only the footage that is
used. Per segment: fps 30 -> exact frame count -> crop (reframe + punch-in) -> scale to 1080x1920;
audio gets 30 ms fades at both edges. Then concat -> captions last (ass) -> loudnorm -> one encode.
"""

from __future__ import annotations

from dataclasses import dataclass

from reels.plan.schema import FPS, Resolved, frame_window

OUT_W, OUT_H = 1080, 1920
FADE_S = 0.03
FACE_TARGET_Y = 0.40      # punch-ins put the face centre 40% down the frame
HEADROOM = 0.02           # the hair keeps at least this share of the window height above it
EYE_LINE = 0.355          # the 9:16 grid (plan framing.grid "eyes"): the eyes sit 35.5% down, the middle of the 33-38% band


from reels.render.layout import chains as layout_chains, resolve as resolve_layout, EASE_MS


def layout_glide(segments: list, k: int, lay) -> tuple | None:
    """(previous layout, seconds) when the window should glide INTO segment k: the speaker slides aside to make room, or
    returns to the full frame, on continuous speech (the same take, no jump, `ease` transition)."""
    if k == 0:
        return None
    prev, s = segments[k - 1], segments[k]
    pl = resolve_layout(getattr(prev, "layout", None))
    if pl == lay or not lay.ease or getattr(s, "transition", "ease") != "ease" or not contiguous(prev, s):
        return None
    if not (pl.src_full and lay.src_full) or pl.matte or (lay.identity and pl.identity):
        return None                 # a crop or a matte on the way in cannot be scaled between geometries: it cuts
    return pl, (getattr(s, "ramp_ms", 0) or EASE_MS) / 1000.0

@dataclass
class Crop:
    w: int
    h: int
    x: int          # the window's top-left: static, or the median of `path` when the window follows the speaker
    y: int
    path: tuple = ()           # ((seconds into the segment, x, y), ...): the window follows the speaker (grid "eyes")
    eye_y: float | None = None  # where the eyes land in the output (0-1 down); punch-ins pivot here
    shake: tuple = ()          # ((seconds into the segment, dx, dy), ...) source px: the steadying shift (enhance/stability.py)
    fit: bool = False           # the whole source, fitted (letterboxed) into 1080x1920 instead of filling it: layout `framed`


def crop_at(c, t: float) -> tuple[float, float]:
    """The window's top-left at `t` seconds into the segment (linear between path keyframes, held outside them)."""
    path = (c.get("path") if isinstance(c, dict) else c.path) or ()
    if not path:
        return (c["x"], c["y"]) if isinstance(c, dict) else (c.x, c.y)
    if t <= path[0][0]:
        return path[0][1], path[0][2]
    for (t0, x0, y0), (t1, x1, y1) in zip(path, path[1:]):
        if t <= t1:
            u = (t - t0) / (t1 - t0) if t1 > t0 else 1.0
            return x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
    return path[-1][1], path[-1][2]


def crop_filter(c: Crop) -> str:
    """The FFmpeg crop for a segment: a fixed window, or one that follows the speaker (x and y as functions of time).
    Without a path the string is exactly what it always was. A steadied window (`shake`) adds the measured correction to
    the window frame by frame, clamped inside the source, compiled as a balanced tree (render/keyframes.piecewise_expr)."""
    if c.shake:
        from reels.render.keyframes import piecewise_expr

        pts = [(t, *crop_at(c, t)) for t, _, _ in c.shake]
        xs = [(t, x + dx) for (t, x, _), (_, dx, _) in zip(pts, c.shake)]
        ys = [(t, y + dy) for (t, _, y), (_, _, dy) in zip(pts, c.shake)]
        return (f"crop={c.w}:{c.h}:'clip({piecewise_expr(xs, 't')},0,in_w-out_w)':"
                f"'clip({piecewise_expr(ys, 't')},0,in_h-out_h)'")
    if not c.path:
        return f"crop={c.w}:{c.h}:{c.x}:{c.y}"

    def expr(i: int) -> str:
        pts = [(k[0], k[i]) for k in c.path]
        out = f"{pts[-1][1]:.1f}"
        for (t0, v0), (t1, v1) in reversed(list(zip(pts, pts[1:]))):
            out = f"if(lt(t,{t1:.3f}),{v0:.1f}+({v1 - v0:.1f})*(t-{t0:.3f})/{max(t1 - t0, 0.001):.3f},{out})"
        return f"if(lt(t,{pts[0][0]:.3f}),{pts[0][1]:.1f},{out})"

    return f"crop={c.w}:{c.h}:'{expr(1)}':'{expr(2)}'"


def _even(v: float) -> int:
    return max(2, int(v) // 2 * 2)


def crop_for(src_w: int, src_h: int, zoom: float, center: dict | None, eye: dict | None = None,
             eye_line: float = EYE_LINE, head_top: float | None = None) -> Crop:
    """Largest 9:16 window that fits the source, shrunk by zoom, placed around `center`. With `eye` (the grid) the window
    is placed so the eyes land on `eye_line` (a configurable target, plan `framing.eye_line`), centred across the speaker,
    at every zoom. `head_top` (the top of the hair, 0-1 down the source) is never cropped: headroom wins over the eye-line
    when the two disagree. `eye_y` records where the eyes really land, so a punch-in pivots there."""
    if src_w / src_h >= OUT_W / OUT_H:
        base_h, base_w = src_h, src_h * OUT_W / OUT_H
    else:
        base_w, base_h = src_w, src_w * OUT_H / OUT_W
    w, h = _even(base_w / zoom), _even(base_h / zoom)
    cx = (center or {}).get("x", (center or {}).get("cx", 0.5))
    cy = (center or {}).get("y", (center or {}).get("cy", FACE_TARGET_Y))
    x = cx * src_w - w / 2
    y = cy * src_h - h * FACE_TARGET_Y
    if eye:
        x = eye["x"] * src_w - w / 2
        y = eye["y"] * src_h - h * eye_line
        if head_top is not None:
            y = min(y, head_top * src_h - HEADROOM * h)       # never start below the hair
    x = min(max(x, 0), src_w - w)
    y = min(max(y, 0), src_h - h)
    ex = None
    if eye:
        ex = round(min(max((eye["y"] * src_h - y) / h, 0.2), 0.6), 4)
    return Crop(w, h, _even(x) if x >= 2 else 0, _even(y) if y >= 2 else 0, (), ex)


def segment_inputs(segments: list[Resolved], sources: dict[str, str], cached: dict[int, str] | None = None) -> list[str]:
    args: list[str] = []
    for k, s in enumerate(segments):
        if cached and k in cached:
            args += ["-i", cached[k]]                      # a cached clip: finished picture and the audio already at the graph's format
        else:
            args += ["-ss", f"{s.start:.4f}", "-t", f"{s.duration + 0.25:.4f}", "-i", sources[s.source]]
    return args


def behind_chains(k: int, label: str, text_idx: int, matte_idx: int, start: float, end: float) -> tuple[list[str], str]:
    """Text behind the speaker: base -> text over it -> the speaker (base masked by the matte) over that.

    The matte covers only the window and is frame-aligned to it; the speaker layer is the base trimmed to the
    same window, so alphamerge pairs frame i of the picture with frame i of the matte.
    """
    a, b, on = frame_window(start, end)
    s, e = f"{a:.4f}", f"{b:.4f}"
    out = f"vbh{k}"
    return [
        f"[{label}]split=2[bb{k}][bf{k}]",
        f"[{text_idx}:v]format=yuva420p,scale={OUT_W}:{OUT_H},setpts=PTS-STARTPTS+{s}/TB[bt{k}]",
        f"[bb{k}][bt{k}]overlay=x=0:y=0:eof_action=pass:enable='{on}'[bwt{k}]",
        f"[{matte_idx}:v]format=gray,setpts=PTS-STARTPTS+{s}/TB[bm{k}]",
        f"[bf{k}]trim=start={s}:end={e},format=yuv420p[bfw{k}]",
        f"[bfw{k}][bm{k}]alphamerge[bp{k}]",
        f"[bwt{k}][bp{k}]overlay=x=0:y=0:eof_action=pass:enable='{on}'[{out}]",
    ], out


def insert_chains(inserts: list, first_input: int, base: str = "vcat",
                  mattes: dict | None = None) -> tuple[list[str], str]:
    """Overlay each alpha insert (one input each, starting at `first_input`) on `base`, on its word-timed
    window. The insert's own clock starts at its window, so its animation plays from frame 1."""
    from reels.plan.inserts import box

    chains, label = [], base
    # Behind-the-head text goes first, straight on the picture; overlays and cards sit above it, captions above all.
    for k, ins in enumerate(inserts):
        if getattr(ins, "mode", "overlay") == "behind":
            c, label = behind_chains(k, label, first_input + k, (mattes or {})[ins.id], ins.start, ins.end)
            chains += c
    for k, ins in enumerate(inserts):
        if getattr(ins, "mode", "overlay") == "behind":
            continue
        x, y, w, h = box(ins)
        out = f"vins{k}"
        a, _, on = frame_window(ins.start, ins.end)     # junctions on whole frames, window half-open [in, out)
        if getattr(ins, "mode", "overlay") == "stage":
            x, y, w, h = ins.stage_box                       # opaque clip, cover-cropped to the free stage
            mv = getattr(ins, "motion", None) or {}
            chains.append(f"[{first_input + k}:v]{speed_chain(mv.get('speed'), ins.end - ins.start)}"
                          f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,"
                          f"crop={w}:{h},{stage_corners(w, h)},setpts=PTS-STARTPTS+{a:.4f}/TB"
                          f"{opacity_chain(mv.get('opacity'), ins.start)}[ins{k}]")
            chains.append(f"[{label}][ins{k}]overlay=x={x}:y={y}:eof_action=pass:format=auto:"
                          f"enable='{on}'[{out}]")
            label = out
            continue
        if getattr(ins, "mode", "overlay") == "card":
            x, y, w, h = 0, 0, OUT_W, OUT_H
        mv = getattr(ins, "motion", None) or {}
        fade = opacity_chain(mv.get("opacity"), ins.start)
        chains.append(f"[{first_input + k}:v]format=yuva420p,scale={w}:{h}:flags=lanczos,"
                      f"setpts=PTS-STARTPTS+{a:.4f}/TB{fade}[ins{k}]")
        ox, oy = overlay_xy(x, y, mv, ins.start)
        chains.append(f"[{label}][ins{k}]overlay=x={ox}:y={oy}:eof_action=pass:"
                      f"enable='{on}'[{out}]")
        label = out
    return chains, label


def _shift(track, by: float):
    from reels.render.keyframes import Key, Track

    return Track([Key(k.t + by, k.v, k.ease) for k in track.keys])


def overlay_xy(x, y, motion: dict, start: float) -> tuple[str, str]:
    """An overlay's position: fixed, or drifting by keyframed offsets (shares of the frame) on the output clock `t`."""
    def moved(base, track, size: int) -> str:
        if track is None or not track.keys or (track.constant and abs(track.keys[0].v) < 1e-9):
            return str(base)
        return f"'{base}+{_shift(track, start).expr('t', size)}'"

    return moved(x, motion.get("x"), OUT_W), moved(y, motion.get("y"), OUT_H)


def opacity_chain(track, start: float) -> str:
    """Keyframed opacity on a graphic's alpha (geq over the output clock T); nothing when it stays solid."""
    if track is None or (track.constant and track.keys[0].v >= 1.0):
        return ""
    e = _shift(track, start).expr("T")
    return f",format=yuva420p,geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':a='alpha(X,Y)*clip({e},0,1)'"


def speed_chain(track, duration: float) -> str:
    """A speed ramp on a stage clip: its own timestamps remapped (render/keyframes.remap_expr), then back to 30 fps."""
    if track is None or (track.constant and abs(track.keys[0].v - 1.0) < 1e-6):
        return ""
    from reels.render.keyframes import remap_expr

    expr, _ = remap_expr(track, duration)
    return f"setpts='({expr})/TB',fps={FPS},"


STAGE_RADIUS = 32


def stage_corners(w: int, h: int, r: int = STAGE_RADIUS) -> str:
    """Rounded corners for a stage clip, as an alpha channel (anti-aliased over one pixel), matching the speaker window."""
    inside = f"pow(max(abs(X-{w / 2})-{w / 2 - r},0),2)+pow(max(abs(Y-{h / 2})-{h / 2 - r},0),2)"
    return f"format=yuva420p,geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':a='clip(255*({r}+0.5-sqrt({inside}))+128,0,255)'"


def push_chain(push: float, frames: int, pivot: float = FACE_TARGET_Y) -> str:
    """Slow push-in from 1.0 to `push` over the segment, anchored where faces sit (40% down).

    zoompan positions in whole pixels, which makes a slow zoom shimmer; working on a 2x canvas halves
    each step before scaling back down to 1080x1920.
    """
    n = max(frames - 1, 1)
    return (f",scale={OUT_W * 2}:{OUT_H * 2}:flags=bicubic,"
            # Ease in and out (half cosine): a linear 5% drift read as nothing on a phone (Phase 5 review).
            f"zoompan=z='1+{push - 1:.4f}*(1-cos(PI*on/{n}))/2':d=1:x='iw/2-(iw/zoom/2)':"
            f"y='ih*{pivot}-(ih/zoom*{pivot})':s={OUT_W}x{OUT_H}:fps={FPS}")


def voice_chain(noisy: bool = False) -> str:
    """What an editor does to every voice before anything else: cut rumble below 80 Hz, even out the level with
    gentle compression, tame harsh "s" sounds; light denoise only for noisy rooms (it smears clean speech)."""
    nr = "afftdn=nr=10:nf=-40," if noisy else ""
    return (f"highpass=f=80,{nr}acompressor=threshold=-22dB:ratio=2.5:attack=8:release=140:makeup=2,"
            f"deesser=i=0.4")


def mix_chain(duration: float, sfx_idx: int | None = None, music: dict | None = None,
              voice_target_lufs: float = -14.0, polish: bool = False, noisy: bool = False,
              music_env: str | None = None, room_tone_db: float | None = None,
              music_dip: tuple[float, float] | None = None, voice: str | None = None,
              duck: dict | None = None) -> tuple[list[str], str]:
    """Voice ([acat]) + music bed + SFX stem -> one label, ready for the two-pass loudnorm.

    Voice first: the voice is polished (polish), the SFX stem dips under speech (sidechain on the voice) so a sound
    never masks a word, and the bed sits `gain_db` under the voice target, ducks under speech and follows the
    moments' envelope (music_env: a volume expression over t). amix normalize=0 keeps each level as set.
    `voice` (enhance/audio.py): a chain measured from this reel's takes, used instead of the fixed polish; `duck`:
    the music's sidechain settings measured from the speech (threshold, ratio, attack, release).
    """
    if sfx_idx is None and not music and not polish and room_tone_db is None and not voice:
        return [], "acat"
    chains, mixed = [], []
    chain = voice
    voice = "acat"
    if chain:
        chains.append(f"[acat]{chain}[vpol]")
        voice = "vpol"
    elif polish:
        chains.append(f"[acat]{voice_chain(noisy)}[vpol]")
        voice = "vpol"
    keys = (1 if music and music.get("duck", True) else 0) + (1 if sfx_idx is not None else 0)
    if keys:
        outs = "[vox]" + "".join(f"[key{i}]" for i in range(keys))
        chains.append(f"[{voice}]asplit={keys + 1}{outs}")
    else:
        chains.append(f"[{voice}]anull[vox]")
    mixed.append("[vox]")
    k = 0
    if music:
        target = voice_target_lufs + music["gain_db"]
        env = f",volume='{music_env}':eval=frame" if music_env else ""
        dip = f",equalizer=f={music_dip[0]:.0f}:t=q:w=0.8:g={music_dip[1]:.1f}" if music_dip else ""   # speech presence stays clear
        chains.append(f"[{music['idx']}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=duration={duration:.4f},"
                      f"asetpts=PTS-STARTPTS,loudnorm=I={target:.1f}:TP=-2:LRA=11,"   # TP must be -9..0 (was -20: any music render failed)
                      f"aresample=48000{dip}{env},afade=t=in:d=0.6,afade=t=out:st={max(duration - 1.2, 0):.4f}:d=1.2[mus]")
        if music.get("duck", True):
            d = duck or {"threshold": 0.03, "ratio": 4, "attack": 20, "release": 350}
            chains.append(f"[mus][key{k}]sidechaincompress=threshold={d['threshold']}:ratio={d['ratio']}:"
                          f"attack={d['attack']}:release={d['release']}[musd]")
            k += 1
            mixed.append("[musd]")
        else:
            mixed.append("[mus]")
    if sfx_idx is not None:
        chains.append(f"[{sfx_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=duration={duration:.4f},"
                      f"asetpts=PTS-STARTPTS[sfxr]")
        # Sounds give way to words: 6:1 above a low threshold, fast attack, so a whoosh never covers a key name.
        chains.append(f"[sfxr][key{k}]sidechaincompress=threshold=0.02:ratio=6:attack=4:release=180[sfxa]")
        mixed.append("[sfxa]")
    if room_tone_db is not None:
        # A seam dip or a tightened pause never falls to digital silence: brown noise at the footage's own floor,
        # under everything, not ducked (it is the room, not an effect).
        amp = min(10 ** ((room_tone_db - BROWN_RMS_DB) / 20), 1.0)       # `a` is the peak; calibrate to the RMS asked for
        chains.append(f"anoisesrc=d={duration:.4f}:c=brown:r=48000:a={amp:.5f}:s={ROOM_SEED},"
                      f"aformat=sample_rates=48000:channel_layouts=stereo[room]")
        mixed.append("[room]")
    chains.append(f"{''.join(mixed)}amix=inputs={len(mixed)}:normalize=0:duration=first[amix]")
    return chains, "amix"


BROWN_RMS_DB = -16.8           # FFmpeg's brown noise measures this far below its `a` (tests/test_phase18 re-checks it)
ROOM_SEED = 18                  # a fixed seed: the same reel always renders the same room
RAMP_FRAMES = 10                 # an eased zoom move between framings on continuous speech: 0.33 s


def contiguous(a: Resolved, b: Resolved) -> bool:
    """b starts exactly where a ends in the same take: a picture-only cut, the audio must not be touched."""
    return a.source == b.source and abs(b.start - a.end) < 0.002


def eased(x: str) -> str:
    return f"(1-cos(PI*({x})))/2"


def motion_expr(keys: list[tuple[int, float]], frames: int) -> str:
    """zoompan z(on): eased interpolation through (frame, zoom) keyframes, held after the last one."""
    keys = sorted(keys)
    expr = f"{keys[-1][1]:.4f}"
    for (f0, z0), (f1, z1) in reversed(list(zip(keys, keys[1:]))):
        span = max(f1 - f0, 1)
        seg = f"{z0:.4f}+{z1 - z0:.4f}*{eased(f'(on-{f0})/{span}')}"
        expr = f"if(lt(on,{f1}),{seg},{expr})"
    return expr


def motion_chain(z_expr: str, pivot: float = FACE_TARGET_Y, pan: dict | None = None) -> str:
    """Keyframed zoom on a 2x canvas (zoompan steps in whole pixels; 2x halves each step), faces held 40% down.

    `pan` (render/keyframes.py, from a segment's `keyframes` or `move`): {"x": expr, "y": expr} are offsets as shares of
    the frame over zoompan's frame counter `on`, clamped so the picture never leaves an edge uncovered; "rot" is a
    rotation in degrees over `t`, and "cover" the scale that keeps the corners filled at the widest angle. Without
    `pan` the string is exactly what it always was."""
    x = "iw/2-(iw/zoom/2)"
    y = f"ih*{pivot}-(ih/zoom*{pivot})"
    if pan and (pan.get("x") or pan.get("y")):
        x = f"clip({x}+({pan.get('x') or '0'})*iw,0,iw-iw/zoom)"
        y = f"clip({y}+({pan.get('y') or '0'})*ih,0,ih-ih/zoom)"
    out = (f",scale={OUT_W * 2}:{OUT_H * 2}:flags=bicubic,"
           f"zoompan=z='{z_expr}':d=1:x='{x}':"
           f"y='{y}':s={OUT_W}x{OUT_H}:fps={FPS}")
    if pan and pan.get("rot"):
        cover = float(pan.get("cover") or 1.0)
        w, h = _even(OUT_W * cover + 1), _even(OUT_H * cover + 1)
        out += (f",scale={w}:{h}:flags=bicubic,rotate=a='({pan['rot']})*PI/180':ow={OUT_W}:oh={OUT_H}:"
                f"c=black:bilinear=1")
    return out


def rotation_cover(max_deg: float, w: int = OUT_W, h: int = OUT_H) -> float:
    """How much a w x h picture must grow so that, turned by up to `max_deg`, it still covers the whole frame."""
    import math

    a = math.radians(abs(max_deg))
    return round(math.cos(a) + max(w / h, h / w) * math.sin(a) + 0.002, 4)


FLASH_S = 0.1                    # each side of a chapter flash: 3 frames into the theme colour, 3 frames out


def flash_chain(segments: list[Resolved], k: int, colour: str | None) -> str:
    """Every typed transition on segment k's picture (render/transitions.py): the head of the cut into it and the tail
    of the cut out of it. Same frame count, so timing and sync never move (a whip or xfade would overlap shots).
    `colour` is the theme colour a `flash` fades through; without it a flash is a plain cut, as it always was."""
    from reels.render.transitions import chain

    return chain(segments, k, colour)


def picture_map(c, width: int = OUT_W, height: int = OUT_H) -> tuple[float, float, float, float]:
    """(kx, ky, ox, oy): a crop-space pixel (x, y) lands at (x * kx + ox, y * ky + oy) in the 1080x1920 picture. A
    filled crop stretches to the frame; a fitted one (`framed`) keeps its shape, centred in the letterbox."""
    cw, ch = (c["w"], c["h"]) if isinstance(c, dict) else (c.w, c.h)
    if (c.get("fit") if isinstance(c, dict) else getattr(c, "fit", False)):
        k = min(width / cw, height / ch)
        return k, k, (width - cw * k) / 2, (height - ch * k) / 2
    return width / cw, height / ch, 0.0, 0.0


def _scale(c) -> str:
    if getattr(c, "fit", False):
        return (f"scale={OUT_W}:{OUT_H}:force_original_aspect_ratio=decrease:flags=lanczos,"
                f"pad={OUT_W}:{OUT_H}:(ow-iw)/2:(oh-ih)/2:black")
    return f"scale={OUT_W}:{OUT_H}:flags=lanczos"


def segment_video_chain(segments: list[Resolved], crops: list[Crop], k: int, src: str, dst: str,
                        pushes: list[float] | None = None, motions: list | None = None, grade: str | list = "",
                        finish: str = "", flash: str | None = None, looks: list | None = None) -> str:
    """One talking-head segment's picture: crop, scale, grade, zoom motion, finish, chapter flash. The same string is
    the heavy part of the one-pass graph and the content of a cached segment clip (render/segment_cache.py).

    `motions[k]` is a zoom expression, or {"z": ..., "x": ..., "y": ..., "rot": ..., "cover": ...} when the segment also
    pans or turns (render/keyframes.py). `looks[k]` (enhance/, `reels enhance`): {"pre": filters on the source before the
    crop (a steadying shift), "grade": this segment's scene-matched correction and grade, which replaces `grade`}."""
    s, c = segments[k], crops[k]
    d = s.duration
    push = (pushes or [1.0] * len(segments))[k]
    m = (motions or [None] * len(segments))[k]
    look = (looks or [None] * len(segments))[k] if looks and k < len(looks) else None
    if look is not None:
        grade = look.get("grade", "")
    elif isinstance(grade, list):
        grade = grade[k] if k < len(grade) else ""
    pre = (look or {}).get("pre", "")
    pivot = c.eye_y if getattr(c, "eye_y", None) else FACE_TARGET_Y       # the eyes where they really land (grid), else 40%
    if isinstance(m, dict):
        motion = motion_chain(m.get("z") or "1", pivot, m)                # zoom, pan and rotation from keyframes
    elif m:
        motion = motion_chain(m, pivot)        # keyframed: zoom ramp from the previous framing, push, beats
    else:
        motion = push_chain(push, s.frames or round(d * FPS), pivot) if push and push > 1.0 else ""
    return (f"[{src}]fps={FPS},tpad=stop_mode=clone:stop_duration=0.5,trim=duration={d:.4f},setpts=PTS-STARTPTS{pre},"
            f"{crop_filter(c)},{_scale(c)}{grade}{motion}{finish}"
            f"{flash_chain(segments, k, flash)},setsar=1,format=yuv420p[{dst}]")


def cacheable(segments: list[Resolved], k: int) -> bool:
    """A segment whose picture depends on nothing but itself (no layout, no glide into or out of one)."""
    lay = resolve_layout(getattr(segments[k], "layout", None))
    return lay.identity and not layout_glide(segments, k, lay)


def filtergraph(segments: list[Resolved], crops: list[Crop], ass_name: str | None, fonts_dir: str | None,
                loudnorm: str, inserts: list | None = None, pushes: list[float] | None = None,
                mix: dict | None = None, mattes: dict | None = None, motions: list | None = None,
                grade: str = "", finish: str = "", flash: str | None = None, layout_mattes: dict | None = None,
                gains: list[float] | None = None, cached: set[int] | None = None,
                audio_idx: list[int] | None = None, looks: list | None = None,
                master_fades: str = "") -> str:
    """`audio_idx`: the input each segment's sound comes from when it is not the segment's own input (the separated
    and remixed take, reels.audio.separate); None keeps the take's own audio."""
    chains = []
    for k, (s, c) in enumerate(zip(segments, crops)):
        d = s.duration
        # Fades only where the audio really jumps; a picture-only cut keeps the speech untouched (the demo's
        # 15 contiguous cuts each dipped the voice for 60 ms: "separate clips glued together").
        fade_in = k == 0 or not contiguous(segments[k - 1], s)
        fade_out = k == len(segments) - 1 or not contiguous(s, segments[k + 1])
        fades = (f",afade=t=in:d={FADE_S}" if fade_in else "") + (
            f",afade=t=out:st={max(d - FADE_S, 0):.4f}:d={FADE_S}" if fade_out else "")
        lay = resolve_layout(getattr(s, "layout", None))
        glide = layout_glide(segments, k, lay)
        pic = f"p{k}" if (not lay.identity or glide) else f"v{k}"      # a layout takes the finished picture and recomposes it
        if cached and k in cached and pic == f"v{k}":
            # A cached clip already holds the finished picture (draft segment cache): just fit it to the timeline.
            chains.append(f"[{k}:v]fps={FPS},tpad=stop_mode=clone:stop_duration=0.5,trim=duration={d:.4f},"
                          f"setpts=PTS-STARTPTS,setsar=1,format=yuv420p[{pic}]")
        else:
            chains.append(segment_video_chain(segments, crops, k, f"{k}:v", pic, pushes, motions, grade, finish, flash,
                                              looks))
        if not lay.identity or glide:
            chains += layout_chains(k, lay, d, pic, f"v{k}", (layout_mattes or {}).get(k), glide)
        chains.append(
            f"[{audio_idx[k] if audio_idx else k}:a]aformat=sample_rates=48000:channel_layouts=stereo,apad,atrim=duration={d:.4f},"
            f"asetpts=PTS-STARTPTS{gain_filter(gains, k)}{fades}[a{k}]"
        )
    pairs = "".join(f"[v{k}][a{k}]" for k in range(len(segments)))
    chains.append(f"{pairs}concat=n={len(segments)}:v=1:a=1[vcat][acat]")
    ins_chains, video = insert_chains(inserts or [], len(segments), mattes=mattes)   # inserts under the captions
    chains += ins_chains
    if ass_name:
        fonts = f":fontsdir={fonts_dir}" if fonts_dir else ""
        chains.append(f"[{video}]ass=filename={ass_name}{fonts}:shaping=complex[vout]")
    else:
        chains.append(f"[{video}]null[vout]")
    audio_chains, audio = mix_chain(**(mix or {"duration": 0}))
    chains += audio_chains
    # master_fades (enhance/audio.py): a fade-in that ends before the first word and a fade-out after the last one
    chains.append(f"[{audio}]{loudnorm},aresample=48000{master_fades}[aout]")
    return ";\n".join(chains) + "\n"


def gain_filter(gains: list | None, k: int) -> str:
    """Take leveling (plan/sound.take_gains): a gain per segment, shared by a run of picture-only cuts. An entry may
    also be (gain_db, filters): the enhancement stage's take tone match (enhance/audio.take_match) after the gain."""
    g = gains[k] if gains and k < len(gains) else 0.0
    eq = ""
    if isinstance(g, (tuple, list)):
        g, eq = g[0], g[1] or ""
    return (f",volume={g:+.2f}dB" if g else "") + eq


def audio_only_graph(segments: list[Resolved], mix: dict | None = None, gains: list[float] | None = None,
                     audio_idx: list[int] | None = None) -> tuple[str, str]:
    """Returns (graph, label of the audio to measure)."""
    graph = _audio_concat(segments, gains, audio_idx)
    audio_chains, audio = mix_chain(**(mix or {"duration": 0}))
    return ";\n".join([graph.rstrip("\n"), *audio_chains]) + "\n", audio


def _audio_concat(segments: list[Resolved], gains: list[float] | None = None, audio_idx: list[int] | None = None) -> str:
    """Pass 1 of two-pass loudnorm: the same audio chain, measured, no video."""
    chains = []
    for k, s in enumerate(segments):
        d = s.duration
        chains.append(f"[{audio_idx[k] if audio_idx else k}:a]aformat=sample_rates=48000:channel_layouts=stereo,apad,"
                      f"atrim=duration={d:.4f},asetpts=PTS-STARTPTS{gain_filter(gains, k)}[a{k}]")
    chains.append("".join(f"[a{k}]" for k in range(len(segments))) + f"concat=n={len(segments)}:v=0:a=1[acat]")
    return ";\n".join(chains) + "\n"


def encoder_args(final: bool, nvenc: bool, bitrate_max_mbps: int = 16) -> list[str]:
    common = ["-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
              "-movflags", "+faststart"]
    if nvenc:
        v = ["-c:v", "h264_nvenc", "-preset", "p5" if final else "p3", "-tune", "hq", "-rc", "vbr",
             "-cq", "19" if final else "24", "-b:v", "0", "-maxrate", f"{bitrate_max_mbps}M",
             "-bufsize", f"{bitrate_max_mbps * 2}M", "-profile:v", "high"]
    else:
        v = ["-c:v", "libx264", "-preset", "medium" if final else "veryfast", "-crf", "18" if final else "23",
             "-maxrate", f"{bitrate_max_mbps}M", "-bufsize", f"{bitrate_max_mbps * 2}M", "-profile:v", "high"]
    return v + common
