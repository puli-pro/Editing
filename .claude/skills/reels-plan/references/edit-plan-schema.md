# edit_plan.json (schema v1)

```json
{
  "schema_version": 1,
  "platform": "reels",
  "preset": "editorial",
  "segments": [
    {"id": "hook", "from_word": "w_0011", "to_word": "w_0018", "zoom": 1.0,
     "reason": "Second take of the hook; the first breaks off at 'um, sorry'"},
    {"id": "step-1", "from_word": "w_0019", "to_word": "w_0040", "zoom": 1.06, "transition": "flash",
     "reason": "First setting starts: a new chapter"}
  ],
  "captions": {"enabled": true, "words_per_card": 2, "mode": "te-mixed"},
  "moments": [{"id": "r1", "type": "reveal", "from_word": "w_0031", "to_word": "w_0034", "reason": "the payoff"}],
  "inserts": [
    {"id": "header", "template": "title-header", "file": "inserts/header.mov", "from_word": "w_0011",
     "to_word": "w_0018", "x": 0.5, "y": 0.2, "scale": 0.78, "data": {"text": "3 settings"},
     "reason": "Hold the number promise above the head (recipe: hook-number-promise-header)"},
    {"id": "ch1", "template": "chapter-card", "file": "inserts/ch1.mp4", "mode": "card", "from_word": "w_0019",
     "to_word": "w_0022", "data": {"number": 1, "total": 3, "label": "Louder sound"},
     "reason": "Announce chapter 1 over the blurred speaker"}
  ],
  "word_overrides": {"w_0042": {"text": "Claude", "was": "cloud"}}
}
```

| Field | Rule |
|---|---|
| `platform` | `reels` or `shorts` (sets safe zones and length limits) |
| `preset` | a file in `presets/` without `.yaml` |
| `segments[].id` | unique, short, readable (`hook`, `step-2`) |
| `from_word`, `to_word` | word IDs in the **same take**, in order. Segments play in list order and may come from different takes |
| `zoom` | 1.0 to the preset's `max_zoom_from_4k` (2.0). 1.10-1.20 is a normal punch-in |
| `center` | optional `{"x": 0-1, "y": 0-1}` face position; default is the person talking in that segment |
| `pad_ms` | optional `[before, after]`, 0-300 ms each; default `[60, 120]`. Padding never reaches into a neighbouring word |
| `reason` | required, plain words |
| `captions.words_per_card` | 1-4 |
| `captions.mode` | `te-mixed` (te-en default), `tenglish` (tenglish default: Telugu in Latin letters, English words spelled as English), `te-script`, or `english` (English speech only). Plan beats the brief's `caption_mode`, which beats the language default |
| `inserts` | optional list of animated overlays: `{"id", "file": "inserts/<name>.mov", "from_word", "to_word", "x", "y", "scale", "reason"}`. Words must be kept in the reel; the insert plays from the first word's start to the last word's end. `x`, `y` = centre as a share of the frame (0-1); `scale` = width as a share of the frame (0.1-1.0). The file needs an alpha channel (ProRes 4444 .mov). Inserts sit under the captions |
| `inserts[].mode` | `behind` (big text behind the speaker's head: a person matte puts them in front; 1-6 s inside one shot, ideally a 1.0x shot; optional `"engine": "rvm" \| "mediapipe"`; QA needs 70% of the text visible), `overlay` (default: a graphic over the video, never on a face) or `card` (a full-frame cutaway such as the hook card; x/y/scale ignored; keep it ≤ 2.5 s). Captions are hidden during cards while `captions.suppress_during_inserts` is on (editorial default) |
| `inserts[].template` / `.data` / `.text` | the device that renders this insert: a folder in hyperframes/templates (including `kinetic-text` with `data.effect` and optional `emph`/`words`) and its data (`library/devices.yaml` lists each shape; `library/techniques/text_animations.yaml` governs kinetic style selection and `latin_only` safety). Word IDs in `at` fields time each move inside the window; `reels insert <slug> <id>` reads all three from here |
| `inserts[].captions` | cards only: `hide` (default while `suppress_during_inserts`) or `dock`: the captions move up to the card's heading position (template `dock_y`, e.g. ui-steps 430) instead of vanishing |
| `inserts[].band` | overlay only, `true` = the chip takes the caption band below the chin and captions step aside for its window. Use it for a call-to-action chip on a tight close-up, where the render reports no free spot above the band at a readable size (above ~0.6 scale) |
| `sfx` | optional list `{"id", "sound": "<kit role>", "at_word" \| "at_cut" \| "at_insert": ..., "gain_db": -24..6, "reason"}`. Roles: tick, tick.crisp, tock, hit, land, land.light, pop, whoosh.short, whoosh.long, drop, key, click, click.confirm, snap, bell, text. The preset's `sfx.auto` already sounds every insert (pop) and card (whoosh); add explicit cues only for words that earn one. `"sfx_auto": false` turns the rules off |
| `music` | optional `{"file": "music/<name>", "gain_db": -18, "duck": true, "reason"}`. Needs a row in `music/LICENSES.csv` (commercial use, this platform) or validation fails |
| `tighten_pauses_ms` | optional: cut pauses longer than this inside segments (about 90 ms kept; jump cuts alternate zoom). Default from the preset (`editorial`: 220), off on music beds; `false` turns it off; a segment's `"tighten": false` keeps its pauses |
| `captions.emphasis` | optional list of word IDs: the one key word per card that gets the accent (`highlight: keywords` presets). Without it, numbers, glossary names and English terms in Telugu speech are picked automatically |
| `moments` | optional list `{"id", "type", "from_word", "to_word", "reason"}`; type from `library/moments.yaml` (secret, reveal, question, warning, number, ask, pause); optional per-channel overrides `zoom`, `music`, `sfx`, `captions`. One beat moves zoom, music, sound and captions together |
| `segments[].transition` | `ease` (default: a zoom change on continuous speech glides), `cut` (snap) or `flash` (a 3-frame flash of the theme's deep colour into this segment: use it into a new chapter, never on continuous speech mid-idea) |
| `inserts[].pip` | cards only: keep the speaker in a ringed circle (shrinks in, grows back); cards may run up to 4 s |
| `word_overrides` | `{word_id: {"text": ..., "was": ...}}` or a plain string: caption spelling fixes. `"text": ""` hides the word (e.g. two misheard words become one: "background" + ""). Never edit words.json |

Validation errors: unknown word ID, words from two takes in one segment, reversed range, zoom out of range,
missing reason, total longer than the platform maximum. Warnings: outside the 15-60 s target, overlapping segments,
a frame held longer than the preset allows (same-zoom contiguous segments count as one hold), a hook slower than 0.3 s.

Consecutive segments (the next starts on the word right after the previous one ends, same take) meet exactly: the
cut changes the picture only, and no audio between them is lost.

qa_patch.json is bound to the exact edit_plan.json it was made for. Any plan change (including caption fixes)
sets the old patch aside as qa_patch.stale.json; run `reels qa <slug> --fix` again after changing the plan.
