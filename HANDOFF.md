# HANDOFF: reels (Claude-directed 9:16 reel editor)

Written 2026-11-30 at the end of the first long build session. Read this first, then `CLAUDE.md`.
Goal of this file: a new session continues with zero context loss and never re-litigates a settled decision.

---

## 0. Start here (new session checklist)

1. **Start Claude Code in `E:\Editing\reels`**, not in `E:\Editing`. The approval hook, permission rules,
   the `reels-plan` skill and the `frame-qa` subagent load only from this folder. (The first session started one
   folder up and ran without them.) **Proof it worked:** a correctly started session prints
   `reels: project hooks loaded (approval guard active).` at startup. If you don't see that line, restart Claude
   Code in the repo folder before doing anything. (`uv run reels doctor` only checks that the files exist.)
2. Read, in order: this file → `CLAUDE.md` (hard rules) → `docs/phases.md` (status log) → `docs/plan.md`
   ("Revision 1" section wins over everything above it) → `docs/measurements.md` → `docs/decisions/0001-asr-engine.md`.
3. Shell setup (PowerShell; older shells miss PATH changes made by installers):
   ```powershell
   $env:PYTHONUTF8='1'; $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')
   ```
   Then everything runs through uv: `uv run reels <command>`, tests: `uv run python -m unittest discover -s tests`.
4. Sanity: `uv run reels doctor` (expect 1 WARN: NVENC needs a newer NVIDIA driver) and the test suite (103 pass).

---

## Creative direction (set 2026-11-30)

**The finished reels should follow https://santoshclaudeskill.pages.dev/** (editing style, visual aesthetic, presentation).
Details, tokens and the gaps we still have: `docs/creative-direction.md`. Hard rules still win (nothing on the face).

## 1. The user and how they want to work

- **Who:** a Telugu-speaking creator in India (Git name `pavan-works`). Makes talking-head phone videos in
  **Telugu, English and Tenglish** (Telugu with English tech words). First real clip: a Telugu-English "3 phone
  settings" tips video with a music bed.
- **Global preferences** (`C:\Users\pulip\.claude\CLAUDE.md`, always apply):
  - Design craft standard: everything must look crafted by an experienced human designer, never generic or
    "AI-made". Sweat small things (alignment, contrast, clipping, seams). Review like a critical art director,
    and check the real output (frames), not just the code.
  - Work **one phase at a time**: show what changed, then wait for approval before the next phase.
  - **Verify before presenting**: tests, then the real output; say plainly what was and was not verified.
  - Never change business logic or data when restyling; no new dependencies without need.
  - Keep replies short: what changed, what was and was not verified, then ask.
- **Git expectations (user asked explicitly):** conventional commits, one feature per commit, a clean documented
  history. Each phase or pass on its own branch, fast-forward merged into `main` when verified. Every commit
  ends with the attribution line the harness gives for the current model (this session used
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; a new session may be told a different model name).
- **The user reviews in files:** they edit `projects/<slug>/plan.md` with ✅ marks and notes. Read it before acting.
- **They like being challenged:** they bring suggestions (often from other AI tools) and want honest evaluation,
  not agreement. Two examples from this session: "use `-filter_complex_script`" (wrong: removed in FFmpeg 9.1,
  already handled) and "bind qa_patch to approved.json" (right idea; refined to bind to the current plan hash).

---

## 2. Product goal and the ideology behind every design choice

**Goal:** raw talking-head takes in → a finished 9:16 Instagram Reel / YouTube Short out, with Claude Code as the
editor and the creator approving every final render. Telugu, English and Tenglish are first-class.

**Core principles (keep them; they were each validated on real footage):**

1. **Code measures and executes; Claude judges and plans; the user approves.** Anything that must hold every time
   lives in the CLI or a hook, never only in skill prose.
2. **Evidence over assumption.** Every non-trivial choice was measured (ground-truth word timings, FLEURS Telugu,
   real footage, seeded defects). When a fix helps one case and hurts another, isolate variables and measure
   before shipping (see the windowing saga in §5). Never ship a regression silently.
