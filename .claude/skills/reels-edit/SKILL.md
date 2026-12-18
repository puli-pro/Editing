---
name: reels-edit
description: Revises, checks and finishes any reel that already has an edit_plan.json and a draft (any language, length or source), using the `reels` CLI. Turns the user's notes ("tighten the hook", "caption says cloud, should be Claude", "cut the follow ask", "too long") into minimal edit_plan diffs, re-validates, re-drafts, runs QA and the frame-qa review, and hands the final render to the user for approval. Use when the user gives feedback on a draft, asks to trim, recaption, fix, re-render, run QA, review the draft, or export the final, even when the user only says 'it's too long' or 'looks off'. Not for ingesting new footage or picking takes (reels-plan) and not for looks, presets or fonts (reels-style).
---

# reels-edit

## Hard rules (read first)
1. **Never run `reels approve`, never create, edit or delete `approved.json`.** The user runs `uv run reels approve <slug>` in their own terminal. Never type it through a terminal tool.
2. **`render --final` only after the user says they approved.** The CLI and hook refuse otherwise; do not try to get around them.
3. Segments are word ranges. Never write seconds into `edit_plan.json`. Never edit `analysis/words.json`.
4. Caption text fixes go in `word_overrides` with `was` copied from words.json (never retyped). Write only fixes the user confirmed or wrote themselves, plus `"auto": true` fixes from `reels asr-fix --apply` (listed for veto).
5. Mechanical QA fixes go only through `reels qa --fix` (qa_patch.json). Anything creative is a plan change.
6. Any change to `edit_plan.json` voids the approval and the QA patch. Say so every time, plainly.
7. Never open `qa/sheet.jpg` or frames in the main conversation. Use the `frame-qa` subagent.
8. Say what failed and what was not checked. Never hide a QA failure.
9. **Pipeline first, not just the video.** Any correction or input from the creator must go into the pipeline (code, rules, presets, templates, skills) or into the learning we have built (`reels learn` → glossary and LESSONS.md, `reels techniques rate` → technique stats, the technique library and relations), not only into one video's plan. Fix the video too, but the fix that matters is the one every future video inherits. For every note, say where it went: the pipeline change (file) or the learning (`reels learn`, `reels techniques rate`).

## Steps
1. **Read state.** `uv run reels status <slug>` first (what changed, what is stale, what waits for the creator). Then `projects/<slug>/plan.md` (the user annotates it with marks and notes), `edit_plan.json`, `qa/qa_report.json`.
2. **Turn each note into the smallest plan diff** using [references/revision-notes.md](references/revision-notes.md). One note, one change. If a note is ambiguous (which line? which take?), ask one short question instead of guessing.
3. **Validate.** `uv run reels plan validate <slug>`. Read the printed text of every changed segment; wrong text means a wrong word ID. Repeat until `plan is valid` with no new warnings.
4. **Draft.** `uv run reels render <slug> --draft` (always allowed).
5. **QA.** `uv run reels qa <slug> --fix` (story and motion findings also go to `analysis/qa_constraints.json`: `uv run reels plan build <slug>` acts on the ones the planners can fix, then draft again; the rest are yours to judge); while iterating add `--no-drift` (skips the 2-3 min re-transcription) and run the full check once before handing over. What each failure means: [references/qa-checklist.md](references/qa-checklist.md).
6. **Frame review.** Run `uv run reels techniques check <slug>` first (it refreshes `qa/visual_checklist.md`, the
   lines frame-qa judges for the techniques this plan uses). Start `frame-qa` (if unavailable: a general-purpose subagent with `model: haiku` told to follow `.claude/agents/frame-qa.md`) on `qa/sheet.jpg`. Apply its smallest fixes to the plan, then repeat from step 3. At most 2 loops, then report what is left.
6b. **Record the evaluation.** After the frame review: `uv run reels techniques rate <slug> --source review
   --good <ids that passed their checklist lines> --bad <ids that failed>`; when the creator gives a verdict, rate
   again with `--source human` (and `--recipe good|bad` for the combination). Never rate what nobody evaluated.
7. **Report in four lines:** what changed (segment ids and why), new length, QA result (the one number that matters), draft path.
8. **Hand over.** Ask the user to watch the draft, confirm any caption fixes, and either send notes or run in their own terminal `uv run reels approve <slug>` (if they ask Claude to run it: the hook refuses by design; prepare everything and ask them to run it).
9. **Finish (after the user approved).** `uv run reels render <slug> --final`, `uv run reels qa <slug>` (full, with sync), `uv run reels cover <slug> --text "<hook line>" --emph <word>`, `uv run reels golden snapshot <slug>`, `uv run reels learn <slug>`, `uv run reels clean <slug>`; send the final and the cover; ask for their verdict and record it with `reels techniques rate --source human`.

## Different footage, same loop
- Source softness, wrong person framed, no-face crops and language limits come from the footage, not from your change: report them as facts and offer the plan-level option (lower `zoom`, set `center`, caption mode), never silently "fix" them.
- Some checks pass vacuously: with no face found, `face overlap` reports pass with "0 face samples checked". Read that count and say the check proved nothing.
- If a note needs something not built (a new preset, an insert, a Devanagari caption font), say which phase builds it. Do not approximate it.

## Speed
A one-line note should reach a new draft in under 2 minutes: validate plus draft render is about 15 s; keep `--no-drift` while iterating. Re-ingest only if the takes or the brief's language or glossary changed (otherwise it is a cache hit).

## Not mine
New footage, take choice, hook and story shape: **reels-plan**. Presets, caption fonts and colours, inserts: **reels-style**.
