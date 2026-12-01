# sfx

Sound effects for word-timed cues. The kit is an Earshot render (MIT tool; everything it renders is free for any
use, commercial too, without credit; its source recordings are public domain or CC0). Every file or folder has a
row in `LICENSES.csv`.

| Path | What | In Git |
|---|---|---|
| `kit.json` | the recipe: preset `crisp`, 18 roles (tick, pop, whoosh.short, hit, land, click, bell ...) | yes |
| `crisp/kit.lock.json` | each take's file, seed, onset and peak (cues land on these) | yes |
| `crisp/*.wav` | 64 takes, 24-bit 48 kHz, 13.6 MB | no: regenerate |

Regenerate on a new machine (about 80 s, CPU only):

    uv tool install "earshot @ git+https://github.com/Leonxlnx/earshot@7a7f7c5c70d4a763a1eca4b3666af7c77e313f97"
    earshot kit render sfx/kit.json --out sfx/crisp

Cues: `edit_plan.json` `sfx` (at a word, a cut or an insert) plus the preset's `sfx.auto` rules. Whooshes peak on
their moment, ticks and pops start on it; `reels qa` re-measures every cue in the mixed stem (pass = within one frame).
