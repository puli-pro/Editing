"""The voice chain and the mix, decided from what enhance/measure.py heard in each take (not one fixed chain for all).

What an engineer does to a voice, and when this stage does it:
- gain staging: a take recorded very quietly is brought up before anything else (so the compressor and the noise
  reduction work on speech, not on hiss); a hot take is brought down. Loudness itself is set later by loudnorm
- declip: only when clipped runs were found (adeclip rebuilds the flattened peaks)
- rumble: a high-pass placed under the voice, higher when there is rumble to remove
- noise: reduction only when the speech stands less than ~38 dB above the room, stronger the closer it gets, with the
  measured floor as the noise reference. Never on a take with music under the voice (it would eat the music:
  `reels separate` is the tool for that)
- mud and presence: a cut around 300 Hz when the low mids crowd the voice, a lift around 3.5 kHz when the speech is dull
  (never above the recording's own bandwidth: a phone codec has nothing up there to lift)
- de-ess: only when the sibilance band is hotter than a clear voice's (a de-esser on a dull voice dulls it further),
  harder the hotter it is
- compression: ratio from how unevenly the voice moves (p90-p10 of the speech level), threshold from the speech level
  itself, so a dynamic speaker is evened out and an already-compressed voice is left alone
- take balance: takes recorded at different levels (a second day, a different mic distance) are brought to the level
  of the take the reel uses most, before the chain, so one chain fits all of them (only when the preset does not
  already level takes from the prosody)
- take tone match: before the shared chain, each other take gets a gentle EQ that brings its low mids and presence to
  the main take's (a second take further from the mic is boomier or duller); static filters only, so a segment
  boundary never restarts anything. Noise reduction stays in the shared chain, set by the noisiest take
- mix: music ducks under speech by a depth chosen from how dense the speech is, keyed on the voice as it leaves the
  chain (its level after the gain staging, not the raw recording); the release follows the speaker's pauses; the reel
  fades in before its first word and out after its last
Every decision carries its reason (analysis/enhance.md and `reels enhance`).
"""

from __future__ import annotations

import statistics

# Reference speech spectrum (share of energy per band, dB) of a clear, close voice; deviations from it drive the EQ.
REF_BANDS = {"mud": -6.0, "presence": -11.5, "sibilance": -19.0}
SNR_DENOISE = 38.0           # speech this far above the floor needs no noise reduction
QUIET_SPEECH_DB = -32.0      # median speech level under this: bring it up before the chain
HOT_SPEECH_DB = -12.0        # ... over this: bring it down
FADE_IN_MAX, FADE_OUT_MAX = 0.25, 0.8
BALANCE_MIN_DB = 1.5         # takes closer than this in speech level are left as they are
BALANCE_MAX_DB = 9.0         # ... and none is moved further than this
MATCH_MIN_DB = 1.5           # tonal differences between takes under this are left alone
MATCH_MAX_DB = 4.0           # ... and none is corrected by more than this
DUCK_BELOW_DB = 18.0         # the music starts ducking this far under the voice's median level


