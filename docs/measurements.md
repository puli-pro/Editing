# Measurements on this laptop

RTX 3050 6 GB Laptop (driver 581.95), i5-13450HX, 16 GB RAM, Windows 11. Dated 2026-11-29/30.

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

## Render

46.4 s draft, 7 segments from two 2160x3840 30 fps takes: 8.9-9.2 s with CPU libx264 `veryfast`
(NVENC unavailable until the driver update).

## Not yet measured

- Telugu accuracy of any engine (needs your recordings; FLEURS preliminary run pending)
- NVENC encode time (needs driver 610+)
- Face detection time on real footage
