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
  "captions": {"enabled": true, "words_per_card": 2},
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
| `transcript` | written by `reels plan build`: the sha256 of `analysis/words.json` this plan was made from. Validation refuses the plan if words.json changed since (the error prints the new value); a plan without it gets a warning. Do not write it by hand |
| `preset` | a file in `presets/` without `.yaml` |
| `segments[].id` | unique, short, readable (`hook`, `step-2`) |
| `from_word`, `to_word` | word IDs in the **same take**, in order. Segments play in list order and may come from different takes |
| `zoom` | 1.0 to the preset's `max_zoom_from_4k` (2.0). 1.10-1.20 is a normal punch-in |
| `center` | optional `{"x": 0-1, "y": 0-1}` face position; default is the person talking in that segment |
| `pad_ms` | optional `[before, after]`, 0-300 ms each; default `[60, 120]`. Padding never reaches into a neighbouring word |
| `hold` | optional `["before"]`, `["after"]` or both: keep the scene before the first word / after the last (a reveal, a music button at the end of a movie clip), up to 150 ms short of the neighbouring word or to the take's edge. No seconds in the plan |
| `segments[].captions` | optional `false`: the segment is heard, not read (a sung chant, a music button): its words get no captions and no graphics are built from them. An explicit `word_overrides` entry still wins. Not a text fix, so no confirmation is needed, but say why in the reason |
| `reason` | required, plain words |
| `captions.words_per_card` | 1-4 |
| `captions.mode` | The video's one caption format: `tenglish` (default for any Telugu speech: Telugu in Latin letters, English words spelled as English), `te-mixed` (Mix: Telugu script, English words in English), `te-script` (all Telugu script), or `english` (English speech only). Plan beats the brief's `caption_mode`, which beats the default; leave it out unless the creator chose |
| `captions.motion` | How spoken words arrive, from `library/creative/caption_motions.yaml`: `static`, `build`, `karaoke`, `stack`, `dynamic`, `rise`, `burst`, `glide`, `snap` (any id the library adds). `reels style` picks it |
| `captions.exit` / `captions.style` | How a card leaves before a pause: `none`, `fade`, `quick`, `blur-out`, `shrink`, `sink` / the stroke, shadow or background treatment from `library/creative/text_treatments.yaml`. `reels style` picks both |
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
| `segments[].transition` | `ease` (default: a zoom change on continuous speech glides), `cut` (snap) or any id in `library/creative/transitions.yaml` (flash, blur, whip-left, dip-black...): `reels pacing` puts one on the cuts that mean something, within a budget. Never on continuous speech mid-idea |
| `inserts[].pip` | cards only: keep the speaker in a ringed circle (shrinks in, grows back); cards may run up to 4 s |
| `word_overrides` | `{word_id: {"text": ..., "was": ...}}` or a plain string: caption spelling fixes. `"text": ""` hides the word (e.g. two misheard words become one: "background" + ""). Never edit words.json |
| `segments[].ramp_ms` | optional 150-1500: length of the zoom glide into this segment. `reels pacing --apply` writes it with `"pacing": "auto"`; `"pacing": "manual"` keeps your values |
| `framing` | optional `{"grid": "eyes", "eye_line": 0.25-0.45 (default 0.355), "follow": true}`: every crop puts the detected eyes on the eye-line and follows them inside a segment (`follow: false` holds still); needs eye points (`reels eyes <slug>`); a segment's `center` beats it |
| `segments[].layout` | optional `{"mode": "full_bleed" \| "lower_stage" \| "split_50_50" \| "blur_chapter" \| "cutout_foreground" \| "framed", "speaker": {"scale", "x", "y"}, "background": "wall" \| "blur" \| "#RRGGBB", "ease": false, "engine": "rvm" \| "mediapipe", "silhouette_s": seconds}` (`engine` and `silhouette_s` apply to `cutout_foreground` only; default speaker scale 0.56 for `lower_stage`, 0.36 for `blur_chapter`; `framed` shows the whole source as a card and sizes itself, for square, landscape or film footage). `reels layouts --apply` proposes them; your layouts are never replaced. Absent = full-bleed as before |
| `inserts[].mode: "stage"` | an opaque library clip in the free stage of a `lower_stage` / `cutout_foreground` segment; `slot`: `full` (default), `left`, `right`, `top`, `bottom` (before/after: the raw clip small beside the result). Written by `reels visuals --apply` |
| `inserts[].place` | `"auto"`: the render places the graphic off faces, hands and torso, on the lead-room side, clear of captions (every `source: auto` insert); otherwise your `x`/`y` stand |
| `inserts[].video_in_ms` / `video_out_ms` | optional 0-300: picture-side J/L-cut offsets for any insert (`video_out_ms` up to 900 on a `source: speech` insert, so it can be read) |
| `inserts[].follow` | overlay only, `"face"`: the graphic rides the speaker's head, smoothed, and holds at a cut |
| `inserts[].voiceover` + `voiceover.allow` | a `card` with `voiceover: true` (the speaker leaves the screen, at most 13 s) needs plan `"voiceover": {"allow": true}`: the creator's OK |
| `audio` | optional `{"level_takes": bool, "room_tone": "auto" \| dB \| false, "music_dip_db": -6..0 \| false}`: beats the preset's `audio:`. Leveling moves a take at most 4 dB toward the reel's median (needs `reels prosody`); room tone is brown noise at the footage's measured floor (-50..-45 dB), never on a music bed; the dip is a 2 kHz cut on the music only. `reels sound <slug>` shows what will happen |
| `captions.routing` | `false` stops captions moving to a free strip when a face or gesturing hand sits in the caption band (default on) |
| `audio.separation` | optional, only after `reels separate <slug>`: `{"use": true, "voice_db": 0, "music_db": -6, "duck_db": 10, "attack_ms": 120, "release_ms": 450}` (defaults shown; each clamped). The render then mixes the voice stem with the music stem ducked under the transcript's phrases; approval covers the stems; a missing stem stops a final. Absent or `use: false` = the original take |
| `captions.display` / `highlight` / `emphasis_style` / `emphasis_scale` | `hybrid` (default: captions on talking-head bridges only), `key_phrases` or `full` / `active` (the spoken word) or `keywords` (the picked words) / `colour`, `serif` or `auto` / 1.0-1.4. `reels style` and `reels visuals --apply` (caption impact) write them; your values win |
| `inserts[].source` | `"auto"` marks an entry `reels visuals --apply` (inside `plan build`) wrote; the next build may replace it. Hand-written entries (no `source`) and `visual_overrides.json` are never replaced. `"speech"` marks a lockup `reels speech --apply` wrote (template `speech-lockup`); it is rewritten on every build, so correct `analysis/phrases.json` instead |
| `speech_design` | written by `reels speech --apply`: `enabled` and `depth` (auto, true, false), `sequence`, the decision per phrase, `source`. `false` turns it off for this reel; `"source": "manual"` keeps your block and lockups |
| `segments[].keyframes` / `move` / `move_strength` | keyframed zoom, pan (`x`, `y`), `rotate` on the speaker (`render/keyframes.py`); each key `{"at": "start" \| "end" \| "40%" \| word ID \| {"word", "edge"}, "value", "ease"}`, never seconds; `move` names one from `library/creative/motion_moves.yaml` (0.2-1.5 strength); eases from `library/creative/easings.yaml`. Validation warns on whip pans (over 0.15 of the frame a second), jumps under 0.1 s and framing steps of 1.5-12% at picture-only cuts (a `push` resetting at a contiguous segment included) |
| `inserts[].keyframes` / `move` | overlay `x`, `y`, `opacity`; stage clips also `speed` (0.25-4, a speed ramp) |
| `enhance` | written by `reels enhance --apply` (the last step of `plan build`): `{"source": "auto", "stage": 2, "color": {"look", "strength", "reason", "auto": {...}}}`. Only the decided look and strength; switches (`color.mode`, `color.correct`, `audio.*`, `stabilize.mode`: auto/on/off) belong in the preset or brief. Change a value here by hand and it is yours: it wins over the brief, and the next `--apply` keeps it as `source: manual`. A block with no `source` is hand-written and never touched. An approved plan is not rewritten unless `--update-approved`. Absent = renders as before |