3. **Test on real footage early.** Synthetic tests passed while the first real clip broke six things. Real
   footage is the exit test for every phase.
4. **Word IDs, not seconds.** `edit_plan.json` segments are word ranges. Times resolve at render time, so cuts
   never land inside words. Cuts between consecutive words keep all audio (picture-only cuts).
5. **Approval is sacred.** Only the user runs `reels approve`, in their own terminal. Three layers enforce it:
   the CLI refuses without a real console, a PreToolUse hook denies it, `permissions.deny` blocks edits.
6. **Mechanical vs creative changes.** QA may make whitelisted mechanical fixes (`qa_patch.json`: caption nudge,
   gain, words per card, small padding, backing box). Those never change the approved plan. Anything creative
   needs a new plan and re-approval. Patches are bound to the exact plan they were made for.
7. **Deterministic-first QA, then one image.** Code checks spec, loudness, safe zone, face cover, contrast, sync,
   missing captions. Claude sees one 12-frame contact sheet via a cheap subagent, never raw frames in the main
   conversation (token budget).
8. **Licence-clean by default.** GPL/non-commercial tools stay optional and are never committed (RVM, MatAnyone…).
9. **Honesty in reporting.** Say what failed, what was not verified, and what was traded off.

---

## 2b. State on 2026-12-01 (read this first; older sections below describe Phases 0-3 in detail)

**All planned phases (0-8) are built** and on `main` up to Phase 7; Phase 8 is on `phase-8` awaiting review.
Status, exit tests and findings per phase: `docs/phases.md`. Creative target: `docs/creative-direction.md`
(santoshclaudeskill.pages.dev). Gaps and ideas: `docs/creative-audit.md`. Supply chain: `docs/security.md`.

| Phase | What it added |
|---|---|
| 4 | `reels-edit`, `reels-style` skills; any-footage guide; trigger prompts |
| 5 | presets (editorial default, calm-story, high-energy, santosh-inspired draft), HyperFrames inserts placed on word IDs and never on a face, push-in, Reference Intelligence (`reels refs ...`) |
| 6 | Earshot SFX cues on words + auto rules, music licence gate, cards, hook/section templates, caption suppression |
| creative pass | cut every breath (tightening), one key word per caption, retention QA |
| 7 | text behind the head: RVM matte in an isolated GPU worker (25 fps), MediaPipe fallback, QA >= 70% visible |
| 8 | `reels learn` + `/reels-learn`, learned glossary, plan history, `tools.lock.yaml`, golden fingerprints, security review, cover, spec chip, breadcrumb |

New commands: `insert`, `cutout`, `setup --cutout`, `refs analyze|sheet|aggregate|promote`, `learn`, `cover`,
`lock`, `golden snapshot|check`. Waiting on the creator: approve/merge Phase 8, watch drafts, the four caption
questions in my-first-reel/plan.md, golden clips, a 3-reel set of their own references.

## 3. Current state (what exists and works)

**Phases done:** 0 (setup), 1 (one working reel), 2 (Telugu + synced captions), 3 (QA + approval guard), plus a
**hardening pass** (10 improvements after the first real clip) and **plan-binding + Tenglish**.
All on `main` (52 commits, 103 tests passing, clean tree). Old branches (`phase-1/2/3`, `real-clip-fixes`,
`hardening`, `plan-binding-tenglish`) are fully merged and can be deleted.

