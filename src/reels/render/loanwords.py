"""English loanwords spoken in Telugu, written back in English for `te-mixed` captions.

Telugu creators say "settings", "battery", "click" inside Telugu sentences, and the Telugu model
writes them in Telugu script (సెట్టింగ్స్). Most Telugu reels caption those words in English.

Method: transliterate the Telugu word (to_tenglish), reduce it and every candidate English word
to a consonant skeleton (sounds Telugu spells the same way collapse together: v/w, ph/f, c/k),
then pick the candidate with the same skeleton whose spelling is most similar. Short skeletons
(2 consonants) need a near-exact spelling match, so native Telugu words are not mistaken for
English. It is a heuristic: anything it misses or gets wrong is fixed with word_overrides.
"""

from __future__ import annotations

import difflib
import re
from functools import lru_cache

from reels.render.translit import is_telugu, to_tenglish

# Words common in Telugu tech, lifestyle and creator speech. Extend freely; the brief's glossary
# is added at run time.
COMMON = """
account accessibility ad ads address alarm always ambient android app apps audio auto
background backup balance bank battery bike bill blink block bluetooth body brand brightness
budget business button cable call camera card case cash charge charger charging chat check
class clean clear click code college colour comment computer contact content corner corners
course cover data delete design device dial display download drain driver edit email emergency
enable enter exam facebook face family fan fans feature file filter first flash follow follower followers
font free friend friends full game gallery gift google group gym hair headset health help
home hotel icon idea image instagram internet job keyboard laptop light lights like link list
live location lock login mail market message mic mobile mode money mono network news night
normal notification notifications number offer office online open option options order page
password payment pc phone photo photos plan play post power premium price problem profile
reel reels remove reply reset review room safe save scan scanning school screen search second
security service setting settings share shop shopping shortcut shortcuts show simple sim size
skin smart software sound speaker speed start status step steps storage story student style
subscribe support switch system tab table team tech test third time tip tips today tool tools
touch trick tricks twitter type update upload use useful user video videos view views voice volume
wallpaper watch whatsapp wifi window work youtube zoom
vivo redmi oppo samsung realme oneplus iphone
amount cashback complete convenience coupon credit debit details discount fee fees install instant interest
loan percent process rent select store transfer tuition upi wallet zero situation situations
meeting meetings cinema movie movies hero heroine director shooting song songs scene scenes fight dialogue
interview fans theatre ticket tickets release trailer teaser
""".split()

SHORT_SKELETON = 2       # skeletons this short need a close spelling match
MIN_RATIO_SHORT = 0.75
GLOSSARY_RATIO = 0.5     # a glossary word with the same skeleton (3+ consonants)
MIN_RATIO = 0.6          # 0.5 let "klig" (a misheard click) become "college"

# Long final vowel signs: ీ ూ ే ై ో ౌ. English words spoken in Telugu that end in a vowel end in a
# long one (ఆడియో, డిస్ప్లే, బ్యాటరీ, వైఫై); short endings (ి ు ె ొ) are typical of native words.
LONG_FINAL = "ీూేైోౌ"
VIRAMA = "్"
# Very common native words, never converted whatever they sound like. అది ("that") had become "audio".
NATIVE = {"అది", "ఇది", "ఏది", "అంతే", "అన్ని", "అలా", "ఇలా", "ఎలా", "ఆ", "ఈ", "అవి", "ఇవి", "అదే", "ఇదే",
          "మీకు", "మాకు", "మనకు", "నాకు", "అయితే", "కాబట్టి", "కానీ", "అని", "ఉంది", "ఉంటుంది"}
# Common English loanwords whose short Telugu spelling falls below the 2-consonant heuristic ratio.
EXACT_LOANWORDS = {"సార్": "Sir", "సర్": "Sir"}
# Canonical brand/acronym casing so title-casing never mangles YouTube -> Youtube or WhatsApp -> Whatsapp.
DISPLAY_CASE = {
    "youtube": "YouTube", "whatsapp": "WhatsApp", "iphone": "iPhone", "oneplus": "OnePlus",
    "linkedin": "LinkedIn", "github": "GitHub", "openai": "OpenAI", "chatgpt": "ChatGPT",
    "paytm": "Paytm", "upi": "UPI", "pdf": "PDF", "ai": "AI", "ui": "UI", "ux": "UX",
    "api": "API", "pc": "PC",
}


