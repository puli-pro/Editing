---
name: reels-plan
description: Plans a 9:16 reel (Instagram Reels, YouTube Shorts) from ANY speech footage: phone talking head, retakes, one long take, interview or podcast clip, screen recording with voice-over, landscape or 1080p source, English, Telugu, Tenglish or Hindi. Runs `reels ingest`, reads the packed transcript, picks the best take of each line, shapes the hook and beats, reviews caption spelling, and writes plan.md plus an edit_plan.json anchored to word IDs, then renders the first draft. Use whenever the user drops new footage, takes or a clip, or asks to plan, cut, trim, pick takes, find the hook, or turn a video into a reel or short, even if they never say 'plan'. Stops at the first draft; feedback and revisions belong to reels-edit; looks, presets and effects belong to reels-style.
---

# reels-plan

## Hard rules (read first)
1. **Never run `reels approve`, and never create, edit or delete `approved.json`.** The user runs `uv run reels approve <slug>` in their own terminal. Do not use any terminal tool to type it for them.
2. Segments are word ranges (`from_word`, `to_word`). Never write seconds into `edit_plan.json`.
3. Never edit `analysis/words.json`. Fix caption text with `word_overrides`, recording what it replaced:
   `"w_0042": {"text": "Claude", "was": "cloud"}`. Only write overrides the user confirmed.
4. Every segment needs a `reason` the user can read in one breath.
5. Read `takes_packed.md`. Do not open `words.json` whole; use `reels captions` for word-level detail.
6. Never assume the footage matches the last project. Classify it first ([references/footage-situations.md](references/footage-situations.md)) and tell the user about anything the tool cannot do (for example Hindi captions) before spending time on it.

