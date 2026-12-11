# sfx

Sound effects for word-timed cues. The kit is an Earshot render (MIT tool; everything it renders is free for any
use, commercial too, without credit; its source recordings are public domain or CC0). Every file or folder has a
row in `LICENSES.csv`.

| Path | What | In Git |
|---|---|---|
| `kit.json` | the recipe: preset `crisp`, 18 roles (tick, pop, whoosh.short, hit, land, click, bell ...) | yes |
| `crisp/kit.lock.json` | each take's file, seed, onset and peak (cues land on these) | yes |
| `crisp/*.wav` | 64 takes, 24-bit 48 kHz, 13.6 MB | no: regenerate |

## wyzowl kit (CC0, 320 sounds, Phase 14.5)

`sfx/wyzowl/` holds wyzowl/sfx-kit (commit `92780e7`): a catalogue (`sounds.json`, a sha256 per file) and the WAVs
(66 MB, gitignored). Install on a new machine from a clone of https://github.com/wyzowl/sfx-kit:

    git clone https://github.com/wyzowl/sfx-kit.git <dir>
    uv run reels setup --sfx-kit <dir> --sfx-commit <sha>

Select it with `sfx: {kit: wyzowl, level_db: -4, auto: {...}}` in a preset. Every one of the 320 sounds is a role under
its own id (`whoosh-fast-soft`, `data-number-land` ...) and the old names (`pop`, `whoosh.short`, `hit` ...) are aliases
(`plan/sfx_wyzowl.py`). Placement uses each sound's `sync.at`; `sfx.under_voice: true` also applies the kit's
`under_voiceover_db` (off by default: the stem is already ducked under speech). No preset switches to it until a
test reel has been listened to.

Regenerate the crisp kit on a new machine (about 80 s, CPU only):

    uv tool install "earshot @ git+https://github.com/Leonxlnx/earshot@7a7f7c5c70d4a763a1eca4b3666af7c77e313f97"
    earshot kit render sfx/kit.json --out sfx/crisp

Cues: `edit_plan.json` `sfx` (at a word, a cut or an insert) plus the preset's `sfx.auto` rules. Whooshes peak on
their moment, ticks and pops start on it; `reels qa` re-measures every cue in the mixed stem (pass = within one frame).
