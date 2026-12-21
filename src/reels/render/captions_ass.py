"""words + plan -> .ass captions on the output timeline.

Clean Punch captions: 1-3 words per card, white with a black outline, the word being spoken in
the accent colour. A card breaks at a pause, at the end of a sentence and at every cut.
Telugu cards use Noto Sans Telugu; libass shapes them with HarfBuzz (`shaping=complex`).
"""

from __future__ import annotations

import re

from dataclasses import dataclass
from functools import lru_cache

from reels.asr.base import Word
from reels.plan.schema import Resolved
from reels.render.loanwords import to_english
from reels.render.translit import is_telugu, to_tenglish

# Family names exactly as stored in the font files (see fonts/README.md).
LATIN_FONT = "Montserrat Thin ExtraBold"
TELUGU_FONT = "Noto Sans Telugu"
PUNCH_SCALE = 1.45                      # a reveal's caption size, unless the face leaves less room (run.punch_room)
SERIF_FONT = "Instrument Serif"          # italic serif for one Latin key word (emphasis_style auto|serif)
TAG_RED = "#E5322D"                       # warning labels: alert red, the colour viewers already read as "careful"
BREAK_PAUSE_S = 0.35
HOLD_AFTER_S = 0.15
SENTENCE_END = (".", "?", "!", "।", "…")


@dataclass
class TimedWord:
    text: str
    start: float
    end: float
    last_in_segment: bool
    id: str = ""
    raw: str = ""            # the transcript text before caption_text (loanword detection needs both)


def _ass_colour(hex_rgb: str) -> str:
    """Style colour: &HAABBGGRR (alpha 00 = opaque)."""
    h = hex_rgb.lstrip("#")
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H00{b}{g}{r}".upper()


def _ass_tag_colour(hex_rgb: str) -> str:
    """Inline override colour: &HBBGGRR& (no alpha)."""
    h = hex_rgb.lstrip("#")
    return f"&H{h[4:6]}{h[2:4]}{h[0:2]}&".upper()


def _ass_time(t: float) -> str:
    t = max(t, 0.0)
    cs = int(round(t * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")")


EDGE_PUNCT = ".,;:\"'“”‘’()[]…-–—"


def display_text(text: str, case: str = "upper", punctuation: str = "question-exclaim") -> str:
    """How one word appears on screen. Breaking rules still read the raw text."""
    shown = text.strip()
    if punctuation == "question-exclaim":
        end = "".join(ch for ch in shown[-2:] if ch in "?!")
        shown = shown.strip(EDGE_PUNCT + "?!") + end
    if case == "upper":
        shown = shown.upper()
    elif case == "lower":
        shown = shown.lower()
    elif case == "title":
        shown = " ".join(p[:1].upper() + p[1:] if p else p for p in shown.split(" "))
    return shown or text


def timeline_words(segments: list[Resolved], words: list[Word], overrides: dict[str, str],
                   skip_words: set[str] | None = None) -> list[TimedWord]:
    """Map every kept word onto the output timeline. Words in `skip_words` (Speech Design lockups) are omitted and
    end the card before them so neighbouring phrases never merge across a lockup."""
    by_id = {w.id: w for w in words}
    skip = skip_words or set()
    out: list[TimedWord] = []
    offset = 0.0
    for seg in segments:
        # An empty override hides the word from captions (its audio still plays); the segment's
        # last visible word still ends a card.
        kept_indices = [i for i, wid in enumerate(seg.word_ids) if overrides.get(wid) != "" and wid not in skip]
        for pos, idx in enumerate(kept_indices):
            wid = seg.word_ids[idx]
            w = by_id[wid]
            nxt_idx = kept_indices[pos + 1] if pos + 1 < len(kept_indices) else None
            skipped_gap = nxt_idx is not None and any(seg.word_ids[k] in skip for k in range(idx + 1, nxt_idx))
            start = offset + max(w.start - seg.start, 0.0)
            end = offset + min(w.end - seg.start, seg.duration)
            out.append(TimedWord(overrides.get(wid, w.text), start, max(end, start + 0.05),
                                 pos == len(kept_indices) - 1 or skipped_gap, wid, w.text))
        offset += seg.duration
    return out


# A card should read as a phrase. Found on real footage: "UP HERE ON", "TO CARVE THE".
# English only; Telugu postpositions attach to the word, so no list is needed there.
WEAK_ENDINGS = {
    "a", "an", "the", "and", "or", "but", "of", "to", "in", "on", "at", "for", "with", "from", "by",
    "is", "are", "was", "my", "your", "our", "their", "his", "her", "its", "i", "we", "you", "it's",
    "i'm", "i'll", "we're", "that", "this", "so", "as", "if", "how", "what", "who",
}


def _weak(word: TimedWord) -> bool:
    return word.text.lower().strip(".,!?\"'") in WEAK_ENDINGS and not word.text.endswith(SENTENCE_END)


def _words_until_break(timed: list[TimedWord], j: int) -> int:
    """How many words from index j up to and including the next hard break."""
    n = 0
    for k in range(j, len(timed)):
        n += 1
        w, nxt = timed[k], timed[k + 1] if k + 1 < len(timed) else None
        if (w.last_in_segment or nxt is None or w.text.endswith(SENTENCE_END)
                or nxt.start - w.end >= BREAK_PAUSE_S):
            return n
    return n


def cards(timed: list[TimedWord], per_card: int) -> list[list[TimedWord]]:
    groups: list[list[TimedWord]] = []
    current: list[TimedWord] = []
    for i, w in enumerate(timed):
        current.append(w)
        nxt = timed[i + 1] if i + 1 < len(timed) else None
        pause = nxt is not None and nxt.start - w.end >= BREAK_PAUSE_S
        hard_break = w.last_in_segment or pause or nxt is None or w.text.endswith(SENTENCE_END)
        if hard_break:
            groups.append(current)
            current = []
        elif len(current) >= per_card:
            if len(current) > 1 and (_weak(current[-1]) or _words_until_break(timed, i + 1) == 1):
                # Weak ending, or a lone orphan would follow ("HI AND HAPPY" / "THANKSGIVING"):
                # carry the last word so the next card reads "HAPPY THANKSGIVING".
                carry = current.pop()          # move "the" / "on" to start the next card
                groups.append(current)
                current = [carry]
            else:
                groups.append(current)
                current = []
    return groups


POP = r"{\fscx92\fscy92\t(0,90,\fscx100\fscy100)}"   # whole card pops in from 92%; no word jitter
# How a card arrives, chosen per video (plan style, `reels style`): the delivery decides, not one house habit.
#   pop    a small scale-in, for explanations          punch  a bigger, faster scale-in, for fast lists and hype
#   fade   a short fade, for conversation and stories  focus  a fade out of a soft blur, for calm and premium pieces
#   none   cut in
CARD_IN = {
    "pop": POP,
    "punch": r"{\fscx80\fscy80\t(0,70,\fscx104\fscy104)\t(70,130,\fscx100\fscy100)}",
    "fade": r"{\fad(140,0)}",
    "focus": r"{\fad(160,0)\blur6\t(0,200,\blur0)}",
    "none": "",
}
CAPTION_LEAD_S = 0.05     # a card lands 1.5 frames before its first word: editors lead text so it reads as in sync


def caption_text(raw: str, mode: str, glossary: tuple[str, ...] = ()) -> str:
    """te-script and english show what was said; tenglish writes Telugu in Latin letters;
    te-mixed keeps Telugu script but writes recognised English loanwords in English."""
    if mode == "tenglish":
        # How people type Tenglish: English words spelled as English ("mobile", not "mobail"),
        # Telugu in Latin letters ("ledante"), a Telugu ending on an English word too ("meeting ki").
        text = to_tenglish(to_english(raw, glossary) or raw)
    elif mode == "te-mixed":
        text = to_english(raw, glossary) or raw
    else:
        text = raw
    try:                                             # a symbol no bundled font draws (₹) becomes readable text
        from reels.qa.glyphs import bundled_coverage, safe_text

        return safe_text(text, bundled_coverage())
    except Exception:                                # no repo (a bare unit test): the text as it is
        return text


NUMBER_WORDS = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "first", "second",
                "third", "hundred", "thousand", "lakh", "crore", "million", "percent"}


