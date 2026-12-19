# Measurements on this laptop

RTX 3050 6 GB Laptop (driver 581.95), i5-13450HX, 16 GB RAM, Windows 11. Dated 2026-11-29/30.
Later numbers (render, hands, QA, the segment cache) live in `HANDOFF.md` §9 and `docs/test-runs/`.

## Speech-to-text: faster-whisper large-v3-turbo

71.2 s English sample (Windows TTS, `scripts/make_speech_sample.ps1`), language `en`,
with `condition_on_previous_text=False` and `hallucination_silence_threshold=2.0`. Three runs each.

| Device / precision | Transcribe time | Real-time factor | Peak GPU memory | WER |
|---|---|---|---|---|
| GPU `int8_float16` (default) | 2.6-2.7 s | 0.037 | 1,315 MiB | 0.0% (all 3 runs) |
| GPU `float16` | 2.8-3.2 s | 0.039-0.045 | 2,339 MiB | 1.2% |
| CPU `int8` | 19 s | 0.267 | 0 | 0.6% |

First model load downloads about 1.6 GB (about 6 minutes here); later loads take 4-6 s.

**Hallucination finding.** Before the two settings above, a warm `int8_float16` run invented
about 50 words after the speech ended (WER 0.6% → 31.8%), including Chinese characters.
With them, 3 of 3 runs were exact. This is why the adapter sets them.

**Hint finding.** Passing a punctuated sentence as `hotwords` fixed casing but inserted a word
that was never spoken. Hotwords now carry only glossary names; captions are upper case.

## Speech-to-text: Telugu, preliminary (FLEURS)

30 FLEURS Telugu test sentences joined with 1 s gaps (5.9 min, 531 words, CC BY 4.0;
`scripts/build_fleurs_set.py`). Read Wikipedia sentences: cleaner and more formal than talking-head
speech, so these numbers rank engines; they do not predict your captions. GPU, `int8_float16`.

| Model | Decoding | WER | CER | RTF | Peak GPU memory |
|---|---|---|---|---|---|
| Stock `large-v3-turbo` | 10 s chunks | 80.4% | 32.6% | 0.08 | 1.8 GB |
| IndicWhisper Telugu (Whisper medium, MIT) | 10 s chunks | 29.2% | 14.7% | 0.20 | 2.5 GB |
| vasista22 Telugu (Whisper large-v2, Apache-2.0) | 10 s chunks | **21.8%** | **9.9%** | 0.29 | 4.1 GB |
| vasista22 | sequential 30 s windows | 60.1% | 52.7% | 0.39 | 2.6 GB |
| vasista22 | 15 s chunks | 42.2% | 31.5% | 0.20 | 4.4 GB |

**Chunking finding.** In 30 s windows, all three models dropped whole sentences (about 200 of
531 words came out). 10 s VAD chunks decoded one by one fixed it. Fine-tunes trained on short
utterances need this; the adapter's `batched` + `chunk_length=10` mode does it.

**Caveats.** vasista22 likely saw FLEURS training data (its card reports FLEURS test WER 9.65), so
this test favours it. IndicWhisper's 29.2% matches its published FLEURS 25.4%. Telugu WER is
inflated by joined words; CER is the fairer number. Word-timestamp accuracy of the fine-tunes is
not yet checked by ear.

## Telugu captions

Noto Sans Telugu Bold through libass with `shaping=complex` renders conjuncts and vowel signs
correctly (checked on frames: అప్లై, చేయాల్సిన, షెంగిన్).

## Word timing (Phase 2)

Ground truth: the Windows synthesizer reports each word's audio position (`scripts/make_tts_truth.ps1`,
16 kHz so its clock matches the file). English, faster-whisper large-v3-turbo:

| | All words median | All within 100 ms | After a pause median | After a pause within 100 ms |
|---|---|---|---|---|
| Raw | 50 ms | 79% | 420 ms (early) | 6% |
| Snapped to audio | 35 ms | 94% | 28 ms | 100% |

Telugu (FLEURS, vasista22, onset check at -55 dB): median 195 ms -> 30 ms, within 100 ms 32% -> 75%.
The snap threshold is the recording's noise floor + 15 dB (a fixed -40 dB moved soft onsets ~190 ms late).

## Caption drift on the finished render (`reels qa`)

| Project | Offset | Median | Within 100 ms |
|---|---|---|---|
| Synthetic English (TTS) | -9 ms | 8 ms | 97% |
| Real footage (NASA, English) | +0 ms | 7 ms | 99% |
| Synthetic Telugu (FLEURS) | -1 ms | 8 ms | 91% (jitter both ways) |

## Face analysis

Tiled Face Detector + per-face Landmarker (jawOpen), 3 fps, CPU: about 20 s for 2.5 min of 720p.
Faces found in 96% of frames on a wide two-person interview, 100% on a portrait clip.

## Telugu decoding on the creator's clip (hardening)

64.6 s Telugu-English with a music bed; IndicWhisper medium; FLEURS read speech as a regression check.

| Decoding | Clip words | Stretched words | FLEURS CER | FLEURS WER |
|---|---|---|---|---|
| VAD chunks, 10 s (batched) | 129 | - | 18.3% | 33.1% |
| Windows 10 s, overlap 2 s, midpoint hand-over | 141 | 8 | 9.8% | 24.3% |
| Overlap 5 s, next-window hand-over, batched | 193 | 0 | 24.2% | 37.7% |
| Overlap 5 s, next-window hand-over, sequential | 197 | 0 | 14.8% | 31.5% |
| **Overlap 5 s, hand-over at pauses, sequential (default)** | **197** | **0** | **10.6%** | **28.1%** |

Findings: the model under-decodes the last ~4-5 s of each window and stretches the final word over them;
batched decoding dropped ~60 of 531 FLEURS words; on a music bed there are no pauses, on read speech there
are, and the hand-over point should follow them. Speed: about real time (RTF ~1.0).

## Render

46.4 s draft, 7 segments from two 2160x3840 30 fps takes: 8.9-9.2 s with CPU libx264 `veryfast`
(NVENC unavailable until the driver update).

## Not yet measured

- Telugu accuracy on your own talking-head speech (needs your recordings)
- NVENC encode time (needs driver 610+)
- Face analysis on 4K phone footage

## Whole-pipeline timings on a real clip (Video_2, 2026-12-05..10)

51.7 s source (1080x1920, 30 fps, Telugu-English, music bed), RTX 3050 6 GB, libx264 (NVENC needs driver 610+):

| Step | Time |
|---|---|
| `reels ingest` (Telugu IndicWhisper windowed, faces, diagnostics) | 91 s |
| `reels look`, `profile`, `techniques select`, `blueprint`, `devices`, `moments` | a few seconds each (profile reads frames for picture motion) |
| `reels insert` (two HyperFrames inserts: 4.0 s card, 2.4 s overlay) | 62 s together |
| `reels render --draft` (12 segments, 2 inserts, captions, SFX) | 25-27 s |
| `reels render --final` | 76 s |
| `reels qa --no-drift` / full `reels qa` (re-transcription) | ~20 s / 2-3 min |
| `reels cover` (candidate frames checked, HyperFrames type) | ~40 s |
| Test suite | ~45 s warm; ~7 min cold (MediaPipe cutout tests) |
