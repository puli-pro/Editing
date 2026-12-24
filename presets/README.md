# presets

A look is data, kept apart from edit logic. All are `status: draft` until approved on a real draft.

| Preset | For | Cards | Rhythm | Accent |
|---|---|---|---|---|
| `editorial` (the base when `reels style` has no better match) | the creative reference (docs/creative-direction.md) | 1-2 words, Inter SemiBold + Noto Sans Telugu SemiBold, sentence case, soft shadow, pop, size 1.15, serif/colour key word | 2-3.5 s, hold ≤ 6 s, zoom 1.00 / punch 1.2 / push 1.12, captions hybrid | `auto`: measured per video (`reels look`) |
| `santosh-inspired` | rhythm measured from the reference (draft) | as editorial | measured | `#9F87FF` (fixed) |
| `clean-punch` (classic) | tips, talking head | 1-3 words, upper case, pop | change every 2.5-4 s, hold ≤ 8 s, zoom 1.10-1.20 | `#FFD400` |
| `high-energy` | lists, hype | 1-2 words, larger, upper, pop | 1.5-2.5 s, hold ≤ 5 s, zoom 1.15-1.30 | `auto` (was `#B6FF00`) |
| `calm-story` | stories, explainers | 3-4 words, smaller, as spoken, no pop | 4-8 s, hold ≤ 10 s, zoom ≤ 1.08, eased 8% push-in | `auto` (was `#B4A0FF`) |

What the renderer reads: `captions.*` (words_per_card, size_scale, colour, stroke, accent or `auto`, halo or
`auto`, case, punctuation, animation, motion, exit, style, tracking_px, highlight, emphasis_style, fonts, position, suppress_during_inserts, display),
`grade` (`auto` = measured correction and vignette), `punch_in.push_in`, `pacing.auto_tighten` and
`cut_pauses_longer_than_ms`, `sfx` (kit, level, auto rules) and `audio.voice_polish`. Validation reads
`pacing.allow_hold_up_to_s` and `punch_in.max_zoom_from_4k`. QA reads `pacing.min_changes_per_10s` (default 2, visual changes in every 10 s) and `render.segment_cache` (draft segment cache, default off). Other fields guide Claude's plan. Card and device
colours always come from the measured theme (`analysis/look.json`); `brand` tokens are fallbacks.

**A preset is a base, not the look.** `reels style` (plan/style.py) chooses the preset from the content and writes a
`style` block into the plan that is merged over it (`style.effective()`): words per card, caption motion
(`pop`, `punch`, `fade`, `focus`, `none`), faces, treatment, size, cut rhythm, punch cap, sound level and the art
direction (`style.art`: the measured mood and what it chose). A brief that names
a preset keeps its taste (only the zoom cap and the music-bed sound level apply); `preset: auto` (the template's
default) lets the content decide. `high-energy` and `calm-story` were completed on 2026-12-14 (voice polish, take
leveling, room tone, grade, sound kit, font files, pause tightening) and their accents are now `auto`.

Switching preset changes the look only. The cut rhythm comes from the plan, so a new preset usually needs a
re-plan (validation shows pacing warnings against the new hold limit).

`reels approve` records the preset file's hash; `render --final` refuses if the preset changed after approval.

## `enhance:` (2026-12-20)

A preset may set the house default of the enhancement stage (`docs/enhance-2026-12-20.md`); the brief and the plan
override it per video:

```yaml
enhance:
  color:     {mode: auto, correct: auto, look: auto, strength: auto}   # look: an id from library/creative/grades.yaml
  audio:     {mode: auto, denoise: auto, declip: auto, eq: auto, compress: auto, deess: auto, duck: auto, fades: auto}
  stabilize: {mode: auto}
```

`color.mode` switches both colour layers; `color.correct` only the technical correction; `look: natural` (or
`strength: 0`) only the creative grade. `audio.eq` also covers the tone match between takes. Precedence: preset <
brief < what `reels enhance --apply` decided (it fills only what is still `auto`) < a value the creator changed in
the plan (kept as `source: manual`).

None of the shipped presets sets it yet (the defaults are `auto`), so editing a preset is never needed to use it;
remember that a preset edit changes the approval hash of every plan that uses it.