def key_word(card: list[TimedWord], glossary: tuple[str, ...]) -> TimedWord | None:
    """The one word a viewer must catch in this card, or None.

    Order: numbers, glossary names, English terms inside Telugu speech (a loanword the caption shows in English),
    then for English the longest content word of 7+ letters. The creative reference tints one key word; tinting
    every spoken word (karaoke) makes nothing stand out.
    """
    gloss = {g.lower() for g in glossary}

    def plain(w: TimedWord) -> str:
        return w.text.strip(EDGE_PUNCT + "?!").lower()

    for test in (lambda w: any(ch.isdigit() for ch in w.text) or plain(w) in NUMBER_WORDS,
                 lambda w: plain(w) in gloss,
                 lambda w: is_telugu(w.raw) and not is_telugu(w.text)):
        hits = [w for w in card if test(w)]
        if hits:
            return max(hits, key=lambda w: len(w.text))
    long = [w for w in card if not is_telugu(w.text) and len(plain(w)) >= 7 and plain(w) not in WEAK_ENDINGS]
    return max(long, key=lambda w: len(w.text)) if long else None


def key_words(card: list[TimedWord], glossary: tuple[str, ...], emphasis: set[str] | None = None) -> list[TimedWord]:
    """The words of this card to pick out: the plan's emphasis words in it (all of them), else key_word(); a glossary
    name of several words ("Gang Leader") is picked out whole, so a phrase reads as one highlight."""
    if emphasis:
        keys = [w for w in card if w.id in emphasis]
    else:
        k = key_word(card, glossary)
        keys = [k] if k else []
    if not keys:
        return []
    plain = [w.text.strip(EDGE_PUNCT + "?!").lower() for w in card]
    for g in glossary:
        parts = str(g).lower().split()
        if len(parts) < 2:
            continue
        for i in range(len(card) - len(parts) + 1):
            if plain[i:i + len(parts)] == parts and any(card[j] in keys for j in range(i, i + len(parts))):
                keys = keys + [card[j] for j in range(i, i + len(parts)) if card[j] not in keys]
    return [w for w in card if w in keys]