def take_chain(a: dict, cfg: dict) -> tuple[dict, list[str]]:
    """Parameters of the voice chain for one take's measurement and the switches (enhance config `audio` block)."""
    from reels.enhance.config import norm

    def sw(key: str) -> str:
        if norm(cfg.get("mode", "auto")) == "off":
            return "off"
        v = norm(cfg.get(key, "auto"))
        return v if v in ("auto", "on", "off") else "auto"

    if not a or a.get("empty"):
        return {}, ["no sound measured"]
    p: dict = {}
    notes: list[str] = []
    sp = float(a.get("speech_db", -24))
    if sp < QUIET_SPEECH_DB:
        p["pre_gain_db"] = round(min(18.0, -24 - sp), 1)
        notes.append(f"quiet recording (speech {sp:.0f} dBFS): {p['pre_gain_db']:+.1f} dB before the chain")
    elif sp > HOT_SPEECH_DB:
        p["pre_gain_db"] = round(max(-12.0, -18 - sp), 1)
        notes.append(f"hot recording (speech {sp:.0f} dBFS): {p['pre_gain_db']:+.1f} dB before the chain")
    if sw("declip") == "on" or (sw("declip") == "auto" and a.get("clipped_per_min", 0) >= 2):
        p["declip"] = True
        notes.append(f"{a.get('clipped_runs', 0)} clipped runs ({a.get('clipped_per_min', 0):.1f}/min): declip")
    bands = a.get("bands_db") or {}
    rumble = bands.get("rumble", -60)
    p["highpass_hz"] = 100 if rumble > -30 else 90 if rumble > -40 else 80
    if p["highpass_hz"] > 80:
        notes.append(f"rumble at {rumble:.0f} dB of the speech energy: high-pass {p['highpass_hz']} Hz")
    floor = a.get("floor_db")
    snr = sp - float(floor) if floor is not None else 99.0
    dn = sw("denoise")
    if dn != "off":
        if a.get("music_bed"):
            notes.append("music under the voice: no noise reduction (it would eat the music; `reels separate` splits them)")
        elif dn == "on" or snr < SNR_DENOISE:
            nr = 18 if snr < 20 else 12 if snr < 28 else 6
            if dn == "on":
                nr = max(nr, 6)
            p["denoise"] = {"nr": nr, "nf": round(min(max(float(floor or -60), -80.0), -20.0), 1)}
            notes.append(f"speech {snr:.0f} dB above the room: noise reduction {nr} dB")
    eq = sw("eq")
    if eq != "off" and bands:
        mud = bands.get("mud", REF_BANDS["mud"]) - REF_BANDS["mud"]
        if mud > 2.0 or (eq == "on" and mud > 0.5):
            p["mud_db"] = round(-min(5.0, mud * 0.7), 1)
            notes.append(f"low mids {mud:+.1f} dB over a clear voice: {p['mud_db']:+.1f} dB at 300 Hz")
        pres = REF_BANDS["presence"] - bands.get("presence", REF_BANDS["presence"])
        if (pres > 2.0 or (eq == "on" and pres > 0.5)) and a.get("bandwidth_hz", 20000) >= 4500:
            p["presence_db"] = round(min(4.0, pres * 0.6), 1)
            notes.append(f"dull speech (presence {pres:.1f} dB under a clear voice): {p['presence_db']:+.1f} dB at 3.5 kHz")
    de = sw("deess")
    if de != "off":
        sib = bands.get("sibilance", REF_BANDS["sibilance"]) - REF_BANDS["sibilance"]
        if de == "on" or sib > 0:
            p["deess"] = round(min(0.6, max(0.25, 0.3 + sib * 0.05)), 2)
            notes.append(f"sibilance {sib:+.1f} dB over a clear voice: de-ess {p['deess']}")
    cp = sw("compress")
    spread = float(a.get("speech_p90_db", sp + 6)) - float(a.get("speech_p10_db", sp - 6))
    if cp != "off" and (cp == "on" or spread > 8):
        ratio = round(min(4.0, max(1.6, 1.8 + (spread - 10) * 0.15)), 2)
        p["compress"] = {"threshold_db": round(sp + p.get("pre_gain_db", 0) + 3, 1), "ratio": ratio}
        notes.append(f"voice moves {spread:.0f} dB: compression {ratio}:1 from {p['compress']['threshold_db']} dB")
    elif cp != "off":
        notes.append(f"voice already even ({spread:.0f} dB): no compression")
    return p, notes


def voice_filter(p: dict) -> str:
    """The voice chain for one take's parameters (comma-separated FFmpeg filters, never empty: the high-pass stays)."""
    out = []
    if p.get("pre_gain_db"):
        out.append(f"volume={p['pre_gain_db']:+.1f}dB")
    if p.get("declip"):
        out.append("adeclip")
    out.append(f"highpass=f={int(p.get('highpass_hz', 80))}")
    if p.get("denoise"):
        out.append(f"afftdn=nr={p['denoise']['nr']}:nf={p['denoise']['nf']}:tn=1")
    if p.get("mud_db"):
        out.append(f"equalizer=f=300:t=q:w=1.0:g={p['mud_db']}")
    if p.get("presence_db"):
        out.append(f"equalizer=f=3500:t=q:w=0.9:g={p['presence_db']}")
    if p.get("compress"):
        c = p["compress"]
        out.append(f"acompressor=threshold={c['threshold_db']}dB:ratio={c['ratio']}:attack=8:release=140:makeup=1")
    if p.get("deess"):
        out.append(f"deesser=i={p['deess']}")
    return ",".join(out)