The finished look follows `docs/creative-direction.md` (reference: https://santoshclaudeskill.pages.dev/): cut every breath, 1-2 word captions, graphics land on the word.

## Steps
0. **Guard.** Claude Code must be started in the repo folder, or the approval hook, rules and `frame-qa` do not load.
   If unsure, run `uv run reels doctor` and check the `claude guard` line.
0b. **Lessons.** Read `learnings/LESSONS.md` (rules from the creator's past corrections) and apply every one that
   fits this footage; name the ones you applied in plan.md. `reels captions` (step 9) marks words fixed before as KNOWN.
1. **Project.** If `projects/<slug>/` does not exist, run `uv run reels new <slug>` and ask the user to copy the takes into `raw/`. Read `brief.yaml`. Ask only about blanks that change the cut: goal, target length, must-keep lines. Leave `speech_language` blank to let ingest detect it.
2. **Ingest.** `uv run reels ingest <slug>`. Re-running with unchanged takes is a cache hit. Use `--force` only if the brief's language or glossary changed.
3. **Classify and read.** Compare `analysis/probe.json`, `diagnostics.json` and the take headers in `analysis/takes_packed.md` with [references/footage-situations.md](references/footage-situations.md): language, aspect ratio and resolution, face or no face, one take or many, music bed, several speakers, length. Write the findings in plan.md's first lines. Then read `analysis/takes_packed.md`. ‹n› marks word `w_{n:04d}` (every 3rd word). ‖x is a pause. `word?` means low confidence. Read the `Audio:` and `Untranscribed speech` lines first:
   - **Music bed**: there are no pauses to trim and any cut also cuts the music. Prefer contiguous segments and cuts at sentence ends.
   - **Untranscribed speech**: real words the model missed. Keep that stretch inside a segment (the audio is kept), list it in plan.md and ask the user for the words.
4. **Pick takes** (see [references/take-selection.md](references/take-selection.md)):
   - For each line, keep the **last complete, clean** take. A flub, restart, "sorry" or `word?` cluster means an earlier take is bad.
   - Cut dead air and filler between lines; never cut inside a word (word ranges guarantee this).
5. **Shape the story.** The hook's first word plays within 0.3 s. Then build, payoff, and a loop or call-to-action ending. Drop lines that repeat a point. Aim inside the brief's `target_seconds` (15-60 s).
6. **Pace it.** Something must change every 2.5-4 s and no frame may hold longer than the preset's limit (8 s).
   Split long passages into segments at sentence breaks and alternate `zoom` 1.0 / 1.10-1.20 on **idea changes**.
   Consecutive segments keep all audio between them, so splitting is free.
5b. **Retrieve techniques**: `uv run reels techniques select <slug>` profiles the video (`analysis/profile.json`)
   and writes `analysis/techniques.md`: only the techniques this video's signals earn, best evidence first, one per
   slot, no conflicts, inside a density budget, judged as a combination against this footage (energy, attention,
   register, motion consistency), each with how to apply it and why. Plan from this recipe. Depart
   from it only with a reason in plan.md (the footage shows something the signals missed). Search more with
   `uv run reels techniques search <words> --for <slug>`.
   Then `uv run reels techniques blueprint <slug>` (`analysis/blueprint.md`): for each chosen technique the best
   recipe atom for this video (parameters to adapt, from which reference), the word windows where it can land, and
   the relations that justify the combination with their basis (validated > observed > curated > predicted).
   Write the plan from the blueprint; adapt parameters to this footage, never copy reference seconds.
6a. **Direct it**: `uv run reels moments <slug>` and choose the beats (`moments`), cards with `"pip": true`, and the
   look is measured by the render (`reels look`). See [references/creative-pass.md](references/creative-pass.md) 4b-4c.
6c. **Devices**: `uv run reels devices <slug>` lists what the words earn (topic header, chapter cards, props such as a
   filling volume bar or flipping Wi-Fi switch, a UI demo of spoken steps, a recap, a follow pill, and the 8 built
   `kinetic-text` treatments). `reels techniques select` also picks at most one kinetic animation from `library/techniques/text_animations.yaml`
   (`slot: text.animation`) matching footage energy, register, and `latin_only` script safety (character-splitting effects
   such as `typewriter` and `tracking-expand` are blocked on Telugu script). Choose few, as an editor would: one device on
   screen at a time, one per idea, each landing on its word. Write each as an insert with `template` and `data`
   (`effect`/`text`/`emph`/`words` + word IDs in `at`), then build it with `uv run reels insert <slug> <id>` only when
   the user asks for a render. Rules and data shapes: `library/devices.yaml`; kinetic text rules: `library/techniques/text_animations.yaml`
   and creative-pass.md section 4d.
6b. **Creative pass** ([references/creative-pass.md](references/creative-pass.md)): hook on screen within 1 s
   (a `hook-card` or the first caption) stating the payoff; length 30-45 s for tips; one `section-card` per numbered
   item; one key word per caption card (`captions.emphasis` where the automatic pick is wrong); a sound cue only on
   a payoff word; one ask at the end. Plan these inserts and cues now, in the same edit_plan.json.
7. **Write two files** in the project folder:
   - `edit_plan.json`, exactly as in [references/edit-plan-schema.md](references/edit-plan-schema.md).
   - `plan.md`: one line per segment with the spoken text and its reason, then the total length and anything you were unsure about.
8. **Validate.** `uv run reels techniques check <slug>` (does the combination hold together: conflicts, density,
   one ask, bookends, contrast; writes `qa/visual_checklist.md` for the frame review), then `uv run reels plan validate <slug>`. It prints the exact text each segment resolves to and warns about pacing and a slow hook. Wrong text means a wrong word ID. Fix and re-run until it says `plan is valid` with no pacing warnings.
9. **Review captions.** `uv run reels captions <slug>` lists every caption word with its ID and flags (LOW confidence,
   LONG = stretched over missed speech, EN = shown in English). From context, find words that are misheard
   (for example English words written phonetically in Telugu script, such as ఫసరింగ్ for "first setting", or any name or brand).
   Put a table of proposed fixes (`w_id: was -> text`) in plan.md and ask the user to confirm before writing any override.
   Copy `was` from words.json, never retype it. Use English spelling for English words in te-mixed/tenglish.
   Any plan change sets the old qa_patch aside, so run step 10 again after writing overrides.
10. **First draft.** `uv run reels render <slug> --draft`, then `uv run reels qa <slug> --fix` and `frame-qa` on
    `qa/sheet.jpg`. Reading QA results and fixing them is the **reels-edit** skill's job. Tell the user the draft path,
    the QA result and the verdict. Never hide a failure.
11. **Stop.** Ask the user to watch the draft. From here **reels-edit** owns notes, re-renders and the final. Only the
    user approves, in their own terminal: `uv run reels approve <slug>`. Never run it for them.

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
