"""Optional voice / music separation (Demucs) and the remix the render can use instead of the take's own audio.

Why: footage edited before it reached us often has music under the voice (ingest's `music_bed` flag). Then every jump
cut also cuts the music and the voice cannot be cleaned or levelled on its own. Separating the take into a voice stem
and a music stem lets the render set each level and duck the music under speech.

Optional by design (creator, 2026-12-19):
- Demucs and PyTorch never enter the reels environment: the worker runs under `uv run --isolated` with pinned
  versions (WORKER), so nothing in ingest, planning or QA depends on them.
- The model is fetched on first use into gitignored models/demucs/ (HF_HUB_CACHE, TORCH_HOME) and reused.
- The take is never touched: stems live in analysis/stems/<take>/, and the render uses them only when the plan says
  `audio.separation.use: true` (or a draft is asked for with `--audio separated`). Without them the original plays.
- CPU when there is no free GPU; the GPU when one is free (GPU steps one at a time on a 6 GB card).

Version choice (checked 2026-12-19): facebookresearch/demucs was archived on 2025-01-01; Alexandre Defossez's fork is
the maintained one and released demucs 4.1.0 on PyPI (2026-07-11): torch >= 2.1, no torchaudio for inference (the
4.0.x torchaudio I/O breaks on torchaudio >= 2.9), weights hosted on Hugging Face. Code MIT; the weights carry no
stated licence, so like RVM they stay in models/ and are never committed or redistributed.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path

from reels.ff import ffprobe_json, run, tool
from reels.paths import find_repo_root

DEMUCS = "demucs==4.1.0"
TORCH = "torch==2.14.1"
PYTHON = "3.11"
CUDA_INDEX = "https://download.pytorch.org/whl/cu126"      # Windows PyPI torch is CPU-only; this one carries CUDA 12.6
MODEL = "htdemucs"
WORKER_REV = 1                                              # bump when the worker's output changes
SR = 44100
SYNC_TOLERANCE_MS = 5.0
NO_MUSIC_DB = 35.0          # music stem this far under the voice: there is no music bed to separate

DEFAULTS = {"use": False, "voice_db": 0.0, "music_db": -6.0, "duck_db": 10.0, "attack_ms": 120, "release_ms": 450,
            "merge_gap_s": 0.35}
LIMITS = {"voice_db": (-12.0, 12.0), "music_db": (-60.0, 6.0), "duck_db": (0.0, 30.0), "attack_ms": (10, 1000),
          "release_ms": (10, 3000), "merge_gap_s": (0.0, 2.0)}


class SeparationError(RuntimeError):
    pass


def stems_root(project) -> Path:
    return project.analysis / "stems"


def stem_dir(project, source: str) -> Path:
    return stems_root(project) / Path(source).stem


def models_dir(repo: Path | None = None) -> Path:
    return (repo or find_repo_root()) / "models" / "demucs"


def controls(plan_audio: dict | None) -> dict:
    """The plan's `audio.separation` block over the defaults, each number clamped to a sane range."""
    raw = (plan_audio or {}).get("separation")
    raw = raw if isinstance(raw, dict) else ({"use": bool(raw)} if isinstance(raw, bool) else {})
    out = {**DEFAULTS, **{k: v for k, v in raw.items() if k in DEFAULTS}}
    out["use"] = bool(out["use"])
    for k, (lo, hi) in LIMITS.items():
        out[k] = min(max(float(out[k]), lo), hi)
    return out


def speech_regions(words: list, source: str, merge_gap: float = DEFAULTS["merge_gap_s"]) -> list[list[float]]:
    """Phrases of this take from the transcript: words closer than `merge_gap` join, so the music does not pump
    between every word."""
    spans = sorted((float(w.start), float(w.end)) for w in words
                   if (getattr(w, "source", None) or source) == source and w.end > w.start)
    out: list[list[float]] = []
    for s, e in spans:
        if out and s - out[-1][1] <= merge_gap:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return [[round(s, 3), round(e, 3)] for s, e in out]


