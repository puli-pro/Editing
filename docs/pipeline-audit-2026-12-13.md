# End-to-end pipeline audit: is it complete, accurate and consistent?

Date 2026-12-13, `main` after Phase 19. Method: every stage traced in the code, then run on real footage
(`video-2`, 51.7 s Telugu-English tutorial with a music bed) in scratch copies. No pipeline code was changed and no
video was rendered. The approved project was only read.

Status after Phase 19.5 (same day): findings 1, 2, 3 and 7 are addressed (`plan/fingerprints.py`, `reels plan build`); 4 partly (near misses reported at ingest, `asr-fix` runs first in the build); 5 partly (`beats` is a view of `visuals`); 6 and 8 are open. 2026-12-14: finding 6 is addressed (`plan/brief_check.py`, brief signals in the profile, `story.apply_brief`). The text below is the audit as written.

## Verdict

The measuring and rendering parts are sound. The pipeline is **not yet consistent or self-checking between stages**.
The same footage can give a different plan, stages can use each other's out-of-date output without saying so, and
speech-recognition mistakes can reach the screen. Each is shown below by a test, not by reading the code alone.

| Question | Answer |
|---|---|
| Is the video's context captured? | Partly. Timing, faces, hands, loudness and audio condition: yes. Words: often wrong for English terms inside Telugu. Meaning: only as far as cue words go, until Claude reviews it |
| Does each stage pass on what the next needs? | Mostly, but nothing checks that what is passed is current |
| Is anything critical lost? | Yes: caption fixes arrive after the graphics are planned; some of the brief is never read |
| Consistent results? | Rendering and analysis: yes. Planning: no (see 1 and 2) |
| Does the output keep the intent? | The speech and cut do. Text on screen does not always |

## Findings, most serious first

### 1. A re-transcription silently moves every cut (critical)
Plans point at word IDs (`w_0042`), numbered in order. One word split or added renumbers everything after it.
Test: split one early word in two, then validate the unchanged plan: **0 errors, "valid"**, the third segment now
starts on a different word and the reel is 0.4 s shorter. `approved.json` hashes only `edit_plan.json` and the preset,
so an approval survives it and `--final` would render cuts you never saw. Triggers: a new glossary name, a model
update, an added take, `ingest --force`.
**Fix:** store the hash of `words.json` in the plan and in `approved.json`; refuse to render on a mismatch.

### 2. The same commands give a different plan the second time (critical for consistency)
`visuals`, `pacing` and `layouts` each read what the others wrote. Run once: the first graphic starts at `w_0019`.
Run again on the same footage: `w_0025` ("moved 1.7 s to clear the punch at 6.3 s", a punch that `pacing` added after
`visuals` ran). From the second pass on, it stays the same.
**Fix:** one `reels plan build` command that runs the stages in a fixed order until nothing changes (with a limit),
and a test that running it twice gives byte-identical output.

### 3. An out-of-date graphic is used without warning (critical)
A graphic is a video file made by `reels insert`. When the plan's text for it changes, the old file stays. Seen: the
plan asks for four rows (`App, Credit, Tuition, Option`); the file on disk was built with three; `plan validate` says
**valid**. The check only asks whether the file exists. The draft would show the old text, and approval would not
notice.
**Fix:** save a fingerprint of the data beside each insert (the cache already computes one) and fail validation when
it differs.

### 4. Speech-recognition errors reach the screen (high)
- The approved Video_2 final burns in "మన్షీ transfer" (money), "డిస్కోన్" (discount), "నెక్ట్" (next) and
  "హౌసిన్ app". It was approved before `asr-fix` existed.
- `asr-fix` today finds 11 sure fixes and 14 questions on this clip, but it is step 12 of the planning skill, after
  the story and the graphics (step 9). Graphics built then carry the uncorrected words: the automatic plan put
  "Zero పర్సన్ కన్విన్సింగ్ fee" and the label "డిస్కోన్" into two graphics.
- Automatic tap rows take any nearby noun: `App`, `Credit`, `Option` are not menu items on any screen.
- Every word scores 0.6 or higher (median 0.97), including the wrong ones, so the "low confidence" marker in
  `takes_packed.md` never fires and gives Claude no warning.
**Fix:** run `asr-fix` straight after ingest; refuse to plan graphics over unanswered words; check every on-screen
string against the corrected transcript in QA; do not rely on the model's confidence.

### 5. Claude's judgement is not recorded in a repeatable way (high)
Takes, cuts, hook, story review and hand-written graphics are decided by Claude in the session. That is intended, but
two sessions on one video can make two different reels, and nothing compares them. The automatic chain also has two
picture planners (`beats`, step 9, and `visuals`) that disagree: on this clip `beats` draws a flow diagram where
`visuals` chooses a B-roll clip.
**Fix:** retire `beats` or make it a view of `visuals`; keep a reviewed plan as the golden result for two or three
clips and compare every pipeline change against it.

### 6. Part of the brief is never read (medium)
`audience`, `tone`, `must_keep`, `call_to_action` and `rights` are read by no code; `must_keep`, `audience` and
`call_to_action` are not mentioned by any skill either. A line you mark "must keep" can be cut with no warning.
**Fix:** make `plan validate` fail when a `must_keep` line is outside every segment; give the other fields to the story
stage or remove them from the template.

### 7. Settings outside the approval can change a final (medium)
The render reads `learnings/glossary.yaml` (caption spelling), the brief (caption mode, language, handle), the insert
files and the pipeline code. None is covered by the approval hash, so a `reels learn` between approval and `--final`
can change captions.
**Fix:** hash what the render reads into `approved.json`, or store the final caption file at approval and compare.

### 8. Meaning worth your decision (medium)
The only words cut from Video_2 are w_0047-0052, "ఈ యాప్ లింగ్ నంబ్ అయిలో ఉంది", recorded in `plan.md` as "an
unclear aside about a link". It sounds like "this app's link is in ...". If so, the viewer lost where to get the app.

## What works

| Stage | Result |
|---|---|
| Ingest: probe, silences, music-bed detection | Correct on this clip; music bed found and pause-cutting switched off |
| Faces and eyes | Present in 100% of sampled frames; crop geometry matched rendered pixels in the Phase 19 audit |
| Prosody, story draft, profile, techniques | Saved files byte-identical on a repeat run. The sound report moved one cue (6.15 s to 7.84 s) only because the plan under it changed (finding 2) |
| Render | Two renders of one plan: audio sample-identical (Phase 19 audit) |
| Approval gate | Refuses a changed plan or preset |
| Intent | One aside cut; order and every step of the tutorial kept |

## Transcription repeatability and speed
Three fresh transcriptions of the same file gave identical words, timings, faces and diagnostics, so the model is not a
source of variation on this machine. The wrong words are wrong the same way every time. Run time for the 51.7 s clip
varied widely: 492 s, 573 s and 131 s. I did not find the cause; another program was also using the GPU during the
second run.

## Not tested
Only one video, one speaker, one language pair: the other projects were not run through this audit. HyperFrames
insert repeatability, and whether two Claude sessions plan the same clip alike, were not measured. The B-roll clip the
planner picked here is a test stand-in cut from the same footage (matched on the tag "transfer"), so B-roll relevance
is untested.

## Suggested order of work
1. Findings 1 and 3: fingerprints for the transcript and for graphics (small, closes the silent failures).
2. Finding 4: move `asr-fix` ahead of planning and add the on-screen text check.
3. Finding 2: one build command with a run-it-twice test.
4. Findings 6 and 7.
5. Finding 5, then prove it on two unseen clips.