### Commands (`uv run reels <command>`)
| Command | What it does |
|---|---|
| `doctor` | Checks Python/UTF-8, FFmpeg/libass, NVENC (real test encode), GPU, Node, disk, speech-to-text on CUDA, and the Claude guard; writes `.platform.json` |
| `new <slug>` | Creates `projects/<slug>/` from `projects/_template/` |
| `ingest <slug>` | Probe, 16 kHz audio, transcript (`words.json`, IDs across takes), word-edge snapping, silences, audio diagnostics (music bed, language probe, untranscribed speech), faces + jaw movement, `takes_packed.md`. Cache hit when nothing changed |
| `plan validate <slug>` | Validates `edit_plan.json`, prints each segment's exact text, warns on pacing (holds > 8 s), slow hook (> 0.3 s), length vs the platform window and vs the brief's `target_seconds` |
| `captions <slug>` | Every caption word with ID, confidence and flags (LOW, LONG, EN, FIXED) → `analysis/caption_review.md` |
| `approve <slug>` | **User only.** Hashes the plan into `approved.json` (also records the QA patch in effect) |
| `render <slug> --draft / --final` | One-pass FFmpeg render; `--final` needs the approval hash to match |
| `sheet <slug>` | Rebuilds `qa/sheet.jpg` for the latest render (no full QA) |
| `qa <slug> [--fix] [--no-drift]` | Spec, loudness, safe zone, face cover, contrast, missing captions, caption sync; `qa/sheet.jpg`; `--fix` patches and re-drafts (≤ 2 loops) |
| `asr bench / transcribe` | Speech-to-text benchmarking (`--windowed`, `--batched`, `--snap`, `--model`) |
| `reference init / score <slug>` | Corrected transcript → real WER/CER (regression set) |
| `clean <slug> [--keep N]` | Deletes old drafts, work folders, QA test variants |

### Repo map
```
src/reels/  cli doctor env ff paths project winenv maintain
            asr/     base (words.json schema) faster_whisper (sequential | batched | windowed) refine (edge snapping) bench registry
            ingest/  run audio transcribe faces (tiled detector + jawOpen) diagnose pack
            plan/    schema (validate, join_contiguous, pacing) load approval qa_patch captions_review
            render/  run graph (filtergraph) captions_ass loanwords translit
            qa/      checks (spec, loudness, captions geometry, face cover, contrast, uncaptioned) drift sheet run
            refs/ cutout/   (empty packages: Phases 5 and 7)
.claude/    settings.json (deny + hooks) hooks/{require_approval,reinject_state}.py agents/frame-qa.md skills/reels-plan/
presets/clean-punch.yaml  platforms/{reels,shorts}.yaml  fonts/ (Montserrat ExtraBold, Noto Sans Telugu Bold, OFL)
scripts/    benchmarks, FLEURS set, model fetch/convert, TTS ground truth, qa_selftest (seeded defects), fonts
docs/       plan.md (research plan + Revision 1) phases.md measurements.md asr-bakeoff.md windows-setup.md decisions/
tests/      103 unit tests + golden Telugu shaping image (tests/fixtures/telugu_shaping.png)
```
Not in Git (gitignored): `projects/*` except `_template`, `models/`, `.cache/`, `.env`, `.platform.json`.

### Per-project files (`projects/<slug>/`)
`brief.yaml` · `raw/` (takes) · `analysis/` (words.json immutable, takes_packed.md, faces.json, diagnostics.json,
caption_review.md) · `plan.md` (human plan; the user annotates it) · `edit_plan.json` · `approved.json` (user only) ·
`qa_patch.json` (+ `.stale.json`) · `renders/draft|final/` · `qa/qa_report.json, sheet.jpg, drift.json`.

### Models on disk (`models/`, gitignored)
- `ct2/indicwhisper-te-medium` (**Telugu default**, MIT, from AI4Bharat Vistaar zip, converted with `scripts/convert_to_ct2.py`)
- `ct2/vasista22-te-large-v2` (Apache-2.0, alternative), `hf/` (originals), `mediapipe/` (face detector + landmarker, Apache-2.0)
- faster-whisper `large-v3-turbo` in the HF cache (English).
- `.cache/samples/`: FLEURS Telugu set (`fleurs_te_30.wav/.txt`), TTS ground truth (`tts_truth.*`), test clips.

### Projects
| Slug | What | State |
|---|---|---|
| `my-first-reel` | **The user's real clip** (64.6 s, 1080x1920, Telugu-English, music bed) | Draft `renders/draft/my-first-reel-20261130-170550.mp4` passes QA; 41 user-confirmed caption fixes applied; `qa_patch` = backing box (bound). **Not approved yet.** Brief: `target_seconds: 55` (creative aim; validation warns at 64.6 s), `caption_mode: te-mixed` |
| `real-nasa` | NASA ISS Thanksgiving message (public domain, 720p 59.94 fps, multi-speaker) | Test footage; used by `scripts/qa_selftest.py` |
| `real-portrait` | 9:16 crop of the NASA clip | Seeded "caption over face" defect test |
| `demo-synthetic`, `demo-telugu` | Synthetic 4K test pattern + TTS / FLEURS audio | Pipeline tests |

