"""Draft segment cache (Phase 19): a beat edit re-renders only the segments it touched.

A draft is one FFmpeg pass, and most of its time goes into the talking-head picture: crop, scale, grade, zoom motion
for every segment. Between two drafts most segments are unchanged. With `reels render <slug> --draft --segment-cache`
(or `render.segment_cache: true` in a preset) each cacheable segment is rendered once into a small clip and the
one-pass graph reads that clip instead of redoing the work.

A cached clip holds the finished picture AND the segment's audio as the graph would first see it (the same
`aformat` to 48 kHz stereo, 32-bit float PCM), so loudness, leveling, fades and the mix see the samples they always did.
(Left at the source rate, the graph's own resampling of a cached clip differed from resampling the source: about 37 dB SNR.) The picture is encoded once more (x264, crf 12), which is
why this is for drafts only: `--final` never uses it, and a draft without the flag is byte-for-byte what it was.

The key is a sha256 over everything that can change the clip: the exact filter text of the segment's picture chain
(crop, zoom path, grade, finish, flash, push), the source file's name, size and mtime, the cut window, the FFmpeg
build and this module's encode recipe. Segments that depend on a neighbour (a layout, a glide into one) are not
cached; they stay in the live graph. Entries sit in projects/<slug>/renders/.segcache/, bounded (least recently used
go first), and `reels clean --cache` empties them.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

from reels.ff import tool
from reels.render import insert_cache as ic
from reels.render.graph import cacheable, segment_video_chain

SCHEMA = 2                    # 2: the clip's audio is already 48 kHz stereo (resampling in the graph differed by ~37 dB SNR)
MAX_BYTES = 3 * 1024 ** 3
MAX_FILES = 150
AUDIO_FORMAT = "aformat=sample_rates=48000:channel_layouts=stereo"     # exactly the graph's first audio filter
ENCODE = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p", "-c:a", "pcm_f32le"]


def cache_dir(project_root: Path) -> Path:
    return project_root / "renders" / ".segcache"


def _ffmpeg_version() -> str:
    try:
        out = subprocess.run([tool("ffmpeg"), "-version"], capture_output=True, text=True, encoding="utf-8").stdout
        return out.splitlines()[0] if out else ""
    except OSError:
        return ""


def key_for(segments, crops, k: int, source_path: Path, chain: str, ffmpeg: str) -> tuple[str, dict]:
    s = segments[k]
    inputs = {"schema": SCHEMA, "chain": chain, "source": ic.file_stamp(source_path), "start": round(s.start, 4),
              "duration": round(s.duration, 4), "ffmpeg": ffmpeg, "encode": ENCODE, "audio": AUDIO_FORMAT}
    return ic.make_key(inputs), inputs


def prune(project_root: Path, max_bytes: int = MAX_BYTES, max_files: int = MAX_FILES) -> list[Path]:
    d = cache_dir(project_root)
    if not d.exists():
        return []
    clips = sorted((p for p in d.glob("*.mkv")), key=lambda p: p.stat().st_mtime)
    total = sum(p.stat().st_size for p in clips)
    gone = []
    while clips and (total > max_bytes or len(clips) > max_files):
        victim = clips.pop(0)
        total -= victim.stat().st_size
        victim.unlink(missing_ok=True)
        victim.with_suffix(".json").unlink(missing_ok=True)
        gone.append(victim)
    return gone


def clear(project_root: Path) -> tuple[int, int]:
    d = cache_dir(project_root)
    if not d.exists():
        return 0, 0
    n = freed = 0
    for p in d.iterdir():
        if p.is_file():
            freed += p.stat().st_size
            n += p.suffix == ".mkv"
            p.unlink()
    return n, freed


def prepare(project_root: Path, segments, crops, sources: dict[str, str], pushes, motions, grade: str, finish: str,
            flash: str | None, log=print, run=subprocess.run, looks: list | None = None) -> tuple[dict[int, str], dict]:
    """Return ({segment index: clip path}, {"hits", "built", "skipped"}). Builds what is missing.
    `sources` maps a source name to its path; `run` is injectable for tests."""
    d = cache_dir(project_root)
    d.mkdir(parents=True, exist_ok=True)
    ffmpeg = _ffmpeg_version()
    clips: dict[int, str] = {}
    stats = {"hits": 0, "built": 0, "skipped": 0}
    for k, s in enumerate(segments):
        if not cacheable(segments, k):
            stats["skipped"] += 1
            continue
        src = Path(sources[s.source])
        chain = segment_video_chain(segments, crops, k, "0:v", "v", pushes, motions, grade, finish, flash, looks)
        key, inputs = key_for(segments, crops, k, src, chain, ffmpeg)
        clip = d / f"{key}.mkv"
        if clip.exists() and clip.stat().st_size > 0:
            os.utime(clip)
            stats["hits"] += 1
        else:
            tmp = d / f"{key}.tmp.mkv"
            cmd = [tool("ffmpeg"), "-y", "-hide_banner", "-nostats", "-v", "error", "-ss", f"{s.start:.4f}",
                   "-t", f"{s.duration + 0.25:.4f}", "-i", str(src),
                   "-filter_complex", f"{chain};[0:a]{AUDIO_FORMAT}[a]",
                   "-map", "[v]", "-map", "[a]", *ENCODE, str(tmp)]
            proc = run(cmd, capture_output=True, text=True, encoding="utf-8")
            if proc.returncode != 0 or not tmp.exists() or tmp.stat().st_size == 0:
                tmp.unlink(missing_ok=True)
                log(f"segment cache: {s.id} could not be cached ({(proc.stderr or '').strip()[:160]}); rendering it live")
                stats["skipped"] += 1
                continue
            os.replace(tmp, clip)
            clip.with_suffix(".json").write_text(json.dumps(inputs, indent=1, sort_keys=True, default=str), encoding="utf-8")
            stats["built"] += 1
        clips[k] = str(clip)
    prune(project_root)
    return clips, stats
