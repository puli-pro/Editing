"""`reels prosody <slug>`: how each word was SAID, measured from the speech audio (analysis/prosody.json).

Phase 15, kept minimal on purpose (no pitch tracker): per word, loudness (RMS dB, relative to this speaker's own
median), the pause before it, and the local speaking pace (words per second over a 7-word window, relative to the
speaker's median). From these, two flags the Story Graph and the beat planner can lean on:
  stress  the word is clearly louder than the speaker's usual (>= STRESS_DB above median) and not a filler-length word
  after_pause  the word follows a deliberate pause (>= PAUSE_S): a beat of tension before it
Code measures; Claude decides what the stress MEANS (emphasis, a turn, a punchline).

Language-agnostic: nothing here reads the words' letters, only their times. Works for Telugu, English and Tenglish.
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
        rows.append({"id": w.id, "source": w.source, "start": w.start, "end": w.end,
                     "db": round(rms_db(seg), 1)})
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
    for o in out:
        o["rel_wps"] = round(o["wps"] / median_wps, 2) if o["wps"] and median_wps else None
        o["stress"] = bool(o["rel_db"] >= STRESS_DB and o["dur"] >= MIN_STRESS_S)
        o["after_pause"] = o["pause_before"] >= PAUSE_S
    return {"median_db": round(median_db, 1), "dynamics_db": round(spread, 1), "median_wps": round(median_wps, 2),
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
    return (f"median {doc['median_db']} dB, dynamics {doc['dynamics_db']} dB, pace {doc['median_wps']} words/s; "
            f"{len(st)} stressed words, {len(ap)} after a pause")