---

## 4. Key decisions (settled, with evidence; do not re-open without new evidence)

| Area | Decision | Why (measured) |
|---|---|---|
| Architecture | One `reels` Python CLI + coarse skills, not 10 skills | Matches Anthropic skill guidance; user's own review (`E:\Editing\My_suggestions.md`) |
| CLI framework | stdlib argparse, minimal deps (pyyaml core; extras `asr`, `vision`) | No dependency without need |
| Package manager | **uv** with committed `uv.lock`; `tool.uv.required-environments` = win_amd64 | Newest `nvidia-cublas-cu12` has Linux-only wheels |
| English ASR | faster-whisper `large-v3-turbo`, int8_float16, sequential, `condition_on_previous_text=False`, `hallucination_silence_threshold=2.0` | Without these a warm run invented ~50 words (WER 0.6% → 31.8%) |
| Telugu ASR | **IndicWhisper medium, 10 s windows overlapping 5 s, handed over at pauses (else at the next window's start, never within 2 s of a window end), audio end padded with 5 s silence, one greedy pass per window** | Creator's clip: 129 → 197 words, 0 stretched words; FLEURS CER 10.6%. vasista22 (FLEURS winner, CER 9.9%) dropped most sentences on real mixed speech; stock Whisper ~33% CER and loops |
| Rejected ASR settings | Batched window decoding (3–4x faster, dropped ~60/531 FLEURS words); `no_repeat_ngram_size` / `repetition_penalty` (turn Telugu byte tokens into gibberish); temperature fallback (348 s and loops); `hotwords` style hints (inserted an unspoken word) | Measured |
| Word timing | Snap word edges to silences (threshold = noise floor + 15 dB) | After-pause words were ~360 ms early; now 28 ms median (EN, ground truth), Telugu 195 → 30 ms |
| Missed speech | VAD gaps + **stretched words** (> 1 s and > 3x median) | Model hid a phrase inside one 1.44 s word at 99.8% confidence; with a music bed VAD hears speech everywhere |
| Caption sync QA | Pass on drift (offset ≤ 40 ms, median ≤ 50 ms, ≥ 60% matched); per-word scatter = jitter warning | Telugu had offset −1 ms but ±300 ms outliers from re-transcription noise |
| Framing | Per-segment crop on the **talking** face (jawOpen variance across face tracks), tiled face detection for wide frames | One median face cropped between two people; detection 30% → 96% |
| Captions | 1–3 words/card, upper case, spoken word in yellow `#FFD400`, card pops in whole (no per-word scaling), breaks at phrases (never end on "the/on/to", no orphans) | Real-footage review |
| Caption modes | `te-mixed` (default for te-en: Telugu script, English loanwords in English), `tenglish` (default for tenglish: Latin letters, English spelled as English), `te-script`, `english` (English speech only; no translation) | Creator preference + common Telugu reel style |
| Loanword matching | Consonant skeleton + spelling similarity ≥ 0.6, Telugu case endings kept (డిస్ప్లేని → display ని), vowel-ending Telugu words must end in a long vowel sign, same opening vowel, native stoplist | False matches seen and fixed: మీకు→mic, అది→audio, అంతర్→enter, క్లిగ్→college |
| Contrast fix | QA measures accent vs background; ≥ 25% low cards → `caption_backing` → libass **BorderStyle 4** (one translucent box per line, 4 px outline), margins +8/+20 | BorderStyle 3 drew seams per text run; first box sat on the safe-zone edge |
| Rendering | Per-segment seeked inputs, one filtergraph file passed with `-/filter_complex` (FFmpeg 9.1 removed `-filter_complex_script`), setpts/asetpts after trims, two-pass loudnorm −14 LUFS / −1 dBTP, libx264 (NVENC when driver allows) | Frame-exact segments verified |
| qa_patch binding | Bound to sha256 of the current `edit_plan.json` (not approved.json); stale → `qa_patch.stale.json` | QA runs before approval exists |
| Renderer for motion (future) | HyperFrames (Apache-2.0) for overlays only; Remotion optional | Remotion company licence above 3 people |
| Background matting (future) | RVM via onnxruntime-gpu on 2–6 s windows only, downloaded not committed (GPL); MediaPipe fallback | Speed/VRAM on RTX 3050 6 GB |

---

## 5. How I think about this project (reasoning patterns worth keeping)

- **Measure against ground truth, not proxies.** The Windows TTS engine reports word positions: that gave exact
  timing truth (note: write 16 kHz, its clock is 16 kHz). FLEURS gives Telugu text truth. Real footage gives truth
  about everything else.
- **When a metric looks too good or too bad, suspect the measurement first.** Examples: a 7.8 s timing error was a
  sample-rate mismatch; "late captions missed" was a bad seeding method (`-itsoffset` vs `adelay`); "caption over
  face missed" was a seed that never put the face under the caption.
- **Isolate variables.** The windowing problem had three interacting changes (overlap, ownership, batching); a
  2×2 experiment showed batching was the culprit for one regression and ownership for another, and the final
  rule (hand over at pauses) fixed both.
- **Check the look, not just the numbers.** The backing box passed QA but had seams; only a frame crop showed it.
- **Prefer the smallest change that fixes the root cause**, and record the finding in the code comment where the
  fix lives (most modules explain *why* with the measured numbers).
- **Fail loudly, never silently.** A hook that failed open on a byte-order mark was worse than one that errored.

---

## 6. Windows / tooling pitfalls already hit (save hours)

- `sys.stdin.isatty()` is **True for NUL** on Windows; the approval guard also requires `GetConsoleMode`.
- PowerShell pipes a **UTF-8 BOM** to native programs; hooks must decode `utf-8-sig`.
- Python defaults to **cp1252**; `PYTHONUTF8=1` is set for the user; always `encoding="utf-8"`.
- Shells opened before an install miss PATH changes (FFmpeg): refresh PATH (§0).
- Bash heredocs / Python string escapes: `"\f"` and `"\t"` in ASS tags become form feed/tab; use raw strings
  `r"{\fscx92...}"`. f-strings cannot contain backslashes in expressions.
- FFmpeg `select='eq(n,..)+...'` with hundreds of terms runs out of memory: batch (60 per call).
- FFmpeg filter paths: use relative paths with `cwd=work` (drive colons break filter parsing); `fonts_dir_for()`
  copies fonts when work and repo are on different drives.
- NVENC with FFmpeg 9.1 needs **NVIDIA driver ≥ 610** (current 581.95) → libx264 fallback (fast enough: ~11 s per 64 s reel).
- `faster-whisper` depends on CPU `onnxruntime`; Phase 7 needs `onnxruntime-gpu` (never both): plan a uv
  `override-dependencies` swap and test it.
- The auto-mode classifier blocks Claude from running `reels approve` even as a test (correct). Test approval
  logic with unit tests only.
- Wikimedia blocks unauthenticated downloads (429) without a contact User-Agent; do not fake one. NASA media and
  Hugging Face downloads worked.
- Project agents (`frame-qa`) are unavailable if the session started outside the repo; fallback: general-purpose
  subagent with `model: haiku` told to follow `.claude/agents/frame-qa.md`.

---

## 7. Pending tasks

### Waiting on the user
1. **Four caption questions** in `projects/my-first-reel/plan.md`: w_0063 (మీని → మీద? not ticked), w_0195
   (మనకున్ని → మనల్ని? not ticked), w_0092 ("లేది" at ~29 s: what was said?), w_0153 ("అంసెట్" at ~48.8 s; user
   wrote "He told Like chesi save": "search" or something else?).
2. **Watch the draft, then approve** (`uv run reels approve my-first-reel`, then `uv run reels render my-first-reel --final`) or give notes.
3. Decide the **length** (64.6 s vs 60 s target; the two asks, segments 2 and 11, are the trim candidates) and
   whether this reel should use **Tenglish** captions (`"mode": "tenglish"` in `edit_plan.json`).
4. **Correct a reference transcript** (`uv run reels reference init my-first-reel`, edit `reference.txt`) to get
   real accuracy numbers and a regression set.
5. Record the **golden clips** (`tests/golden/README.md`): clean, retake-heavy, noisy; ideally 4K 9:16, plus a 2-min
   Telugu/Tenglish/English sample with what was said written down.
6. Optional: update the **NVIDIA driver to ≥ 610** for GPU encoding.

### Engineering backlog (my suggestions, roughly by value)
1. **Telugu decoding speed** (~real time now). Investigate why `BatchedInferencePipeline` with `clip_timestamps`
   drops words (likely `without_timestamps=True` / different decoding options in batched mode); if fixed, re-enable
   `batch_windows` after re-running FLEURS + the creator's clip. Or try `beam_size=1` and measure CER.
2. **Retake-heavy footage is untested.** The creator's clip had no retakes. Take selection (Claude reading
   `takes_packed.md`) needs a real retake-heavy golden clip before Phase 4 ships `reels-edit`.