def _main_take(segments) -> str | None:
    dur: dict[str, float] = {}
    for s in segments:
        dur[s.source] = dur.get(s.source, 0.0) + s.duration
    return max(dur, key=dur.get) if dur else None


def _audio(doc: dict, name: str) -> dict:
    t = (doc.get("takes") or {}).get(name) or {}
    return {} if t.get("error") else (t.get("audio") or {})


def take_balance(doc: dict, segments) -> tuple[list[float], list[str]]:
    """A gain (dB) per segment that brings every take's measured speech level to the main take's (the one the reel
    plays longest). All zeros when the reel uses one take, or the takes already match within BALANCE_MIN_DB."""
    gains = [0.0] * len(segments)
    main = _main_take(segments)
    ref = _audio(doc, main).get("speech_db") if main else None
    if ref is None or len({s.source for s in segments}) < 2:
        return gains, []
    notes, done = [], set()
    for k, s in enumerate(segments):
        lv = _audio(doc, s.source).get("speech_db")
        if s.source == main or lv is None:
            continue
        diff = float(ref) - float(lv)
        if abs(diff) < BALANCE_MIN_DB:
            continue
        g = max(-BALANCE_MAX_DB, min(BALANCE_MAX_DB, round(diff * 2) / 2))
        gains[k] = g
        if s.source not in done:
            done.add(s.source)
            notes.append(f"{s.source} speaks at {lv:.1f} dBFS against {main}'s {ref:.1f}: {g:+.1f} dB")
    return gains, notes


def take_match(doc: dict, segments) -> tuple[list[str], list[str]]:
    """A static EQ per segment (FFmpeg filters starting with a comma, "" for none) that brings each other take's low
    mids and presence to the main take's measured balance, before the shared chain."""
    out = [""] * len(segments)
    main = _main_take(segments)
    ref = _audio(doc, main).get("bands_db") if main else None
    if not ref or len({s.source for s in segments}) < 2:
        return out, []
    notes, cache = [], {}
    for k, s in enumerate(segments):
        if s.source == main:
            continue
        if s.source not in cache:
            bands = _audio(doc, s.source).get("bands_db") or {}
            parts, said = [], []
            for band, f, w in (("mud", 300, 1.0), ("presence", 3500, 0.9)):
                if band in bands and band in ref:
                    d = float(ref[band]) - float(bands[band])
                    if abs(d) >= MATCH_MIN_DB:
                        g = round(max(-MATCH_MAX_DB, min(MATCH_MAX_DB, d * 0.7)), 1)
                        parts.append(f",equalizer=f={f}:t=q:w={w}:g={g}")
                        said.append(f"{band} {g:+.1f} dB")
            cache[s.source] = "".join(parts)
            if said:
                notes.append(f"{s.source} matched to {main}: {', '.join(said)}")
        out[k] = cache[s.source]
    return out, notes


def reel_params(doc: dict, segments, cfg: dict) -> tuple[str | None, dict, list[str]]:
    """(main take, voice chain parameters, notes) for the reel (reel_chain without the filter string)."""
    main = _main_take(segments)
    if main is None:
        return None, {}, []
    dur = {s.source for s in segments}
    a = dict(_audio(doc, main))
    others = [_audio(doc, t) for t in dur if t != main]
    if others:
        # The noisiest and dullest take sets the cleaning (a chain for the clean one would leave the other dirty).
        for o in others:
            if o.get("floor_db") is not None and a.get("floor_db") is not None and o["floor_db"] > a["floor_db"]:
                a["floor_db"] = o["floor_db"]
            if o.get("clipped_per_min", 0) > a.get("clipped_per_min", 0):
                a["clipped_per_min"], a["clipped_runs"] = o["clipped_per_min"], o.get("clipped_runs", 0)
            a["music_bed"] = a.get("music_bed") or o.get("music_bed")
    p, notes = take_chain(a, cfg)
    return main, p, [f"voice chain from {main}" + (f" (+{len(others)} other take(s))" if others else ""), *notes]


