# HANDOFF: reels (Claude-directed 9:16 reel editor)

Updated 2026-12-26. `main` holds Phases 0-19.5, the content-aware pass (2026-12-14), the meaning layer and web
stock (2026-12-15), the autonomy layer (2026-12-18), voice/music separation, Story Understanding and visual selection
(2026-12-19), caption formats, the creative library, enhancement and film clips (2026-12-20), speech design,
typography and the wiring audit (2026-12-21), and art direction, readable type and scene-led large words (2026-12-24 to
12-26). Waiting to be merged: `fix/language-check-and-outline` (2026-12-26 review fixes). No draft has been rendered with the last two. The first whole-pipeline run (Video_2) ended in a
creator-approved final; the second (two-tutorials) did too, on 2026-12-18 (see §3). Read this first, then `CLAUDE.md`.
Goal: a new session continues with zero context loss and never re-litigates a settled decision.

---

## 0. Start here (new session checklist)

1. **Start Claude Code in `E:\Editing\reels`**, not `E:\Editing`. Hooks, permission rules, skills and subagents load
   only from this folder. Proof: the SessionStart hook prints `reels: project hooks loaded (approval guard active).`
   at session start. Seeing it only when you run the script by hand means the session started elsewhere and the
   approval hook is NOT active: restart in this folder.
2. Read, in order:
   1. this file
   2. `CLAUDE.md` (hard rules, core development rules, creative principles, commands)
   3. The newest records: `docs/art-direction-2026-12-24.md`, `docs/speech-design-2026-12-20.md` (its "Current rules"
      first), `docs/wiring-audit-2026-12-21.md`, `docs/typography-2026-12-21.md`, `docs/enhance-2026-12-20.md`,
      `docs/visual-selection-2026-12-19.md`; then `docs/story-refinement-2026-12-19.md` (Story Understanding, with its acceptance checks),
      `docs/autonomy-architecture-2026-12-18.md` (status, autopilot, journal, insights),
      `docs/quality-audit-2026-12-15.md` and `docs/pipeline-audit-2026-12-15.md` (the two-tutorials run, the meaning
      layer); older: `docs/test-runs/phase-19-audit.md`, `docs/phase-17-compositor-audit.md`,
      `docs/test-runs/2026-12-video-2.md` (the first approved final)
   4. `docs/phases.md` (status log)
   5. `docs/plan.md` (plan of record; Revision 12 is the newest and wins: what 2026-12-20 to 2026-12-26 built; Revision 10: 2026-12-14 to 12-19; Revision 7 holds the Phase 20 roadmap)
   6. `docs/creative-direction.md` and `docs/creative-intelligence-schema.md` (what good looks like; the data model)
   7. `docs/architecture.md`
3. Shell (PowerShell; refresh PATH in old shells):
   ```powershell
   $env:PYTHONUTF8='1'; $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')
   ```
   Everything runs through uv: `uv run reels <command>`; tests: `uv run python -m unittest discover -s tests`.
4. Sanity: `uv run reels doctor` (ready, 1 WARN expected: NVENC needs NVIDIA driver 610+). Tests: 1297
   (2026-12-26; a few minutes, longer cold, because the MediaPipe cutout and hand tests load models). In a worktree
   without `npm ci` in `hyperframes/`, three insert-cache tests stop with "HyperFrames is not installed".
   `reels hands` needs `reels setup --hands` once.
4b. **What needs attention:** `uv run reels status` (also printed at session start). `uv run reels next <slug>` runs the
   safe steps; `uv run reels journal --failed` shows what broke and whether it was the machine or the pipeline;
   `uv run reels insights` reads every video together. Design: `docs/autonomy-architecture-2026-12-18.md`.
5. **No video renders unless the user asks for one** (core development rule). Verify code with unit tests and
   templates as still pages in the browser. The preview config is the parent folder's `E:\Editing\.claude\launch.json`
   (`device-previews`, port 8765, serves `reels/.preview-devices/`); the repo's own
   `.claude/launch.json` (`beat-stills`) points at an old temporary folder and is unused.
6. **If the user asks Claude to run `reels approve`**: explain that the hook and the console check refuse it by
   design, prepare everything else, and ask them to run `uv run reels approve <slug>` in their own terminal.
   (2026-12-10: exactly this happened; the user ran it and the final was rendered.)

---

## 1. The user and how they work

- **Who:** a Telugu-speaking creator in India making talking-head phone videos in Telugu, English and Tenglish
  (Telugu with English tech words). GitHub `puli-pro`; another Claude session committed as `pavan-works`.
- **Global preferences** (`C:\Users\pulip\.claude\CLAUDE.md`): designer-grade craft, never generic; review like an
  art director against the real output; verify before presenting; never change business logic when restyling; no new
  dependencies without need; short replies (what changed, what was and was not verified, then ask).
- **Rules they set here:**
  - no video generation during development or after each change, only when asked
  - a universal pipeline: examples are principles to generalise, never hard-coded styles
  - one phase at a time
  - replies contain only the important things
  - nothing ever sits on a face
  - prove work on unseen clips
- **Git:** conventional commits, a branch per phase or pass, fast-forward merge into `main` when the user approves,
  ask before pushing. Every commit ends with the attribution line the harness gives for the current model.
- **They review in files** (`projects/<slug>/plan.md`) and like being challenged: evaluate suggestions honestly.
  They often paste suggestions from other AI tools: check each against the code before agreeing.
- **Environments:** uv only. Optional heavy tools (Demucs, the RVM worker) run in isolated `uv run --isolated`
  environments, never in the project's `.venv` (creator, 2026-12-19).
- **Next:** the creator watches a draft with art direction on (Nani and two-tutorials were offered, 2026-12-26), rates
  the reels, then the Phase 20 go-ahead. Fold
  every new note into the pipeline first (CLAUDE.md core rule 5), then this file and `docs/plan.md`.

---

## 2. Product goal and principles

**Goal:** raw talking-head takes in, a finished 9:16 Reel / Short out that feels directed by an expert human editor,
for any video, with the creator approving every final. Telugu, English and Tenglish first-class.

1. **Code measures and executes; Claude judges and plans; the user approves.** What must always hold lives in the CLI
   or a hook.
2. **Decide from the content, never from constants:**
   - theme from the footage (`reels look`)
   - graphics from the words (`reels devices`)
   - techniques from the measured profile (`reels techniques select`)
   - placement and sizes from the face and the free space
3. **Creative knowledge accumulates as data** (technique library, recipe atoms, relation graph), and is re-ranked
   only by explicit evaluations.
4. **Evidence over assumption.** Measure against ground truth; isolate variables; never ship a regression silently.
5. **Word IDs, not seconds.** Every cut and every graphic move is timed by a word ID.
6. **Approval is sacred** (CLI console check + PreToolUse hook + `permissions.deny`).
7. **Mechanical vs creative changes:** QA patches whitelisted fields (`qa_patch.json`); anything creative is a new
   plan and a new approval.
8. **Deterministic QA first, then one image** (12-frame sheet via `frame-qa`) plus the techniques' visual checklist.
9. **Licence-clean:** GPL / non-commercial tools stay outside Git (RVM in `models/`).
10. **Prove it on an unseen clip:** a clip the library learned from is training data, not a test.
11. **Honest reporting.**

---

## 3. State on 2026-12-26

### Branches and remote
- Remote `origin` = https://github.com/puli-pro/Editing.
- `main` holds Phases 0-19.5, the steps 1-4 fixes (`fix/steps-1-4-gaps`), the library consolidation and playbook
  (`library-consolidation`) and the content-aware pass (`content-aware-pipeline`), merged and pushed 2026-12-14 at the
  creator's request. Start new work on a new branch from `main`; push and merge only when the user says so.
- 2026-12-15: `claude/project-thread-uktni0` (two-tutorials run fixes, the meaning layer `reels semantics`, web stock
  inside `plan build`, the quality audit) fast-forwarded into `main`; 2026-12-18: the Gemini meaning model.
- Merged phase branches (`phase-12-recipes`, `phase-13-kinetic-text`, `phase-14.5`, `phase-15`, `phase-16`, `phase-16.5`,
  `phase-17`, `phase-18`, `phase-19`, `hyperframes-bump`, `gate-15-16`, `registry-audit`) can be deleted.
- Older branches (`phase-1`..`phase-8`, `director-pass`, `phase-9-devices`, `hardening`, `creative-pass`,
  `real-clip-fixes`, `plan-binding-tenglish`, `cleanup-docs-cli`) are merged and can be deleted.

- 2026-12-19: `main` also holds `claude/project-thread-ngsfq8` (autonomy layer: `reels status/next/watch/journal/insights`,
  approval and status fixes, QA findings feeding `plan build`, optional Demucs separation) and
  `claude/story-graph-relations` (Objective 1, Story Understanding; `docs/story-refinement-2026-12-19.md`), merged at
  the creator's request.
