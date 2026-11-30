---
name: reels-style
description: Defines and applies the look of a 9:16 reel for any language or footage: presets (Clean Punch, High-Energy, Calm Story), caption mode (Telugu script, mixed English words, Tenglish, English), fonts, colours, accent word, backing box, punch-in rhythm, animated inserts, slow push-in, and reference-reel analysis. Use when the user asks for a style, preset, font, caption colour or size, "make it more energetic or calmer", a title or motion graphic, or to match another reel's look, even when the user only says 'make it pop' or 'more like X'. Not for cutting, take selection, or fixing a draft's timing or wording (reels-plan, reels-edit).
---

# reels-style

## Hard rules (read first)
0. **Creative reference: https://santoshclaudeskill.pages.dev/** — every look aims at it; read `docs/creative-direction.md` first. The `editorial` preset is the default for new work. Our rules below win where they conflict.
1. **Never run `reels approve`, never touch `approved.json`.**
2. **Any look change after approval needs a new approval.** `reels approve` records the preset file's hash and `render --final` refuses if it changed; plan-level looks (`preset`, `captions.mode`, `words_per_card`, `zoom`) change the plan hash. Tell the user: "This changes the look of what you approved; watch a new draft and approve again." 
3. Edit looks only in `presets/*.yaml` or the plan's caption fields. A new preset stays `status: draft` until the user approves it on a real draft.
4. Fonts, sounds, music: each needs a row in its folder's `LICENSES.csv` and an OFL or permissive licence. No GPL or non-commercial assets in the repo.
5. Captions stay inside the platform safe zone with enough contrast: verify with `reels qa`, not by eye alone.
6. Restraint: one change per idea change. Do not stack effects.
7. **Inserts never cover a face or hair, on any video.** The render refuses an insert on a face and prints a free spot (x, y and, if needed, a smaller scale); QA re-checks it (`insert on face`). Never override this: if nothing fits, use shorter text, other words (a wider shot), or no insert.

## What exists now
- **Presets** (`presets/README.md` has the table): `clean-punch` (default: 1-3 upper-case words, pop, `#FFD400`), `high-energy` (1-2 larger words, hold ≤ 5 s, zoom 1.15-1.30, `#B6FF00`), `calm-story` (3-4 smaller words as spoken, no pop, hold ≤ 10 s, eased 8% push-in, `#FFB547`). All drafts.
- **Switching preset** = set the plan's `preset`. The look changes at once; the cut rhythm does not. Run `plan validate`: pacing warnings against the new hold limit mean the plan needs re-cutting (reels-edit) before the new preset really fits.
- **Caption modes** (plan `captions.mode`): `te-mixed`, `tenglish`, `te-script`, `english`. Parameters: [references/captions.md](references/captions.md).
- **Backing box** for low contrast comes from `reels qa --fix`, never by hand.
- **Inserts** (titles, follow buttons, app screens): any transparent video in the project's `inserts/` folder, placed with the plan's `inserts` list on word IDs (schema: reels-plan's `references/edit-plan-schema.md`). Validation checks the file exists, has alpha, is not invisible, and fits the frame; it warns outside the safe zone. Make one with `uv run reels insert <slug> <id> --template follow-cta --text "FOLLOW"` (HyperFrames, about 25 s) (add `--compact` beside a tight close-up: no icon, bigger words in a narrow gap) or delegate to the `insert-builder` subagent (one insert per spawn). Placement is measured on the painted pixels, not the transparent canvas.

## Script and language limits (check before promising a look)
| Captions in | Status |
|---|---|
| Latin (English, Tenglish) | Montserrat ExtraBold: works |
| Telugu script | Noto Sans Telugu Bold with the complex shaper: works |
| Devanagari (Hindi) and any other script | **No bundled font, so not supported.** Adding one needs an OFL font file, its licence text, a `LICENSES.csv` row, a style in `captions_ass.py` and a golden shaping test: a Phase 5 task, not a quick tweak |

## Not built yet (say so, do not fake it)
Slow push-in motion (Phase 5, later step), SFX (Phase 6); `reels refs` reference analysis (Phase 5); background cutout (Phase 7). Those commands exit with code 2 and name their phase.

## Steps
1. Read the brief (`tone`, `goal`) and `presets/`. Ask only what changes the look.
2. Map the request to one parameter in [references/captions.md](references/captions.md). Change the fewest values.
3. `uv run reels plan validate <slug>`, `uv run reels render <slug> --draft`, `uv run reels qa <slug> --fix --no-drift`, then `frame-qa` on the sheet.
4. Report the parameter, old and new value, QA result and draft path. Ask the user to watch and approve.
