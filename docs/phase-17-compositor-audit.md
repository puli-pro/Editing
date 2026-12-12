# Phase 17 compositor audit: is it content-aware or fixed? (2026-12-12)

Brief: `E:\Editing\My_suggestions.md` lines 298-598 (creator). Method: read the code, measure the real footage in
`projects/video-2-e2e`, `real-nasa-e2e`, `my-first-reel-e2e`, fix what the evidence justified, add tests, and look at real
frames. No video was rendered; the evidence is single-frame stills cut from the real clip with the same crop the render uses.

Categories: CORRECT (data-driven, verified) · PARTIALLY CORRECT · HARDCODED (a fixed assumption affected the picture) ·
MISSING · UNVERIFIED (code exists, not seen on real footage).

## Summary

| # | Area | Before | Now |
|---|---|---|---|
| 1 | Eye-line target | HARDCODED constant `EYE_LINE` | CORRECT: plan `framing.eye_line` (0.25-0.45), default 0.355 |
| 2 | Eyes come from the detected speaker | PARTIAL: one median per segment, the window never moved | CORRECT: window follows the eyes (`plan/tracking.py`) |
| 3 | Punch-in pivot | HARDCODED to the target even where the window could not reach it | CORRECT: pivots on where the eyes really land (`Crop.eye_y`) |
| 4 | Headroom | MISSING | CORRECT: hair is never cropped (`head_top`, `HEADROOM`) |
| 5 | Manual centre vs grid | BUG: the grid overrode a `center` the creator wrote | CORRECT: manual centre wins |
| 6 | No eye data | PARTIAL: silent fallback | CORRECT: said in the framing note and a render warning |
| 7 | Active speaker among several faces | PARTIAL: nearest the crop aim | CORRECT for tracking; UNVERIFIED on real multi-face footage (real-nasa has no eye data yet) |
| 8 | Crop jitter | n/a (static) | CORRECT: median-of-3, dead band, persistence, speed limit |
| 9 | `split_50_50` band | HARDCODED row 288 (face assumed 40% down) | CORRECT: aimed at the detected face; `band_y` overrides |
| 10 | Caption routing vs faces | CORRECT (face-driven windows) | CORRECT |
| 11 | Caption routing vs graphics | MISSING: subsystems decided alone | CORRECT: one shared obstacle list |
| 12 | Unsolvable caption moments | PARTIAL: only QA failed later | CORRECT: render warning at once, never placed on a person |
| 13 | Overlay placement vs faces, lead room, stage | CORRECT | CORRECT |
| 14 | Overlay placement vs captions and other graphics | MISSING | CORRECT |
| 15 | Hands and gestures | MISSING (torso zone is an estimate) | STILL MISSING: needs a hand-landmark model (download, see below) |
| 16 | Speaker window, cutout matte | CORRECT: window shows the whole picture, matte is per frame | UNVERIFIED as video |
| 17 | Lean forward/back changes the face size | PARTIAL: position follows, scale does not | PARTIAL (zoom stays the planner's call) |
| 18 | Video-specific special cases | none found (grep of `src/`: only comments mention real-nasa / video-2) | CORRECT |

## Findings (file, function, problem, genuine bug or default, fix, tests)

**1-3. Eye-line, tracking, pivot.** `render/graph.py::crop_for`, `ingest/faces.py::eye_for`, `render/run.py::framing_for`.
Problem: `EYE_LINE = 0.355` was a module constant; `eye_for` took the median eye of the whole segment, so the window was one
fixed rectangle. Measured on video-2 `step-2`: the eyes move 178 px vertically and 159 px horizontally inside one segment (the
speaker looks down and leans); a static window cannot follow, and the punch-in pivot was a fixed 35.5% whether or not the eyes
were there. Genuine bug (the 35.5% is a legitimate default, the assumption that it holds all segment is not).
Fix: `eye_track()` returns the speaker's eye samples; `plan/tracking.follow()` turns them into at most 12 keyframes (median of 3,
dead band 2.5% of the window height, two samples in a row before it moves, at most 0.12 window heights per second);
`Crop.path` is written as time expressions by `crop_filter()`; `crop_at()` lets the QA face mapping use the moving window;
`Crop.eye_y` feeds the zoom pivot. A speaker who stays inside the dead band gets no path: the same string as before.
Plan options: `framing.grid: "eyes"` (still opt-in), `framing.eye_line`, `framing.follow: false`.
Tests: `tests/test_phase17c.py` `FollowTests`, `CropTests`, `EyeTrackTests`, `FramingTests` (includes a real FFmpeg check that
the crop expression keeps a moving square on its row).

**4. Headroom.** `crop_for(head_top=...)`: the window never starts below the top of the hair (face box top minus 0.8 face
heights, the same allowance `plan/inserts.face_zone` uses). Headroom wins over the eye-line when they disagree. Test:
`test_the_hair_is_never_cropped_even_when_it_costs_the_eye_line`.

**5-6. Manual centre, no eye data.** `framing_for` ran the grid even when the plan segment had a `center`: a manual position
was overwritten. Now `center` wins. A segment without eye landmarks (real-nasa and my-first-reel were ingested before eyes
existed) keeps the face-centre framing and the render says so: `warning: framing.grid is on but N segment(s) have no eye data ...
Run reels eyes <slug>`. Tests: `test_a_centre_the_creator_set_beats_the_grid`, `test_no_eye_data_is_said_out_loud...`.

