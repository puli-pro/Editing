# Security and supply-chain review (Phase 8, 2026-12-01; re-checked 2026-12-10)

Every third-party piece the pipeline runs, what it can reach, and how it is pinned. Re-read this before adding a
tool, skill, plugin or MCP server, and add a row.

| Component | Source / pin | Runs | Network | Licence | Verdict |
|---|---|---|---|---|---|
| FFmpeg 9.1 full build | winget Gyan.FFmpeg; version in `tools.lock.yaml` | every step | none | GPL build (local use only; never redistributed) | OK |
| faster-whisper, CTranslate2 | `uv.lock` | ingest, QA drift | first run downloads `large-v3-turbo` from Hugging Face | MIT | OK |
| IndicWhisper medium (CT2) | `models/ct2/` (converted locally); sha256 in `tools.lock.yaml` | Telugu ingest | none at run time | MIT | OK |
| MediaPipe | `uv.lock` | face detection, matte fallback | `ingest/faces.py` fetches its two model files from storage.googleapis.com once | Apache-2.0 | OK |
| HyperFrames 0.10.2 | `hyperframes/package-lock.json` (exact version + integrity hash) | `reels insert`, `reels cover` | **sends usage telemetry to PostHog (us.i.posthog.com) by default**; also has HeyGen login/billing commands we never call | Apache-2.0 | **Fixed:** every call sets `HYPERFRAMES_NO_TELEMETRY=1` and `DO_NOT_TRACK=1` (its documented opt-outs); templates are CSS-only, so no GSAP/CDN fetch at render time |
| Chrome headless shell 158 | `npx hyperframes browser ensure` → `~/.cache/hyperframes` (284 MB) | HyperFrames renders | none beyond the one download | Chromium BSD-style | OK |
| Earshot 1.0.0 | uv tool from git, **commit 7a7f7c5c70d4a763a1eca4b3666af7c77e313f97** (pin it on reinstall, see `sfx/README.md`) | one-off `kit render` | none for `kit` (the optional `listen` models are never installed) | MIT; outputs free for any use | OK |
| onnxruntime-gpu 1.23.2 + CUDA/cuDNN wheels | `WORKER_DEPS` in `cutout/setup.py`; isolated `uv run --isolated` env | Phase 7 matte worker only | wheels from PyPI on first use | MIT (NVIDIA libs under NVIDIA terms, local use) | OK; never shares an environment or process with faster-whisper |
| RVM MobileNetV3 fp16 | `reels setup --cutout` → gitignored `models/rvm/`; size + sha256 checked | matte worker | one download from GitHub releases | **GPL-3.0** | OK: never committed (a test asserts `models/` is ignored and untracked); repo stays MIT |
| MediaPipe multiclass segmenter | `reels setup --cutout` → `models/mediapipe/` | matte fallback | one download | Apache-2.0 | OK |
| Fonts (Inter, Noto Sans Telugu, Instrument Serif, Montserrat) | `fonts/` + `LICENSES.csv`; sha256 in `tools.lock.yaml` | captions, inserts | none | OFL 1.1 | OK |
| Reference reels (Santosh clips) | `refs/` (gitignored), downloaded with the creator's OK | `reels refs analyze` | none | © the creator; studied only, never in outputs | OK |

## Claude Code surface
- Project skills: `reels-plan`, `reels-edit`, `reels-style` (model-invoked), `reels-learn` (manual only). No
  third-party skills, plugins or MCP servers are installed in this project. Doctor's `skills` check validates them.
- Hooks: `require_approval.py` (denies `reels approve`, writes to approved.json, unapproved finals) and
  `reinject_state.py` (prints state); standard library only; fail loudly on unreadable input.
- `permissions.deny`: edits to approved.json, reads of `.env`.

## Secrets
`.env` holds tokens (HF_TOKEN, GITHUB_TOKEN, SARVAM_API_KEY); `reels` loads it into the environment and never
prints it; Claude never reads it (deny rule). No token is needed by any step that runs today.

## Drift
`reels lock` records versions and hashes; `reels doctor` warns on any drift (`tool lock`). `reels golden check`
proves a reel's cuts, captions, graph, inserts and sound are unchanged after code or skill changes.

## Re-check 2026-12-10 (Phases 9-13b)
No new third-party components: the device and kinetic templates, technique library, recipes, relations, blueprint
and cover changes are our own code and data. HyperFrames is still 0.10.2 with telemetry opt-outs on every call;
templates stay CSS-only (no network at render time). A GitHub remote now exists (`origin`, puli-pro/Editing);
footage, models, `.env` and `.platform.json` stay gitignored.
