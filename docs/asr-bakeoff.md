# Speech-to-text bake-off (Phase 0)

**Question:** which engine turns your Telugu and English speech into accurate text with
**word-level timestamps**, locally, on the RTX 3050, under a licence that allows commercial use?
Captions, cuts and take selection all depend on the answer.

## Languages

Telugu and English, including mixed Telugu-English sentences. One engine per project is fine;
the brief's `speech_language` picks it.

## Candidates

| # | Engine | Runs | Licence | Word timestamps | Notes |
|---|---|---|---|---|---|
| A | faster-whisper `large-v3-turbo` | Local GPU | MIT | Native | English baseline; stock Whisper is weak on Telugu (about 82.65 CER on FLEURS) |
| B | faster-whisper `large-v3` | Local GPU | MIT | Native | Slower, sometimes better on Telugu than turbo |
| C | `vasista22/whisper-telugu-large-v2`, converted to CTranslate2 | Local GPU | Apache-2.0 | Native (via faster-whisper) | Self-reported FLEURS WER 9.65: verify on your speech |
| D | AI4Bharat IndicWhisper Telugu (Vistaar), converted to CTranslate2 | Local GPU | MIT | Native (via faster-whisper) | Published Telugu WER about 25 (Kathbath). Base size not stated (likely medium) |
| E | IndicConformer Telugu ONNX (`OpenVoiceOS/ai4bharat-indicconformer-te-onnx`) | Local | MIT | Not documented | Text only as published; would need alignment |
| F | Sarvam `saaras:v4` | Cloud API (paid key) | Commercial terms | **Phrase level only** per official docs | Strong on code-mixed speech; needs alignment for word times |

C and D are Whisper fine-tunes. Once converted, they run in the same faster-whisper adapter,
so their word timestamps come out of the same code. That is why they are the preferred local
path. E and F win only if their text is clearly better, since both add a forced-alignment step
whose licence must be checked (MMS-based aligners are believed to be non-commercial).

## Test audio

Recorded by you, kept in `tests/golden/` (gitignored):

| File | Content | Length |
|---|---|---|
| `bakeoff_te.mp4` | Telugu as you normally speak on camera, including names, numbers, and a brand or app name | 2 min |
| `bakeoff_mix.mp4` | Telugu-English mixed sentences | 1 min |
| `bakeoff_en.mp4` | English | 1 min |

Also write what you actually said into `tests/golden/bakeoff_*.txt`. Accuracy is scored against those files.

## Measurements per engine (`reels asr bench`)

- Load time, transcription time, real-time factor (lower is faster)
- Peak GPU memory above idle (must leave room: 6 GB total)
- Word error rate and character error rate against your reference text
- Word timestamp quality: on 10 random words, is the start within 100 ms of where the word begins? Checked by ear with `ffplay -ss`
- Names and numbers: how many come out right

## Preliminary result (FLEURS, 2026-11-30)

Details in [measurements.md](measurements.md). With 10 s chunks: vasista22 CER 9.9%, IndicWhisper
14.7%, stock turbo 32.6%. Stock Whisper is out for Telugu. Sarvam and IndicConformer
were not run (Sarvam needs a paid key in `.env`; both need an aligner for word times).

To recreate the models on another machine:

```powershell
uv run python scripts/fetch_bakeoff_assets.py
```

```powershell
uv run --with transformers --with "torch>=2.6" python scripts/convert_to_ct2.py models/hf/vasista22-whisper-telugu-large-v2 models/ct2/vasista22-te-large-v2
```

## Final result (creator's own clip, 2026-11-30)

On the creator's real Telugu-English speech with a music bed, vasista22 dropped most sentences and
IndicWhisper medium gave coherent Telugu. **`reels ingest` uses IndicWhisper medium for Telugu**, decoded
in 10 s windows overlapping by 5 s and handed over at pauses (197 words on the clip, FLEURS CER 10.6%).
Details: [decisions/0001-asr-engine.md](decisions/0001-asr-engine.md) (Revision) and
[measurements.md](measurements.md). vasista22 remains available through the brief's `asr.model`.

## Decision rule

1. Drop any engine whose transcript needs more than about 3 fixes per minute of speech.
2. Among the rest, prefer native word timestamps and local processing.
3. Then prefer faster and lower GPU memory.
4. Record the result in `docs/decisions/0001-asr-engine.md` and pin versions in `uv.lock` / `tools.lock.yaml`.

## Known issue for Phase 7

faster-whisper depends on the CPU `onnxruntime` package (for its voice-activity filter).
Phase 7 needs `onnxruntime-gpu`, and the two must not be installed together. Plan: a uv
`override-dependencies` entry that swaps `onnxruntime` for `onnxruntime-gpu`, which also
provides the CPU provider faster-whisper needs. Test this before Phase 7.
