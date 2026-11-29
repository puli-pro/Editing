# Phases

Each phase ends with an exit test and your approval before the next one starts.
Durations are estimates. Full detail: [plan.md](plan.md), "Phased build plan".

| Phase | Deliverable | Status |
|---|---|---|
| 0 | Setup, `reels doctor`, measured speeds, Telugu speech-to-text bake-off | **In progress** |
| 1 | One working reel: ingest, minimal `reels-plan`, CLI approval gate, one-pass FFmpeg render | Not started |
| 2 | Telugu transcription and synced captions | Not started |
| 3 | Editing checks, QA loop, approval hooks | Not started |
| 4 | Three core skills complete, with trigger tests | Not started |
| 5 | Styles, motion graphics, Reference Intelligence v1 | Not started |
| 6 | Sound effects and advanced effects | Not started |
| 7 | Background removal (GPU matting) | Not started |
| 8 | `/reels-learn` and hardening | Not started |

## Phase 0 checklist

### Done in the scaffold
- [x] Repository, licence, ignore rules
- [x] Plan of record, architecture, phases, Windows setup docs
- [x] Package layout and `reels` CLI with every planned command (later ones say which phase builds them)
- [x] `reels doctor` writes `.platform.json`
- [x] Platform specs and safe zones, Clean Punch preset (draft), licence ledgers
- [x] Unit tests for the doctor

### Needs you (installs download software, so each one waits for your go-ahead)
- [ ] Install FFmpeg (`winget install --id Gyan.FFmpeg -e`)
- [ ] Set `PYTHONUTF8=1` for your user account
- [ ] Create the virtual environment and install `reels`
- [ ] Record the three golden clips (see [tests/golden/README.md](../tests/golden/README.md))
- [ ] `reels doctor` shows no `FAIL`

### Still to build in Phase 0, after the installs
- [ ] Install faster-whisper with the CUDA 12 / cuDNN 9 libraries, then measure GPU and CPU time and VRAM on a 60 s clip
- [ ] Speech-to-text bake-off on 2 minutes of your own Telugu/Tenglish speech: faster-whisper vs IndicWhisper vs Sarvam `saaras:v4`
  - Score accuracy by reading the transcripts
  - Record whether each engine gives **word-level timestamps**; if not, pick a forced aligner and check its licence (MMS-based aligners may be non-commercial)
- [ ] Write the decision into `docs/decisions/0001-asr-engine.md`
- [ ] Pin the chosen versions in `tools.lock.yaml`

### Exit test
`reels doctor` green. NVENC and libass present. faster-whisper speed and VRAM measured
on this laptop. One speech-to-text engine chosen in writing, with its word-timestamp source.
