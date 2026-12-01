# Creative direction: the look every final export aims for

**Primary creative reference: https://santoshclaudeskill.pages.dev/** ("Editor Skill" by Santosh, @mp4santosh).
Set by the creator on 2026-11-30: the finished reels from this pipeline should follow its editing style, visual
aesthetic and presentation. It is a paid product's page: we study it for taste, we never copy its code, assets,
footage or exact designs ("inspired by, never a copy", as the page itself says of references).

Read this before choosing a look, writing a preset, building an insert template or reviewing a demo.

## What the reference does (studied 2026-11-30: page text, CSS tokens, frames of its example edits)

| Area | Reference | How we do it |
|---|---|---|
| Captions | SF Pro, 2 words at a time, small, white, sentence case, no heavy outline | `editorial` preset: Inter SemiBold (SF Pro is Apple-licensed), 1-2 words, `as-spoken`, soft shadow, `#F4F4F5` |
| Accent | one purple beat when the point lands; brand `#491AB1`, light `#7B5CFF` | caption accent `#9F87FF` (lifted for contrast on video); `#491AB1` for chips, cards and beats, never caption text |
| Big type | giant bold words and numbers behind the speaker's head ("Claude Editing", most used look) | built (Phase 7): `behind` inserts with the `behind-word` template, matted with RVM; one short word, on a 1.0x shot |
| Full-screen cards | light grey paper, black bold lowercase word, small purple sparkles; "editorial serif moments" | insert templates (follow-up): paper `#E6E6E3`, ink `#0B0B0C`, Instrument Serif italic for one emphasised word |
| Spec chips | numbers flying in as chips while talking ("30fps", purple tile) | insert template `spec-chip` (follow-up) |
| Pacing | "cut every pause and breath", "graphics land on the word" | word-ID cuts and inserts already land on words; `editorial` pause cuts at 120-200 ms |
| Zoom | "Zoom in 104%" | `editorial` punch-in 1.04-1.08 |
| Sound | "music 18 dB under the voice", "a sound on every move" | Phase 6 (SFX cue sheet, music gate, mix at -18 dB) |
| Workflow | send 3-4 loved reels, it learns the taste; nothing exports without your OK | Reference Intelligence (Phase 5) + approval gate (Phase 1-3): same idea, already ours |
| Page system | background `#0B0B0C`, text `#F4F4F5` / 66% / 42%, SF Pro 600 with tight tracking, SF Mono labels, ease `cubic-bezier(.22,1,.36,1)` | use these tokens in insert templates and any review page |

## What the 3 reference cards added (library/refs/santosh-*.md)

- Hook: one uncut opening shot carried by one-word caps cards beside the face (LOOK / THE / SAME), last word larger.
- Body: each claim backed by a full-screen paper-grey card with one purple accent, then a hard cut back to the face, about 2.5 s shots.
- Captions: two layers: big caps hook words vs small sentence-case running captions with one tinted key word.

## Rules for our output

1. **Our hard rules win over the reference.** Its signature look puts big type "over my face"; ours never puts an
   insert or caption on a face. Big type goes behind the head (Phase 7 matte) or on a full-screen card.
2. Captions stay inside the platform safe zone and pass QA contrast; the purple accent must stay readable.
3. Licence-clean only: OFL fonts (Inter, Instrument Serif, Noto Sans Telugu), our own templates, no assets from the
   reference site in the repo or in any output.
4. Telugu and English captions share one weight and colour system (Noto Sans Telugu SemiBold beside Inter SemiBold).
5. Restraint: one bold idea per beat, one accent colour, a graphic only when a word earns it.

## Gaps between our output today and the reference (tracked in docs/phases.md)

- Insert templates: hook title card, numbered section chip (`01 · MONO AUDIO`), UI breadcrumb / spec chip.
- `suppress_during_inserts`: hide captions while a full-width card is on screen.
- Music bed at -18 dB and a sound on every move: Phase 6.

## Adaptive, never fixed (creator's direction, 2026-12-02)

The effects and graphics that hold or touch the speaker's video must feel like one composition. Shape, layout,
proportion, motion, transition, colour and type are **chosen per video** from its subject, motion, words and colour.
Examples the creator gives are principles to generalise, not specs to copy. Where code makes a creative choice, it
measures or scores; it does not pick a constant:

| Choice | Decided by |
|---|---|
| Theme colour, deep tone, card surface, ink | `reels look`: candidate hues around the wheel scored for contrast on the caption band, distance from the subject's own colours, and harmony with the footage temperature (cool footage → warm accent and the reverse). A brand colour in the brief or preset is a preference, not an override |
| Vignette and grade | `reels look`: a bounded vignette only when the frame edges are as bright as the subject (flat light pulls the eye nowhere); a gentle lift or calm, never a "look" filter |
| Key-word treatment in captions | the script: an italic serif accent word for Latin text (English, Tenglish), a colour accent for Telugu script (no italic Telugu face exists); a tag (boxed label) only for a warning beat |
| Which device appears | `reels devices`: what is said (a number of steps, a setting toggled, a battery draining, a follow ask) |
| Where it sits | the face rule and the free space (`free_spot`), each template's natural zone (above the head, chest, caption band, full card) |
| Transition at a jump | the beat: an eased glide on continuous speech, a hard cut on a jump, a flash of the theme colour into a new chapter |

## What the creator's own edit teaches (my-first-reel/raw/My_Editing_ideas_on_original_video.mp4, studied 2026-12-02)

The creator edited the same footage by hand. Principles drawn from it (not a template; each became an adaptive
device in `library/devices.yaml`):

1. **A topic header holds the promise.** The hook's number and noun ("3 SETTINGS") stay pinned above the head in the
   intro and return at the end: a bookend that tells the viewer where they are.
2. **Kinetic words swap on the spoken word.** "mee daggara VIVO / REDMI": a small serif lead with one big word that
   changes each time a new name is said. Names and brands land on screen exactly when spoken.
3. **Chapters are announced, then tracked.** A chapter card (speaker blurred behind, "Step" in serif, a big numeral
   in the theme colour, progress pills 01 02 03, a spaced label), then a quiet breadcrumb ("01 // LOUDER SOUND") for
   the rest of the chapter.
4. **Props make the words visible.** A volume slider fills to 100% on "volume full", a waveform when sound is heard,
   a battery drains from 80% to 19%, Wi-Fi and Bluetooth tiles switch off with a slash, like and save buttons fill
   when asked. Each prop sits on the chest, never the face, and moves on its word.
5. **Show the steps, do not just say them.** A themed full-screen surface holds a UI panel (settings rows, a search
   field, a toggle) and a cursor performs each spoken step on its word. The running captions move up and become the
   panel's heading instead of vanishing.
6. **Social proof is a little interaction.** A profile pill with the handle; a cursor taps Follow and it becomes
   "Following ✓".
7. **A recap closes the list.** Checked items stack one by one at the end, then the topic header returns.
8. **One theme colour carries everything.** Numerals, chips, toggles, the card surface and the caption accent share
   one hue, picked against cool grey footage (orange there) and graded with a vignette so the face leads.
9. **Type has roles.** A heavy condensed display for headers and numerals, a clean sans for UI and captions, an
   italic serif for the one emphasised word, a spaced mono-like label for breadcrumbs.
10. **Transitions belong to the story.** Cards enter with a blur from the speaker, chapters change with a flash or a
    whip of the theme colour, continuous speech never shows a seam.
