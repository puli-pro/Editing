# Security and supply-chain review (Phase 8, 2026-12-01; re-checked 2026-12-10)

Every third-party piece the pipeline runs, what it can reach, and how it is pinned. Re-read this before adding a
tool, skill, plugin or MCP server, and add a row.

| Component | Source / pin | Runs | Network | Licence | Verdict |
|---|---|---|---|---|---|
| FFmpeg 9.1 full build | winget Gyan.FFmpeg; version in `tools.lock.yaml` | every step | none | GPL build (local use only; never redistributed) | OK |
| faster-whisper, CTranslate2 | `uv.lock` | ingest, QA drift | first run downloads `large-v3-turbo` from Hugging Face | MIT | OK |
| IndicWhisper medium (CT2) | `models/ct2/` (converted locally); sha256 in `tools.lock.yaml` | Telugu ingest | none at run time | MIT | OK |
| MediaPipe | `uv.lock` | face detection, matte fallback | `ingest/faces.py` fetches its two model files from storage.googleapis.com once | Apache-2.0 | OK |
| HyperFrames 0.10.34 | `hyperframes/package-lock.json` (exact version + integrity hash) | `reels insert`, `reels cover` | **sends usage telemetry to PostHog (us.i.posthog.com) by default**; also has HeyGen login/billing commands we never call | Apache-2.0 | **Fixed:** every call (`render/insert.py` `hyperframes_env`) sets `HYPERFRAMES_NO_TELEMETRY=1`, `DO_NOT_TRACK=1`, `HYPERFRAMES_NO_UPDATE_CHECK=1`, `HYPERFRAMES_NO_AUTO_INSTALL=1` and `HYPERFRAMES_SKIP_SKILLS=1`, and drops every environment variable named like a key, token, secret, password or credential (0.10.34 can schedule a background install of a newer version, check for skills updates and read a `.env` in its working folder; ours has none there); templates are CSS-only, so no GSAP/CDN fetch at render time |
| Chrome headless shell 158 | `npx hyperframes browser ensure` → `~/.cache/hyperframes` (284 MB) | HyperFrames renders | none beyond the one download | Chromium BSD-style | OK |
| Earshot 1.0.0 | uv tool from git, **commit 7a7f7c5c70d4a763a1eca4b3666af7c77e313f97** (pin it on reinstall, see `sfx/README.md`) | one-off `kit render` | none for `kit` (the optional `listen` models are never installed) | MIT; outputs free for any use | OK |
| onnxruntime-gpu 1.23.2 + CUDA/cuDNN wheels | `WORKER_DEPS` in `cutout/setup.py`; isolated `uv run --isolated` env | Phase 7 matte worker only | wheels from PyPI on first use | MIT (NVIDIA libs under NVIDIA terms, local use) | OK; never shares an environment or process with faster-whisper |
| RVM MobileNetV3 fp16 | `reels setup --cutout` → gitignored `models/rvm/`; size + sha256 checked | matte worker | one download from GitHub releases | **GPL-3.0** | OK: never committed (a test asserts `models/` is ignored and untracked); repo stays MIT |
| MediaPipe Hand Landmarker (`hand_landmarker.task`) | `reels setup --hands` → `models/mediapipe/`, Hugging Face `litert-community/MediaPipe-HandLandmarker-Full` pinned to revision `74806d5014cd…`, 7,819,105 bytes, sha256 `fbc2a300…cde1` checked on every setup, byte-identical to Google's official file (same size and md5); no token needed | hands for captions and graphics | one download | Apache-2.0 | OK |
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

## Re-check 2026-12-11 (Phase 14.5: HyperFrames 0.10.2 to 0.10.34, wyzowl/sfx-kit)
HyperFrames 0.10.34 (Apache-2.0) is pinned exactly in `hyperframes/package-lock.json`; `npm install` changed that one
package (the only install script in the tree is still esbuild's). New in it and handled: usage telemetry plus an update
check that can schedule a background install, a skills update check, and a `.env` read from its working folder
(`inserts/<id>/`, which has none; it reads nothing above it). All five opt-outs are set and secrets are scrubbed from
the child environment (tests in `tests/test_phase145.py`). `browser path` now reports the system Chrome 158 (the cached
headless shell 158.0.8127.88 is also present); the 23 templates render pixel-identically as stills (max difference 5 of
255) and a real transparent insert render is frame-identical to the 0.10.2 one (`docs/test-runs/2026-12-hyperframes-0.10.34-alpha.md`). wyzowl/sfx-kit is CC0; every WAV is checked against the catalogue's sha256 at install and the catalogue is pinned
in `tools.lock.yaml`.

## Re-check 2026-12-12 (Phases 15-17: hand landmarker)
One new component: the MediaPipe Hand Landmarker model from Hugging Face (`litert-community/MediaPipe-HandLandmarker-Full`,
Apache-2.0, 7,819,105 bytes), fetched only by `reels setup --hands` from one pinned revision, checked against its sha256
before it is used, and recorded in `tools.lock.yaml` so `reels doctor` sees drift. It runs on the MediaPipe runtime the
face detector already uses (no new package, CPU only). It is ungated: `HF_TOKEN` is sent only if it is already set in the
environment. The model sits in `models/` (gitignored). Phases 15-16.7 added no third-party code; the registry blocks were
audited and none vendored (`docs/registry-audit.md`). Web stock and generated inserts stay off unless a brief opts in.

## Re-check 2026-12-10 (Phases 9-13b)
No new third-party components: the device and kinetic templates, technique library, recipes, relations, blueprint
and cover changes are our own code and data. HyperFrames is still 0.10.2 with telemetry opt-outs on every call;
templates stay CSS-only (no network at render time). A GitHub remote now exists (`origin`, puli-pro/Editing);
footage, models, `.env` and `.platform.json` stay gitignored.
