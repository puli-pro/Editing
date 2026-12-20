"""`reels prosody <slug>`: how each word was SAID, measured from the speech audio (analysis/prosody.json).

Phase 15, kept minimal on purpose (no pitch tracker): per word, loudness (RMS dB, relative to this speaker's own
median), the pause before it, and the local speaking pace (words per second over a 7-word window, relative to the
speaker's median). From these, two flags the Story Graph and the beat planner can lean on:
  stress  the word is clearly louder than the speaker's usual (>= STRESS_DB above median) and not a filler-length word
  after_pause  the word follows a deliberate pause (>= PAUSE_S): a beat of tension before it
Code measures; Claude decides what the stress MEANS (emphasis, a turn, a punchline).

Language-agnostic: nothing here reads the words' letters, only their times. Works for Telugu, English and Tenglish.

Version 2 (2026-12-20, speech design): how a word was said also decides how it is SET. Three more measures per word,
still numpy only:
  f0 / pitch_st   the word's median pitch (Hz, autocorrelation over 40 ms frames) and its distance from this
                  speaker's median in semitones; a word well above the speaker's own pitch is a pitch peak
  slope_st        pitch movement inside the word (second half minus first half): a rise or a fall at a phrase end
  pause_after     the silence after the word (the beat a phrase lands on)
  lengthened      the word is held far longer than its letters need ("Sooo"): a drawn-out word the edit can spread
"""
from __future__ import annotations

import json
import math
import wave
from pathlib import Path

import numpy as np

PAUSE_S = 0.35            # same as the takes_packed pause marker
STRESS_DB = 3.0           # louder than the speaker's median word by this much
MIN_STRESS_S = 0.12       # a sliver of a word is not stressed, it is a fragment
RATE_WINDOW = 3           # words either side for the local pace
FLOOR_DB = -80.0
VERSION = 2
F0_RANGE = (70.0, 400.0)  # speech pitch, adult voices
F0_FRAME_S, F0_HOP_S = 0.04, 0.01
VOICED_R = 0.45           # normalised autocorrelation a frame needs to count as voiced
PEAK_ST = 2.5             # a pitch this many semitones above the speaker's median is a peak
LENGTHEN_X = 2.2          # held this many times longer per letter than the speaker's usual
LENGTHEN_MIN_S = 0.42


def f0_track(x: np.ndarray, rate: int) -> list[float]:
    """Pitch per frame (Hz, 0 = unvoiced) by normalised autocorrelation: enough to tell a raised word from a flat one."""
    n, hop = int(F0_FRAME_S * rate), int(F0_HOP_S * rate)
    lo, hi = int(rate / F0_RANGE[1]), int(rate / F0_RANGE[0])
    if n <= hi or x.size < n:
        return []
    out = []
    win = np.hanning(n).astype(np.float32)
    for a in range(0, x.size - n + 1, hop):
        f = x[a:a + n] * win
        f = f - f.mean()
        e = float(np.dot(f, f))
        if e < 1e-7:
            out.append(0.0)
            continue
        spec = np.fft.rfft(f, 2 * n)
        ac = np.fft.irfft(spec * np.conj(spec))[:n]
        ac = ac / ac[0]
        seg = ac[lo:hi]
        k = int(np.argmax(seg))
        out.append(rate / (lo + k) if seg[k] >= VOICED_R else 0.0)
    return out


def word_pitch(x: np.ndarray, rate: int) -> tuple[float | None, float | None]:
    """(median f0 in Hz, slope in semitones second half minus first half) for one word's samples; None when unvoiced."""
    tr = f0_track(x, rate)
    voiced = [f for f in tr if f > 0]
    if len(voiced) < 3:
        return None, None
    med = float(np.median(voiced))
    half = len(tr) // 2
    a = [f for f in tr[:half] if f > 0]
    b = [f for f in tr[half:] if f > 0]
    slope = 12 * math.log2(float(np.median(b)) / float(np.median(a))) if a and b else 0.0
    return med, slope


def _letters(text: str) -> int:
    return max(sum(ch.isalnum() for ch in text), 1)


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    """Mono 16-bit PCM -> float32 in [-1, 1] and the sample rate."""
    with wave.open(str(path), "rb") as w:
        rate, n, width = w.getframerate(), w.getnframes(), w.getsampwidth()
        raw = w.readframes(n)
        ch = w.getnchannels()
    if width != 2:
        raise ValueError(f"{path.name}: expected 16-bit PCM, got {width * 8}-bit")
    x = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    return (x.reshape(-1, ch).mean(axis=1) if ch > 1 else x), rate


def rms_db(x: np.ndarray) -> float:
    if x.size == 0:
        return FLOOR_DB
    r = float(np.sqrt(np.mean(np.square(x, dtype=np.float64))))
    return max(FLOOR_DB, 20 * math.log10(r)) if r > 0 else FLOOR_DB