- 2026-12-19: `claude/visual-selection` (Objective 2, automatic visual selection inside the Visual Plan:
  meaning-grounded concepts, ranked library and stock candidates with reasons and runners-up, Story Graph treatment,
  swap/reject/accept/from_word overrides, new pre-compose checks; `docs/visual-selection-2026-12-19.md`). Merged
  into `main` at the creator's request (2026-12-19).

- 2026-12-20 to 12-21: caption formats and the creative library, enhancement, film clips, speech design, typography and
  the wiring audit, all merged at the creator's request (`main` 46e5252 after the language and framing fixes).
- 2026-12-24 to 12-26: `claude/project-thread-v3w1hm` (art direction, reading time, stronger hero words, no fixed
  number of large words, these documents).
  Merged into `main` at the creator's request (2026-12-26).
- 2026-12-26: the language check started on 2026-12-22, merged into `main` at the creator's request. Ingest probes up to
  six speech regions as well as the whole; Tamil, Kannada or Malayalam guesses are read as Telugu; an unsure guess or a
  transcript that repeats itself (made-up English, as on Maharshi) asks for confirmation (`reels ingest --language
  --caption-mode --no-prompt`, `reels captions --set`), and `plan validate` warns until the brief has a language. It only
  prompts a person at a real console, never the autopilot, and saving a choice keeps the brief's comments. Not yet run on
  a new clip.
- 2026-12-26: review fixes (`fix/language-check-and-outline`): plain language names work and unknown ones are refused
  (`src/reels/languages.py`); English inside Telugu-English no longer asks, nor does a phrase repeated far apart;
  confirming a language does not transcribe again; outlined words that arrive letter by letter fill with colour.