**7-8. Speakers and jitter.** The speaker is the face nearest the crop aim; a face that vanishes or has hidden eyes leaves a
gap in the track (never a guessed point); a person who walks in is ignored. One bad landmark cannot move the frame (tests
`test_one_bad_sample...`, `test_a_vanished_face_or_hidden_eyes...`, `test_a_person_who_walked_in...`).

**9. `split_50_50`.** `render/layout.py::resolve` cropped rows 288-1248 for every speaker. `run._aim_split_band` now sets
`band_y` from the detected eye or face position (face centred in the band); with no face data the old 288 remains
(`DEFAULT_BAND_Y`); a `band_y` the creator wrote is kept; `layout.check` validates it.

**11-12, 14. Cross-element collisions.** `run._refuse_inserts_on_faces` now builds one obstacle list in priority order: faces
(hard rule) > the creator's graphics and stage clips (`run.fixed_rects`) > caption strips that moved off a face
(`caption_routing.routes(blocked=...)`) > automatic graphics, placed one by one around everything already down
(`placement.place(obstacles=...)`). A strip never lands on a fixed graphic; if a graphic cannot avoid a caption strip or another
graphic it still avoids every face and its note says "overlaps ...: check the frame". When no caption strip is free
(`real-nasa` group shot: 5 moments) `run.caption_conflicts` warns at render time. Tests: `CollisionTests`.

**13. Placement inputs.** Faces and hair, torso (an estimate: 1.8 face widths either side, `placement.BODY_W`), lead-room side,
the safe zone and the caption band, stage and other graphics. Position is chosen per insert from the union of the faces during
its window, so it is stable (it does not hop mid-graphic) but does not reposition if the speaker moves a long way inside one
long graphic: PARTIAL, intentional.

**15. Hands: MISSING.** Captions and graphics avoid the face, hair and an estimated torso, not the actual hands. Detecting hands
needs MediaPipe's hand-landmark model, which is not in `models/`. Proposal, needs the creator's OK for the download:
`reels setup --hands`, then `ingest/faces` stores hand boxes next to the face samples and `placement.body_zone` uses them.

**17. Lean.** The window follows a lean in position; the face getting bigger is not answered by changing the zoom (that stays
with `reels pacing`).

## Real-footage evidence (video-2 `step-2`, zoom 1.25, stills from the real clip)

Eye position as a share of the output height (target 0.355), six moments across the segment:

| moment | static window (before) | following window (now) |
|---|---|---|
| 0.0 s | 0.336 | 0.354 |
| 0.9 s | 0.337 | 0.355 |
| 1.8 s | 0.352 | 0.370 |
| 2.7 s (head down) | 0.441 | 0.421 |
| 3.5 s (head down) | 0.446 | 0.427 |
| 4.4 s (head back up) | 0.334 | 0.315 |

Reading it honestly: the start is now on the line (0.354 against 0.336). When the speaker lowers their head the eyes sit
lower in the *source*, and at 1.25x the window is already at the bottom edge of the source, so it can only recover 0.02 of
0.09; the rest is a physical limit, not a missing feature (the headroom guard and the clamp keep the hair and the picture
intact). The window lags the move by design (speed limit) and, on the last sample, has not yet climbed back (0.315, just
under the 33-38% band). Before/after sheet: `scratchpad/aud/sheet.jpg` (cyan line = eye-line, red ring = detected eyes).

## Not verified

- No rendered video: the follow path, the caption strips and the automatic placement are proven by unit tests, real FFmpeg
  stills and the real video-2 measurements above, not by a watched render.
- Multi-face real footage: real-nasa and my-first-reel have no eye points (run `reels eyes <slug>`); captions on real-nasa
  still cross faces in 5 moments with no free strip (reported, needs a wider shot or less zoom).
- Hands (see 15) and the matte's table edge.

## Backward compatibility

A plan without `framing.grid` gets the identical filter graph (`golden check video-2`: graph unchanged; the `captions:
changed` and my-first-reel changes pre-date this work). Optional fields default to the old behaviour; `reels layouts` and
the grid never overwrite a creator's layout, centre or `band_y`. Suite: 570 tests OK.

## Configurable now (documented)

| Where | Option | Default | Why |
|---|---|---|---|
| plan `framing` | `grid: "eyes"` | off | the content-aware framing is opt-in |
| plan `framing` | `eye_line` | 0.355 | middle of the 33-38% band editors use |
| plan `framing` | `follow` | true | `false` = a still window per segment |
| plan `captions` | `routing` | true | `false` stops caption strips moving |
| layout | `band_y` | from the face | creator override for `split_50_50` |
| code constants | `tracking.DEADBAND` 2.5%, `MAX_SPEED` 0.12/s, `MAX_KEYS` 12; `graph.HEADROOM` 2%; `caption_routing.CARD_H` 170, `GAP` 28; `placement.BODY_W` 1.8, `CLEAR` 12 | | each has its rationale in a comment next to it; not exposed as config because no creator need was seen |
