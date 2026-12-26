"""What kind of audio is this? Facts the planner and QA need, measured, never assumed.

Found on the first real clip: an already-edited video with music under the voice. Silence-based
steps (edge snapping, dead-air cuts) found nothing, a phrase the model missed went uncaptioned,
and stock Whisper called Telugu "English" at 45% confidence. None of it was reported.

- `audio_profile`: noise floor, share of silence, speech share, and a music-bed flag
- `untranscribed_speech`: stretches where an independent speech detector (Silero VAD) hears
  speech but the transcript has no words, i.e. captions that will be missing
- `probe_language`: picks the speech language when the brief leaves it blank
"""

from __future__ import annotations

from pathlib import Path

from reels.asr.base import Word
from reels.asr.refine import noise_floor_db, silent_spans

MUSIC_FLOOR_DB = -50        # a quiet room sits well below this; a music bed sits above it
MUSIC_MAX_SILENCE = 0.05    # and leaves almost no silence
MIN_GAP_S = 0.8             # untranscribed stretches shorter than this are not reported
WORD_REACH_S = 0.25         # a word "covers" this much audio either side of itself
TELUGU_PROB = 0.15          # any real Telugu signal means Telugu-English, not English
CONFIDENT_PROB = 0.65       # below this aggregate confidence, ask the user to confirm language & caption format
REGION_AGREE_SHARE = 0.60   # below this dominant-vote share across speech regions, flag mixed/uncertain audio
MAX_PROBE_REGIONS = 6       # spread across the clip so code-switched videos aren't judged only by the opening
# Whisper large-v3-turbo routinely guesses Tamil/Kannada/Malayalam on Telugu speech with music beds
# (Maharshi.mp4: top="ta" 57%, te=0.2%, en=7.6%). Falling back to English hallucinates fake English dialogue.
DRAVIDIAN_NEAR_TE = {"ta", "kn", "ml"}
# Code-switched speech is one choice (te-en, hi-en), so English stretches inside it are expected, not a doubt. These are
# the guesses that count as the speaker's own language there.
NATIVE_VOTES = {"te-en": {"te", *DRAVIDIAN_NEAR_TE}, "hi-en": {"hi", "ur"}}
MIN_NATIVE_SHARE = 1 / 3    # with fewer native regions than this, it may be English speech with a few borrowed lines
REGION_SURE_PROB = 0.50     # a region's guess weaker than this is noise: it cannot raise a "mixed languages" doubt alone
LOOP_WINDOW = 60            # words: a made-up transcript repeats itself close together; a speaker's habit is spread out
LOOP_REPEATS = 4            # the same three words this often inside one window


def speech_regions(wav: Path) -> list[tuple[float, float]]:
    """Speech per Silero VAD (bundled with faster-whisper), independent of any transcript."""
    from faster_whisper import decode_audio
    from faster_whisper.vad import VadOptions, get_speech_timestamps

    rate = 16000
    audio = decode_audio(str(wav), sampling_rate=rate)
    ts = get_speech_timestamps(audio, VadOptions(min_silence_duration_ms=300, speech_pad_ms=100))
    return [(t["start"] / rate, t["end"] / rate) for t in ts]


def uncovered(regions: list[tuple[float, float]], words: list[tuple[float, float]],
              min_gap: float = MIN_GAP_S) -> list[tuple[float, float]]:
    """Parts of `regions` that no word (widened by WORD_REACH_S) touches, at least `min_gap` long."""
    covered = sorted((max(0.0, s - WORD_REACH_S), e + WORD_REACH_S) for s, e in words)
    out = []
    for r0, r1 in regions:
        cursor = r0
        for c0, c1 in covered:
            if c1 <= cursor or c0 >= r1:
                continue
            if c0 > cursor and c0 - cursor >= min_gap:
                out.append((round(cursor, 2), round(c0, 2)))
            cursor = max(cursor, c1)
        if r1 - cursor >= min_gap:
            out.append((round(cursor, 2), round(r1, 2)))
    return out


