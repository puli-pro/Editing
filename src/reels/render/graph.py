"""Build the single FFmpeg command for one render.

Each segment is its own input, seeked with -ss/-t, so FFmpeg decodes only the footage that is
used. Per segment: fps 30 -> exact frame count -> crop (reframe + punch-in) -> scale to 1080x1920;
audio gets 30 ms fades at both edges. Then concat -> captions last (ass) -> loudnorm -> one encode.
"""

from __future__ import annotations

from dataclasses import dataclass

from reels.plan.schema import FPS, Resolved

OUT_W, OUT_H = 1080, 1920
FADE_S = 0.03
FACE_TARGET_Y = 0.40      # punch-ins put the face centre 40% down the frame


@dataclass
class Crop:
    w: int
    h: int
    x: int
    y: int


def _even(v: float) -> int:
    return max(2, int(v) // 2 * 2)


def crop_for(src_w: int, src_h: int, zoom: float, center: dict | None) -> Crop:
    """Largest 9:16 window that fits the source, shrunk by zoom, placed around `center`."""
    if src_w / src_h >= OUT_W / OUT_H:
        base_h, base_w = src_h, src_h * OUT_W / OUT_H
    else:
        base_w, base_h = src_w, src_w * OUT_H / OUT_W
    w, h = _even(base_w / zoom), _even(base_h / zoom)
    cx = (center or {}).get("x", (center or {}).get("cx", 0.5))
    cy = (center or {}).get("y", (center or {}).get("cy", FACE_TARGET_Y))
    x = cx * src_w - w / 2
    y = cy * src_h - h * FACE_TARGET_Y
    x = min(max(x, 0), src_w - w)
    y = min(max(y, 0), src_h - h)
    return Crop(w, h, _even(x) if x >= 2 else 0, _even(y) if y >= 2 else 0)


def segment_inputs(segments: list[Resolved], sources: dict[str, str]) -> list[str]:
    args: list[str] = []
    for s in segments:
        args += ["-ss", f"{s.start:.4f}", "-t", f"{s.duration + 0.25:.4f}", "-i", sources[s.source]]
    return args


def insert_chains(inserts: list, first_input: int, base: str = "vcat") -> tuple[list[str], str]:
    """Overlay each alpha insert (one input each, starting at `first_input`) on `base`, on its word-timed
    window. The insert's own clock starts at its window, so its animation plays from frame 1."""
    from reels.plan.inserts import box

    chains, label = [], base
    for k, ins in enumerate(inserts):
        x, y, w, h = box(ins)
        out = f"vins{k}"
        chains.append(f"[{first_input + k}:v]format=yuva420p,scale={w}:{h}:flags=lanczos,"
                      f"setpts=PTS-STARTPTS+{ins.start:.4f}/TB[ins{k}]")
        chains.append(f"[{label}][ins{k}]overlay=x={x}:y={y}:eof_action=pass:"
                      f"enable='between(t,{ins.start:.4f},{ins.end:.4f})'[{out}]")
        label = out
    return chains, label


def push_chain(push: float, frames: int) -> str:
    """Slow push-in from 1.0 to `push` over the segment, anchored where faces sit (40% down).

    zoompan positions in whole pixels, which makes a slow zoom shimmer; working on a 2x canvas halves
    each step before scaling back down to 1080x1920.
    """
    n = max(frames - 1, 1)
    return (f",scale={OUT_W * 2}:{OUT_H * 2}:flags=bicubic,"
            # Ease in and out (half cosine): a linear 5% drift read as nothing on a phone (Phase 5 review).
            f"zoompan=z='1+{push - 1:.4f}*(1-cos(PI*on/{n}))/2':d=1:x='iw/2-(iw/zoom/2)':"
            f"y='ih*{FACE_TARGET_Y}-(ih/zoom*{FACE_TARGET_Y})':s={OUT_W}x{OUT_H}:fps={FPS}")


def filtergraph(segments: list[Resolved], crops: list[Crop], ass_name: str | None, fonts_dir: str | None,
                loudnorm: str, inserts: list | None = None, pushes: list[float] | None = None) -> str:
    chains = []
    for k, (s, c) in enumerate(zip(segments, crops)):
        d = s.duration
        push = (pushes or [1.0] * len(segments))[k]
        motion = push_chain(push, s.frames or round(d * FPS)) if push and push > 1.0 else ""
        chains.append(
            f"[{k}:v]fps={FPS},tpad=stop_mode=clone:stop_duration=0.5,trim=duration={d:.4f},setpts=PTS-STARTPTS,"
            f"crop={c.w}:{c.h}:{c.x}:{c.y},scale={OUT_W}:{OUT_H}:flags=lanczos{motion},setsar=1,format=yuv420p[v{k}]"
        )
        chains.append(
            f"[{k}:a]aformat=sample_rates=48000:channel_layouts=stereo,apad,atrim=duration={d:.4f},"
            f"asetpts=PTS-STARTPTS,afade=t=in:d={FADE_S},afade=t=out:st={max(d - FADE_S, 0):.4f}:d={FADE_S}[a{k}]"
        )
    pairs = "".join(f"[v{k}][a{k}]" for k in range(len(segments)))
    chains.append(f"{pairs}concat=n={len(segments)}:v=1:a=1[vcat][acat]")
    ins_chains, video = insert_chains(inserts or [], len(segments))   # inserts under the captions
    chains += ins_chains
    if ass_name:
        fonts = f":fontsdir={fonts_dir}" if fonts_dir else ""
        chains.append(f"[{video}]ass=filename={ass_name}{fonts}:shaping=complex[vout]")
    else:
        chains.append(f"[{video}]null[vout]")
    chains.append(f"[acat]{loudnorm},aresample=48000[aout]")
    return ";\n".join(chains) + "\n"


def audio_only_graph(segments: list[Resolved]) -> str:
    """Pass 1 of two-pass loudnorm: the same audio chain, measured, no video."""
    chains = []
    for k, s in enumerate(segments):
        d = s.duration
        chains.append(f"[{k}:a]aformat=sample_rates=48000:channel_layouts=stereo,apad,atrim=duration={d:.4f},"
                      f"asetpts=PTS-STARTPTS[a{k}]")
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
