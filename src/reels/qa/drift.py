"""Caption drift: are captions on screen when their words are heard in the finished reel?

Re-transcribes the render's audio with the project's engine (plus edge snapping), matches the
words to the captions by text, and measures |heard start - caption start|. Errors here come
from cutting, frame snapping or concatenation, not from the original transcription, so a steady offset is a real sync fault.

Pass = no drift: |signed mean| <= 40 ms and median <= 50 ms, with >= 60% of words matched.
Per-word scatter is reported as jitter, not failed: on 52 s of Telugu the signed mean was
-1 ms and the median 8 ms, but 9% of words differed by 100-320 ms in both directions, which is
disagreement between two transcriptions of the same audio, not caption timing.
"""

from __future__ import annotations

import difflib
import statistics
import unicodedata
from pathlib import Path

from reels.asr import registry
from reels.asr.refine import silent_spans, snap_words
from reels.ff import run, tool
from reels.ingest.transcribe import asr_settings
from reels.plan.load import load_and_validate, load_words
from reels.plan.schema import overrides_map
from reels.project import Project
from reels.render.captions_ass import timeline_words

LIMIT_MS = 100
MAX_MEAN_MS = 40
MAX_MEDIAN_MS = 50
JITTER_SHARE = 0.95
MIN_MATCHED = 0.6


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFC", text).lower()
    return "".join(ch for ch in text if not unicodedata.category(ch).startswith(("P", "S")))


def latest_render(project: Project) -> Path:
    final = project.renders / "final" / f"{project.slug}.mp4"
    if final.exists():
        return final
    drafts = sorted((project.renders / "draft").glob("*.mp4"))
    if not drafts:
        raise FileNotFoundError(f"No render in {project.renders}. Run `uv run reels render {project.slug} --draft`.")
    return drafts[-1]


def check_drift(slug: str, render: Path | None = None) -> dict:
    project = Project.open(slug)
    plan, result, _, _ = load_and_validate(project)
    render = render or latest_render(project)
    expected = timeline_words(result.segments, load_words(project), {})  # raw text matches ASR text

    wav = project.analysis / "qa_audio.wav"
    run([tool("ffmpeg"), "-y", "-v", "error", "-i", str(render), "-vn", "-ac", "1", "-ar", "16000", str(wav)])
    settings = asr_settings(project.brief())
    engine = registry.create(settings["engine"], model=settings.get("model_path") or settings.get("model"),
                             batched=settings.get("batched"), chunk_length=settings.get("chunk_length"),
                             windowed=settings.get("windowed"))
    heard = engine.transcribe(wav, settings.get("language"))
    engine.unload()
    heard_words, _ = snap_words(heard.words, silent_spans(wav))

    report = score(expected, heard_words)
    report.update({"render": str(render), "overrides_ignored_for_matching": len(overrides_map(plan))})
    return report


def score(expected, heard) -> dict:
    """Match caption words to heard words by text and measure timing. Pure: no I/O."""
    a = [_norm(w.text) for w in expected]
    b = [_norm(w.text) for w in heard]
    errors: list[tuple[str, float, float]] = []
    for block in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_matching_blocks():
        for k in range(block.size):
            e, h = expected[block.a + k], heard[block.b + k]
            errors.append((e.text, e.start, (h.start - e.start) * 1000))

    report = {"expected_words": len(expected), "matched": len(errors), "limit_ms": LIMIT_MS}
    if not errors:
        report.update({"pass": False, "reason": "no words matched; is the render's audio silent?"})
        return report
    ab = sorted(abs(x[2]) for x in errors)
    share = sum(x <= LIMIT_MS for x in ab) / len(ab)
    matched_share = len(errors) / max(len(expected), 1)
    mean_signed = statistics.mean(x[2] for x in errors)
    report.update({
        "matched_share": round(matched_share, 3),
        "median_abs_ms": round(statistics.median(ab)),
        # A steady offset (signed mean far from 0) means real drift; scatter around 0 is ASR jitter.
        "mean_signed_ms": round(mean_signed),
        "p95_abs_ms": round(ab[int(0.95 * (len(ab) - 1))]),
        "max_abs_ms": round(ab[-1]),
        "within_limit": round(share, 3),
        "worst": [{"word": t, "at": round(st, 2), "off_ms": round(d)}
                  for t, st, d in sorted(errors, key=lambda x: -abs(x[2]))[:5]],
        "jitter_warning": bool(share < JITTER_SHARE),
        "pass": bool(abs(mean_signed) <= MAX_MEAN_MS and statistics.median(ab) <= MAX_MEDIAN_MS
                     and matched_share >= MIN_MATCHED),
    })
    return report
