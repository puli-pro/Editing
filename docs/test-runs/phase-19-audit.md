# Phase 19 acceptance audit (branch `phase-19`)

Date 2026-12-12. Project: a scratch copy of video-2-e2e (49.6 s, 12 segments, 7 graphics, music bed under the voice). Drafts and
comparison files: `projects/_acceptance-19/` (gitignored). No QA threshold was changed; every fix below has a measurement behind it.

## What the audit found and fixed

| # | Finding | Evidence | Fix |
|---|---|---|---|
| 1a | **n07 had no picture** | The Visual Plan drew a `ui-steps` mockup but `--apply` held it: the second tap row stayed `?` ("...details ఇక్కడ enter చేయండి": nothing to tap after the cue) | `plan/autofill.py`: with nothing after the cue, the tapped thing is the nearest spoken Latin noun just before it, unless it is already a row. n07 became Bank / Details and a rendered frame shows it |
| 1b | **n11 flagged as a miss** | The Visual Plan itself chose the face ("third graphic in a row and too short for a check-in"), so the QA contradicted a recorded decision | `qa/story.py` reads the plan: a decided face hold passes with its reason (warns above 6 s), a drawn-but-unplaceable picture warns with its open fields, a recorded capability gap still warns, no record still fails |
| 2 | **Framing changed at 11 of 11 cuts** | Not a QA artefact: the planner's own "rest" rule fired at nearly every cut (a 3.5 s hold plus a 4.5 s segment exceeds the 6 s limit), and it counted only framing, not graphics, as a change of picture. With 7 graphics on screen the picture was never static | `plan/pacing.py`: the hold limit counts graphic edges as picture changes. Proposal on this reel: 11 of 11 becomes 6 of 11, all topic shifts or a real 5.9 s / 8.1 s still stretch |
| 3 | **191 px eye jump at 15.0 s** | Measured on the rendered pixels (face detector on the draft): rendered eye height matches the crop geometry within 0.003. A full-frame 9:16 shot cannot move its window (eyes at 0.454); the 1.25 punch-in grid pulled the eyes to 0.355 | `render/run._match_neighbours`: a window that can slide takes its neighbour's eye height as far as the frame edge allows. Same footage, geometry: worst adjacent jump 196 px -> 37 px (limit 60). A creator's `framing.eye_line`, layouts and a change of source are never touched |
| 4 | **Skin-tone false alarm (found while verifying on the new render)** | A card covered the face at 24.5 s, so the "face" sampled was the blue mockup (236 degrees) | The comparison skips moments a card, stage clip or overlay hides the face |
| 5 | **Cached audio differed from normal audio** | First benchmark: 28 dB SNR (max sample difference 0.15). Cause: the clip held the 44.1 kHz source audio and the graph resampled it a second time differently | The clip stores the audio after the graph's own `aformat` (48 kHz stereo). Now bit-identical (below). Cache schema bumped to 2 |

Verified against rendered footage (not plan metadata): eye heights from a face detector on the draft frames, face-colour sampling on real frames, and real frames at n04, n07, n09, n11 show the picture the QA reports (Bank/Details mockup with the speaker in a window at n07; the face with a caption at n11).

## Segment cache benchmark (same project, same machine, libx264 draft)

Three alternating pairs, nothing else running:

| | wall time | FFmpeg time |
|---|---|---|
| normal draft | 42.1 / 40.2 / 39.8 s (mean 40.7) | 37.6 / 36.4 / 35.8 s |
| `--segment-cache`, all hits | 30.2 / 29.5 / 28.9 s (mean 29.5) | 26.1 / 25.6 / 24.9 s |

- Warm cache: **28% faster**. Cold cache (first build, 10 of 12 segments): about 9 s **slower** than normal (43.9 -> 53.1 s). It pays off from the second draft.
- One edit (one segment's zoom changed): **8 reused, 2 rebuilt** (the edited segment, and the next one, whose zoom glide starts from the edited framing), 2 segments with a layout stay live. 67 s wall on a loaded machine; use the table above for speed, this row is for the invalidation count.
- Disk: 117 MB of clips for the 12 segments (143 MB after the edit) against a 22 MB draft; LRU-pruned at 3 GB / 150 files; `reels clean --cache` empties it.
- Quality: cached vs normal video SSIM 0.991, PSNR 43.5 dB (one extra x264 crf 12 encode of the picture); frame count identical (1487). Cached warm vs cached cold: SSIM 1.0, identical.
- **Audio: sample-identical** (maximum difference 0.0 over 4,758,416 samples) for cold, warm and after-edit, against the normal render of the same plan.

## Invalidation (unit tests, `tests/test_phase19.py`)

A change of source file (size or mtime), the filter text (grade, finish, flash, crop, motion), a cut window, or the FFmpeg version string rebuilds exactly the clips it touches; unchanged inputs hit. A failed build falls back to the live graph.

## Gate and compatibility

- `--final` never uses the cache (`wants_segment_cache`, tested); without `--segment-cache` and without `render.segment_cache` in the preset the draft is the normal path.
- With the cache off the filter graph is the same text as before Phase 19 (test), `reels golden check video-2` reports the same two differences as after Phase 18 (captions, sfx; graph unchanged).
- Full suite: 693 tests OK (631 before Phase 19; every existing test kept).

## Not fixed, on purpose

- The `n03-stage` insert touching a face at 6.3 s (QA fail on this reel) is an earlier-phase placement result, identical before and after these changes.
- The wyzowl kit level (Phase 18 report) is unchanged.
- The creator's `framing.eye_line` default (35.5%) is now a target, not a guarantee, on cuts next to a full-frame shot: continuity wins. Say if you want the old behaviour back as an opt-out.
