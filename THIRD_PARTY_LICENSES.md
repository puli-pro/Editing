# Third-party licences

`reels` code is MIT. This file lists what it uses or may use, and the traps.
Check here **before** adding any tool, model, font, sound or track. Sources: [docs/plan.md](docs/plan.md).

## Used by default

| Component | Licence | How it is used |
|---|---|---|
| FFmpeg (gyan.dev full build) | GPL build | Installed separately, called as a program. Never shipped in this repo |
| faster-whisper, CTranslate2 | MIT | pip dependency (`[asr]` extra) |
| PySceneDetect | BSD-3 | pip dependency (Phase 1) |
| MediaPipe | Apache-2.0 | pip dependency, face detection on CPU (Phase 1) |
| HyperFrames | Apache-2.0 | Node package, overlays only (Phase 5) |
| Earshot | MIT; its rendered sounds are free for any use | Run once to render an SFX kit (Phase 6) |
| Noto Sans Telugu, Ramabhadra, NTR, Mandali, Suranna, Gidugu, Tenali Ramakrishna, Inter, Montserrat, Instrument Serif, Anton, Bebas Neue, Poppins, Playfair Display | SIL OFL 1.1 | Fonts in `fonts/` with their licence text (rows in `fonts/LICENSES.csv`) |
| Permanent Marker | Apache 2.0 | Font in `fonts/` with `PermanentMarker-LICENSE.txt` |

## Optional, with conditions

| Component | Licence | Condition |
|---|---|---|
| RobustVideoMatting (RVM) | **GPL-3.0** | Downloaded into `models/` at setup, never committed. If this tool is ever sold or shipped, switch to MediaPipe Selfie Segmenter |
| Demucs 4.1.0 (adefossez/demucs, maintained fork of the archived facebookresearch/demucs) | MIT code; the `htdemucs` weights on Hugging Face state no licence | Optional `reels separate`. Runs in an isolated environment (never a reels dependency); weights fetched on first use into `models/demucs/`, never committed or redistributed. Treat the weights as personal use until a licence is stated |
| IndicWhisper / IndicConformer (AI4Bharat) | MIT | Candidate Telugu engines (Phase 0 bake-off) |
| Sarvam `saaras:v4` | Commercial API | Paid key in `.env`, never committed |
| Remotion | Company licence above 3 people | Not installed |
| rea-video | Apache-2.0, but downloads CC BY-SA BandIt weights | Optional reference analyser (Phase 8) |

## Do not use

| Component | Why |
|---|---|
| tenfoldmarc/video-edit-skill code | No LICENSE file: all rights reserved. Study only |
| claude-video-effects code | PolyForm Shield 1.0.0 (no-compete) since 2026-11-28 |
| MatAnyone, BiRefNet non-commercial checkpoint | Non-commercial |
| Ultralytics YOLO, tscaps | AGPL-3.0 |
| openshorts `cloud/` | No SaaS, resale or white-labelling |
| herk-edit-kit brand assets | Not licensed for reuse (its code is MIT) |
| MMS-based forced aligners | Weights believed to be CC BY-NC; verify before use |
| Freesound CC BY-NC, Instagram general music library, Suno free tier | Not for monetised or client posts |
