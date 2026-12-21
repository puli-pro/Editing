"""The three caption formats for Telugu speech, made side by side from one timeline.

    te-script   Telugu      every word in Telugu script                     నేను మీటింగ్‌కి వెళ్తున్నా
    te-mixed    Mix         Telugu script, English words in English         నేను meeting కి వెళ్తున్నా
    tenglish    Tenglish    all in Latin letters, English words as English  nenu meeting ki velthunna

One reel burns one of them in (plan `captions.mode`, else the brief's `caption_mode`, else the language's default);
every render also writes all three as subtitle files next to the video (<render>.telugu.srt, .mix.srt,
.tenglish.srt), so the creator can upload whichever the audience reads, or switch the burned-in one, without a new
plan. The three come from the same cards (render/captions_ass.cards on the transcript), so they change on the same
frames and say the same words; only the writing differs. English speech has one format (english).

The conversions are deterministic: render/loanwords.py restores English loanwords (మీటింగ్ -> meeting) and
render/translit.py writes Telugu in Latin letters. A word the creator fixed in `word_overrides` keeps the fix in every
format (a Telugu fix is transliterated for Tenglish; a Latin fix stays Latin).
"""
from __future__ import annotations

import re

from reels.render.translit import is_telugu, to_tenglish

TELUGU_FORMATS = ("te-script", "te-mixed", "tenglish")
NAMES = {"te-script": "Telugu", "te-mixed": "Mix", "tenglish": "Tenglish", "english": "English"}
FILE_TAG = {"te-script": "telugu", "te-mixed": "mix", "tenglish": "tenglish", "english": "english"}
# Names a creator may write in brief.yaml or the plan, for the same three modes.
ALIASES = {"telugu": "te-script", "te": "te-script", "script": "te-script", "te_script": "te-script",
           "mix": "te-mixed", "mixed": "te-mixed", "te-en": "te-mixed", "te_mixed": "te-mixed",
           "telugu-english": "te-mixed", "telugu+english": "te-mixed", "telugu + english": "te-mixed",
           "telugu+en": "te-mixed",
           "roman": "tenglish", "latin": "tenglish", "romanized": "tenglish", "romanised": "tenglish",
           "en": "english"}


def canonical(mode: str | None) -> str:
    m = str(mode or "").strip().lower()
    return ALIASES.get(m, m)


def formats_for(speech_language: str | None, words: list | None = None) -> tuple[str, ...]:
    """Which formats this speech has: all three for Telugu (or Telugu-English), english otherwise. With no language
    in the brief, the transcript decides (any Telugu script)."""
    lang = str(speech_language or "").lower()
    if lang.startswith("te") or lang == "tenglish":
        return TELUGU_FORMATS
    if not lang and words and any(is_telugu(getattr(w, "text", "")) for w in words):
        return TELUGU_FORMATS
    return ("english",)


def convert(raw: str, mode: str, glossary: tuple[str, ...] = ()) -> str:
    """One word in one format (the same rule the burned-in captions use: captions_ass.caption_text)."""
    from reels.render.captions_ass import caption_text

    return caption_text(raw, canonical(mode), glossary)


def _title_words(text: str) -> str:
    """Every word starts uppercase, preserving existing inner caps (e.g. YouTube, WhatsApp)."""
    return " ".join(p[:1].upper() + p[1:] if p else p for p in text.split(" "))


