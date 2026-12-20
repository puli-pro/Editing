"""takes_packed.md: every take as compact text, the one file Claude reads to plan.

Format per spoken line:
    s_003 7.82-11.40 ‹21›Second, the software ‹24›listens to every ‹27›take ‖0.6 and finds…
‹n›  word w_000n starts here (every 3rd word, so any word is at most 2 away from a marker)
‖x   a pause of x seconds inside or between lines (>= PAUSE_S)
word? the engine was unsure of this word (confidence < LOW_CONF): a likely flub or mis-hearing
"""

from __future__ import annotations

from reels.asr.base import Transcript, Word

MARK_EVERY = 3
PAUSE_S = 0.35
LOW_CONF = 0.5


def _num(word_id: str) -> int:
    return int(word_id.split("_")[1])


def pack(slug: str, transcript: Transcript, probes: dict, faces: dict, settings: dict,
         diagnostics: dict | None = None) -> str:
    lines = [
        f"# Takes: {slug}",
        "",
        f"Engine: {transcript.engine} {transcript.model}, language {transcript.language}. "
        "Times are seconds in each take.",
        f"Markers: ‹n› = word w_{{n:04d}} starts here (every {MARK_EVERY}rd word). "
        f"‖x = pause of x s (>= {PAUSE_S}). word? = low confidence.",
        "Plan with word IDs (from_word / to_word), then run `uv run reels plan validate <slug>`.",
    ]
    if settings.get("speech_language", "").startswith("te"):
        lines.append("Note: Telugu is transcribed by IndicWhisper medium in overlapping windows. Expect some "
                     "wrong words (English tech words especially); judge takes by timing and pauses too, "
                     "and review captions with `reels captions`.")

    by_source: dict[str, list[Word]] = {}
    for w in transcript.words:
        by_source.setdefault(w.source or "", []).append(w)
    seg_by_id = {s.id: s for s in transcript.segments}

    for name, probe in probes.items():
        face = faces.get(name, {})
        c = face.get("center")
        face_txt = (f"face x{c['cx']:.2f} y{c['cy']:.2f} ({face.get('coverage', 0):.0%} of frames)"
                    if c else "no face found (centre crop)")
        lines += ["", f"## {name} · {probe['duration']:.1f} s · {probe['width']}x{probe['height']} "
                      f"{probe['fps']:g} fps{' VFR' if probe['vfr'] else ''} · {face_txt}"]
        prof = ((diagnostics or {}).get("sources") or {}).get(name) or {}
        if prof.get("music_bed"):
            lines.append(f"Audio: music bed under the voice (floor {prof['noise_floor_db']} dB, "
                         f"{prof['silence_share']:.0%} silence). No pauses to trim; any cut also cuts the music, "
                         f"so prefer cuts at sentence ends and keep segments contiguous.")
        cuts = prof.get("shot_cuts") or []
        if cuts:
            lines.append(f"Shots: {len(cuts)} cut(s) already in the footage (an edited source: a shot every "
                         f"{probe['duration'] / (len(cuts) + 1):.1f} s). A plan cut that lands on a new shot reads as "
                         f"natural; pacing and QA count these cuts as picture changes (analysis/shots.json).")
        for a, b in prof.get("untranscribed") or []:
            lines.append(f"Untranscribed speech {a:.1f}-{b:.1f} s: spoken but not in the transcript; its caption "
                         f"will be missing. Keep it inside a segment (audio is kept) or ask the user for the words.")
        words = by_source.get(name, [])
        if not words:
            lines.append("(no speech found)")
            continue

        current_seg, parts, prev = None, [], None
        for w in words:
            if w.segment != current_seg:
                if parts:
                    lines.append(" ".join(parts))
                seg = seg_by_id[w.segment]
                gap = f"‖{w.start - prev.end:.1f} " if prev and w.start - prev.end >= PAUSE_S else ""
                parts = [f"{gap}{seg.id} {seg.start:.2f}-{seg.end:.2f}"]
                current_seg = w.segment
            elif prev and w.start - prev.end >= PAUSE_S:
                parts.append(f"‖{w.start - prev.end:.1f}")
            n = _num(w.id)
            marker = f"‹{n}›" if (n - 1) % MARK_EVERY == 0 else ""
            flag = "?" if w.conf is not None and w.conf < LOW_CONF else ""
            parts.append(f"{marker}{w.text}{flag}")
            prev = w
        if parts:
            lines.append(" ".join(parts))
    return "\n".join(lines) + "\n"
