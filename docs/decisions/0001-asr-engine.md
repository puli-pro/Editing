# 0001 Speech-to-text engine
Date: 2026-11-30   Status: **accepted** (revised after the creator's own clip)

## Context
Captions, cuts and take selection all read word-level timestamps. The creator speaks Telugu
and English. Stock Whisper scored CER 32.6% on FLEURS Telugu; two MIT/Apache Whisper fine-tunes
scored 9.9% (vasista22 large-v2) and 14.7% (IndicWhisper medium) when decoded in 10 s chunks.
In 30 s windows the fine-tunes dropped whole sentences. Sarvam documents phrase-level timestamps
only. English with faster-whisper large-v3-turbo was exact on a 71 s sample (RTF 0.037, 1.3 GB).

## Decision (proposed, SUPERSEDED by the Revision at the bottom)

> Kept for history. The creator's own clip overturned it: the Telugu default is IndicWhisper medium in
> pause-aware overlapping windows, not vasista22 in batched chunks. See "Revision" below.
- English: faster-whisper `large-v3-turbo`, `int8_float16`, sequential, with
  `condition_on_previous_text=False` and `hallucination_silence_threshold=2.0`.
- Telugu / Telugu-English: `vasista22/whisper-telugu-large-v2` converted to CTranslate2, run by the
  same adapter in batched mode with 10 s chunks. IndicWhisper medium is the lighter fallback
  (2.5 GB vs 4.1 GB GPU memory).

## To confirm on the user's recordings
1. CER on `bakeoff_te` and `bakeoff_mix` for vasista22 vs IndicWhisper (FLEURS may favour vasista22).
2. Word start times within 100 ms on 10 random words, by ear.
3. English words inside Telugu sentences: script and spelling.

## Consequences
One adapter, one transcript format, native word timestamps, no paid API. Telugu runs at about
0.3x real time and uses 4.1 GB of the 6 GB GPU, so no other GPU step may run at the same time.

## Revision (creator's own clip)

On the creator's real Telugu-English speech with a music bed, vasista22 (the FLEURS winner) dropped most
sentences (39-86 words of ~190) and stock turbo looped. IndicWhisper medium gave coherent Telugu.
**Telugu default: IndicWhisper medium (CTranslate2), 10 s windows overlapping by 5 s, handed over at pauses,
one greedy pass per window.** 197 words on the clip, FLEURS CER 10.6%. vasista22 stays available via the
brief's `asr.model`. Real accuracy on the creator's voice awaits the corrected reference (`reels reference`).
