---
name: reels-plan
description: Plans a 9:16 talking-head reel (Instagram Reels, YouTube Shorts) from raw takes. Runs `reels ingest`, reads the packed transcript, picks the best take of each line, shapes the hook and beats, reviews caption spelling, and writes plan.md plus an edit_plan.json anchored to word IDs, then renders a draft for review. Use when the user drops new footage or takes, asks to plan, cut, pick takes, find the hook, or turn clips into a reel. Stops before the final render; the user approves. Not for styling presets or effects.
---

# reels-plan

## Hard rules (read first)
1. **Never run `reels approve`, and never create, edit or delete `approved.json`.** The user runs `uv run reels approve <slug>` in their own terminal. Do not use any terminal tool to type it for them.
2. Segments are word ranges (`from_word`, `to_word`). Never write seconds into `edit_plan.json`.
3. Never edit `analysis/words.json`. Fix caption text with `word_overrides`, recording what it replaced:
   `"w_0042": {"text": "Claude", "was": "cloud"}`. Only write overrides the user confirmed.
4. Every segment needs a `reason` the user can read in one breath.
5. Read `takes_packed.md`. Do not open `words.json` whole; use `reels captions` for word-level detail.

## Steps
0. **Guard.** Claude Code must be started in the repo folder, or the approval hook, rules and `frame-qa` do not load.
   If unsure, run `uv run reels doctor` and check the `claude guard` line.
1. **Project.** If `projects/<slug>/` does not exist, run `uv run reels new <slug>` and ask the user to copy the takes into `raw/`. Read `brief.yaml`. Ask only about blanks that change the cut: goal, target length, must-keep lines. Leave `speech_language` blank to let ingest detect it.
2. **Ingest.** `uv run reels ingest <slug>`. Re-running with unchanged takes is a cache hit. Use `--force` only if the brief's language or glossary changed.
3. **Read** `analysis/takes_packed.md`. ‹n› marks word `w_{n:04d}` (every 3rd word). ‖x is a pause. `word?` means low confidence. Read the `Audio:` and `Untranscribed speech` lines first:
   - **Music bed**: there are no pauses to trim and any cut also cuts the music. Prefer contiguous segments and cuts at sentence ends.
   - **Untranscribed speech**: real words the model missed. Keep that stretch inside a segment (the audio is kept), list it in plan.md and ask the user for the words.
4. **Pick takes** (see [references/take-selection.md](references/take-selection.md)):
   - For each line, keep the **last complete, clean** take. A flub, restart, "sorry" or `word?` cluster means an earlier take is bad.
   - Cut dead air and filler between lines; never cut inside a word (word ranges guarantee this).
5. **Shape the story.** The hook's first word plays within 0.3 s. Then build, payoff, and a loop or call-to-action ending. Drop lines that repeat a point. Aim inside the brief's `target_seconds` (15-60 s).
6. **Pace it.** Something must change every 2.5-4 s and no frame may hold longer than the preset's limit (8 s).
   Split long passages into segments at sentence breaks and alternate `zoom` 1.0 / 1.10-1.20 on **idea changes**.
   Consecutive segments keep all audio between them, so splitting is free.
7. **Write two files** in the project folder:
   - `edit_plan.json`, exactly as in [references/edit-plan-schema.md](references/edit-plan-schema.md).
   - `plan.md`: one line per segment with the spoken text and its reason, then the total length and anything you were unsure about.
8. **Validate.** `uv run reels plan validate <slug>`. It prints the exact text each segment resolves to and warns about pacing and a slow hook. Wrong text means a wrong word ID. Fix and re-run until it says `plan is valid` with no pacing warnings.
9. **Review captions.** `uv run reels captions <slug>` lists every caption word with its ID and flags (LOW confidence,
   LONG = stretched over missed speech, EN = shown in English). From context, find words that are misheard
   (especially English tech words written phonetically in Telugu script, e.g. ఫసరింగ్ for "first setting").
   Put a table of proposed fixes (`w_id: was -> text`) in plan.md and ask the user to confirm before writing any override.
   Copy `was` from words.json, never retype it. Use English spelling for English words in te-mixed/tenglish.
   Any plan change sets the old qa_patch aside, so run step 10 again after writing overrides.
10. **Draft and check.** `uv run reels render <slug> --draft` (always allowed), then `uv run reels qa <slug> --fix`.
    It fixes mechanical problems itself (loudness, caption width, a backing box for low contrast) through qa_patch.json.
    If it still fails (caption over a face, sync), change the plan: less zoom or a `center` that puts the face higher.
    Then ask the `frame-qa` subagent to review `qa/sheet.jpg`. If it is not available in this session, start a
    general-purpose subagent with `model: haiku` and tell it to follow `.claude/agents/frame-qa.md`. Never open the
    sheet in the main conversation. Tell the user the draft path, the QA result and the verdict. Never hide a failure.
11. **Stop.** Ask the user to watch the draft and either give notes or run, in their own terminal:
    `uv run reels approve <slug>` then `uv run reels render <slug> --final`.
    If they give notes, change `edit_plan.json`, re-validate, re-draft. Any change after approval needs a new approval; that is expected.
    Afterwards, `uv run reels clean <slug>` removes old drafts.

## Captions and Telugu
- `captions.mode`: `te-mixed` (default for `te-en`: Telugu script, English loanwords in English),
  `tenglish` (default for `tenglish`: all Latin letters, "mee daggara vivo mobile ledante"), `te-script`
  (everything as spoken), or `english` (English speech only; there is no translation).
  The plan's mode wins, then the brief's `caption_mode`, then the language default.
- Telugu is transcribed by IndicWhisper in overlapping windows. Expect some wrong words: judge takes by timing and
  pauses too, and propose fixes in step 9 instead of guessing silently.
- Add names and brand words to the brief's `glossary`: they help transcription and te-mixed recognition.
- Framing follows the person talking in each segment automatically; set `center` only to override it.
- For real accuracy numbers, ask the user to correct `reference.txt` (`uv run reels reference init <slug>`), then
  `uv run reels reference score <slug>`.