def tracks(segments, words, overrides, modes: tuple[str, ...], glossary: tuple[str, ...] = (),
           per_card: int = 3) -> dict[str, list[tuple[float, float, str]]]:
    """{mode: [(start, end, text)]} on the output timeline. The cards are cut once, from the transcript as spoken,
    so every format shows its card on the same frames. `overrides` is the plan (word_overrides with per-format
    spellings, schema.overrides_for) or a plain {word id: text}."""
    from reels.plan.schema import overrides_for
    from reels.render.captions_ass import HOLD_AFTER_S, cards, timeline_words

    per_mode = ({m: overrides_for(overrides, m) for m in modes} if isinstance(overrides, dict)
                and "word_overrides" in overrides else {m: dict(overrides or {}) for m in modes})
    by_id = {w.id: w for w in words}
    timed = timeline_words(segments, words, per_mode[modes[0]])
    groups = cards(timed, per_card)
    out: dict[str, list[tuple[float, float, str]]] = {m: [] for m in modes}
    for gi, card in enumerate(groups):
        start = card[0].start
        end = card[-1].end + HOLD_AFTER_S
        if gi + 1 < len(groups):
            end = min(end, groups[gi + 1][0].start)
        for m in modes:
            shown = [per_mode[m].get(w.id, by_id[w.id].text if w.id in by_id else w.text) for w in card]
            text = " ".join(convert(t, m, glossary) for t in shown if t != "").strip()
            if m == "tenglish":
                text = _title_words(text)
            if text:
                out[m].append((round(start, 3), round(max(end, start + 0.2), 3), text))
    return out


def _srt_time(t: float) -> str:
    ms = int(round(max(t, 0.0) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def srt(cards: list[tuple[float, float, str]]) -> str:
    return "".join(f"{i}\n{_srt_time(a)} --> {_srt_time(b)}\n{text}\n\n" for i, (a, b, text) in enumerate(cards, 1))


def write_sidecars(out_path, tracks_by_mode: dict[str, list]) -> list:
    """<render>.<format>.srt for each track given (a render passes only its one format); returns the paths written."""
    written = []
    for mode, cards in tracks_by_mode.items():
        p = out_path.with_name(f"{out_path.stem}.{FILE_TAG.get(mode, mode)}.srt")
        p.write_text(srt(cards), encoding="utf-8")
        written.append(p)
    return written


def table(tracks_by_mode: dict[str, list], limit: int | None = None) -> str:
    """The formats side by side, card by card (`reels captions <slug> --formats`)."""
    modes = list(tracks_by_mode)
    rows = list(zip(*(tracks_by_mode[m] for m in modes)))
    head = "| time | " + " | ".join(NAMES.get(m, m) for m in modes) + " |"
    lines = [head, "|---|" + "---|" * len(modes)]
    for row in rows[:limit] if limit else rows:
        t0 = row[0][0]
        lines.append(f"| {t0:.2f} | " + " | ".join(c[2].replace("|", "/") for c in row) + " |")
    return "\n".join(lines) + "\n"


def consistency(tracks_by_mode: dict[str, list]) -> list[str]:
    """Problems that would make the formats disagree: a different number of cards, a card on other frames, Telugu
    script left in Tenglish, Latin-only words where Telugu script was expected."""
    out = []
    counts = {m: len(c) for m, c in tracks_by_mode.items()}
    if len(set(counts.values())) > 1:
        out.append(f"card counts differ: {counts}")
    for m, cards in tracks_by_mode.items():
        if m == "tenglish":
            left = [c[2] for c in cards if is_telugu(c[2])]
            if left:
                out.append(f"tenglish: {len(left)} card(s) still hold Telugu script, e.g. {left[0]!r}")
        if m == "te-script":
            latin = [c[2] for c in cards if re.search(r"[A-Za-z]", c[2])]
            if latin:
                out.append(f"telugu: {len(latin)} card(s) hold Latin letters, e.g. {latin[0]!r}: give those word_overrides "
                           "a Telugu spelling (\"te-script\": \"...\") so the Telugu format stays all Telugu")
    times = [[(a, b) for a, b, _ in c] for c in tracks_by_mode.values()]
    if times and any(t != times[0] for t in times[1:]):
        out.append("cards start or end on different frames in different formats")
    return out


def tenglish_word(text: str) -> str:
    """A Telugu word as Tenglish, Latin text untouched (shared helper for other renderers)."""
    return to_tenglish(text)
