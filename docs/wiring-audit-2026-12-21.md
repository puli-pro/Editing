# Wiring audit, 2026-12-21: is everything built 18-21 December reached by a live `reels` run?

The creator asked whether the work of 18-21 December is connected to the pipeline, not only present as modules and
library files. Method: every module changed in that range was traced to a `reels` command that reaches it; then
`reels plan build` ran on a copy of two-tutorials and the Nani film clip was re-edited from raw footage through
`plan build`, `insert`, `render --draft` and `qa`. Every gap found is fixed in code with a test in
`tests/test_wiring_2026_12_21.py` (17 tests).

## Reached, as built

| Work | Reached by |
|---|---|
| One caption format per video (Tenglish default), caption formats preview | `render` (`render/caption_formats`, `overrides_for`), `captions --formats` |
| Creative library: fonts, caption motions and exits, transitions | `style` (type system, motion, exit), `pacing` (transitions), `render`, `creative check` |
| Enhancement stage: correction vs look, voice chain, ducking, fades, steadying, scene measurement, cache, precedence | last step of `plan build` (`enhance --apply`), `render` (`enhance/render.for_render`) |
| Keyframe engine, named moves, easings | `plan validate`, `render` (segment and insert motion, caption reveals) |
| Reframing to other aspects | `reels reframe` (a report by design: the 9:16 reel keeps its own framing) |
| Speech design steps 1-5 (Phrase Map, lockups, depth, kinetic forms, cuts) | `plan build` round (`speech --apply`), `insert`, `render` |
| Automatic visual selection | `plan build` round (`visuals --apply`) |
| Film-clip work (framed card, scene holds, uncaptioned segments, source shots) | merged from its branch; see the fixes below |

## Disconnected or broken, now fixed

1. **Word-anchored keyframes crashed the build.** Speech Design's punch keys sit on words; four of five callers of
   `render.run.plan_motion` passed no word times, so `plan build` died in `reels speech` (two-tutorials). All callers
   now pass `word_times_of(project)`; a test fails if a new caller forgets.
2. **The n09 stage clip lost its window.** `visuals --apply` gives a stage clip's segment `lower_stage`; the layouts
   round then deleted every auto layout it had not proposed. `layouts.stage_segments` now keeps and protects it.
3. **Text treatments were hand-only.** `reels style` now picks `captions.style` from `choose` rules in
   `library/creative/text_treatments.yaml` (format, pacing, signals, voice); no match keeps the preset's. Wide or
   glowing ink now grows the caption margins, so a glow stays inside the band (QA safe-zone fail on the first draft).
4. **Motion paths and face-follow were hand-only.** Speech Design now writes `follow: face` on lockups anchored to
   the head and a path `move` (arc-in, swoop-up, orbit-drift) on others when a `travel.paths` rule in
   `speech_grammar.yaml` matches, one path per 8 s, never on text behind the head or a kinetic hero.
5. **The framed layout was hand-only.** `reels layouts` now proposes `framed` from the probe: a square or landscape
   source a 9:16 fill would enlarge past 2x, or finished footage (`edited_source`, `dialogue`, `finished_footage`).
6. **A framed card was stretched, and crashed without steadying.** The framed crop passed `fit` by position; the
   enhancement stage's `shake` field had been added before it, so `fit` stayed False (the square was stretched to
   9:16 and then cut into the card) and `shake` became `True`. Passed by keyword now.
7. **Chant captions came back.** `captions: false` lived in `overrides_map`; the caption-format work burned captions
   from `overrides_for`, which had lost it in the merge. Every format now hides an uncaptioned segment.
8. **A film's night was lifted and its camera steadied.** New profile signal `finished_footage` (already cut, or a
   soundtrack under a voice in a square or landscape picture); the enhancement stage then defaults to no exposure
   correction and no steadying (preset and brief still win); the look and the sound chain still apply.
9. **QA blamed the grade for the film's own light.** Grade seams now measure the source at the cut and pass a step
   the footage makes itself; change density and retention count the footage's light changes (`annotate_light`).
10. **Speech design never designed on a framed card.** A framed shot is no longer treated as a composed layout whose
    graphic owns the free space.

## Nani end-to-end

Clean re-edit from `raw/` on the latest pipeline (caption fixes the creator confirmed on 2026-12-20 re-applied, the
Phrase Map reviewed). Result: framed card chosen automatically, calm-story preset, glow captions, two word graphics,
the chant uncaptioned, no correction or steadying on the film. QA: needs review, no failures (change density warns:
one visual change from 10 to 20 s; speech design stands aside with only one confident design).

Still open, not fixed here: automatic graphics on a framed card can only use the small stage above it (the
"Gang Leader" kinetic text was dropped for lack of room); a framed card ignores segment zoom, so pacing's punch-in
on a framed segment does nothing (frame review: a slow push on the 6 s chant would clear the change-density warning);
the two word graphics placed above the card touch the top of the safe zone; the night scene is now as dark as the
film made it (a face-only lift would be a creative choice, not a correction).