3. Loanwords still missed: "follow/on/off" (short skeletons). Add tests from each new real clip; grow the
   COMMON list; consider letting the brief's glossary carry Telugu spellings.
4. Telugu words are long: consider `words_per_card` 2 for te-script cards, or width-aware card breaking.
5. Music-bed reels: cuts that remove material will chop the music; recommend voice-only takes, or add a
   longer crossfade at non-contiguous cuts when `music_bed` is true.
6. Auto-generate `plan.md` from `edit_plan.json` + captions review (currently hand-written by Claude).
7. Delete merged branches; consider tags per phase (`v0.3-phase3` …).

---

## 8. How to build the next phases (my recommendations)

Phase numbering is "Revision 1" in `docs/plan.md`. Keep the pattern that worked: branch per phase, measure,
real-footage exit test, frame review, user approval, fast-forward merge.

### Phase 4: the three core skills, complete
- **`reels-edit` skill (new):** owns everything after approval-request: render, QA, frame review, and turning
  natural-language notes ("tighten the hook", "caption says cloud, should be Claude", "cut the follow ask") into
  minimal `edit_plan.json` diffs, then re-validate → re-draft → `qa --fix`. Hard rules at the top (never approve;
  copy `was` from words.json; any plan change invalidates the patch and the approval).
