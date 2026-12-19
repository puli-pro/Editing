# Test run: Kaggle story sample 18 (unseen scripted drama), 2026-12-19

Footage: InfoBay AI, English Vertical Storyline Video Dataset, sample 18 (Kaggle, CC BY 4.0, research and
educational samples; `library/resources/tools.yaml` `infobay-english-vertical-story-video`). 372 s, 720x1280 30 fps,
a finished multi-character micro-drama with its own camera cuts, grade and music bed. Project:
`projects/story-sample-18/` (gitignored). Sample 3 (28 s) was also ingested: music only, 0 words, not usable.
TikTok-10M (`tiktok-10m`) holds metadata and TikTok post URLs only; no video was fetched from it.

Result: a 59.2 s, 9-segment draft (`renders/draft/story-sample-18-20261219-234103.mp4`). QA release: blocked on one
check (captions on faces). Nothing approved or rendered final.

## Stage by stage

| Stage | Time | Result |
|---|---|---|
| ingest | 83 s | 646 words, 75 lines; music bed and 10 untranscribed stretches flagged correctly; faces in 66% of frames |
| playbook | 2 s | Guessed `podcast-interview-clip`; no format fits scripted drama, `personal-story` set by hand |
| look, techniques select | 10 s | Sensible theme; recipe includes tutorial devices (tap actions, chapter cards held off) |
| asr-fix, prosody | 3 s | No fixes; `plus -size` split by the ASR is not joined anywhere |
| story draft | 2 s | Weak: nodes split mid-line across speakers, 10 of 12 roles unsure, a payoff guessed as `metric`. Rewritten by hand (12 nodes, all `face_only`) |
| semantics | 2 s | Reviewed to `show: face` everywhere |
| plan build | 53 s first run (did not settle after 3 rounds), settled in 2 on the second |
| graphics | about 55 s each, 10 min for 11 | All 11 were word-swaps (`plan/wordplay.py`) |
| render | 22-48 s | First render refused: 10 of 11 graphics sat on faces. Kept one ("size") |
| qa | 27 s | See below |
| frame review | 31 s | Verdict fix: captions on two close-ups, faces cut at the frame edge on 3 frames, a 10.9 s hold (fixed by splitting the last segment) |

## Findings (pipeline, not this video)

1. **Wordplay ignores the review.** With every idea marked `show: face` and `face_only`, and `visual_overrides.json`
   `use: face`, the build still filled those ideas with word-swaps ("should / their", "named / after"). Overriding a
   kinetic-text pick only handed the slot to wordplay.
2. **Wordplay sets an unsure word large.** `big` (confidence 0.27, flagged LOW LONG) became a word-swap, against the
   module's own rule; for English every Latin word passes `_term`.
3. **Graphics are placed before free space is checked.** The face guard in the render caught all ten, but only after
   10 minutes of insert renders. The visuals planner should drop a graphic that has no free spot.
4. **Story draft assumes one speaker.** Node boundaries ignore speaker turns, so lines from two characters share a node.
5. **Source shot changes are unknown.** Ingest, pacing and QA do not measure the cuts already in the footage, so
   change-density, eye-line and cut-rhythm checks fire on correct speaker-following, and the hold check misses real
   changes. PySceneDetect (BSD-3, `pyscenedetect`) is already in the resources list.
6. **Pacing and validate disagree.** On a 720p source, pacing writes 1.1x punch-ins; validate and the render then warn
   they read as micro-zooms and soft upscales.
7. **ASR hyphen tokens.** `plus` + `-size` show as "plus -size" in captions and a word-swap lead.
8. **No drama format** in `library/playbook/` and no `need` for dialogue (two people, reaction shots).

## Captions on faces (still failing)
22 caption cards cross a face. Close-ups in this source sit lower than a talking head, so the caption band at about
73% meets the chin. The frame review asks for a lower band on close-ups; `captions.routing` did not move them.

## Fixes (2026-12-20, same branch)

All general, measured from the footage; a single-shot talking head is unchanged (asserted in tests and by a
regression build). Tests: `tests/test_source_shots.py` (24); full suite 1030 pass.

| Finding | Fix |
|---|---|
| 5. Source shot changes unknown | `ingest/shots.py`: FFmpeg scene cuts per take in `analysis/shots.json` (ingest; `plan build` measures it when missing). Pacing counts them as picture changes and treats a plan cut onto a new shot as no jump; validate's hold and framing-rhythm warnings, QA change density, retention, eye line and cut rhythm read them; caption strips never reach across one |
| 1. Wordplay ignored the review | `visual_overrides.json` `use: face` now holds words off that idea too |
| 2. Unsure word set large | wordplay skips words under 0.6 confidence or stretched over missed speech, unless an override confirms them |
| 3. Graphics placed before free space | `reels visuals --apply` drops an automatic overlay with no free spot on the planned frame before anything renders |
| 4. Story draft and speakers | boundaries at a skip in the recording (2 s or more), at a line change on a shot cut (speaker turn); a tiny tail joins its idea |
| 6. Pacing vs validate | pacing holds 1.00 when the source's punch cap is under a clean 1.15 |
| 7. Hyphen tokens | `asr-fix` joins "plus" + "-size" (auto, listed for veto) and hides the tail everywhere |
| 8. No drama format | profile signals `edited_source` and `dialogue`; playbook format `scripted-dialogue`; word-swap techniques avoid `dialogue` |
| (found on the way) | pacing crashed on a jump cut when no story.json existed |

Fresh build and draft on this project (no hand overrides): format detected as `scripted-dialogue`, zero graphics
(word-swaps avoided on dialogue, three kinetic texts dropped for lack of room before rendering), every segment holds
1.00, "plus-size" joined. QA: 1 failing check (from 3): captions still cross faces on 24 cards, because these
close-ups fill the 9:16 frame (face boxes about 950 px tall, chin below the caption floor) and no strip is free.
Left open: a feature-aware fallback (keep the caption off the eyes and mouth when no strip exists).

Talking-head regression: a scratch copy of two-tutorials builds the identical plan on main's code and on this branch
(source: one continuous shot per take); the delivered plan renders and QA passes.