def duck_expr(regions: list[list[float]], duck_db: float, attack_ms: float, release_ms: float) -> str | None:
    """A volume expression over t: 1 between phrases, down by `duck_db` during speech, with a ramp that starts
    `attack_ms` before the first word and recovers over `release_ms` after the last (speech-aware ducking: the
    transcript knows where speech is, so a loud drum hit never ducks the music and a soft word always does)."""
    if not regions or duck_db <= 0:
        return None
    g = 10 ** (-duck_db / 20)
    att, rel = max(attack_ms, 1) / 1000, max(release_ms, 1) / 1000
    terms = [f"clip(min((t-{s - att:.3f})/{att:.3f},({e + rel:.3f}-t)/{rel:.3f}),0,1)" for s, e in regions]
    while len(terms) > 1:                      # balanced max() tree: FFmpeg's max takes two arguments
        terms = [f"max({a},{b})" if b else a for a, b in zip(terms[::2], terms[1::2] + [None])]
    return f"1-{1 - g:.5f}*{terms[0]}"


def worker_command(wav: Path, out: Path, device: str, speech: Path | None, source: Path | None,
                   model: str = MODEL) -> list[str]:
    deps = ["--with", DEMUCS, "--with", TORCH, "--with", "numpy", "--with", "psutil"]   # torch no longer pulls numpy in
    index = ["--index", CUDA_INDEX] if device != "cpu" else []
    cmd = [tool("uv"), "run", "--isolated", "--no-project", "--python", PYTHON, *index, *deps, "python",
           str(Path(__file__).with_name("demucs_worker.py")), "--input", str(wav), "--out", str(out),
           "--model", model, "--device", device, "--ffmpeg", tool("ffmpeg")]
    if speech:
        cmd += ["--speech", str(speech)]
    if source:
        cmd += ["--source", str(source)]
    return cmd


def worker_env(repo: Path | None = None) -> dict:
    """Weights go to models/demucs (gitignored), fetched only on first use and reused after."""
    m = models_dir(repo)
    return {**os.environ, "HF_HUB_CACHE": str(m / "hf"), "TORCH_HOME": str(m / "torch"),
            "HF_HUB_DISABLE_TELEMETRY": "1", "PYTHONUTF8": "1"}


def extract(source: Path, wav: Path) -> None:
    """The take's audio at 44.1 kHz stereo, sample 0 = the video's t = 0 (first_pts pads a late-starting audio
    stream), so the stems line up with the picture exactly as the take's own audio does."""
    run([tool("ffmpeg"), "-y", "-v", "error", "-i", str(source), "-map", "0:a:0", "-vn",
         "-af", f"aresample={SR}:async=1:first_pts=0", "-ac", "2", "-c:a", "pcm_s16le", str(wav)])


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def cache_key(wav: Path, model: str) -> str:
    return hashlib.sha256(f"{_sha(wav)}|{DEMUCS}|{model}|{WORKER_REV}".encode()).hexdigest()[:16]


def load_meta(project, source: str) -> dict | None:
    p = stem_dir(project, source) / "stems.json"
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    except (OSError, ValueError):
        return None


def ready(project, source: str) -> bool:
    d = stem_dir(project, source)
    meta = load_meta(project, source)
    return bool(meta and meta.get("ok") and (d / "voice.wav").is_file() and (d / "music.wav").is_file())