def reel_chain(doc: dict, segments, cfg: dict) -> tuple[str, list[str]]:
    """One voice chain for the reel, from the take it plays longest (the others are balanced to it first by
    take_balance; the noisiest take sets the cleaning). One chain keeps the voice one voice."""
    main, p, notes = reel_params(doc, segments, cfg)
    if main is None:
        return "", []
    return voice_filter(p), notes


def duck_params(doc: dict, segments, words_by_id: dict | None = None, cfg: dict | None = None,
                balanced: bool = True) -> tuple[dict, str]:
    """Music ducking from the speech: keyed on the voice as it leaves the chain (the main take's level plus the chain's
    gain staging; the other takes are balanced to it), depth from how much of the reel is speech, release from the
    speaker's pauses."""
    main, p, _ = reel_params(doc, segments, cfg or {})
    if balanced and main is not None and _audio(doc, main).get("speech_db") is not None:
        sp = float(_audio(doc, main)["speech_db"])
    else:
        levels = [float(_audio(doc, s.source).get("speech_db", -24)) for s in segments]
        sp = statistics.median(levels) if levels else -24.0
    sp += float(p.get("pre_gain_db", 0.0))
    pauses = []
    if words_by_id:
        for s in segments:
            ws = [words_by_id[w] for w in s.word_ids if w in words_by_id]
            pauses += [b.start - a.end for a, b in zip(ws, ws[1:]) if 0.05 < b.start - a.end < 2.0]
    gap = statistics.median(pauses) if pauses else 0.3
    total = sum(s.duration for s in segments) or 1.0
    talk = sum(min(s.duration, (words_by_id[s.word_ids[-1]].end - words_by_id[s.word_ids[0]].start))
               for s in segments if words_by_id and s.word_ids and s.word_ids[0] in words_by_id
               and s.word_ids[-1] in words_by_id) / total if words_by_id else 0.85
    depth = 10.0 if talk > 0.8 else 8.0
    ratio = round(min(8.0, max(3.0, depth / 2.5)), 1)
    release = int(min(600, max(200, gap * 1000 * 1.2)))
    threshold = round(10 ** ((sp - DUCK_BELOW_DB) / 20), 4)
    return ({"threshold": max(0.005, min(0.1, threshold)), "ratio": ratio, "attack": 15, "release": release},
            f"music ducks about {depth:.0f} dB under speech ({talk:.0%} of the reel talks), keyed {DUCK_BELOW_DB:.0f} dB "
            f"under the cleaned voice ({sp:.1f} dBFS), releases in {release} ms (median pause {gap * 1000:.0f} ms)")


def master_fades(first_word: float | None, last_word_end: float | None, duration: float, loop: bool) -> tuple[str, str]:
    """A fade-in that finishes before the first word and a fade-out that starts after the last word; never into a word.
    A looping reel (preset ending: loop) keeps the fades tiny so the loop point does not dip."""
    if duration <= 0:
        return "", "no fades"
    fin = min(FADE_IN_MAX, max(0.01, (first_word or 0.0) * 0.8))
    tail = max(0.0, duration - (last_word_end if last_word_end is not None else duration))
    fout = min(FADE_OUT_MAX, max(0.02, tail * 0.9))
    if loop:
        fin, fout = min(fin, 0.03), min(fout, 0.06)
    st = max(duration - fout, 0.0)
    return (f",afade=t=in:d={fin:.3f},afade=t=out:st={st:.4f}:d={fout:.3f}",
            f"fade in {fin * 1000:.0f} ms (first word at {first_word or 0:.2f} s), fade out {fout * 1000:.0f} ms"
            + (" (kept short: the reel loops)" if loop else ""))
