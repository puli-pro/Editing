---
name: reels-plan
description: Plans a 9:16 talking-head reel (Instagram Reels, YouTube Shorts) from raw takes. Runs `reels ingest`, reads the packed transcript, picks the best take of each line, shapes the hook and beats, and writes plan.md plus an edit_plan.json anchored to word IDs, then renders a draft for review. Use when the user drops new footage or takes, asks to plan, cut, pick takes, find the hook, or turn clips into a reel. Stops before the final render; the user approves. Not for styling presets or effects.
---

# reels-plan

## Hard rules (read first)
1. **Never run `reels approve`, and never create, edit or delete `approved.json`.** The user runs `uv run reels approve <slug>` in their own terminal. Do not use any terminal tool to type it for them.
2. Segments are word ranges (`from_word`, `to_word`). Never write seconds into `edit_plan.json`.
3. Never edit `analysis/words.json`. Fix caption text with `word_overrides`, recording what it replaced:
   `"w_0042": {"text": "Claude", "was": "cloud"}`.
4. Every segment needs a `reason` the user can read in one breath.
5. Read `takes_packed.md`. Do not open `words.json` whole; look up single IDs only when the markers are not enough.

## Steps
1. **Project.** If `projects/<slug>/` does not exist, run `uv run reels new <slug>` and ask the user to copy the takes into `raw/`. Read `brief.yaml`. Ask only about blanks that change the cut: goal, target length, must-keep lines, speech language.
2. **Ingest.** `uv run reels ingest <slug>`. Re-running with unchanged takes is a cache hit. Use `--force` only if the brief's language or glossary changed.
3. **Read** `analysis/takes_packed.md`. ‹n› marks word `w_{n:04d}` (every 3rd word). ‖x is a pause. `word?` means low confidence: a likely flub.
4. **Pick takes** (see [references/take-selection.md](references/take-selection.md)):
   - For each line, keep the **last complete, clean** take. A flub, restart, "sorry" or `word?` cluster means an earlier take is bad.
   - Cut dead air and filler between lines; never cut inside a word (word ranges guarantee this).
5. **Shape the story.** The hook's first word plays within 0.3 s. Then build, payoff, and a loop or call-to-action ending. Drop lines that repeat a point. Aim inside the brief's `target_seconds` (15-60 s).
6. **Punch-ins.** Alternate `zoom` 1.0 and 1.10-1.20 on **idea changes**, not on a timer. Something should change every 2.5-4 s. Max zoom is in the preset.
7. **Write two files** in the project folder:
   - `edit_plan.json`, exactly as in [references/edit-plan-schema.md](references/edit-plan-schema.md).
   - `plan.md`: one line per segment with the spoken text and its reason, then the total length and anything you were unsure about.
8. **Validate.** `uv run reels plan validate <slug>`. It prints the exact text each segment resolves to. Read it: wrong text means a wrong word ID. Fix and re-run until it says `plan is valid`.
9. **Draft and check.** `uv run reels render <slug> --draft` (always allowed), then `uv run reels qa <slug> --fix`.
   It fixes mechanical problems itself (loudness, caption width) through qa_patch.json. If it still fails
   (caption over a face, sync), change the plan: less zoom or a `center` that puts the face higher.
   Then ask the `frame-qa` subagent to review `qa/sheet.jpg`; never open the sheet in the main conversation.
   Tell the user the draft path, the QA result and frame-qa's verdict. Never hide a failure.
10. **Stop.** Ask the user to watch the draft and either give notes or run, in their own terminal:
    `uv run reels approve <slug>` then `uv run reels render <slug> --final`.
    If they give notes, change `edit_plan.json`, re-validate, re-draft. Any change after approval needs a new approval; that is expected.

## Captions and Telugu
- `captions.mode`: `te-script` (Telugu as spoken), `tenglish` (Telugu in Latin letters, e.g. namaskaaram), or
  `english` (English speech only; there is no translation). Default follows the brief's `speech_language`.
- Telugu is transcribed by a Telugu Whisper fine-tune (provisional). Expect some wrong words: judge takes by
  timing and pauses too, and list suspected caption fixes for the user instead of guessing.
- English words inside Telugu speech come out in Telugu script; in `tenglish` mode they come out phonetic
  (అప్లై -> aplai). Fix the ones that matter with `word_overrides`.
- Framing follows the person talking in each segment automatically; set `center` only to override it.
