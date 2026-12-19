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