# How spoken words arrive inside a card (captions.motion; `reels style` picks it from the delivery):
#   static   the card arrives whole (CARD_IN), as before
#   build    each word appears as it is spoken, out of a soft blur: stories, conversation
#   karaoke  the card shows dimmed and each word lights up as it is spoken: tutorials, explainers
#   stack    a card with a key word sets that word on its own line, large, in the punch face, the rest small
#   dynamic  per card, from its content: stack for a strong key word (not twice in a row), karaoke for a phrase,
#            a pop for a single word, so the presentation changes with what is said
# The motions themselves (and any new per-word reveal) are declared in library/creative/caption_motions.yaml.
MOTIONS_FILE = "library/creative/caption_motions.yaml"


@lru_cache(maxsize=1)
def motion_library() -> dict:
    """{id: spec} from library/creative/caption_motions.yaml, plus its `choose` rules under the key None."""
    from reels.paths import find_repo_root
    from reels.project import load_yaml

    data = load_yaml(find_repo_root() / MOTIONS_FILE) or {}
    out: dict = {str(m["id"]): dict(m) for m in data.get("motions") or [] if m.get("id")}
    out[None] = list(data.get("choose") or [])
    return out


TREATMENTS_FILE = "library/creative/text_treatments.yaml"


def text_treatments() -> dict:
    """{id: spec} from library/creative/text_treatments.yaml (stroke, shadow and background treatments)."""
    from reels.paths import find_repo_root
    from reels.project import load_yaml

    data = load_yaml(find_repo_root() / TREATMENTS_FILE) or {}
    return {str(t["id"]): dict(t) for t in data.get("treatments") or [] if t.get("id")}


def caption_exits() -> dict:
    """{id: spec} of the card exits in library/creative/caption_motions.yaml, plus `exit_gap_s` under the key None."""
    from reels.paths import find_repo_root
    from reels.project import load_yaml

    data = load_yaml(find_repo_root() / MOTIONS_FILE) or {}
    out: dict = {str(e["id"]): dict(e) for e in data.get("exits") or [] if e.get("id")}
    out[None] = float(data.get("exit_gap_s", 0.15))
    return out


def _secs(stamp: str) -> float:
    h, m, s = stamp.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def with_exits(events: list[str], spec: dict, gap_s: float = 0.15) -> list[str]:
    """Caption cards that are followed by a pause leave with `spec` (a fade over its last `ms`, plus its `tags` as a
    transform); a card that hands straight to the next one, and every label (Tag style), keeps its hard cut."""
    ms = int(spec.get("ms") or 0)
    rows = []
    for k, e in enumerate(events):
        parts = e.split(",", 9)
        if not e.startswith("Dialogue:") or len(parts) < 10 or parts[3] not in ("Latin", "Telugu"):
            continue
        rows.append((k, _secs(parts[1]), _secs(parts[2])))
    starts = sorted(t0 for _, t0, _ in rows)
    out = list(events)
    for k, t0, t1 in rows:
        nxt = next((s for s in starts if s >= t1 - 0.01 and s > t0), None)
        if nxt is not None and nxt - t1 < gap_s:
            continue
        dur = int(round((t1 - t0) * 1000))
        if dur < 3 * ms:
            continue                                     # a flash of a card: an exit would eat what little it shows
        parts = out[k].split(",", 9)
        text = parts[9]
        m = re.search(r"\\fad\((\d+),0\)", text)
        text = (text[:m.start()] + f"\\fad({m.group(1)},{ms})" + text[m.end():]) if m else f"{{\\fad(0,{ms})}}" + text
        if spec.get("tags"):
            text = f"{{\\t({dur - ms},{dur},{spec['tags']})}}" + text
        out[k] = ",".join(parts[:9] + [text])
    return out


def caption_motions() -> tuple[str, ...]:
    return tuple(k for k in motion_library() if k is not None)


def word_in(spec: dict, off: int) -> str:
    """A per-word motion's override block for a word that starts `off` ms into the card. A motion with `ease` (an id
    from library/creative/easings.yaml) gets libass's acceleration on its \\t, so a word can land and settle instead of
    arriving at constant speed; without `ease` the block is exactly as written."""
    word = str(spec.get("word", ""))
    if spec.get("ease"):
        from reels.render.keyframes import ass_accel

        word = word.replace("\\t($off,$end,", f"\\t($off,$end,{ass_accel(spec['ease']):g},")
    return word.replace("$off", str(off)).replace("$end", str(off + int(spec.get("ms", 100))))


CAPTION_MOTIONS = ("static", "build", "karaoke", "stack", "dynamic")    # the built-in ones; the library adds more
DIM_ALPHA = "&H8C&"          # not yet spoken (karaoke): about 45% opaque, still readable ahead of the voice
STACK_GAP_S = 2.5            # a stacked key word needs air: never two within this
STACK_SMALL = 0.72           # the words around a stacked key word
STACK_KEY = 1.55             # the stacked key word (a long word is set smaller so it never wraps)


FRAME_S = 1 / 30             # captions leave on the frame before a graphic enters
HANDOFF_MIN_S = 0.25         # less than this of a card left beside a graphic is a flicker, not a caption
RESUME_FADE = r"{\fad(100,0)}"   # coming back after a graphic: a soft fade, never a pop flash