Validation errors: unknown word ID, words from two takes in one segment, reversed range, zoom out of range,
missing reason, total longer than the platform maximum. Warnings: outside the 15-60 s target, overlapping segments,
a frame held longer than the preset allows (same-zoom contiguous segments count as one hold), a hook slower than 0.3 s.

Consecutive segments (the next starts on the word right after the previous one ends, same take) meet exactly: the
cut changes the picture only, and no audio between them is lost.

qa_patch.json is bound to the exact edit_plan.json it was made for. Any plan change (including caption fixes)
sets the old patch aside as qa_patch.stale.json; run `reels qa <slug> --fix` again after changing the plan.

## `style`, `style_source` and `preset: auto` (2026-12-14)

- `style`: written by `reels style --apply` (and `reels plan build`); deep-merged over the preset by everything that
  reads one. Allowed keys: `captions.{words_per_card, animation, emphasis_style, highlight, display, case, size_scale,
  font_latin, font_telugu, bold, accent, halo, fonts, motion, exit, style, tracking_px}`, `art.{mood, palette,
  word_enter, hero_enters, exit, ink, light_wall}` (the reel's art direction), `pacing.{cut_pauses_longer_than_ms, visual_change_every_s,
  allow_hold_up_to_s}`, `punch_in.{zoom, push_in}`, `sfx.{kit, level_db, auto}`, `grade`, `ending`. Any other key
  is a validation error. `captions.animation`: pop | punch | fade | focus | none. Plan `captions.*` still wins.
- `"style_source": "manual"`: `reels style` never changes the plan's preset or style.
- `"preset": "auto"`: allowed while planning (a warning; editorial is used); approval refuses it.
- Brief `must_keep` lines are found in the transcript; validation fails when under 80% of one is in the cut.
