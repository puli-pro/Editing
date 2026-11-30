---
name: reels-style
description: Defines and applies the look of a 9:16 reel for any language or footage: presets (Clean Punch, later High-Energy and Calm Story), caption mode (Telugu script, mixed English words, Tenglish, English), fonts, colours, accent word, backing box, punch-in rhythm, and later animated inserts and reference-reel analysis. Use when the user asks for a style, preset, font, caption colour or size, "make it more energetic or calmer", a title or motion graphic, or to match another reel's look, even when the user only says 'make it pop' or 'more like X'. Not for cutting, take selection, or fixing a draft's timing or wording (reels-plan, reels-edit).
---

# reels-style

## Hard rules (read first)
1. **Never run `reels approve`, never touch `approved.json`.**
2. **A preset change after approval changes the final render without changing `edit_plan.json`'s hash** (presets are separate files). Always tell the user: "This changes the look of what you approved; watch a new draft and approve again." Plan-level looks (`captions.mode`, `words_per_card`, `zoom`) void approval too.
3. Edit looks only in `presets/*.yaml` or the plan's caption fields. A new preset stays `status: draft` until the user approves it on a real draft.
4. Fonts, sounds, music: each needs a row in its folder's `LICENSES.csv` and an OFL or permissive licence. No GPL or non-commercial assets in the repo.
5. Captions stay inside the platform safe zone with enough contrast: verify with `reels qa`, not by eye alone.
6. Restraint: one change per idea change. Do not stack effects.

## What exists now
- **Preset `clean-punch`**: hook by 0.3 s, punch-in 1.10-1.20 alternating on idea changes, 1-3 upper-case word cards, spoken word in `#FFD400`, white text with black stroke, lower third. Montserrat ExtraBold (Latin), Noto Sans Telugu Bold.
- **Caption modes** (plan `captions.mode`): `te-mixed`, `tenglish`, `te-script`, `english`. Parameters: [references/captions.md](references/captions.md).
- **Backing box** for low contrast comes from `reels qa --fix`, never by hand.

## Script and language limits (check before promising a look)
| Captions in | Status |
|---|---|
| Latin (English, Tenglish) | Montserrat ExtraBold: works |
| Telugu script | Noto Sans Telugu Bold with the complex shaper: works |
| Devanagari (Hindi) and any other script | **No bundled font, so not supported.** Adding one needs an OFL font file, its licence text, a `LICENSES.csv` row, a style in `captions_ass.py` and a golden shaping test: a Phase 5 task, not a quick tweak |

## Not built yet (say so, do not fake it)
High-Energy and Calm Story presets, HyperFrames inserts, SFX (Phases 5-6); `reels refs` reference analysis (Phase 5); background cutout (Phase 7). Those commands exit with code 2 and name their phase.

## Steps
1. Read the brief (`tone`, `goal`) and `presets/`. Ask only what changes the look.
2. Map the request to one parameter in [references/captions.md](references/captions.md). Change the fewest values.
3. `uv run reels plan validate <slug>`, `uv run reels render <slug> --draft`, `uv run reels qa <slug> --fix --no-drift`, then `frame-qa` on the sheet.
4. Report the parameter, old and new value, QA result and draft path. Ask the user to watch and approve.