def caption_zone(platform: dict) -> dict:
    """Where running captions sit: the platform's caption band (x from the safe zone), else the safe zone's floor."""
    zone = platform.get("safe_zone") or {"x": [65, 1015], "y": [270, 1250]}
    band = platform.get("caption_band") or {}
    return {"x": list(zone["x"]), "y": [zone["y"][0], int((band.get("y") or [0, zone["y"][1]])[1])],
            "band_top": int((band.get("y") or [zone["y"][1] - 300, 0])[0])}


def build_ass(segments: list[Resolved], words: list[Word], overrides: dict[str, str], preset: dict,
              platform: dict, width: int = 1080, height: int = 1920, mode: str = "english",
              y_offset: int = 0, glossary: tuple[str, ...] = (), backing: bool = False,
              quiet: list[tuple[float, float]] | None = None, emphasis: set[str] | None = None,
              styles: list[tuple[float, float, str]] | None = None,
              docks: list[tuple[float, float, int]] | None = None, display: str = "full",
              routes: list[tuple[float, float, int]] | None = None,
              skip_words: set[str] | None = None) -> str:
    cap = preset.get("captions") or {}
    per_card = int(cap.get("words_per_card", [1, 3])[-1] if isinstance(cap.get("words_per_card"), list)
                   else cap.get("words_per_card", 3))
    white, outline = _ass_colour(cap.get("colour", "#FFFFFF")), _ass_colour(cap.get("stroke", "#000000"))
    case, punct = cap.get("case", "upper"), cap.get("punctuation", "question-exclaim")
    if mode == "tenglish" and case == "as-spoken":
        case = "title"        # every word in Tenglish starts uppercase by default convention
    accent_tag = _ass_tag_colour(cap.get("accent", "#FFD400"))
    white_tag = _ass_tag_colour(cap.get("colour", "#FFFFFF"))
    # Fonts come from the preset ({file, family}); the family must be the name stored in the file.
    latin_font = (cap.get("font_latin") or {}).get("family") if isinstance(cap.get("font_latin"), dict) else None
    telugu_font = (cap.get("font_telugu") or {}).get("family") if isinstance(cap.get("font_telugu"), dict) else None
    latin_font, telugu_font = latin_font or LATIN_FONT, telugu_font or TELUGU_FONT
    # Calm presets use longer cards in smaller type; 1.0 keeps Clean Punch exactly as measured.
    scale = float(cap.get("size_scale", 1.0))
    latin_size, telugu_size = round(86 * scale), round(82 * scale)
    # Key-word treatment, chosen per word (docs/creative-direction.md): "auto" sets a Latin-script key word in the
    # italic serif (the creator's edit: "Aa *settings*") and a Telugu-script one in the accent colour, because no
    # italic Telugu face exists; "colour" and "serif" force one treatment.
    emphasis_style = str(cap.get("emphasis_style", "colour"))
    emph_scale = float(cap.get("emphasis_scale", 1.0))      # the picked word is set larger than its neighbours
    serif_font = ((cap.get("font_serif") or {}).get("family") if isinstance(cap.get("font_serif"), dict) else None) \
        or SERIF_FONT
    from reels.render.fonts import role_font

    def face(role: str, script: str) -> dict | None:
        """A role's face (render/fonts.py type system) when it differs from the body face of that script."""
        f = role_font(cap, role, script)
        body = latin_font if script == "latin" else telugu_font
        return f if f and f.get("family") != body else None

    def font_tag(f: dict | None, size: int | None = None) -> str:
        """Switch to a role's face; with `size`, also set the size, corrected by the face's optical `scale` (fonts.py:
        Telugu display faces with tall line metrics draw small at the same point size)."""
        if not f:
            return ""
        tag = f"\\fn{f['family']}\\b{1 if f.get('bold') else 0}" + ("\\i1" if f.get("italic") else "")
        return tag + (f"\\fs{round(size * float(f.get('scale') or 1))}" if size is not None else "")

    zone = caption_zone(platform)
    margin_l, margin_r = zone["x"][0], width - zone["x"][1]
    margin_v = height - zone["y"][1] - y_offset   # bottom on the caption band's lower edge; qa_patch may nudge

    # Backing (qa_patch caption_backing, set when QA finds low contrast): libass BorderStyle 4 draws ONE translucent box
    # (BackColour) behind the whole line; BorderStyle 3 boxes each run of text separately, so cards got stepped boxes.
    # Stroke, shadow and background treatments are data (library/creative/text_treatments.yaml): `captions.style`
    # names one; QA's low-contrast fix (`backing`) switches to that treatment's `low_contrast` partner (a box for the
    # outline look, a soft blurred halo for the shadow looks: the box's edges fought the editorial paper language).
    treatments = text_treatments()
    treat = treatments.get(str(cap.get("style", "outline"))) or treatments.get("outline") or {}
    if backing:
        treat = treatments.get(str(treat.get("low_contrast", "backing"))) or treat
    blur = f"{{\\blur{treat['blur']:g}}}" if treat.get("blur") is not None else ""
    border, edge, shadow = str(treat.get("border", 1)), f"{float(treat.get('edge', 7)):g}", f"{float(treat.get('shadow', 0)):g}"
    back = str(treat.get("back", "&H00000000"))
    if treat.get("outline") == "accent":
        outline = "&H" + str(treat.get("outline_alpha", "80")) + _ass_colour(cap.get("accent") or "#FFD400")[4:]
    elif treat.get("outline"):
        outline = str(treat["outline"])
    bold = "-1" if cap.get("bold", True) else "0"
    spacing = str(cap.get("tracking_px", 0))
    if treat.get("pad"):
        # Keep the box, not just the text, inside the safe zone (the first version's box sat
        # 13 px below it on every card).
        # 20 px: the box's 4 px padding plus 16 px of air; at +8 it sat on the zone's edge (frame review).
        margin_l, margin_r, margin_v = margin_l + 8, margin_r + 8, margin_v + 20
    else:
        # A wide stroke or a blurred glow draws ink past the letters: keep that ink inside the band too (2026-12-21:
        # `reels style` chose `glow`, whose 10 px stroke plus 8 px blur sat 1 px under the band on every card). The
        # classic 7 px outline is the measure the band was set with, so it and every thinner look stay where they were.
        grow = int(max(0.0, float(treat.get("edge", 7)) + float(treat.get("blur") or 0) + float(treat.get("shadow", 0)) - 7) + 0.999)
        margin_l, margin_r, margin_v = margin_l + grow, margin_r + grow, margin_v + grow
    head = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {width}", f"PlayResY: {height}",
        "WrapStyle: 0", "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Latin,{latin_font},{latin_size},{white},{white},{outline},{back},0,0,0,0,100,100,{spacing},0,{border},{edge},{shadow},2,"
        f"{margin_l},{margin_r},{margin_v},1",
        f"Style: Telugu,{telugu_font},{telugu_size},{white},{white},{outline},{back},{bold},0,0,0,100,100,0,0,{border},{edge},{shadow},2,"
        f"{margin_l},{margin_r},{margin_v},1",
        # A warning beat as a label: an opaque box (BorderStyle 3 draws it in OutlineColour) in alert red, the colour
        # every viewer reads as "careful" (the creator's EMERGENCY tag). Used by moments with captions: tag.
        f"Style: Tag,{latin_font},{latin_size},{white},{white},{_ass_colour(TAG_RED)},&H00000000,0,0,0,0,100,100,2,0,3,16,0,2,"
        f"{margin_l},{margin_r},{margin_v},1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    events = []
    timed = timeline_words(segments, words, overrides, skip_words)
    for t in timed:
        t.text = caption_text(t.text, mode, glossary)
    groups = cards(timed, per_card)
    anim = str(cap.get("animation", "pop"))
    if anim == "focus" and blur:
        anim = "fade"                                    # the halo's blur must stay: un-blurring would remove it
    pop = CARD_IN.get(anim, POP)
    keywords = cap.get("highlight", "active") == "keywords"

    def dock(t0: float) -> str:
        """Captions over a docked card move up to be the card's heading instead of vanishing."""
        for a, b, y in docks or []:
            if a - 0.05 <= t0 < b:
                return f"{{\\an8\\pos({width // 2},{y})}}"
        return ""

    def place(t0: float, t1: float | None = None) -> str:
        """Where this caption sits: a docked card's heading, else a face-free strip (Phase 17), else the band.
        A strip is used when it covers most of the card, not merely its first frame: a card that starts a frame
        before a cut would otherwise carry the strip into the next shot (two-tutorials test run, 45.1 s)."""
        d = dock(t0)
        if d:
            return d
        for a, b, y in routes or []:                    # a face sits in the caption band, so the words move
            if t1 is None or t1 <= t0:
                if a <= t0 < b:
                    return f"{{\\an8\\pos({width // 2},{y})}}"
            elif min(t1, b) - max(t0, a) >= 0.5 * (t1 - t0):
                return f"{{\\an8\\pos({width // 2},{y})}}"
        return ""

    def in_quiet(t0: float, t1: float) -> bool:
        return bool(quiet and any(q0 < t1 and t0 < q1 for q0, q1 in quiet)) and not dock(t0)

    def handoff(t0: float, t1: float) -> tuple[float, float, str] | None:
        """Captions step aside for a graphic on its entry frame and come back on the next spoken words.
        A card running into a graphic ends one frame before it (it used to vanish whole, leaving a gap before the
        graphic arrived); a card still being spoken when the graphic leaves resumes on the exit frame with a short
        fade (no pop flash). Returns (t0, t1, extra tags) or None when nothing worth reading is left."""
        if not in_quiet(t0, t1):
            return t0, t1, ""
        for q0, q1 in sorted(quiet or []):
            if not (q0 < t1 and t0 < q1):
                continue
            if t0 < q0 - HANDOFF_MIN_S:                 # starts before the graphic: end on its entry frame
                return t0, q0 - FRAME_S, ""
            if t1 > q1 + HANDOFF_MIN_S:                 # still talking when it leaves: resume on its exit frame
                t0 = q1
                if not any(r0 < t1 and t0 < r1 for r0, r1 in quiet if (r0, r1) != (q0, q1)):
                    return t0, t1, RESUME_FADE
            return None
        return None

    def reset(style: str) -> str:
        base_font, base_size = (telugu_font, telugu_size) if style == "Telugu" else (latin_font, latin_size)
        b = 1 if (style == "Telugu" and bold == "-1") else 0
        return f"{{\\fn{base_font}\\b{b}\\i0\\fs{base_size}\\c{white_tag}}}"

    def accented(w, text: str, style: str) -> str:
        """The key word: italic serif for Latin script under "auto"/"serif", the accent colour otherwise. A Telugu key
        word also changes face when the reel's type system has a contrasting Telugu `key` face (render/fonts.py)."""
        serif = emphasis_style == "serif" or (emphasis_style == "auto" and not is_telugu(w.text))
        base_font, base_size = (telugu_font, telugu_size) if style == "Telugu" else (latin_font, latin_size)
        if not serif:
            tface = face("key", "telugu") if is_telugu(w.text) else None
            if tface:
                return (f"{{{font_tag(tface, round(base_size * max(emph_scale, 1.08)))}\\c{accent_tag}}}{text}"
                        + reset(style))
            if emph_scale > 1.0:
                return (f"{{\\fs{round(base_size * emph_scale)}\\c{accent_tag}}}{text}"
                        f"{{\\fs{base_size}\\c{white_tag}}}")
            return f"{{\\c{accent_tag}}}{text}{{\\c{white_tag}}}"
        lface = face("key", "latin")
        if lface and not lface.get("italic"):
            return f"{{{font_tag(lface, round(base_size * emph_scale))}\\c{accent_tag}}}{text}" + reset(style)
        family = lface["family"] if lface else serif_font
        # The serif's small x-height needs ~18% more size to sit level with the sans beside it.
        return (f"{{\\fn{family}\\i1\\b0\\fs{round(base_size * 1.18 * emph_scale)}\\c{accent_tag}}}{text}"
                f"{{\\fn{base_font}\\i0\\fs{base_size}\\c{white_tag}}}")

    def base_of(style: str) -> int:
        return telugu_size if style == "Telugu" else latin_size

    def script_of(style: str) -> str:
        return "telugu" if style == "Telugu" else "latin"

    def hook_tag(gi: int, style: str) -> str:
        """The opening card speaks in the hook face, so the reel's character shows in its first second."""
        f = face("hook", script_of(style)) if gi == 0 else None
        return f"{{{font_tag(f, base_of(style))}}}" if f else ""

    motion = str(cap.get("motion", "static"))
    motions = motion_library()
    if motion not in motions:
        motion = "static"
    per_word = {k: v for k, v in motions.items() if k is not None and v.get("kind") == "per_word"}
    last_stack = [-99.0]

    def word_run(w, text: str, style: str, lat: str | None = None, hook: dict | None = None,
                 size: int | None = None) -> str:
        """One plain word; a Latin word inside a Telugu card switches to the Latin face and back. When the card's face
        carries an optical scale, the Latin word gets the unscaled size and the face's own size comes back after it."""
        if style == "Telugu" and not is_telugu(w.text):
            back = hook["family"] if hook else telugu_font
            if hook and hook.get("scale"):
                base = size or telugu_size
                return (f"{{\\fn{lat or latin_font}\\fs{base}}}{text}"
                        f"{{\\fn{back}\\fs{round(base * float(hook['scale']))}}}")
            return f"{{\\fn{lat or latin_font}}}{text}{{\\fn{back}}}"
        return text

    def strong(card, keys) -> bool:
        """A key word worth its own line: a number, a name the creator listed, or a word the plan picked."""
        gloss = {g.lower() for g in glossary}
        return any(k.id in (emphasis or set()) or any(ch.isdigit() for ch in k.text)
                   or k.text.strip(EDGE_PUNCT + "?!").lower() in gloss or k.text.lower() in NUMBER_WORDS for k in keys)

    def card_motion(gi: int, card, keys, t0: float, t1: float) -> str:
        if motion in per_word:
            return motion
        stackable = (keys and len(card) > len(keys) and card[0].start - last_stack[0] >= STACK_GAP_S
                     and not place(t0, t1) and t1 - t0 >= 0.6)
        if motion == "stack":
            return "stack" if stackable else "karaoke"
        if stackable and strong(card, keys) and gi > 0:
            return "stack"
        return "pop" if len(card) == 1 else "karaoke"

    def stacked(card, keys, style: str, t0: float, t1: float, fade: str) -> list[str]:
        """A key word on its own line, large, in the punch face and the accent; the words before and after it small,
        above and below, in reading order. Three events at fixed margins, so the key word's spring never moves the
        small lines. Bottom-anchored on the caption band, like every running caption."""
        script = script_of(style)
        pf = face("punch", script) or face("hook", script)
        base_size = telugu_size if style == "Telugu" else latin_size
        key_text = " ".join(_escape(display_text(k.text, case, punct)) for k in keys)
        long = len(key_text) > 10
        key_size = round(base_size * (1.25 if long else STACK_KEY))
        small_size = round(base_size * STACK_SMALL)
        lh = 1.45 if style == "Telugu" else 1.2                       # Telugu stacks taller than Latin
        first, last = card.index(keys[0]), card.index(keys[-1])
        before, after = card[:first], card[last + 1:]

        def small(words) -> str:
            return " ".join(word_run(w, _escape(display_text(w.text, case, punct)), style) for w in words)

        out = []
        v = margin_v
        ttxt = f"{_ass_time(t0)},{_ass_time(t1)}"
        arrive = fade or "{\\fad(90,0)}"
        if after:
            out.append(f"Dialogue: 0,{ttxt},{style},,0,0,{v},,{blur}{arrive}{{\\fs{small_size}\\alpha&H18&}}{small(after)}")
            v += round(small_size * lh)
        spring = ("{\\fscx62\\fscy62\\t(0,120,\\fscx108\\fscy108)\\t(120,200,\\fscx100\\fscy100)}" if not fade
                  else "")
        lat = (face("punch", "latin") or {}).get("family")
        kt = " ".join(word_run(k, _escape(display_text(k.text, case, punct)), style, lat, pf, key_size) for k in keys)
        out.append(f"Dialogue: 1,{ttxt},{style},,0,0,{v},,{blur}{fade}{spring}"
                   f"{{{font_tag(pf, key_size)}\\c{accent_tag}}}{kt}")
        v += round(key_size * lh * 0.92)
        if before:
            out.append(f"Dialogue: 0,{ttxt},{style},,0,0,{v},,{blur}{arrive}{{\\fs{small_size}\\alpha&H18&}}{small(before)}")
        return out

    for gi, card in enumerate(groups):
        # The next card appears CAPTION_LEAD_S before its word; this card must be gone by then, or two cards draw
        # in one place for a few frames (Video_2: "process" over the next card left a stray "p").
        nxt_start = groups[gi + 1][0].start - CAPTION_LEAD_S if gi + 1 < len(groups) else None
        card_end = card[-1].end + HOLD_AFTER_S
        if nxt_start is not None:
            card_end = min(card_end, nxt_start) if nxt_start - card[-1].end < 0.3 else card_end
        style = "Telugu" if any(is_telugu(w.text) for w in card) else "Latin"
        hit = next((st for st in styles or [] if st[0] - 0.05 <= card[0].start < st[1]), None)
        moment_style = hit[2] if hit else None
        # A punch may carry its own size limit (4th item): the room left under the chin in that moment.
        punch = round(100 * (hit[3] if hit and len(hit) > 3 else PUNCH_SCALE))
        if moment_style:
            # A moment's type for this card: whisper = smaller, lower case, no accent (the voice drops, so does the
            # type); punch = larger, every word in the accent (the payoff lands on screen too).
            t0, t1 = max(card[0].start - CAPTION_LEAD_S, 0.0), card_end
            ho = handoff(t0, t1) if t1 > t0 else None
            if ho is None:
                continue
            t0, t1, fade = ho
            if moment_style == "tag":
                # The label carries the words in caps on the alert box; no accent inside it (the box is the accent).
                words_up = " ".join(_escape(display_text(w.text, "upper", punct)) for w in card)
                tag_style = "Telugu" if style == "Telugu" else "Tag"
                events.append(f"Dialogue: 0,{_ass_time(t0)},{_ass_time(t1)},{tag_style},,0,0,0,,{place(t0, t1)}{fade or pop}{words_up}")
                continue
            pf = face("punch", script_of(style)) if moment_style == "punch" else None
            parts = []
            for w in card:
                raw_txt = display_text(w.text, "lower" if moment_style == "whisper" else case, punct)
                text = word_run(w, _escape(raw_txt), style, None, pf)
                parts.append(f"{{\\c{accent_tag}}}{text}{{\\c{white_tag}}}" if moment_style == "punch" else text)
            size = r"{\fscx84\fscy84\alpha&H30&}" if moment_style == "whisper" else f"{{\\fscx{punch}\\fscy{punch}}}"
            if moment_style == "punch" and anim in ("pop", "punch"):
                # The pop must land on the punch size: POP's own transform to 100% reset it, so the 1.45x never
                # showed (found in frame review).
                start = round(punch * 0.88)
                size = f"{{\\fscx{start}\\fscy{start}\\t(0,110,\\fscx{punch}\\fscy{punch})}}"
            lead = place(t0, t1) + blur + fade + size + (f"{{{font_tag(pf, base_of(style))}}}" if pf else "")
            events.append(f"Dialogue: 0,{_ass_time(t0)},{_ass_time(t1)},{style},,0,0,0,,{lead}{' '.join(parts)}")
            continue
        if display == "key_phrases":
            # Only the cards that carry a key word, shown as that word (plus its Telugu case ending when it is the
            # next word), larger, with the pop: the viewer reads the point, not the transcript. The opening card
            # always shows, so there is something to read in the first second.
            key = next((w for w in card if w.id in emphasis), None) if emphasis else key_word(card, glossary)
            t0, t1 = max(card[0].start - CAPTION_LEAD_S, 0.0), card_end
            ho = handoff(t0, t1) if t1 > t0 and not (key is None and gi > 0) else None
            if ho is None:
                continue
            t0, t1, fade = ho
            shown = [key] if key else card
            if key is not None:
                k = card.index(key)
                if k + 1 < len(card) and is_telugu(card[k + 1].text) and len(card[k + 1].text) <= 3:
                    shown = [key, card[k + 1]]
            parts = []
            for w in shown:
                text = _escape(display_text(w.text, case, punct))
                if w is key:
                    parts.append(accented(w, text, style))
                    continue
                if style == "Telugu" and not is_telugu(w.text):
                    text = f"{{\\fn{latin_font}}}{text}{{\\fn{telugu_font}}}"
                parts.append(text)
            size = (r"{\fscx106\fscy106\t(0,120,\fscx120\fscy120)}" if anim in ("pop", "punch") and not fade
                    else (pop if anim in ("fade", "focus") and not fade else "") + r"{\fscx120\fscy120}")
            events.append(f"Dialogue: 0,{_ass_time(t0)},{_ass_time(t1)},{style},,0,0,0,,{place(t0, t1)}{blur}{fade}{size}{' '.join(parts)}")
            continue
        if motion != "static":
            t0, t1 = max(card[0].start - CAPTION_LEAD_S, 0.0), card_end
            ho = handoff(t0, t1) if t1 > t0 else None
            if ho is None:
                continue
            t0, t1, fade = ho
            keys = key_words(card, glossary, emphasis) if (keywords or motion in ("stack", "dynamic")) else []
            kind = card_motion(gi, card, keys, t0, t1)
            if kind == "stack":
                events += stacked(card, keys, style, t0, t1, fade)
                last_stack[0] = card[0].start
                continue
            hook = face("hook", script_of(style)) if gi == 0 else None
            lat = (face("hook", "latin") or {}).get("family") if hook else None
            parts = []
            for w in card:
                off = max(0, round((w.start - t0) * 1000))
                spec = per_word.get(kind) or (per_word.get("karaoke") if kind == "karaoke" else None)
                pre = word_in(spec, off) if spec else (
                    f"{{\\alpha{DIM_ALPHA}\\t({off},{off + 70},\\alpha&H00&)}}" if kind == "karaoke" else "")
                text = _escape(display_text(w.text, case, punct))
                if w in keys:
                    # accented() resets to the body face; the opening card goes back to its hook face after it.
                    parts.append(pre + accented(w, text, style) + (f"{{{font_tag(hook, base_of(style))}}}" if hook else ""))
                    continue
                parts.append(pre + word_run(w, text, style, lat, hook))
            arrive = "" if (per_word.get(kind) or {}).get("card_in") == "none" else (fade or pop)
            if kind == "pop" and not fade:
                arrive = CARD_IN["punch"]
            lead = place(t0, t1) + blur + arrive + (f"{{{font_tag(hook, base_of(style))}}}" if hook else "")
            events.append(f"Dialogue: 0,{_ass_time(t0)},{_ass_time(t1)},{style},,0,0,0,,{lead}{' '.join(parts)}")
            continue
        if keywords:
            # One event per card; only its key word carries the accent (plan emphasis, else key_word()).
            if emphasis:
                key = next((w for w in card if w.id in emphasis), None)
            else:
                key = key_word(card, glossary)
            t0, t1 = max(card[0].start - CAPTION_LEAD_S, 0.0), card_end
            ho = handoff(t0, t1) if t1 > t0 else None
            if ho is None:
                continue
            t0, t1, fade = ho
            parts = []
            for w in card:
                text = _escape(display_text(w.text, case, punct))
                if w is key:
                    parts.append(accented(w, text, style))
                    continue
                if style == "Telugu" and not is_telugu(w.text):
                    text = f"{{\\fn{latin_font}}}{text}{{\\fn{telugu_font}}}"
                parts.append(text)
            events.append(f"Dialogue: 0,{_ass_time(t0)},{_ass_time(t1)},{style},,0,0,0,,{place(t0, t1)}{blur}{fade or pop}{' '.join(parts)}")
            continue
        for wi, active in enumerate(card):
            t0 = active.start
            t1 = card[wi + 1].start if wi + 1 < len(card) else card_end
            if t1 <= t0:
                continue
            parts = []
            for w in card:
                text = _escape(display_text(w.text, case, punct))
                if style == "Telugu" and not is_telugu(w.text):
                    text = f"{{\\fn{latin_font}}}{text}{{\\fn{telugu_font}}}"
                parts.append(f"{{\\c{accent_tag}}}{text}{{\\c{white_tag}}}" if w is active else text)
            # suppress_during_inserts: a full-frame card carries the words itself; captions on top read twice.
            ho = handoff(t0, t1)
            if ho is None:
                continue
            t0, t1, fade = ho
            lead = place(t0, t1) + blur + (fade or (pop if wi == 0 else ""))
            events.append(f"Dialogue: 0,{_ass_time(t0)},{_ass_time(t1)},{style},,0,0,0,,{lead}{' '.join(parts)}")
    exits = caption_exits()
    ex = exits.get(str(cap.get("exit") or "none")) or {}
    if int(ex.get("ms") or 0) > 0:
        events = with_exits(events, ex, float(exits.get(None) or 0.15))
    return "\n".join(head + events) + "\n"