def measure(words: list, audio: dict[str, tuple[np.ndarray, int]], offsets: dict[str, float] | None = None) -> dict:
    """words: transcript Words (source-timeline seconds). audio: source name -> (samples, rate), wav time =
    source time minus offsets[source]. Returns the prosody document."""
    offsets = offsets or {}
    rows = []
    for w in words:
        x, rate = audio.get(w.source or "", (np.zeros(0, np.float32), 16000))
        a = int(max(0.0, w.start - offsets.get(w.source or "", 0.0)) * rate)
        b = int(max(0.0, w.end - offsets.get(w.source or "", 0.0)) * rate)
        seg = x[a:b]
        f0, slope = word_pitch(seg, rate) if seg.size else (None, None)
        rows.append({"id": w.id, "source": w.source, "start": w.start, "end": w.end,
                     "db": round(rms_db(seg), 1), "f0": f0, "slope": slope, "letters": _letters(w.text)})
    voiced = [r["db"] for r in rows if r["db"] > FLOOR_DB + 5]
    median_db = float(np.median(voiced)) if voiced else FLOOR_DB
    spread = float(np.percentile(voiced, 90) - np.percentile(voiced, 10)) if len(voiced) >= 10 else 0.0

    out, durs = [], []
    for k, r in enumerate(rows):
        prev = rows[k - 1] if k and rows[k - 1]["source"] == r["source"] else None
        pause = round(max(0.0, r["start"] - prev["end"]), 2) if prev else 0.0
        lo, hi = max(0, k - RATE_WINDOW), min(len(rows) - 1, k + RATE_WINDOW)
        span = rows[hi]["end"] - rows[lo]["start"]
        wps = (hi - lo + 1) / span if span > 0 and rows[lo]["source"] == rows[hi]["source"] else None
        durs.append(wps)
        out.append({"id": r["id"], "db": r["db"], "rel_db": round(r["db"] - median_db, 1), "pause_before": pause,
                    "wps": round(wps, 2) if wps else None, "dur": round(r["end"] - r["start"], 2)})
    wps_vals = [d for d in durs if d]
    median_wps = float(np.median(wps_vals)) if wps_vals else 0.0
    f0s = [r["f0"] for r in rows if r["f0"]]
    median_f0 = float(np.median(f0s)) if f0s else None
    per_letter = [(r["end"] - r["start"]) / r["letters"] for r in rows if r["end"] > r["start"]]
    usual = float(np.median(per_letter)) if per_letter else 0.0
    for k, (o, r) in enumerate(zip(out, rows)):
        o["rel_wps"] = round(o["wps"] / median_wps, 2) if o["wps"] and median_wps else None
        o["stress"] = bool(o["rel_db"] >= STRESS_DB and o["dur"] >= MIN_STRESS_S)
        o["after_pause"] = o["pause_before"] >= PAUSE_S
        nxt = rows[k + 1] if k + 1 < len(rows) and rows[k + 1]["source"] == r["source"] else None
        o["pause_after"] = round(max(0.0, nxt["start"] - r["end"]), 2) if nxt else None
        o["f0"] = round(r["f0"], 1) if r["f0"] else None
        o["pitch_st"] = round(12 * math.log2(r["f0"] / median_f0), 1) if r["f0"] and median_f0 else None
        o["slope_st"] = round(r["slope"], 1) if r["slope"] is not None else None
        o["pitch_peak"] = bool(o["pitch_st"] is not None and o["pitch_st"] >= PEAK_ST and o["dur"] >= MIN_STRESS_S)
        held = (r["end"] - r["start"]) / r["letters"]
        o["lengthened"] = bool(usual and o["dur"] >= LENGTHEN_MIN_S and held >= LENGTHEN_X * usual)
    return {"version": VERSION, "median_db": round(median_db, 1), "dynamics_db": round(spread, 1),
            "median_wps": round(median_wps, 2), "median_f0": round(median_f0, 1) if median_f0 else None,
            "stress_threshold_db": STRESS_DB, "pause_s": PAUSE_S, "words": out}


def run(project) -> Path:
    from reels.plan.load import load_words

    words = load_words(project)
    probe_p = project.analysis / "probe.json"
    probes = project.read_json(probe_p) if probe_p.exists() else {}
    audio, offsets = {}, {}
    for name in sorted({w.source for w in words if w.source}):
        wav = project.analysis / "audio" / f"{Path(name).stem}.wav"
        if wav.exists():
            audio[name] = read_wav(wav)
            offsets[name] = float((probes.get(name) or {}).get("audio_offset") or 0.0)
    doc = measure(words, audio, offsets)
    doc["slug"] = project.slug
    out = project.analysis / "prosody.json"
    out.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


def load(project) -> dict | None:
    p = project.analysis / "prosody.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def by_id(doc: dict | None) -> dict[str, dict]:
    return {w["id"]: w for w in (doc or {}).get("words", [])}


def summary(doc: dict) -> str:
    ws = doc["words"]
    st = [w["id"] for w in ws if w["stress"]]
    ap = [w["id"] for w in ws if w["after_pause"]]
    pk = [w["id"] for w in ws if w.get("pitch_peak")]
    held = [w["id"] for w in ws if w.get("lengthened")]
    pitch = f", pitch {doc['median_f0']} Hz" if doc.get("median_f0") else ""
    return (f"median {doc['median_db']} dB, dynamics {doc['dynamics_db']} dB, pace {doc['median_wps']} words/s{pitch}; "
            f"{len(st)} stressed words, {len(ap)} after a pause, {len(pk)} pitch peaks, {len(held)} drawn out")


def current(doc: dict | None) -> bool:
    """True when the document carries every measure this version makes (older ones lack pitch and lengthening)."""
    return bool(doc) and int(doc.get("version") or 1) >= VERSION