def separate_take(project, source: str, words: list, device: str = "auto", model: str = MODEL,
                  force: bool = False, log=print) -> dict:
    """Voice and music stems for one take, cached by the audio's content, the Demucs version and the model."""
    d = stem_dir(project, source)
    d.mkdir(parents=True, exist_ok=True)
    wav = d / "input.wav"
    extract(project.raw / source, wav)
    key = cache_key(wav, model)
    meta = load_meta(project, source)
    if not force and meta and meta.get("key") == key and ready(project, source):
        wav.unlink(missing_ok=True)
        log(f"{source}: stems up to date ({meta.get('device')}, {meta.get('seconds')} s when made)")
        return {**meta, "cached": True}
    speech = d / "speech.json"
    speech.write_text(json.dumps(speech_regions(words, source)), encoding="utf-8")
    if not models_dir().exists():
        log(f"{source}: separating with {DEMUCS} ({model}); the first run downloads PyTorch with CUDA and the model "
            "into the uv cache and models/demucs (once)")
    proc = subprocess.run(worker_command(wav, d, device, speech, project.raw / source, model), capture_output=True,
                          text=True, encoding="utf-8", errors="replace", env=worker_env())
    line = next((l for l in reversed(proc.stdout.strip().splitlines()) if l.startswith("{")), None)
    report = json.loads(line) if line else {"ok": False, "error": (proc.stderr or proc.stdout)[-600:]}
    wav.unlink(missing_ok=True)
    if not report.get("ok"):
        (d / "stems.json").write_text(json.dumps({**report, "key": None}, indent=2) + "\n", encoding="utf-8")
        raise SeparationError(f"{source}: Demucs failed ({report.get('error')}); the original audio stays in use")
    problems = check(report)
    report.update({"key": key, "source": source, "package": DEMUCS, "torch": TORCH, "problems": problems,
                   "verdict": verdict(report)})
    (d / "stems.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for p in problems:
        log(f"{source}: warning: {p}")
    return report


def check(report: dict) -> list[str]:
    """What would make the stems unsafe to use: drift against the picture, lost samples, a broken split."""
    out = []
    s = report.get("samples") or {}
    if s and not (s.get("input") == s.get("voice") == s.get("music")):
        out.append(f"stem length differs from the take ({s})")
    for w in report.get("sync") or []:
        # Under 5 ms is seek jitter of the check itself (it varies in sign); lip sync is felt from about 20 ms.
        if abs(w.get("lag_ms", 0)) > SYNC_TOLERANCE_MS and w.get("corr", 0) > 0.5:
            out.append(f"stems are {w['lag_ms']} ms off the take at {w['at_s']} s")
    snr = (report.get("quality") or {}).get("reconstruction_snr_db")
    if snr is not None and snr < 20:
        out.append(f"voice + music rebuilds the take only to {snr} dB (expected > 20 dB)")
    return out


def verdict(report: dict) -> str:
    """Is there music to separate at all? Measured on the stems, not guessed from the noise floor."""
    q = report.get("quality") or {}
    gap = q.get("voice_over_music_db")
    if gap is None and not q.get("speech_s") and q.get("voice_leak_in_pauses_db") is not None:
        gap = q["voice_leak_in_pauses_db"]          # no transcript: the whole take was measured as one stretch
    if gap is None:
        return "unknown (no speech regions: separate after ingest for the measurement)"
    if gap >= NO_MUSIC_DB:
        return f"no music bed: the music stem sits {gap:.0f} dB under the voice, separation changes nothing audible"
    return f"music under the voice: {gap:.0f} dB under it; separation lets the render lower and duck it"


def remix_key(meta: dict, regions: list, c: dict) -> str:
    blob = json.dumps({"stems": meta.get("key"), "regions": regions, **{k: c[k] for k in sorted(c) if k != "use"}},
                      sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:12]


def remix(project, source: str, words: list, c: dict) -> Path:
    """voice * voice_db + music * music_db, the music ducked under speech: one 48 kHz stereo WAV the length of the
    take, which the render seeks exactly like the take's own audio."""
    d = stem_dir(project, source)
    meta = load_meta(project, source)
    if not ready(project, source) or meta is None:
        raise SeparationError(f"{source}: no stems; run `uv run reels separate {project.slug}`")
    regions = speech_regions(words, source, c["merge_gap_s"])
    out = d / f"mix-{remix_key(meta, regions, c)}.wav"
    if out.is_file():
        return out
    duck = duck_expr(regions, c["duck_db"], c["attack_ms"], c["release_ms"])
    music = f"volume={c['music_db']:+.2f}dB" + (f",volume='{duck}':eval=frame" if duck else "")
    voice = f"[0:a]aformat=sample_fmts=fltp:channel_layouts=stereo,volume={c['voice_db']:+.2f}dB"
    if duck or c["duck_db"] <= 0:
        graph = (f"{voice}[v];[1:a]aformat=sample_fmts=fltp:channel_layouts=stereo,{music}[m];"
                 f"[v][m]amix=inputs=2:normalize=0:duration=first,aresample=48000[out]")
    else:
        # No transcript for this take: duck on the voice stem itself (it holds no music, so music never ducks music).
        ratio = min(max(10 ** (c["duck_db"] / 20), 1.0), 20.0)
        graph = (f"{voice},asplit=2[v][key];[1:a]aformat=sample_fmts=fltp:channel_layouts=stereo,{music}[m0];"
                 f"[m0][key]sidechaincompress=threshold=0.02:ratio={ratio:.2f}:attack={c['attack_ms']:.0f}:"
                 f"release={c['release_ms']:.0f}[m];[v][m]amix=inputs=2:normalize=0:duration=first,aresample=48000[out]")
    gfile = d / "remix_graph.txt"
    gfile.write_text(graph, encoding="utf-8")
    tmp = out.with_suffix(".part.wav")
    run([tool("ffmpeg"), "-y", "-v", "error", "-i", str(d / "voice.wav"), "-i", str(d / "music.wav"),
         "-/filter_complex", str(gfile), "-map", "[out]", "-c:a", "pcm_f32le", str(tmp)])
    tmp.replace(out)
    for old in d.glob("mix-*.wav"):          # one remix per take: the newest controls win
        if old != out:
            old.unlink(missing_ok=True)
    return out


def for_render(project, plan: dict, words: list, sources: list[str], override: str | None, final: bool,
               log=print) -> dict[str, Path] | None:
    """{take: remixed audio} when this render should use the separated audio, else None (the original plays).

    The plan decides (`audio.separation.use`). A draft may override it (`--audio original|separated`) to compare;
    a final follows the plan only. If the plan asks for stems that are missing, a draft falls back to the original
    with a warning and a final stops, because the approved sound would not be what is rendered."""
    c = controls(plan.get("audio") if isinstance(plan.get("audio"), dict) else {})
    want = c["use"] if (final or override is None) else override == "separated"
    if not want:
        return None
    missing = [s for s in sources if not ready(project, s)]
    if missing:
        msg = (f"separated audio asked for but {', '.join(missing)} has no stems: run `uv run reels separate "
               f"{project.slug}`")
        if final:
            raise SeparationError(msg)
        log(f"warning: {msg}; this draft keeps the original audio")
        return None
    bad = {s: check(load_meta(project, s) or {}) for s in sources}       # today's tolerances, not the ones stored
    bad = {s: p for s, p in bad.items() if p}
    if bad and final:
        raise SeparationError("the stems failed their checks: " + "; ".join(f"{s}: {', '.join(p)}" for s, p in bad.items()))
    for s, p in bad.items():
        log(f"warning: {s}: {', '.join(p)}")
    out = {s: remix(project, s, words, c) for s in sources}
    log(f"sound  separated audio: voice {c['voice_db']:+.0f} dB, music {c['music_db']:+.0f} dB, ducked "
        f"{c['duck_db']:.0f} dB under speech ({len(out)} take(s))")
    return out


def compare(project, source: str, words: list, c: dict, at: float | None = None, span: float = 8.0) -> Path:
    """One listening file: `span` seconds of the take's own audio, a short gap, then the same seconds separated and
    remixed, so the two can be judged back to back on the same words."""
    d = stem_dir(project, source)
    mix = remix(project, source, words, c)
    dur = float(ffprobe_json(mix)["format"]["duration"])
    regions = speech_regions(words, source)
    if at is None:            # the first phrase that starts after 20% of the take: past the intro, on real speech
        at = next((s for s, _ in regions if s > dur * 0.2), 0.0)
    at = max(0.0, min(at, dur - span))
    out = d / "compare.wav"
    graph = (f"[0:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,atrim=duration={span},"
             f"asetpts=PTS-STARTPTS,loudnorm=I=-16:TP=-1.5[a];"
             f"[1:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,atrim=duration={span},"
             f"asetpts=PTS-STARTPTS,loudnorm=I=-16:TP=-1.5[b];"
             f"anullsrc=r=48000:cl=stereo,atrim=duration=0.8[g];[a][g][b]concat=n=3:v=0:a=1[out]")
    run([tool("ffmpeg"), "-y", "-v", "error", "-ss", f"{at:.3f}", "-i", str(project.raw / source),
         "-ss", f"{at:.3f}", "-i", str(mix), "-filter_complex", graph, "-map", "[out]", "-c:a", "pcm_s16le", str(out)])
    return out