def _norm_latin(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[^a-z]", "", s)
    for a, b in (("tion", "shan"), ("sion", "shan"), ("ght", "t"), ("ph", "f"), ("ck", "k"), ("qu", "kv"),
                 ("q", "k"), ("x", "ks"), ("z", "j"), ("wh", "v"), ("w", "v"), ("th", "t"), ("dh", "d"), ("bh", "b"),
                 ("kh", "k"), ("gh", "g")):
        s = s.replace(a, b)
    s = re.sub(r"c(?=[eiy])", "s", s)
    # A soft g (emergency, charger, page) is a "j" in Telugu speech (ఎమర్జెన్సీ); before i it varies, so only e/y.
    s = re.sub(r"g(?=[ey])", "j", s)
    s = s.replace("c", "k")
    s = re.sub(r"ow$", "o", s)
    return s


def skeleton(s: str) -> str:
    """Consonant skeleton: first vowel kept as 'V', other vowels (and y) dropped, doubles merged."""
    n = _norm_latin(s)
    if not n:
        return ""
    head = "V" if n[0] in "aeiouy" else ""
    body = re.sub(r"[aeiouy]", "", n)
    return head + re.sub(r"(.)\1+", r"\1", body)


@lru_cache(maxsize=8)
def _index(extra: tuple[str, ...]) -> dict[str, list[str]]:
    idx: dict[str, list[str]] = {}
    # A glossary name of several words ("Gang Leader") also teaches each of its words, so లీడర్ alone is "Leader".
    parts = [p for w in extra for p in str(w).split() if len(p) > 2]
    for w in dict.fromkeys([*COMMON, *extra, *parts]):
        idx.setdefault(skeleton(w), []).append(w)
    return idx


# Telugu case endings that attach to a loanword: డిస్ప్లేని = display + ని.
SUFFIXES = ("ల్లో", "లో", "ని", "ను", "కి", "కు", "తో", "గా", "లు")   # లు: plural (వ్యాలెట్లు = wallets)


def _even(s: str) -> str:
    """Even out long vowels and a leading y-glide (aadiyo ~ audio, yoosphul ~ useful)."""
    s = _norm_latin(s)
    for x, y in (("aa", "a"), ("ee", "i"), ("oo", "u"), ("ou", "u"), ("iy", "i"), ("uv", "u")):
        s = s.replace(x, y)
    # Telugu writes the English "a" after a consonant as ్యా (బ్యాటరీ battery, బ్యాక్ back), and "u" as ్యూ (యూట్యూబ్).
    s = re.sub(r"(?<=[bcdfgjklmnpstvz])ya", "a", s)
    s = re.sub(r"(?<=[bcdfgjklmnpstvz])yu", "u", s)
    # A word-initial English "a" is written యా (యాప్ app, యాడ్ ad), like ^yu for "u" (యూస్ఫుల్ useful).
    s = re.sub(r"^ya", "a", s)
    return re.sub(r"^yu", "u", s)


def _similar(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, _even(a), _even(b)).ratio()


def to_english(word: str, glossary: tuple[str, ...] = ()) -> str | None:
    """English spelling for a Telugu-script loanword (keeping any Telugu ending or punctuation), else None."""
    raw = word.replace("\u200c", "").replace("\u200d", "")      # joiners shape the script (మీటింగ్‌కి); no sound
    m = re.match(r"^([^\u0c00-\u0c7fA-Za-z0-9]*)(.*?)([^\u0c00-\u0c7fA-Za-z0-9]*)$", raw)
    lead, word, tail = m.groups() if m else ("", raw, "")
    if not is_telugu(word) or word in NATIVE:
        return None
    if word in EXACT_LOANWORDS:
        return f"{lead}{EXACT_LOANWORDS[word]}{tail}"
    hit = _match(word, glossary)
    if hit:
        return f"{lead}{DISPLAY_CASE.get(hit.lower(), hit)}{tail}"
    for suffix in SUFFIXES:
        if word.endswith(suffix) and len(word) > len(suffix) + 2:
            hit = _match(word[: -len(suffix)], glossary)
            if hit:
                return f"{lead}{DISPLAY_CASE.get(hit.lower(), hit)} {suffix}{tail}"
    return None


def _match(word: str, glossary: tuple[str, ...]) -> str | None:
    latin = to_tenglish(word)
    # Telugu adds a short "u" to English words that end in a consonant (కార్డు card, బ్యాంకు bank). On a
    # long skeleton (3+ consonants) that ending is the English consonant ending, not a native word: native words
    # this long that end in ు are rare, and the short ones (మీకు) keep their protection below.
    # The added u follows a consonant cluster (ర్డు, ంకు, స్సు); after a single consonant (తెలుసు "know") the
    # word is native: the first version of this rule turned తెలుసు into "tools".
    epenthetic = (word.endswith("ు") and len(word) >= 4 and word[-3] in (VIRAMA, "ం")
                  and len(skeleton(latin).replace("V", "")) >= 3)
    if epenthetic:
        latin = re.sub(r"u$", "", latin)
    key = skeleton(latin)
    candidates = _index(tuple(glossary)).get(key)
    if not candidates:
        return None
    if word.endswith(VIRAMA) or epenthetic:
        # A consonant ending in Telugu is a consonant ending in English: స్టోర్ is "store", never "story".
        candidates = [c for c in candidates if _norm_latin(c)[-1:] not in tuple("aiouy")]
        if not candidates:
            return None
    # Native Telugu words end in a vowel (మీకు); an English word ending in a consonant is written
    # with a virama (మైక్ = mic). So a vowel-ending Telugu word never maps to a consonant-ending
    # English word. Without this, మీకు ("to you") became "mic".
    if not word.endswith(VIRAMA) and not epenthetic:
        if word[-1] not in LONG_FINAL:
            return None
        candidates = [c for c in candidates if _norm_latin(c)[-1:] in tuple("aeiouy")]  # "follow" ends in a vowel sound
        if not candidates:
            return None
    # A word that starts with a vowel needs the same vowel: అంతర్ (a-) is not "enter" (e-).
    head = _even(latin)[:1]
    if head in "aeiou":
        candidates = [c for c in candidates if _even(c)[:1] == head or (head == "a" and _even(c)[:1] == "o")]
        if not candidates:
            return None
    best = max(candidates, key=lambda c: _similar(latin, c))
    ratio = _similar(latin, best)
    short = len(key.replace("V", "")) <= SHORT_SKELETON
    need = MIN_RATIO_SHORT if short else MIN_RATIO
    # A word of the creator's own glossary with the same consonant skeleton is strong evidence on its own: English
    # vowel spellings ("ea" in Leader) are far from how Telugu writes the sound (లీడర్ leedar).
    gloss = {p.lower() for g in glossary for p in str(g).split()}
    if best.lower() in gloss and not short:
        need = GLOSSARY_RATIO
    return best if ratio >= need else None
