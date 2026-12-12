# Phase 18 audio acceptance (draft renders, branch `phase-18`)

Date 2026-12-12. All renders are `--draft`; nothing approved, final-rendered, merged or pushed.
Drafts for listening: `projects/_acceptance-18/` (gitignored, never committed).

**Honest limit:** I cannot hear audio. Every check below is a measurement (EBU R128 with FFmpeg, per-cue
voice/SFX stems rebuilt from the real mix graph, silence detection, band levels). The "listen for" items
(abrupt changes, pumping, excess) are answered by numbers; please still listen to the drafts listed at the end.

## What was rendered

| Draft | Source | Preset (temporary, deleted after) | Tests |
|---|---|---|---|
| `ed-original-main` | video-2 (12 segments, 6 graphics, music already in the footage) | editorial **as on `main`**, rendered with `main`'s code | the original render |
| `ed-base` | same | editorial with Phase 18 options off, Phase 18 code | backward compatibility |
| `ed-crisp` | same | current editorial (beats, leveling, room tone auto, dip) + crisp kit | beat cues, crisp |
| `ed-wyzowl` | same | same, kit wyzowl | beat cues, wyzowl |
| `ed-allon` | same | crisp + `beat_out` + `emphasis` | excess / stress |
| `tel-base`, `tel-p18` | demo-telugu (no bed in footage, floor -57.7 dB) + synthetic music bed (1980/2420 Hz shimmer) | clean-punch, without / with Phase 18 | music dip, room tone with a bed |
| `tight-base`, `tight-p18` | tight-test (two takes, no bed, digital silence between words) | clean-punch, without / with Phase 18 | take leveling, room tone path |

## Results

| Brief item | Result |
|---|---|
| Backward compatibility | **Pass.** `main`'s code and Phase 18 code with options off give a bit-identical audio track (same decoded MD5) and identical cue list. |
| Cue timing vs graphics | **Pass.** Every cue is at its graphic's first frame (offset 0.000 s); the card whoosh leads by the designed 0.18 s. `reels qa`: "all N sounds land within one frame" on all four video-2 drafts (worst 30 ms, one frame is 33 ms; base 6 ms). |
| Loudness, clipping | **Pass.** All drafts -14.0 LUFS (tight -14.6), true peak -1.0 dBTP, sample peak -0.99 dBFS, no clipped samples. |
| Abrupt changes, pumping | **Pass.** video-2: momentary loudness std 1.94 (base) vs 1.95 (crisp); largest 100 ms step 5.4 LU in all; mean level step across cuts 3.46 -> 3.40 LU. No added pumping. |
| Excess SFX | **Pass.** Default: 6 cues in 49.6 s (same count as before). Stress run (`beat_out` + `emphasis`): 12 cues, never more than 2 in a second, nearest pair 0.78 s apart. Emphasis ticks sit 26-31 dB under the voice. |
| SFX vs speech | **Pass for crisp**, with a note. Ducked cue level against the voice (same 0.35 s window): whoosh 17-22 dB under, snap 16 dB, land.light 11.5 dB, pop 4-8 dB under (a 40 ms accent, as before: the same pops were 1-5 dB under in the original). Phase 18 did not make any cue louder against speech. |
| Quiet moments stay quiet | **Pass.** Room tone -50 dB leaves the quietest 400 ms window at -42 LUFS (music-free clips); nothing above the original's lowest speech-free level. |
| Room tone, no bed | **Pass.** tight-test: 24 stretches of digital silence (6.6 s, longest 0.86 s) in the original become 0 stretches below -60 dB, 0 below -80 dB; the quietest moment moves from -115 to -42 LUFS. Mean loudness step across a cut halves (10.5 -> 5.4 LU; largest 70.7 -> 25.4). Speech levels unchanged. Seeded noise: identical on re-render (unit-tested). |
| Take leveling | **Works, small here.** tight-test: 1 of 16 segments moves (-2.5 dB, a 1 s segment); measured 0.7 dB closer to the median. demo-telugu and video-2: nothing moves (all within 1.5 dB), correct. Speech segment std unchanged (0.88 / 2.7 / 0.46 LU). |
| Music dip | **Pass.** demo-telugu with the bed: the 2 kHz band falls 2.1 dB in the full mix, the 200 Hz band moves 0.06 dB. Voice stays at the same loudness. |
| Crisp vs wyzowl | **Timing identical, level not.** See finding 1. |

## Findings

1. **wyzowl kit is about 24 dB quieter than crisp** (raw ducked cue 49-58 dB, i.e. about 30 dB, under the voice). Cues are inaudible in practice. Cause: its `catalog_level` is -25 dB (crisp -6) on top of quieter samples; it is the same on `main`, not a Phase 18 effect. I did not change it (no evidence of the intended level; an audible-level choice for a licensed kit is the creator's). Suggested follow-up: a per-kit calibration that brings each role's loudest take to the crisp level, with a test.
2. `reels qa` fails on these scratch drafts for reasons unrelated to sound and identical with Phase 18 on and off: an insert touching a face (n03-stage at 6.3 s, video-2) and two caption cards leaving the safe zone (demo-telugu).
3. Not checked: whether any cue falls within 100 ms of a segment cut (the 30 ms fades are unchanged); the listening items above.

## Scratch material removed

Temporary `_acc-*` presets, `music/_acc18_bed.wav` and its `LICENSES.csv` row, scratch projects `acc18-*`, the `main` worktree used for the original render.