- **`reels-style` skill (new):** presets, caption mode/fonts/colours, transitions, motion treatments; later
  Reference Intelligence (Phase 5). Keep descriptions disjoint from `reels-plan` so triggering stays clean.
- `reels-plan`: trim to planning only once `reels-edit` exists (move render/QA steps there).
- **Trigger evals:** use the skill-creator plugin with ~10 should/should-not prompts per skill; target ≥ 90%.
- Exit test: a one-line note re-renders in < 2 min (measure), and each skill triggers correctly.

### Phase 5: styles, motion graphics, Reference Intelligence v1
- Presets `high-energy.yaml` and `calm-story.yaml` (parameters in `docs/plan.md`); the renderer already reads
  pacing/caption params from presets.
- HyperFrames inserts (titles, follow CTA, app screens) rendered as alpha overlays by an `insert-builder` subagent,
  composited in the existing filtergraph (`overlay`). Pin the exact version; check Windows Smart App Control vs `sharp`.
- Reference Intelligence: `refs/<id>/` → `reels refs analyze` (cuts, shot length, BPM, palette, caption regions,
  no tokens) → one cut-triplet sheet → `ref-analyst` subagent writes a technique card → `library/patterns.md` →
  user approves promotion to a preset. References are never rendered into outputs.
- Card pop for mixed-script cards and per-word emphasis: verify there is no layout jitter (whole-card scaling only).

### Phase 6: sound effects and advanced effects
- Earshot (MIT) kit rendered once into `sfx/` with `LICENSES.csv`; SFX cues tied to word IDs / cuts in the plan;
  mix under voice; the music licence gate (QA blocks tracks without a licence row).
