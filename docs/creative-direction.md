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
| Big type | giant bold words and numbers behind the speaker's head ("Claude Editing", most used look) | needs a matte: Phase 7 (windowed cutout). Until then, big type only on full-screen cards, never over the face |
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
- Text behind the head: Phase 7 matte.
- Music bed at -18 dB and a sound on every move: Phase 6.
