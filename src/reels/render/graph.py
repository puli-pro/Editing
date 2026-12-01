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


def behind_chains(k: int, label: str, text_idx: int, matte_idx: int, start: float, end: float) -> tuple[list[str], str]:
    """Text behind the speaker: base -> text over it -> the speaker (base masked by the matte) over that.

    The matte covers only the window and is frame-aligned to it; the speaker layer is the base trimmed to the
    same window, so alphamerge pairs frame i of the picture with frame i of the matte.
    """
    s, e = f"{start:.4f}", f"{end:.4f}"
    out = f"vbh{k}"
    return [
        f"[{label}]split=2[bb{k}][bf{k}]",
        f"[{text_idx}:v]format=yuva420p,scale={OUT_W}:{OUT_H},setpts=PTS-STARTPTS+{s}/TB[bt{k}]",
        f"[bb{k}][bt{k}]overlay=x=0:y=0:eof_action=pass:enable='between(t,{s},{e})'[bwt{k}]",
        f"[{matte_idx}:v]format=gray,setpts=PTS-STARTPTS+{s}/TB[bm{k}]",
        f"[bf{k}]trim=start={s}:end={e},format=yuv420p[bfw{k}]",
        f"[bfw{k}][bm{k}]alphamerge[bp{k}]",
        f"[bwt{k}][bp{k}]overlay=x=0:y=0:eof_action=pass:enable='between(t,{s},{e})'[{out}]",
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
        if getattr(ins, "mode", "overlay") == "card":
            x, y, w, h = 0, 0, OUT_W, OUT_H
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


def mix_chain(duration: float, sfx_idx: int | None = None, music: dict | None = None,
              voice_target_lufs: float = -14.0) -> tuple[list[str], str]:
    """Voice ([acat]) + music bed + SFX stem -> one label, ready for the two-pass loudnorm.

    music: {"idx": input index, "gain_db": level relative to the voice target, "duck": bool}. The bed is levelled
    to voice target + gain_db (the reference: 18 dB under the voice), faded in and out, and ducked under speech.
    amix normalize=0: inputs keep their levels instead of being divided by the input count.
    """
    if sfx_idx is None and not music:
        return [], "acat"
    chains, mixed = [], []
    if music and music.get("duck", True):
        chains.append("[acat]asplit=2[vox][key]")
    else:
        chains.append("[acat]anull[vox]")
    mixed.append("[vox]")
    if music:
        target = voice_target_lufs + music["gain_db"]
        chains.append(f"[{music['idx']}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=duration={duration:.4f},"
                      f"asetpts=PTS-STARTPTS,loudnorm=I={target:.1f}:TP={min(target + 12, -2):.1f}:LRA=11,"
                      f"aresample=48000,afade=t=in:d=0.6,afade=t=out:st={max(duration - 1.2, 0):.4f}:d=1.2[mus]")
        if music.get("duck", True):
            chains.append("[mus][key]sidechaincompress=threshold=0.03:ratio=4:attack=20:release=350[musd]")
            mixed.append("[musd]")
        else:
            mixed.append("[mus]")
    if sfx_idx is not None:
        chains.append(f"[{sfx_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=duration={duration:.4f},"
                      f"asetpts=PTS-STARTPTS[sfxa]")
        mixed.append("[sfxa]")
    chains.append(f"{''.join(mixed)}amix=inputs={len(mixed)}:normalize=0:duration=first[amix]")
    return chains, "amix"


def filtergraph(segments: list[Resolved], crops: list[Crop], ass_name: str | None, fonts_dir: str | None,
                loudnorm: str, inserts: list | None = None, pushes: list[float] | None = None,
                mix: dict | None = None, mattes: dict | None = None) -> str:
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
    ins_chains, video = insert_chains(inserts or [], len(segments), mattes=mattes)   # inserts under the captions
    chains += ins_chains
    if ass_name:
        fonts = f":fontsdir={fonts_dir}" if fonts_dir else ""
        chains.append(f"[{video}]ass=filename={ass_name}{fonts}:shaping=complex[vout]")
    else:
        chains.append(f"[{video}]null[vout]")
    audio_chains, audio = mix_chain(**(mix or {"duration": 0}))
    chains += audio_chains
    chains.append(f"[{audio}]{loudnorm},aresample=48000[aout]")
    return ";\n".join(chains) + "\n"


def audio_only_graph(segments: list[Resolved], mix: dict | None = None) -> tuple[str, str]:
    """Returns (graph, label of the audio to measure)."""
    graph = _audio_concat(segments)
    audio_chains, audio = mix_chain(**(mix or {"duration": 0}))
    return ";\n".join([graph.rstrip("\n"), *audio_chains]) + "\n", audio


def _audio_concat(segments: list[Resolved]) -> str:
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