def audio_profile(wav: Path, duration: float) -> dict:
    floor = noise_floor_db(wav)
    silence = sum(min(e, duration) - s for s, e in silent_spans(wav)) if duration else 0.0
    regions = speech_regions(wav)
    speech = sum(e - s for s, e in regions)
    share = silence / duration if duration else 0.0
    music = floor is not None and floor > MUSIC_FLOOR_DB and share < MUSIC_MAX_SILENCE
    return {
        "noise_floor_db": round(floor, 1) if floor is not None else None,
        "silence_share": round(share, 3),
        "speech_share": round(speech / duration, 3) if duration else 0.0,
        "music_bed": bool(music),
        "speech_regions": [(round(a, 2), round(b, 2)) for a, b in regions],
    }


STRETCH_MIN_S = 1.0         # a single word longer than this ...
STRETCH_FACTOR = 3.0        # ... and this many times the median word is swallowing missed words
NORMAL_WORD_S = 0.45        # how much of a stretched word is the word itself


def swallowed(words: list) -> list[tuple[float, float]]:
    """Words stretched far past normal length: the model folded missed speech into them.

    Found on the creator's clip: "వినిపి" spanned 1.44 s (typical words 0.2-0.5 s) at 99.8%
    confidence, hiding the phrase "సెకండ్ సెటింగ్ వచ్చేసి". With a music bed the speech
    detector hears speech everywhere, so gaps alone cannot reveal it; word length can.
    """
    import statistics

    if len(words) < 5:
        return []
    median = statistics.median(w.end - w.start for w in words)
    limit = max(STRETCH_MIN_S, STRETCH_FACTOR * median)
    return [(round(w.start + NORMAL_WORD_S, 2), round(w.end, 2)) for w in words if w.end - w.start > limit]


def untranscribed_speech(profile: dict, words: list[Word], offset: float = 0.0) -> list[tuple[float, float]]:
    """In source time (wav time + offset): uncovered speech plus speech hidden in stretched words."""
    regions = [(a + offset, b + offset) for a, b in profile["speech_regions"]]
    return sorted(uncovered(regions, [(w.start, w.end) for w in words]) + swallowed(words))


def _sample_regions(regions: list[tuple[float, float]], limit: int = MAX_PROBE_REGIONS,
                    min_s: float = 0.8) -> list[tuple[float, float]]:
    good = [(a, b) for a, b in regions if b - a >= min_s]
    if len(good) <= limit:
        return good
    step = (len(good) - 1) / max(limit - 1, 1)
    return [good[round(i * step)] for i in range(limit)]


def assess_language_probe(top: str, prob: float, ranked: list[tuple[str, float]],
                          region_votes: list[dict] | None = None) -> dict:
    """Decide speech language from aggregate + per-region probabilities and flag when the user should confirm."""
    probs = dict(ranked)
    te = float(probs.get("te", 0.0))
    en = float(probs.get("en", 0.0))
    reasons: list[str] = []
    ambiguous = False
    if top == "te" or te >= TELUGU_PROB:
        chosen = "te-en"
    elif top in DRAVIDIAN_NEAR_TE and en < 0.30:
        chosen = "te-en"
        ambiguous = True
        reasons.append(f"detected {top} ({prob:.0%}), which Whisper often confuses with Telugu")
    elif top in ("en", "hi"):
        chosen = "en" if top == "en" else "hi-en"
    else:
        chosen = "en"
        ambiguous = True
        reasons.append(f"unsupported top language {top} ({prob:.0%})")
    if prob < CONFIDENT_PROB and chosen != "te-en":
        reasons.append(f"low aggregate confidence ({top} {prob:.0%})")
    elif prob < CONFIDENT_PROB and top != "te" and te < 0.30:
        reasons.append(f"low aggregate confidence ({top} {prob:.0%}, Telugu {te:.0%})")

    votes = [r.get("top") for r in (region_votes or []) if r.get("top")]
    if len(votes) >= 3:
        counts: dict[str, int] = {}
        for v in votes:
            counts[v] = counts.get(v, 0) + 1
        dom_lang, dom_n = max(counts.items(), key=lambda kv: kv[1])
        share = dom_n / len(votes)
        native = NATIVE_VOTES.get(chosen, set())
        expected = (top in native - DRAVIDIAN_NEAR_TE and prob >= CONFIDENT_PROB
                    and sum(v in native for v in votes) / len(votes) >= MIN_NATIVE_SHARE
                    and sum(v in native | {"en"} for v in votes) / len(votes) >= REGION_AGREE_SHARE)
        sure = {r.get("top") for r in region_votes if float(r.get("prob", 1.0)) >= REGION_SURE_PROB}
        if not expected and share < REGION_AGREE_SHARE:
            ambiguous = True
            reasons.append(f"speech regions disagree ({', '.join(f'{k}:{v}' for k, v in sorted(counts.items()))})")
        if not expected and "en" in sure and sure & (DRAVIDIAN_NEAR_TE | {"te", "hi"}):
            ambiguous = True
            reasons.append("mixed English and Indian-language regions detected")
    needs_confirmation = bool(ambiguous or reasons)
    return {
        "chosen": chosen,
        "top": top,
        "top_prob": round(float(prob), 3),
        "te_prob": round(te, 3),
        "en_prob": round(en, 3),
        "ambiguous": ambiguous,
        "needs_confirmation": needs_confirmation,
        "reasons": reasons,
        "region_votes": region_votes or [],
        "ranked": [(k, round(float(v), 3)) for k, v in ranked[:5]],
    }