- Speed ramps and transitions defined in presets; keep "restraint" (one effect per idea change).

### Phase 7: background removal (GPU matting)
Guardrails (set by the creator, 2026-12-01), enforced in code from the first commit:
1. **VRAM handoff**: unload Whisper / CTranslate2 (and free CUDA) before `onnxruntime-gpu` loads RVM; assert free VRAM before loading; never both at once on the 6 GB RTX 3050.
2. **GPL-3.0 isolation**: RVM weights only via `reels setup --cutout` into gitignored `models/`; never committed; the repo stays MIT. MediaPipe Selfie Segmenter (Apache-2.0) is the fallback.
3. **Pre-roll + frame parity**: feed ~1 s of pre-roll into RVM for each 2-6 s window so its temporal state settles, trim it off, and assert the matte's frame count equals the a-roll window's exactly before compositing behind-head text.
- RVM MobileNetV3 via `onnxruntime-gpu` on the marked 2–6 s windows only, ~1 s pre-roll, frame-count assertion,
  MediaPipe fallback; unload Whisper first (6 GB VRAM). Solve the onnxruntime vs onnxruntime-gpu conflict first.

### Phase 8: `/reels-learn` and hardening
- `disable-model-invocation` skill that turns the user's corrections into short rules in `learnings/LESSONS.md`;
  feed `word_overrides` history into the glossary; SHA-pin third-party skills; security read of every MCP/skill.

---

## 9. Constraints and rules (non-negotiable)

- Never run `reels approve`, pipe input to it, or type it through a terminal tool; never create/edit/delete `approved.json`.
- Never put seconds in `edit_plan.json`; never edit `analysis/words.json` (use `word_overrides` with `was`, copied from words.json; `""` hides a word).
- Only write caption fixes the user confirmed.
- Never read, print or commit `.env` (tokens: HF_TOKEN, GITHUB_TOKEN, SARVAM_API_KEY; values unknown to Claude).
- Licences: no GPL/non-commercial code or weights in the repo; every font/sound/track needs a `LICENSES.csv` row.
- Downloads: state source, size and licence; respect sites' bot policies; never fake a User-Agent.
- GPU steps one at a time (RTX 3050 6 GB). FFmpeg always via argument lists.
- One phase at a time with the user's approval; conventional commits; branch per phase.
- Keep CLAUDE.md under ~100 lines; SKILL.md under 500 lines with hard rules at the top.

---

## 10. Machine and environment

Windows 11 Home · NVIDIA GeForce RTX 3050 6 GB Laptop (driver 581.95) · i5-13450HX · 16 GB RAM · E: drive ~94 GB free (2026-11-30).
Python 3.11.9 (uv `.venv`), Node 22.14, Git 2.48, FFmpeg 9.1 full build (gyan.dev, winget), uv 0.11.
Measured speeds: English ASR RTF ~0.04 (GPU); Telugu windowed ~1.0; ingest of a 64 s clip ~95 s; draft render ~11 s (libx264); QA with drift ~2–3 min.

## 11. Review of this handoff (second session, resolved)

A new session read everything and found seven inconsistencies; all are fixed on `main`: stale ASR docs
(vasista22 / "provisional"), `reels sheet` not wired, `target_seconds` never read, brief `caption_mode` and BOM,
the windowed mode label saying "batched", a stale approval docstring, and no proof that hooks loaded. Disk space
and the attribution line were updated here. The Phase 1 exit test assumed 4K footage; the creator's clip is
1080p, so punch-ins are soft (the renderer warns). That is expected, not a bug.

## 12. Related files outside the repo (`E:\Editing`)

- `PRD_AI_Video_Editing.md`: original product plan (Pinterest section removed).
- `AI_Video_Editing_Research_and_Toolchain.md`: merged tool research + video/creator notes.
- `My_suggestions.md`: the user's architecture review (1 CLI + 3 skills, word IDs, scene cache, deterministic-first QA).
- `reports/Claude video editing repo plan.md` + `research_notes/…/`: the deep-research report (the
  `analysis_segmentation` note was never saved; its content is in the report). `docs/plan.md` is the in-repo copy.
