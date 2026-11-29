# Phases

Each phase ends with an exit test and your approval before the next one starts.
Durations are estimates. Full detail: [plan.md](plan.md), "Phased build plan".

| Phase | Deliverable | Status |
|---|---|---|
| 0 | Setup, `reels doctor`, measured speeds, Telugu speech-to-text bake-off | **Done, except the Telugu decision** (needs your recordings) |
| 1 | One working reel: ingest, minimal `reels-plan`, CLI approval gate, one-pass FFmpeg render | **Built; waiting for a real clip** |
| 2 | Telugu transcription and synced captions | Not started |
| 3 | Editing checks, QA loop, approval hooks | Not started |
| 4 | Three core skills complete, with trigger tests | Not started |
| 5 | Styles, motion graphics, Reference Intelligence v1 | Not started |
| 6 | Sound effects and advanced effects | Not started |
| 7 | Background removal (GPU matting) | Not started |
| 8 | `/reels-learn` and hardening | Not started |

## Phase 0

- [x] Repository, docs, licence ledgers, `reels` CLI skeleton
- [x] FFmpeg 9.1 full build (libass), `PYTHONUTF8=1`, uv environment with `uv.lock`
- [x] `reels doctor`: ready (1 warning: NVENC needs NVIDIA driver 610+, see below)
- [x] faster-whisper measured on this laptop ([measurements.md](measurements.md))
- [x] Bake-off tooling and protocol ([asr-bakeoff.md](asr-bakeoff.md))
- [ ] **You:** record `bakeoff_te`, `bakeoff_mix`, `bakeoff_en` and the three golden clips ([tests/golden/README.md](../tests/golden/README.md))
- [ ] **You (optional):** update the NVIDIA driver to 610 or newer to turn on GPU encoding
- [x] Preliminary Telugu bake-off on FLEURS: vasista22 CER 9.9%, IndicWhisper 14.7%, stock Whisper 32.6%
- [x] Decision record drafted as proposed ([0001](decisions/0001-asr-engine.md))
- [ ] Confirm on your own recordings (moves into Phase 2 if they arrive later)

## Phase 1

### Built
- [x] `reels new <slug>`: project folder from the template
- [x] `reels ingest <slug>`: probe, 16 kHz speech audio, one project-wide `words.json` (IDs across all takes), silences, face boxes (MediaPipe, CPU), `takes_packed.md`; cache hit when nothing changed
- [x] `edit_plan.json` v1 with `reels plan validate` (prints each segment's exact text)
- [x] `reels approve`: refuses without a real console (Claude's shell cannot approve); `render --final` needs the exact approved hash
- [x] `reels render --draft | --final`: one FFmpeg pass, per-segment seek, punch-in crops from 4K, 30 ms fades, frame-exact segments, upper-case word-by-word captions (Montserrat / Noto Sans Telugu), two-pass loudnorm to -14 LUFS
- [x] Minimal `reels-plan` skill (`.claude/skills/reels-plan/`)
- [x] `.env` for tokens (gitignored), `.env.example` committed

### Verified on a synthetic 4K two-take project
46.4 s draft from 7 segments: 1080x1920, constant 30 fps, H.264 High, AAC 48 kHz, 1391 frames
(exactly the planned length), -14.7 LUFS, -1.0 dB peak. Render time 9 s (CPU x264). Captions
sit on the safe zone's lower edge, the spoken word is highlighted, and punch-ins are visible.
`render --final` refused without approval. Second ingest was a cache hit.

### Exit test (needs you)
1. `uv run reels new <slug>`, put a real 4K 9:16 talking-head clip (with retakes) in `raw/`.
2. Ask Claude to plan it (the `reels-plan` skill), then watch the draft.
3. If you would post it: `uv run reels approve <slug>`, then `uv run reels render <slug> --final`.

Also verified: a Telugu synthetic project (FLEURS audio) ingests with the Telugu fine-tune and
renders correctly shaped Telugu captions.

Not yet checked: face-based crops on a real face (synthetic footage has none), and caption timing
by ear on real speech.