def detect_hallucination(segments: list, words: list) -> dict:
    """Flag repetitive ASR output (common when English Whisper runs over non-English audio or heavy music)."""
    import re
    from collections import Counter

    def norm(text: str) -> str:
        return re.sub(r"[^a-z0-9\u0c00-\u0c7f\u0900-\u097f]+", " ", text.lower()).strip()

    seg_texts = [norm(getattr(s, "text", "")) for s in segments]
    seg_texts = [s for s in seg_texts if len(s.split()) >= 3]
    if len(seg_texts) >= 4:
        top_seg, count = Counter(seg_texts).most_common(1)[0]
        if count >= 3 and count / len(seg_texts) >= 0.40:
            return {"suspected": True, "repeated_phrase": top_seg, "count": count,
                    "reason": f"{count} of {len(seg_texts)} lines repeat {top_seg!r}"}

    toks = [norm(getattr(w, "text", "")) for w in words]
    toks = [t for t in toks if t]
    if len(toks) >= 12:
        at: dict[str, list[int]] = {}
        for i in range(len(toks) - 2):
            seen = at.setdefault(" ".join(toks[i:i + 3]), [])
            if not seen or i - seen[-1] >= 3:                # "no no no no" is one outburst, not many phrases
                seen.append(i)
        best = (0, "", 0)
        for phrase, places in at.items():
            for k, start in enumerate(places):
                n = sum(p + 3 - start <= LOOP_WINDOW for p in places[k:])
                if n > best[0]:
                    best = (n, phrase, min(places[k + n - 1] + 3 - start, LOOP_WINDOW))
        count, phrase, span = best
        if count >= LOOP_REPEATS or (count >= 3 and (count * 3) / len(toks) >= 0.35):
            return {"suspected": True, "repeated_phrase": phrase, "count": count,
                    "reason": f"phrase {phrase!r} repeats {count} times within {span} words"}
    return {"suspected": False, "repeated_phrase": "", "count": 0, "reason": ""}


def probe_language(wav: Path, seconds: float = 30.0) -> dict:
    """Language across the spoken regions of the clip (aggregate + sampled regions), favouring confirmation when unsure."""
    import numpy as np
    from faster_whisper import WhisperModel, decode_audio

    from reels.winenv import add_nvidia_dll_dirs

    add_nvidia_dll_dirs()
    rate = 16000
    full = decode_audio(str(wav), sampling_rate=rate)
    regions = speech_regions(wav)
    if regions:
        chunks = [full[int(a * rate): int(b * rate)] for a, b in regions if b > a]
        audio = np.concatenate(chunks)[: int(seconds * rate)] if chunks else full[: int(seconds * rate)]
    else:
        audio = full[: int(seconds * rate)]
    model = WhisperModel("large-v3-turbo", device="cuda", compute_type="int8_float16")
    top, prob, ranked = model.detect_language(audio)
    region_votes = []
    for a, b in _sample_regions(regions):
        chunk = full[int(a * rate): int(b * rate)]
        if len(chunk) >= int(0.8 * rate):
            rt, rp, _ = model.detect_language(chunk)
            region_votes.append({"start": round(a, 2), "end": round(b, 2), "top": rt, "prob": round(float(rp), 3)})
    del model
    return assess_language_probe(top, prob, ranked, region_votes)