### What each phase added (details: `docs/phases.md`)
| Phase | Added |
|---|---|
| 0-3 | doctor, ingest (Telugu ASR, word snapping, faces, diagnostics), captions (te-mixed, tenglish, te-script, english), plan + approval gate, one-pass FFmpeg render, QA + fix loop, hooks |
| 4 | `reels-edit`, `reels-style` skills; any-footage guide |
| 5 | presets (editorial default), HyperFrames inserts on word IDs never on a face, push-in, Reference Intelligence v1 |
| 6 | Earshot SFX on words, music licence gate, cards, caption suppression during cards |
| creative pass | tighten pauses, one key word per caption card, retention QA |
| 7 | text behind the head: RVM matte in an isolated GPU worker, MediaPipe fallback |
| 8 | `reels learn` + `/reels-learn`, glossary, plan history, `tools.lock.yaml`, golden fingerprints, security review, cover |
| director pass | seamless audio on picture-only cuts, eased zooms, moments (one beat drives zoom, music, sound, type), voice-first mix, speaker circle (now any shape: rounded, circle, pill, arch) on cards, adaptive look, CTA chip in the caption band |
| 9 | theme from the footage, device library + `reels devices`, word-timed device templates, serif/colour key words, docked captions, alert tag, flash transition |
| 10 | Reference Intelligence v2: technique library, `reels profile`, `techniques select/check/search`, `refs extract`, soft-transition measurement |
| 11 | Creative Compatibility Engine (character, footage direction, combination memory, attention cap, motion consistency, tiers, decision log); evaluated learning (`rate`, `promote`, capped +-25%); cinematic techniques |
| 12 | Creative Intelligence Schema v2: recipe atoms per reference, reference index, typed relation graph with basis, `techniques blueprint` |
| 13 | kinetic text (one template, 8 built effects, 12 candidates, `slot: text.animation`), `latin_only` script guard, `insert_effect` |
| 13b | Video_2 whole-pipeline run to an approved final; 18 generalisation fixes plus the cover and learning-baseline fixes (record: `docs/test-runs/2026-12-video-2.md`) |
| 14 | Visual storytelling engine (creator's review of the Video_2 final, `docs/plan.md` Revision 6): `reels beats` (Visual Beat Script), beat primitives (flow-diagram, search-pill, comparison-strike, stat-split), surfaces (glass_dark default, clean_light, minimal_card; ribbed opt-in), caption band (~73%) and `captions.display` (hybrid default), natural zoom warnings, blur-through UI entry, `reels asr-fix` (auto near-miss fixes), blueprint paint split. Round 2: ASR timestamps, speaker in a shaped window during full cards, 2-in-a-row cap with face check-ins, frame-clean caption handoffs, glass contrast tests, motion checks in the frame review. Not yet proven in a rendered reel |
| 14.5 | insert cache (content hash + HyperFrames version), `framecheck`, `readcheck` (reading hold, blank frame 0, clipping), free-space guard, wyzowl sfx-kit loader (installed, not in any preset), HyperFrames 0.10.34 |
| 15 | `reels prosody` (RMS, pace, pauses, stress), `reels story` (Story Graph: hook formula, open loop, energy target), eye points at ingest and `reels eyes`, story-aware `reels beats`, voice and story profile signals |
| 16 | `reels visuals` (Visual Plan: intent to primitive or asset, fallbacks, slideshow-risk and focal checks), primitives annotation, timeline, chart-story, before-after, definition-card, notification, `assets/` library and `reels assets`; planner places graphics clear of punch-ins and caption pops |
| 16.5 | counter-stack, recap-pills, device-screen, waveform; caption impact (`plan/caption_impact.py`, picked words by colour, size, serif); series title; state, level, follow-pill planning |
| 16.6 | creative auto-discovery: `plan/needs.py`, `library/capabilities.yaml`, `plan/autofill.py`, `plan/sources.py`, `visual_overrides.json`, `reels visuals --apply` |
| 16.7 | picture tiers 1-5, story `visual_need` / `visual_why` / `broll_query`, requests not downloads, `brief.yaml` `visuals:` opt-ins and budget; end-to-end run on video-2, real-nasa, my-first-reel (six bugs fixed) |
| 17 | compositor: layouts (`lower_stage`, `split_50_50`, `blur_chapter`, `cutout_foreground`), stage clips and slots, `reels pacing`, speaker glide, caption zone routing, `place: auto` placement, `framing.grid: "eyes"` with a following window (`plan/tracking.py`), `reels layouts`, silhouette opener, before/after, voice-over opt-in, J/L picture offsets, hands (`reels hands`, pinned Hugging Face model) |
| 18 | sound (`plan/sound.py`): beat cues by graphic family (kit-independent roles, nothing under 1 s, max 2 per second), take leveling from prosody (max 4 dB, runs of contiguous cuts share a gain), room tone at the measured floor (-50..-45 dB, never on a music bed), a 2 kHz music dip, `reels sound`; options live in the preset `audio:` / `sfx.auto:` and the plan `audio:`; the `editorial` preset turns them on |
| 19 | story and motion QA (`qa/story.py`: beat coverage that reads the Visual Plan's decisions, variety, visual changes per 10 s, hook payoff, pacing arc, eye jump, steady speaker, cut rhythm, skin tone, caption impact, series title) and the opt-in draft segment cache (`render/segment_cache.py`, `--segment-cache`, schema 2, audio at the graph's format). Audit fixes: `plan/autofill.py` takes the noun before a tap, `plan/pacing.py` counts graphics as picture changes, `render/run._match_neighbours` keeps one eye height across cuts. Cache measured: warm 28% faster, cold about 9 s slower, 117 MB per 49.6 s draft (`docs/test-runs/phase-19-audit.md`) |
| 19.5 | word moments (`plan/wordplay.py`), speaker compositions (`plan/compose.py`, `library/compositions.yaml`), `reels plan build` (`plan/build.py`), the Compatibility Engine as the one selector (`plan/engine.py`), approval fingerprints (`plan/fingerprints.py`), stale-graphic check |
| content pass (12-14) | `reels style` (`plan/style.py`, `style.effective()`), brief tone/audience/CTA/must_keep as signals and a must_keep check (`plan/brief_check.py`), wider story roles, five caption motions, punch cap from source resolution, completed presets, `reels assets --fetch` (`plan/fetch.py`), rupee fallback (`docs/content-aware-pass-2026-12-14.md`) |
| meaning + stock (12-15) | `reels semantics` (`plan/semantics.py`, `analysis/semantics.json`, read by `visuals` before keywords; `--model claude\|gemini` optional, extra `meaning`), `plan build` makes semantics, look and hands when missing and fetches web stock when the brief allows it and a key is set; two-tutorials run fixes (`docs/pipeline-audit-2026-12-15.md`, `docs/quality-audit-2026-12-15.md`, `docs/investigation-2026-12-14-visual-intelligence.md`) |
| autonomy (12-18) | `reels status` (`status.py`, printed at session start), `reels next` / `reels watch` (`autopilot.py`, safe steps only), `reels journal` (`journal.py`, `logs/journal.jsonl`), `reels insights` (`insights.py`, `logs/insights.md`); approval inputs v2 (measurements and every file the plan names); status judges approval by the final render's own gate; QA story and motion findings into `analysis/qa_constraints.json`, read by the next `plan build` (`plan/qa_feedback.py`) (`docs/autonomy-architecture-2026-12-18.md`) |
| separation (12-19) | optional `reels separate` (`audio/separate.py`, `audio/demucs_worker.py`): Demucs 4.1.0 `htdemucs` in an isolated uv worker, GPU when 2.5 GB are free, stems in `analysis/stems/<take>/` with measurements; used only when the plan sets `audio.separation.use` (approval covers the stems) or a draft asks `--audio separated` |
| Story Understanding (12-19) | Story Graph links (contradicts, proves, answers, explains, exemplifies, results_from, delivers, restates, corrects, refines, qualifies) read in context (`plan/story_reading.py`), importance (core / supporting / trimmable), viewer effect (steers pacing), drafted sections, uncertainty, corrected slips kept off screen (`story.superseded`; QA `slip shown`), QA `story judgment`, `reels learn` records what the story review changed (`analysis/story.draft.json`) (`docs/story-understanding-2026-12-19.md`, `docs/story-refinement-2026-12-19.md`, `docs/story-validation-2026-12-19.md`) |
| visual selection (12-19) | Objective 2 inside the Visual Plan: concept from meaning (`sources.concept`), ranked library and stock candidates with runner-ups and reasons (`assets.rank`, `fetch.rank_stock`), once per reel, crop refusal, Story Graph gate (`visuals.story_gate`), overrides `use` / `reject` / `accept` / `from_word`, visual QA in `visuals.check` (`docs/visual-selection-2026-12-19.md`) |
| captions + creative library (12-20) | one caption format per video (Tenglish by default for Telugu), `library/creative/`, `fonts/catalog.yaml`, `reels creative`, typed transitions (`plan/transitions.py`, `render/transitions.py`) |
| enhancement (12-20) | `reels enhance` (`enhance/`), the keyframe engine (`render/keyframes.py`), `reels reframe` (`docs/enhance-2026-12-20.md`) |
| film clips (12-20, merged 12-21) | cuts already in the footage (`ingest/shots.py`, `analysis/shots.json`), layout `framed`, segment `hold` and `captions: false`, format scripted-dialogue, signals `dialogue`, `edited_source`, `finished_footage` |
| speech design (12-20 to 12-21) | `reels phrases`, `reels speech` (`plan/phrases.py`, `speech_design.py`, `speech_cuts.py`, `render/lockup_html.py`, `library/playbook/speech_grammar.yaml`); quiet lines make it the caption system (`docs/speech-design-2026-12-20.md`) |
| typography + wiring (12-21) | caption exits, text treatments, motion paths, `follow: face`; ten disconnected or broken parts fixed (`docs/typography-2026-12-21.md`, `docs/wiring-audit-2026-12-21.md`) |
| language + framing (12-21) | the speech language is the brief's, else what ingest detected (`project.speech_language`); Tenglish starts words upper case; square and wide sources get a wider framed card; lines stay off faces and hands |
| art direction (12-24) | `plan/art_direction.py`, `library/creative/art_direction.yaml`, plan `style.art`; reading time (`speech_design.settle`); type room around framed cards; hero scoring; drawn rupee sign (`docs/art-direction-2026-12-24.md`) |
| large words (12-26) | no fixed number: one, several or the whole line, by each word's `weight` and the scene (grammar `emphasis`, `phrases._shape`, `step_down`; lockups `stacked` and `inline`); unaccented words of a whole large line now appear (`docs/speech-design-2026-12-20.md`) |

- 2026-12-21: `claude/project-thread-3nbo19` (speech drives the edit, steps 1 to 5 and the creator's refinements A to
  D: `docs/speech-design-2026-12-20.md`; the typography audit and its four additions: caption exits, text treatments
  as a library, motion paths, text that follows the face: `docs/typography-2026-12-21.md`). Merged into `main` at the
  creator's request. First drafts with it: Nani and Maharshi, 2026-12-21.
- 2026-12-20: `claude/project-thread-vnanuz` (caption formats, the creative library, typed transitions, type system,
  caption motions; see "Captions and the creative library" below). Merged into `main` at the creator's request.
  The film-clip work (`claude/project-thread-keocwd`, built on `claude/project-thread-cnws4i`) was merged 2026-12-21.

### Captions and the creative library (2026-12-20)
- **One caption format per video.** Tenglish is the default for any Telugu speech ("Nenu meeting ki velthunna");
  Mix (`te-mixed`, "నేను meeting కి వెళ్తున్నా") and Telugu (`te-script`) are chosen with the brief's `caption_mode`
  (`mix`, `telugu`) or the plan's `captions.mode`. The render burns in and writes (`<render>.<format>.srt`) only that
  one; `reels captions <slug> --formats` previews all three. two-tutorials' final was made with Mix under the old
  default: a re-render would switch it to Tenglish unless its brief names `mix` (changing the brief needs re-approval).
- **The creative library is data** (`library/creative/README.md`): 16 faces in `fonts/catalog.yaml`, 20 transitions
  in `library/creative/transitions.yaml` (15 hand-built effects plus cut and ease, and spin, dream, pulse composed from
  primitives), 9 caption motions in `library/creative/caption_motions.yaml` (static, build, karaoke, stack, dynamic,
  rise, burst as templates, and the eased glide, snap). `reels creative list|check [--ffmpeg]|add-font`. The creator's rule: good finds go
  into the library, never hard-coded (CLAUDE.md).
- **Telugu display faces are scaled** by their measured letter height (libass sizes by line span; Ramabhadra 1.6,
  Suranna 1.73), so a key or punch word is never smaller than the text around it. NTR is light: key/note only.

### Enhancement stage and keyframes (2026-12-20, merged into main)

The creator's suggestions (My_suggestions.md lines 1215-1310), built as pipeline stages, not one-off fixes. Full page:
`docs/enhance-2026-12-20.md`.
- `reels enhance <slug> [--apply] [--stills]` is the last step of `reels plan build`. It measures every take once
  (`enhance/measure.py`, cached: scenes and lighting sections, colour per scene, camera shake by phase correlation on
  the backdrop, speech level/floor/peaks/clipping/spectrum), decides with reasons (`analysis/enhance.md`) and writes
  the plan's `enhance` block (only the decided look and strength). Settings: preset < brief < the stage's decision <
  the creator's edit, `auto`/`on`/`off` per feature and sub-switch (`color.correct` for the correction alone).
- Colour: per-scene correction toward one reference mid and white (levels, exposure, white balance keeping 40% of the
  room's cast and protecting skin, contrast, vibrance, highlight shoulder, shadow lift), then one look from
  `library/creative/grades.yaml` (8 looks) at a strength measured from the footage. Supersedes `reels look`'s bounded
  grade for plans with the block (vignette stays).
- Sound: the fixed voice polish becomes a measured chain (gain staging, declip, high-pass, noise reduction by SNR and
  never on a music bed, mud cut, presence lift within the recording's bandwidth, de-ess, compression from the voice's
  spread), music ducking from speech density and pauses, fades that never touch a word.
- Steadying: shaky takes (over ~2.5 px RMS at 1080) get the correction added to the crop window every frame plus the
  least extra zoom (max 1.08); steady takes are left alone.
- Keyframes: `render/keyframes.py`, 17 easing curves as data (`easings.yaml`), exact FFmpeg expressions, 16 named moves
  (`motion_moves.yaml`); segment `keyframes`/`move` (zoom, pan, rotate), insert drift/opacity, stage-clip speed ramps,
  eased caption reveals (`glide`, `snap`).
- `reels reframe <slug> --aspect 1:1|4:5|16:9` plans subject-keeping windows with a still sheet (rendering other
  aspects end to end is a follow-up).
- A plan without the `enhance` block renders exactly as before; `analysis/enhance.json` is covered by approvals.
- Second pass: flash-proof scene cuts, strip agreement for shake, face-weighted exposure, a self-
  invalidating cache and per-take errors; a change budget, natural skin keeping the room's colour, one correction per
  continuous stretch; de-ess only when hot, take balance, ducking keyed on the cleaned voice; keyframe motion
  warnings; soft-limited steadying; dead-zone reframing with `fit: pad` suggestions; an auto plan block carries only
  the look and strength (brief switches always win); a QA "grade seams" row. Details: the second-pass section of
  `docs/enhance-2026-12-20.md`.
- Third round (creator's review): `color.correct` switches the correction apart from the look; creator edits inside
  the stage's block win and are kept as `source: manual`; `--apply` never changes an approved plan unless
  `--update-approved`; content-hash measurement cache; per-take tone match; frame-accurate keyframe tests.
- Found while checking: `reels plan build` on a copy of two-tutorials left insert `n09-stage` without a stage layout
  (a layouts-round issue that predates this work); and a cutout matte would have broken on keyframed motion (fixed).

### Library numbers (2026-12-26)
- **Techniques:** 182 (25 proven, 94 built, 63 candidate).
- **Recipe atoms:** 43, from 5 references: `creator-edit`, `santosh-after`, `santosh-chips`, `santosh-claude`, `wajid-before-after`.
- **Relations:** 803.
- **Profile signals:** 59.
- **Library entries:** 20 device entries, 7 moment types, 4 speaker compositions, 26 capabilities
  (`library/capabilities.yaml`), the playbook (14 formats, 9 story spines, 12 hooks, 6 pacing modes, 35 release checks, the
  speech grammar) and the resources catalogue (73 tools, 37 rules).
- **Creative library:** 16 faces, 20 transitions, 9 caption motions, 6 exits, 8 text treatments, 8 grading looks, 17
  easings, 16 moves; art direction: 6 mood axes, 12 word entrances, 6 exits, 5 inks.
- **Templates and presets:** 34 HyperFrames templates, 5 presets (`editorial`, `santosh-inspired`, `clean-punch`,
  `high-energy`, `calm-story`). Hand model: `models/mediapipe/hand_landmarker.task` (gitignored, pinned in
  `tools.lock.yaml`); Demucs weights in `models/demucs/` (fetched on first `reels separate`).
- **Lessons:** `learnings/LESSONS.md` has three short rules (caption emphasis, pacing by the clip, content-aware placement).
- **Ratings:** one review rating (`caption-dock-on-demo`, Video_2). two-tutorials is final but not yet rated or learned.

### How a reel is made now
Full diagrams (stages, decisions, data flow, approval gate, learning loop, autonomy layer):
[docs/architecture.md](docs/architecture.md). Step by step: `.claude/skills/reels-plan/SKILL.md`.

```mermaid
flowchart LR
    S("reels status<br/>what needs attention") --> A("new + ingest")
    A --> R["Claude reviews:<br/>asr-fix · story · semantics"]
    R --> B("reels plan build<br/>profile · style · visuals ·<br/>pacing · layouts · speech, until<br/>stable, then enhance")
    B --> D["Claude: reads what it decided,<br/>plan.md + edits, check + validate"]
    D --> F("insert → draft →<br/>qa --fix → frame-qa")
    F -- "qa_constraints.json" --> B
    F --> G{"creator happy?"}
    G -- "notes: pipeline first, then plan" --> D
    G -- yes --> H{{"creator: reels approve"}}
    H --> I("final → qa → cover →<br/>golden → learn → rate")
    I -. "learning feeds the next video" .-> B
```

1. `reels status` (also printed at session start); `reels next <slug>` runs the safe steps (ingest, plan build, qa
   without `--fix`) and stops at a gate.
2. `reels new` → takes in `raw/`, brief filled (`speech_language` always) → `reels ingest`.
3. A provisional whole-take plan (the analysis commands need a valid plan); `reels playbook` (format, spines,
   hooks, pacing), `reels look`, `reels techniques select` → `blueprint`.
4. Claude's review before pictures: `reels asr-fix --apply`, `reels prosody`, `reels story` (roles, links,
   importance, viewer effect, sections, uncertainty; `--check`), `reels semantics` (labels, codes, stock query; `--check`).
5. `reels plan build`: caption fixes, then look and hands when missing, then profile, style, visuals, pacing,
   layouts and speech design until the plan stops changing, then `reels enhance --apply`; web stock when the brief
   allows it and a key is in `.env`. Renders nothing.
6. Claude reads `analysis/visuals.md`, `style.md`, `phrases.md` (reviewed: `reels phrases --check`), `speech_design.md`,
   `enhance.md` and the plan, fixes what it disagrees with (`visual_overrides.json`,
   `"pacing": "manual"`), writes `plan.md`, then `reels techniques check` and `reels plan validate`.
7. `reels captions`: propose the remaining fixes; the user confirms.
8. When asked: `reels insert` per graphic → `reels render --draft` → `reels qa --fix --no-drift` (story and motion
   findings go to `analysis/qa_constraints.json`; the next `plan build` acts on them) → frame-qa →
   `reels techniques rate --source review`.
9. **The user** runs `reels approve`.
10. `reels render --final` → `reels qa` (full, with sync) → `reels cover` → `reels golden snapshot` → `reels learn`
   → the creator's verdict via `reels techniques rate --source human`.

### Repo map
```
src/reels/  cli doctor env ff paths project winenv maintain look golden lockfile diskguard creative
            status autopilot journal insights            (autonomy layer)
            asr/     base faster_whisper refine bench registry
            audio/   separate demucs_worker              (optional voice/music separation)
            ingest/  run audio transcribe faces hands diagnose pack shots
            enhance/ run config measure color audio stability render reframe   (colour, sound, steadying)
            plan/    build engine schema load approval fingerprints qa_patch qa_feedback brief_check captions_review
                     inserts moments sfx sfx_wyzowl music sound devices beats asr_fix story story_reading prosody
                     semantics style visuals visuals_apply needs capabilities autofill sources assets fetch
                     caption_impact wordplay compose pacing layouts placement caption_routing tracking
                     phrases speech_design speech_cuts art_direction transitions
            render/  run graph layout captions_ass loanwords translit insert insert_cache segment_cache cover icons
                     devices_html beats_html primitives_html lockup_html fonts caption_formats keyframes transitions
            qa/      checks drift sheet run story framecheck readcheck glyphs
            refs/    measure cut_sheet aggregate profile techniques recipes relations blueprint playbook resources
            cutout/  setup run rvm_worker
            learn/   history corrections glossary
.claude/    settings.json, hooks/, agents/ (frame-qa, insert-builder, ref-analyst), skills/ (reels-plan, reels-edit, reels-style, reels-learn)
hyperframes/templates/  34 templates; each has template.json (size, mode, builder, zone)
library/    techniques/ (yaml + evidence.json + combinations.json + INDEX.md), recipes/, relations.json,
            references.json, schema/, playbook/, resources/, creative/, capabilities.yaml, compositions.yaml, devices.yaml,
            moments.yaml, refs/ (cards), patterns.md, TEMPLATE.md
docs/       plan, phases, architecture, creative-direction, creative-intelligence-schema, security, measurements,
            windows-setup, asr-bakeoff, decisions/, test-runs/, and dated audits and reports (records, not current
            state): creative-audit, creative-benchmark, registry-audit, asset-resolution-review,
            phase-17-compositor-audit, pipeline-audit-2026-12-13 and -12-15, content-aware-pass-2026-12-14,
            investigation-2026-12-14-visual-intelligence, quality-audit-2026-12-15, autonomy-architecture-2026-12-18,
            story-understanding / story-refinement / story-validation-2026-12-19, visual-selection-2026-12-19,
            enhance-2026-12-20, speech-as-a-creative-asset / speech-design-2026-12-20, typography-2026-12-21,
            wiring-audit-2026-12-21, art-direction-2026-12-24
presets/ platforms/ fonts/ sfx/ music/ assets/ learnings/ refs/ (reference media, gitignored) tests/ scripts/
```
Not in Git: `projects/*` except `_template`, `refs/*/` media, `models/`, `.cache/`, `.env`, `.platform.json`,
`logs/`, `tests/golden/fingerprints/`, `.preview-devices/`.

### Projects (on this machine, 2026-12-26)
| Slug | What | State |
|---|---|---|
| `two-tutorials` | Second whole-pipeline test: the credit-card-to-bank tip and a battery tip combined (copies of `original` and `video-two` raws; Telugu-English) | **Approved and final** (2026-12-18): `renders/final/two-tutorials.mp4`, QA pass / needs review (transcript gaps at 6.0-6.7 s and 18.6-19.8 s; two word graphics over a hand, partly outside the safe zone). A Pixabay clip (`pixabay-304946`) is fetched for n09 but not placed: placing it changes the plan and needs a new approval. The newest draft (`two-tutorials-20261219-132622.mp4`) passed QA on 2026-12-26 (release: needs review): the same two transcript gaps, a colour step at 3 picture-only cuts (worst `bonus` to `bonus-why`; the draft predates the enhancement stage), and three words to check by ear (5.13, 18.18 and 28.18 s). `qa/qa_report.json` now describes that draft, not the final. `reels learn` and the creator's rating are owed |
| `nani` | Film clip (Gang Leader scene, square, Telugu-English), re-edited 2026-12-21 | 7 drafts, newest `nani-20261221-151642.mp4`, QA pass; waiting for the creator's review. Drawn before art direction and large words |
| `Maharshi` | Film clip | 1 draft (`Maharshi-20261221-184538.mp4`), **ignore this draft**: QA passed, but its captions are invented English over Telugu speech. The clip was transcribed again in Telugu after the draft (2026-12-21); next: review story and meaning, rebuild the plan, then a new draft when the creator asks |
| `story-sample-18` | Kaggle English story sample (`docs/test-runs/2026-12-19-kaggle-story-sample-18.md`) | 5 drafts, last QA fail: captions cross a face on 24 cards; eye-line jump at 53.47 s |
| `story-sample-03` | Kaggle English story sample | Ingested, no plan |
| `original`, `video-two`, `telugu` | Raw clips: the first clip, the Video_2 clip, and a Telugu take with real music under the voice | Takes added, not ingested |

`reels status` is the source of truth for project state; this table is a snapshot. Earlier projects (`video-2`,
`my-first-reel`, `real-nasa`, `preset-test` and the test footage) are no longer in `projects/` on this machine;
their records are in `docs/test-runs/`. Golden fingerprints for `preset-test`, `my-first-reel` and `video-2` are
still in `tests/golden/fingerprints/` (local).

References in `refs/`:
- `santosh-after`, `santosh-chips`, `santosh-claude`: the creative reference's examples.
- `creator-edit`: the creator's hand edit, the richest card (25 technique links with params).
- `wajid-before-after`: @wajidsarwar4, words as design and speaker compositions (Phase 19.5).
- `creator-tips`: the unedited take; not a style reference.

### Latest video findings (two-tutorials, 2026-12-14 to 2026-12-18)
- The creator's review of the drafts (2026-12-15): the speaker shown twice, generic UI, no typing, the real code
  (HSF100) ignored, no money motion, no follow button. Root causes were fixed in the pipeline and the meaning layer
  was added (`docs/investigation-2026-12-14-visual-intelligence.md`, `docs/pipeline-audit-2026-12-15.md`,
  `docs/quality-audit-2026-12-15.md`).
- Ingest's `music_bed` flag was a false positive on these takes: the Demucs music stem measured -68.5 LUFS against
  the voice's -23. Only the `telugu` take has real music (about 17-20 dB under the voice). Not built: letting the
  measured stems correct `music_bed`.
- Auto-detect picked English at 35% on Telugu clips and ingest went on: always set `speech_language` in the brief
  (since 2026-12-26 an unsure guess asks for confirmation).

### Earlier findings (Video_2, 2026-12-05 to 2026-12-10)
- **Shot:** same speaker and room as the first reel, but a teal shirt, a lower seated posture, a payments topic,
  176 wpm, and a music bed with 0% silence.
- **What held:** the theme (orange against teal, halo on), the UI demo with docked captions, the ₹50 counter on the
  metric, seamless audio, -14 LUFS, and SFX within one frame.
- **What broke, all fixed:** vocabulary shaped by the first (Settings) video; enlarged captions growing into a low
  chin; a cover chosen on jawOpen alone; learning that counted Claude's own planning as the creator's corrections.
- **The creator's review of the final (2026-12-10)** found it assembled, not edited; Phase 14 answers each point
  (`docs/plan.md` Revision 6).

---

### Notes per pass (kept as the record; the state above wins)

### 8.0c Phase 19.5: words as design, speaker compositions (2026-12-13)

Creator notes: spoken words were only captions, and the speaker never moved. Built: `plan/wordplay.py` (word moments, written by `reels visuals --apply`) and `plan/compose.py` with `library/compositions.yaml` and `library/techniques/composition.yaml` (`reels layouts`). Checked with stills and unit tests; **no video rendered, not yet reviewed**. Next: a draft of my-first-reel for the creator's review (run `reels eyes my-first-reel` first: it has no eye data).
Known limits: moves happen only between cuts; wide graphics rarely fit beside the speaker; the cut-out ground is a flat wall tone; lead words of a word moment are not spell-checked; before a graphic is rendered its size is taken from `template.json`; the engine judges only what a library technique names. The golden snapshot of video-2 reports captions and sound changed (new phone-brand loanwords and word moments): re-snapshot after the creator accepts.
The 2026-12-13 pipeline audit's silent failures and non-idempotent planners are addressed below; its other findings stay open.

### 8.0e Content-aware pass (2026-12-14)

Asked: remove hardcoded creative choices, wire what was disconnected, check assets, merge everything to `main`.
Built (unit-tested, nothing rendered): `reels style` (preset and style block from the format, pacing mode, speaker's
pace, caption script, source resolution, face size, music bed and the brief; `style.effective()` everywhere a preset is
read; in `reels plan build`), brief `preset: auto` in the template, brief tone/audience/CTA/must_keep as signals and a
must_keep validation error, story roles setup/payoff/aside with `core_role()`, caption motions pop/punch/fade/focus/none,
punch cap passed to pacing, complete `high-energy` and `calm-story` presets with measured accents, `reels assets <slug>
--fetch` (Pexels/Pixabay, gated by the brief and keys; not run live), rupee-sign fallback in captions. Review and the
list of what stays fixed: `docs/content-aware-pass-2026-12-14.md`. Next: run `reels plan build` on a project whose
brief says `preset: auto`, then a draft for the creator to watch. (Done on two-tutorials, 2026-12-14 to 2026-12-18;
the stock fetcher has since been run live: `pixabay-304946`.)

### Meaning layer, autonomy, separation, Story Understanding (2026-12-15 to 2026-12-19)

One line each; the phase table above and `docs/plan.md` Revision 10 hold the detail.
- 2026-12-15: `reels semantics` and web stock inside `plan build` (the creator's standing OK: `allow_web_media: true`
  in the template brief; a `PEXELS_API_KEY` or `PIXABAY_API_KEY` in `.env` is still the creator's to add).
- 2026-12-18: the autonomy layer, deliberately one orchestrating session and an event-driven workflow, not
  multi-agent (dependent chain, shared context, one GPU, token cost; `docs/autonomy-architecture-2026-12-18.md`).
  Open proposals: register `reels watch` as a Windows scheduled task; a capability eval set once more videos exist.
- 2026-12-19: optional Demucs separation (isolated uv worker; never run by `plan build` or the autopilot) and
  Story Understanding (Objective 1). Then Objective 2, automatic visual selection (merged
  2026-12-19).

### 8.0d Phase 19.5, continued: architecture review, steps 1-4 (2026-12-13)

The review (`E:\Editing\Reels editor architecture review against Main_Idea.md`) lists nine next steps; only 1-4 were asked for.
Done: 1 (fingerprints in the approval, stale-graphic check, near misses at ingest, asr-fix before graphics), 2 (`reels plan build`), 4 (`plan/engine.py`).
**Open: step 3.** No draft of Phases 15-19.5 has been watched or rated. `projects/my-first-reel-review` is set up (local, gitignored): render its six missing graphics and the draft, then record the creator's verdict with `reels techniques rate`.
(2026-12-19: the creator has since watched the two-tutorials drafts and approved its final; the rating is still owed. `my-first-reel-review` is no longer on this machine.)
Known limits of step 4: only templates, effects, moments and transitions a technique names are judged; devices and capabilities without a technique pass.

## 4. Key decisions (settled; do not re-open without new evidence)

| Area | Decision | Why |
|---|---|---|
| Architecture | one `reels` CLI + coarse skills | skill guidance; the user's review |
| Dependencies | stdlib argparse, pyyaml; extras `asr`, `vision`; uv + `uv.lock` | no dependency without need |
| Telugu ASR | IndicWhisper medium, 10 s windows overlapping 5 s, handed over at pauses | creator's clip 129 → 197 words; FLEURS CER 10.6% (ADR 0001) |
| English ASR | faster-whisper large-v3-turbo, `condition_on_previous_text=False`, hallucination guard | a warm run invented ~50 words otherwise |
| Word timing | snap edges to silences | after-pause words ~360 ms early → ~30 ms |
| Framing | per-segment crop on the talking face, tiled detection | detection 30% → 96% on wide frames |
| Captions (plain, the fallback under speech design) | editorial base: Inter SemiBold + Noto Sans Telugu SemiBold, 1-2 words, as spoken (Tenglish starts words upper case), soft shadow, size 1.15, one key word (serif italic for Latin, colour for Telugu), halo when white reads under 4.5:1 | creative reference + art reviews |
| Loanwords | consonant ending ↔ consonant ending; Telugu's added u after a cluster = English consonant end; soft g = j; word-initial యా = a; plural లు; native guards (మీకు, అది, తెలుసు, యాభై) | Video_2 |
| Colour | theme measured per video; brand colours only as a brief preference; cover uses the theme too | user; engine picks the creator's own orange |
| Audio | no fades on picture-only cuts; voice polish; SFX sidechained; whooshes peak 180 ms before the word | seam dips -25.4 → -17.3 dB |
| Motion | eased zoom glides on continuous speech; moments drive every channel together | "separate clips glued together" |
| Sizes near faces | enlarged captions and graphics take the room the face leaves in that moment (`punch_room`, `free_spot`) | Video_2 QA failure |
| Cards | speaker in a circle or blurred behind; captions hidden or docked; docked demo cards up to 9 s | user notes; Video_2 |
| Inserts | never on a face or hair; render refuses and prints a free spot; CTA chips may take the caption band | user rule |
| Behind the head | RVM fp16 in an isolated worker, MediaPipe fallback, pre-roll + frame parity | Phase 7 guardrails |
| HyperFrames | 0.10.34 (exact pin), CSS-only templates, telemetry opt-outs always set, secrets scrubbed from its environment | security review; Phase 14.5 |
| Placement | content-aware: eyes, crop, captions and graphics from what is detected in each frame; fixed values are configurable defaults; one obstacle list; a conflict is reported, never hidden | creator, 2026-12-12; `docs/phase-17-compositor-audit.md` |
| Hands | pinned Hugging Face MediaPipe model, sha-checked, CPU, kept ranges only, cached; face rule still wins | Phase 17; `docs/security.md` |
| Technique selection | relevance gates → tiers (core > demanded > generic) → evidence (one vote per source), specificity, pairs, relations, capped learning → slots, conflicts, requires, density budget, attention cap, motion consistency | Phases 10-11 |
| Device triggers | generic app-step cues; count-up only on a metric (≥ 10 or a percentage); ordinals alone, never before a unit; the plan's caption mode governs the script guard | Video_2 |
| Learning | only explicit ratings and manual corrections move rankings; shrink n/(n+3); cap ±25%; corrections start at the first rendered draft; nothing recorded without one | user: no self-confirming learning; Video_2 |
| Testing | every phase proven on an unseen real clip, whole chain, final only after approval | Revision 5 |
| Approval | the creator runs `reels approve` even when they ask Claude to | hard rule 1 |
| Storytelling | plan what the viewer sees per idea (`reels beats`), 6-10 beats per 45-60 s (scaled by length: 49.6 s → 6-8), one focal graphic at a time | Revision 6 |
| Captions | selective (`captions.display: hybrid`), in the caption band (~73%), below hands and chest | Revision 6 |
| Zoom | 1.00 baseline, slow push <= 1.12 on the hook, punch 1.18-1.22 only on shifts; no micro-zooms | Revision 6 |
| References | layout is adapted, paint is never copied; surfaces and colours from this video | Revision 6 |
| Caption fixes | sure near misses auto-applied (marked `auto`, vetoable); ambiguous ones asked | Revision 6 (creator, 2026-12-10) |
| One build | `reels plan build` runs the planners in a fixed order until the plan stops changing; never the planners one by one | 2026-12-13 audit: a second hand run gave a different plan |
| Meaning before keywords | `analysis/semantics.json` (reviewed by Claude) is read by `visuals` before cue words | creator review of two-tutorials, 2026-12-15 |
| Web stock | allowed by default in the template brief (`visuals.allow_web_media: true`); fetched only with a key in `.env`; never music | creator's standing OK, 2026-12-15 |
| Autonomy | observer + autopilot for safe steps only (ingest, plan build, qa without `--fix`, doctor); never renders, draws graphics or approves; one orchestrating session, not multi-agent | 2026-12-18 design; core development rules 1-4 |
| Approval inputs | `approved.json` also covers words.json, brief, glossary, measurements (look, faces, hands, prosody, probe, diagnostics), every graphic and every file the plan names; older approvals warn, never refuse | 2026-12-13 and 2026-12-18 |
| Voice/music separation | optional, isolated uv environment (Demucs + its own PyTorch), GPU only with 2.5 GB free; the render uses stems only when the plan says so | creator: uv only, 2026-12-19 |
| Caption format | one per video, burned in; Tenglish by default for Telugu speech | creator, 2026-12-20 |
| Speech design | the phrase is the unit of design and the caption system; plain captions are the fallback; low confidence falls back with its reason | creator, 2026-12-20 and 2026-12-21 |
| Large words | size marks what matters most; never a fixed number: one, several or all, as the scene asks, balanced and easy to read | creator, 2026-12-26 |
| Art direction | looks come from a mood measured per video, never from a short list; a new option states its `feel` | creator, 2026-12-24 |
| Story | links read in context; core ideas never trimmed; a corrected slip never emphasised or drawn; viewer effect steers pacing; Claude reviews every draft story | Objective 1, 2026-12-19 |

---

## 5. How I think about this project

- Measure against ground truth; when a number looks too good or too bad, suspect the measurement.
- Isolate variables; fix the root cause, not the symptom (e.g. punch size from the face, not a smaller constant).
- Read the user's examples as principles: what is the editor's reason, and what measurable signal triggers it?
- When a fix comes from one clip, ask whether it generalises; add the regression test from that clip.
- Fail loudly, never silently; say what was not verified.

---

## 6. Windows / tooling pitfalls already hit

- `sys.stdin.isatty()` is True for NUL; the approval guard also requires `GetConsoleMode`.
- PowerShell pipes a UTF-8 BOM to native programs; hooks decode `utf-8-sig`. Always `encoding="utf-8"`.
- Bash heredocs and Python escapes corrupt `\f`, `\t`, `\b` and `|` escapes: write patch scripts with the Write tool,
  use raw strings, re-read the changed line.
- FFmpeg 9.1: `-/filter_complex`; filter paths relative with `cwd=work`. NVENC needs driver ≥ 610 (current 581.95).
- onnxruntime-gpu needs `preload_dlls()` and the NVIDIA bin folders on PATH; isolated uv env.
- YAML 1.1 reads `on:` as true (moment recipes use `land`); quote values containing `: `.
- The browser pane shows `file://` pages as static snapshots: serve previews over local http.
- The shell refuses `rm` with directory-traversing globs: list exact paths, delete those.
- Plan snapshots are deduplicated by hash; renders now mark the existing snapshot ("draft render").
- `reels learn` rewrites `learnings/glossary.yaml` even with no change (line endings): `git checkout --` it.
- `tests/golden/fingerprints/` is gitignored: golden fingerprints are machine-local.
- Project agents need the session started in the repo; fallback: a general-purpose subagent told to follow the file.
- A `cd` into a subfolder breaks every Bash/PowerShell call (the approval hook's path is relative): stay in
  `E:\Editing\reels`.
- Ingest auto-detect can pick English on Telugu speech (35% on two-tutorials) and carry on: set `speech_language`
  (an unsure guess now asks and `plan validate` warns, 2026-12-26).
- `reels plan build` re-applies `source: auto` inserts; after hand corrections to those, run only validate, check,
  insert and render, or move the correction into `visual_overrides.json` so the build keeps it.
- Windows PyPI PyTorch is CPU-only: the Demucs worker installs from the PyTorch cu126 index.
- Ingest's `music_bed` flag can be a false positive (two-tutorials); `reels separate` measures the stems' loudness
  (`--compare` also writes a listening file).

---

## 7. Pending

### Not yet done (connect at the exact time)
1. **wyzowl sfx-kit into the presets.** All 320 sounds are installed and loadable (`sfx/wyzowl/`, `kit: wyzowl`) but NO
   preset uses them. Connect when: (a) the creator has listened to a test reel with the kit, (b) the creator has listened to a Phase 18 draft,
   or (c) the creator says so. How: set `sfx: {kit: wyzowl, level_db: -4, auto: {insert_in: pop, card_in: whoosh.short,
   punch_in: none}}` in one preset first (`editorial`), listen, rate with `reels techniques rate`, then the others;
   decide `sfx.under_voice` by ear. Aliases for the old role names are in `plan/sfx_wyzowl.py`.
2. (Done: full drafts with HyperFrames 0.10.34 graphics were rendered on two-tutorials, 2026-12-14 to 2026-12-18.)
3. Phases 14.5-19.5 and the later passes are built and merged. Next: the creator rates two-tutorials
   (`reels techniques rate`), listens to the Phase 18 sound, then the Phase 20 go-ahead (Objective 2, visual
   selection, is merged). Art direction (2026-12-24) and scene-led large words (12-26) are merged and wait for a watched draft. Open inside Phase 17: hand-safe zoom, the matte's table edge (typed transitions: built
   2026-12-20).
4. **Claude, per video:** two-tutorials: `reels learn two-tutorials`, then `/reels-learn` (QA on the newest draft is
   done, 2026-12-26). Maharshi: review story and meaning against the new Telugu transcript, then rebuild the plan.
   story-sample-18: fix the QA failure (captions cross a face on 24 cards). See `reels status`.
5. Not built: let measured stems correct ingest's `music_bed`; the sparse vision pass; tier-4 generated inserts.

### Waiting on the user
1. Rate the two-tutorials final: `reels techniques rate two-tutorials --source human --good <ids> --bad <ids>`.
2. Say whether to place the fetched Pixabay clip (`pixabay-304946`) on n09 in two-tutorials: it changes the plan, so
   a new approval and a new final follow.
3. The words spoken in the two-tutorials transcript gaps (6.0-6.7 s, 18.6-19.8 s).
4. A `PEXELS_API_KEY` or `PIXABAY_API_KEY` in `.env` if stock should be fetched on every build (Claude never reads `.env`).
5. `handle` (and optionally `brand_colors`) in briefs for follow-profile and handle-mark.
6. Review the newest Nani draft; whether to render new drafts of Nani and two-tutorials with art direction on.
7. Golden clips (clean, retake-heavy, noisy) and a corrected reference transcript.
8. More references, including "Reference Reel #001" (luxury real estate) media, so the cinematic techniques get
   measured evidence.

### Roadmap: Phases 14.5-19 BUILT (below, kept as the record); Phase 20 planned (planned 2026-12-10; `docs/plan.md` Revision 7, `docs/phases.md`)
Why: the pipeline matches cue words and windows of 4-6 s; it does not understand the script. Order = impact over cost.
0. **Quick wins (branch `phase-14.5`; DONE: insert cache, framecheck, readcheck, free-space guard, wyzowl sfx-kit loader (installed, CC0, not yet in any preset); 344 tests pass; HyperFrames 0.10.34, alpha render verified, merged into main):** insert cache (content hash incl. HyperFrames version); `wyzowl/sfx-kit` loader (CC0, ~67 MB: ask before
   download); HyperFrames upgrade 0.10.2 to the research's 0.10.31 in a branch with a parity check of the 23
   templates; `framecheck` and `readcheck` ports into `reels qa`; render free-space guard; reconcile the caption band
   (y 1340-1470) with the safe zone (y <= 1250) and confirm it on a real Reels upload.
1. **Phase 15 Story Graph + minimal prosody (BUILT and merged 2026-12-11: story signals, `reels eyes` backfill, delivery energy in the engine; the real test of the story's judgement is the Phase 16 gate clips)** (`reels story`, `reels prosody`: RMS, rate, pauses, no pitch tracker): idea units on word IDs, roles, relations,
   emphasis, visual intent, hook formula, open loop to payoff, energy target; eye points stored at ingest; `reels beats` reads it (cue families stay as priors/fallback).
2. **Phase 16 Visual Plan + primitive library (BUILT 2026-12-11 on branch `phase-16`; registry blocks deferred; asset placement is Phase 17)** (`reels visuals`): intent to primitive or asset; registry primitives,
2e. **E2E test 2026-12-12** (`docs/test-runs/2026-12-12-phase-16-7-e2e.md`): video-2, real-nasa, my-first-reel run story→visuals→insert→draft→QA on `-e2e` copies; six bugs fixed (silent clips, layout on demotion, asset reuse, ui-steps shape, `reels render --autoplace`, held-back placeholders). Open: group-shot captions, tier-2 asset rendering (Phase 17), strike timing, UI-row labels.
2d. **Phase 16.7 Picture tiers + opt-ins (BUILT 2026-12-12 on `phase-16.5`)**: story `visual_need`/`visual_why`/`broll_query`, tiers 1-5 in `visuals.md`, requests (no downloads), `brief.yaml` `visuals:` block. Not yet: Pexels/Pixabay fetcher (built 2026-12-14: `reels assets --fetch`, inside `plan build` since 2026-12-15), generated inserts, `reels insert promote`. Review: `docs/asset-resolution-review.md`.
2c. **Phase 16.6 Creative auto-discovery (BUILT 2026-12-12 on `phase-16.5`)**: `plan/needs.py`, `library/capabilities.yaml`, `plan/autofill.py`, `plan/sources.py`, `plan/visuals_apply.py`, `reels visuals --apply`, `visual_overrides.json`. Not yet: Claude-authored templates from gap specs, web search/download (needs approval flow).
2b. **Phase 16.5 Primitive set 2 + caption impact (BUILT 2026-12-12 on branch `phase-16.5`, from the gate review and `docs/creative-benchmark.md`)**: `plan/caption_impact.py` (picked words, `captions.highlight/emphasis_style/emphasis_scale`), four new primitives (counter-stack, recap-pills, device-screen, waveform), planner rules for state, level, sound, counters, recap, follow pill, persistent series title. Not yet: inserting `persistent` titles and caption keys into `edit_plan.json` is still Claude's step after review; the transitions/zoom pacing item is Phase 17.
   user assets (screen recordings, B-roll), annotation, timeline, chart, before/after; slideshow-risk validator.
   **GATE: after 15 + 16, render and rate 2-3 unseen real clips before Phase 17 (docs/plan.md §7.6).**
3. **Phase 17 Compositor, slice 1 BUILT 2026-12-12 on `phase-17`:** `render/layout.py` (lower_stage, split_50_50, blur_chapter; speaker window over a blurred copy), `layout` on segments, `mode: stage` inserts, faces mapped through the window, tier-2 assets fill the stage. NOT yet: transition/zoom pacing, RVM `cutout_foreground`, eye-line grid, speaker easing between segments, `before_after_canvas`, voice-over card, J/L offsets, caption zone routing and compositor-chosen overlay placement beyond `--autoplace`. The ratings gate (docs/plan.md A2) was waived by the creator's go-ahead.
3h. **Phase 19 Story and motion QA + draft cache BUILT and AUDITED 2026-12-12, merged** (see `docs/phases.md` Phase 19): `qa/story.py` (coverage, variety, 10 s density, hook payoff, pacing arc, eye jump, steady speaker, cut rhythm, skin tone, caption impact, persistent title; called from `qa/run.story_findings`), `render/segment_cache.py` (`reels render <slug> --draft --segment-cache`), `graph.segment_video_chain` / `cacheable`, mute test in `agents/frame-qa.md`. Run on the video-2 draft: beat coverage FAIL (n07, n11 have no picture), cut rhythm FAIL (11 of 11 cuts reframe), eye line WARN. Audited 2026-12-12 (`docs/test-runs/phase-19-audit.md`): cache warm 28% faster, audio sample-identical; fixes in `plan/autofill.py` (tap rows), `plan/pacing.py` (hold limit counts graphics), `render/run._match_neighbours` (eye height across cuts), `qa/story.py` (reads Visual Plan decisions, skin tone skips hidden faces). NOT done: "visual changes per 10 s" uses a preset floor, not a measured reference. Phase 18 was merged into `main` locally 2026-12-12 (not pushed); the audio acceptance report is `docs/test-runs/phase-18-audio-acceptance.md` (finding: the wyzowl kit is ~24 dB quieter than crisp; not changed).
3g. **Phase 18 Sound BUILT 2026-12-12, merged** (see `docs/phases.md` Phase 18): `plan/sound.py`, `reels sound <slug>`, `graph.gain_filter` / `mix_chain(room_tone_db, music_dip)`, `Insert.template`, `sfx.auto.beats`. NOT built: music-bed crossfades, J/L sound bridges. Heard by nobody yet: the creator should listen to a draft of a clip with `beats` on (and the wyzowl kit, if wanted: `sfx: {kit: wyzowl}`), then `reels techniques rate`. Room tone needs a clip without a music bed to be heard at all. `reels golden check video-2` now reports `sfx: changed` (snap for the strike, land.light for the number).
3f. **Hands BUILT 2026-12-12 on `phase-17`:** `reels setup --hands` (pinned HF model, sha-checked, in `tools.lock.yaml`), `reels hands <slug>` (CPU, cached, `analysis/hands.json`), `qa/checks.hands_in_output`, `placement.place(hands=)`, `caption_routing.routes(hands=)`, shared `run._frame_data`. Run `reels hands <slug>` after ingest for any project that uses auto inserts or captions on a gesturing speaker; the render says when it is missing. Real draft rendered on video-2-e2e. Open: zoom does not yet protect gesturing hands, peak memory not measured, real-nasa and my-first-reel not re-rendered.
3e. **Phase 17 compositor audit DONE 2026-12-12** (creator's checklist, `My_suggestions.md` 298-598; full report `docs/phase-17-compositor-audit.md`): window follows the speaker (`plan/tracking.py`), `framing.eye_line` / `framing.follow`, eye pivot from `Crop.eye_y`, headroom guard, manual `center` wins over the grid, no-eye-data warning, `split_50_50` `band_y` from the face, one obstacle list for captions + graphics + stage (`run.fixed_rects`, `placement.place(obstacles)`, `caption_routing.routes(blocked)`), `run.caption_conflicts`. 570 tests OK; real-footage stills on video-2 `step-2`. Open: hands (needs the MediaPipe hand model: ask the creator before downloading), `reels eyes real-nasa` / `my-first-reel` to give them eye data, a watched render, matte table edge.
3d. **Phase 17 slices 4-6 BUILT 2026-12-12 on `phase-17`** (every remaining Phase 17 item): `plan/caption_routing.py` (captions leave faces, `captions.routing`), `plan/placement.py` (`place: auto` overlays off face/body, lead-room side), plan `framing.grid: "eyes"` (eye-line 35.5%, eye pivot), `plan/layouts.py` + `reels layouts` (planner picks `lower_stage`/`cutout_foreground`, fits graphics to the stage = compose_slots, silhouette opener on the opening hook), `slot: left|right|top|bottom` stage inserts (before/after canvas), `video_in_ms`/`video_out_ms` J/L offsets, opt-in `voiceover` cards (plan `voiceover.allow`), rounded stage corners, wall colour sampled from the upper strip. Tests 541 OK. NOT verified: any of it in a rendered video on real footage (no render this turn, by rule); the matte still keeps the table edge; typed transitions and the audio side of J/L-cuts are Phase 18 items.
3c. **Phase 17 slice 3 BUILT 2026-12-12 on `phase-17`:** `cutout_foreground` layout (real RVM matte checked on video-2) and the speaker glide between layouts (`layout.ease`, `ramp_ms`). Known: the matte keeps the table edge and the wall gradient picks up the desk colour; the glide's rounded corners are eased but corners are visible at the very start of a glide-in; the planner does not yet choose cutout/lower_stage by itself (only tier-2 assets get lower_stage). Next: caption zone routing, before_after_canvas, planner-chosen layouts, overlay placement by the compositor.
3a. **Phase 17 slice 2 BUILT 2026-12-12 on `phase-17`:** `plan/pacing.py`, `reels pacing [--apply]`, `ramp_ms` and `pacing: auto|manual` on segments (see docs/phases.md). `--apply` changes the plan, so it needs re-approval. Next slices: matte cutout + speaker easing, before_after_canvas, caption routing for group shots.
3b. **Phase 17 plan (whole):** `layout_mode` (lower_stage, split_50_50, cutout_foreground, before_after_canvas), caption
   zone routing, typed transitions, matte as a general layer.
4. **Phase 18 Sound (BUILT, see 3g):** sfx-kit metadata (sync, ducking), automatic cues on beat entries, room tone and take leveling,
   music-aware tightening.
5. **Phase 19 Story and motion QA + draft cache (BUILT, see 3h):** beat coverage, variety, visual changes per 10 s, text clipping and
   reading time, flicker, hook payoff, pacing arc, eye-line jump, skin tone, mute test.
6. **Phase 20 Notes ledger, rubric, variants:** `learnings/notes.jsonl`, hook/coherence/emotion/value/payoff rubric,
   `reels variants` + eyes-open cover. Deferred until 15-18 make publishable reels: `reels refs fetch`, sparse vision pass.
Each phase is proven on an unseen real clip (Revision 5) and starts only with the creator's go-ahead.
Ask the creator before: any download, any dependency, the HyperFrames bump, merging to `main`.

### Engineering backlog (by value)
1. **From Video_2** (`docs/test-runs/2026-12-video-2.md` §4):
   - (done in Phase 14: `reels asr-fix`)
   - payoff detection for moments (the hook's promise words returning)
   - currency detection for count-ups
   - UI demos only show spoken labels plus neutral filler (now a skill rule; enforce in code)
   - music-aware tightening, or voice-only recording advice
   - (done in the content pass: punch cap from the source resolution, `reels style`)
   - mark Claude's own QA re-renders apart from drafts handed to the creator (`--handover`)
   - (done in Phase 14.5: insert render cache)
   - analysis commands that do not need a provisional plan
   - NVENC driver update
2. **From the Phase 14 review:** (done: the Visual Plan writes `source: auto` inserts; Phase 18 sounds beat entries;
   primitives rendered in the two-tutorials drafts) multi-word key phrases for `key_phrases`; a `reels beats` rating loop (which primitive worked) feeding the technique stats.
3. 63 candidate techniques (`reels techniques list --status candidate`; for example lock-screen demo, floating cards,
   parallax, riser, match cut and several kinetic effects).
4. Vision signals for `reels profile` (gestures, energy, objects in frame): the sparse vision pass.
5. Noisy-room silence threshold clamp (`docs/creative-audit.md`).
6. Loop ending (`ending: loop` unused); Telugu decoding speed (~real time).

---

## 8. Constraints and rules (non-negotiable)

- **Pipeline first, not just the video.** Any correction or input from the creator must go into the pipeline (code, rules, presets, templates, skills) or into the learning we have built (`reels learn` → glossary and LESSONS.md, `reels techniques rate` → technique stats, the technique library and relations), not only into one video's plan. Fix the video too, but the fix that matters is the one every future video inherits.
- Never run `reels approve` or touch `approved.json`; `render --final` only after the user approved.
- Never put seconds in `edit_plan.json`; never edit `analysis/words.json`; caption fixes only as `word_overrides`
  with `was` copied from words.json: confirmed by the creator, or `"auto": true` from `reels asr-fix` (vetoable).
- Never read, print or commit `.env`.
- No GPL / non-commercial code or weights in the repo; every font, sound and track needs a `LICENSES.csv` row.
- Downloads: state source, size and licence, and ask first.
- GPU steps one at a time (RTX 3050 6 GB). FFmpeg via argument lists.
- No video renders during development; one phase at a time with the user's approval; ask before pushing.
- Keep CLAUDE.md short (about 120 lines on 2026-12-19: trim before adding); SKILL.md under 500 lines with hard rules at the top.

---

## 9. Machine and environment

Windows 11 Home · RTX 3050 6 GB Laptop (driver 581.95) · i5-13450HX · 16 GB RAM.
Python 3.11.9 (uv `.venv`), Node 22.x, FFmpeg 9.1 full (gyan.dev), uv 0.11, HyperFrames 0.10.34.
Speeds (Video_2, 51.7 s): hands 23 s for 51 s kept (CPU, cached after); draft with the grid and auto placement 104 s; ingest 91 s; two inserts 62 s; draft render ~25 s; final render 76 s (libx264); full QA
with re-transcription 2-3 min; cover ~40 s. English ASR RTF ~0.04; RVM matte ~25 fps.

## 10. Where the important files are (checked 2026-12-26)

The GitHub repository is **public**: anything pushed can be read by anyone. Ask the creator before adding personal
notes, footage or renders.

| What | GitHub `main` | This PC | Project's shared files |
|---|---|---|---|
| Code, tests, guides, `docs/`, library, presets, skills | yes, the latest | yes; `E:\Editing\reels` matches `main` since 2026-12-26 | old copies only |
| `fix-steps-1-4/`, `library-consolidation/`, `knowledge-base/` patches (2026-12-13) | yes, in history (checked: all three patches in full, 5 of the 15 `fix-steps-1-4` files); later code replaced them | through Git | yes, safe to ignore |
| Dated audits, autonomy design, Kaggle test run | yes, same or newer | yes | older or equal copies |
| `Main_Idea.md` (project vision) | **no** | `E:\Editing\Main_Idea.md` (newer, 2026-12-18) | shorter copy, 2026-12-13 |
| `PRD_AI_Video_Editing.md`, `AI_Video_Editing_Research_and_Toolchain.md`, `My_suggestions.md`, the architecture review, `reports/`, `research_notes/` | **no** (`docs/plan.md` is the in-repo plan) | `E:\Editing\` | the review, as an artifact |
| Raw footage, `projects/<slug>/` (plans, analysis, drafts, finals), `models/`, `refs/*/` media | no, gitignored on purpose | `E:\Editing\reels\` | `IMG_1380.MOV` and two of the two-tutorials drafts |
| `learnings/decisions/` (4 files), six stills in `projects/` | **no**, untracked | `E:\Editing\reels\` | the six stills |
| First nani edit (2026-12-20): `plan.md`, `caption_formats.md`, drafts `nani-20261220-010843`, `-172805`, `-185237` | no | **not found**; the project was rebuilt on 2026-12-21 | **only copy found** |
| Review stills (caption motions, transitions, text treatments, large words, text stills and similar) | no | 14 of 23 not found in the project folders | yes |

So the files marked "no" in the GitHub column have no copy on GitHub: losing this PC would lose them. Also local:
`E:\Editing\.claude\launch.json` (preview server for template stills).
