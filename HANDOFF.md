# HANDOFF: reels (Claude-directed 9:16 reel editor)

Updated 2026-12-10 after Phases 0-13 and the first whole-pipeline test on an unseen real clip (Video_2).
Read this first, then `CLAUDE.md`. Latest session record: `docs/test-runs/2026-12-video-2.md`.
Goal of this file: a new session continues with zero context loss and never re-litigates a settled decision.

---

## 0. Start here (new session checklist)

1. **Start Claude Code in `E:\Editing\reels`**, not in `E:\Editing`. Hooks, permission rules, skills and subagents
   load only from this folder. Proof: the session prints `reels: project hooks loaded (approval guard active).`
   at startup. No line, restart in the repo folder.
2. Read, in order: this file → `CLAUDE.md` (hard rules, **core development rules**, creative principles) →
   `docs/phases.md` (status log per phase) → `docs/creative-direction.md` (what good looks like, the device grammar,
   Reference Intelligence v2) → `docs/plan.md` (plan of record; later revisions win) → `docs/architecture.md`.
3. Shell (PowerShell; refresh PATH in old shells):
   ```powershell
   $env:PYTHONUTF8='1'; $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')
   ```
   Everything runs through uv: `uv run reels <command>`; tests: `uv run python -m unittest discover -s tests`.
4. Sanity: `uv run reels doctor` (1 WARN expected: NVENC needs NVIDIA driver 610+) and the tests (286 pass; about
   45 s warm, up to 7 min cold because the MediaPipe cutout tests load models).
5. **Never render a video unless the user asks for one** (core development rule, 2026-12-02). Verify code with
   unit tests and templates as still pages in the browser.
6. **If the user asks Claude to run `reels approve`**, explain that the hook and the console check refuse it by design
   and ask them to run `uv run reels approve <slug>` in their own terminal; prepare everything else first (it happened
   on 2026-12-10: the user ran it, then the final was rendered).

---

## 1. The user and how they want to work

- **Who:** a Telugu-speaking creator in India who makes talking-head phone videos in Telugu, English and Tenglish
  (Telugu with English tech words). Their real clip: a 64.6 s "3 phone settings" tips video with a music bed.
- **Global preferences** (`C:\Users\pulip\.claude\CLAUDE.md`): design craft standard (crafted by a human designer,
  never generic or AI-made); review like an art director and check the real output; verify before presenting;
  never change business logic when restyling; no new dependencies without need; short replies (what changed, what
  was and was not verified, then ask).
- **Working rules they set in this project:**
  - No video generation during development or after each change; render only when explicitly asked.
  - Build a universal pipeline: examples are principles to generalise into adaptive rules, never hard-coded styles.
  - Build a whole phase, then (only if asked) one demo, review, refine.
  - Replies contain only the important things.
  - Nothing ever sits on a face.
- **Git:** conventional commits, one feature per commit, a branch per phase or pass, fast-forward merge into `main`
  when the user approves. Every commit ends with the attribution line the harness gives for the current model.
- **They review in files** (`projects/<slug>/plan.md` with marks and notes) and like being challenged: evaluate
  their suggestions honestly.

---

## 2. Product goal and the principles behind every choice

**Goal:** raw talking-head takes in → a finished 9:16 Reel / Short out that feels directed by an expert human
editor, for any video, with the creator approving every final render. Telugu, English and Tenglish first-class.

1. **Code measures and executes; Claude judges and plans; the user approves.** What must always hold lives in the
   CLI or a hook, never only in skill prose.
2. **Decide from the content, never from constants.** Theme colour from the footage (`reels look`), graphics from
   what is said (`reels devices`), techniques from the video's measured profile (`reels techniques select`),
   placement from the face and the free space.
3. **Creative knowledge accumulates as data.** `library/techniques/` holds evidenced, structured techniques that
   every reference makes richer and every reel's outcome re-ranks (Reference Intelligence v2).
4. **Evidence over assumption.** Measure against ground truth; when a fix helps one case and hurts another,
   isolate variables. Never ship a regression silently.
5. **Word IDs, not seconds.** Plans are word ranges; every graphic move is timed by a word ID.
6. **Approval is sacred.** Only the user runs `reels approve` in their own terminal (CLI console check, a
   PreToolUse hook, `permissions.deny`). Never run it, pipe to it or type it through a terminal tool.
7. **Mechanical vs creative changes.** QA may patch whitelisted mechanical fields (`qa_patch.json`, bound to the plan
   hash); anything creative is a new plan and a new approval.
8. **Deterministic QA first, then one image** (a 12-frame sheet through the `frame-qa` subagent, plus the visual
   checklist of the techniques used).
9. **Licence-clean.** GPL / non-commercial tools stay optional and outside Git (RVM in `models/`).
10. **Honest reporting:** what failed, what was not verified, what was traded off.

---

## 3. State on 2026-12-10

### Branches and remote (important)
- Remote: `origin` = https://github.com/puli-pro/Editing (GitHub). `origin/main` = Phase 11 (`30c5061`).
- Not merged into `main`, stacked in order: `phase-12-recipes` (pushed) → `phase-13-kinetic-text` (Phase 13 pushed by
  another session as `pavan-works`; the Video_2 fixes, cover fix, learning fix and these docs are local commits on
  top, not pushed yet). Merging `phase-13-kinetic-text` fast-forwards `main` through Phases 12, 13 and 13b.
- Older branches (`phase-1`..`phase-8`, `director-pass`, `phase-9-devices`, `hardening`, `creative-pass`,
  `real-clip-fixes`, `plan-binding-tenglish`, `cleanup-docs-cli`) are merged and can be deleted. Start each new
  phase on its own branch from `main`.

### What each phase added (details and exit tests: `docs/phases.md`)
| Phase | Added |
|---|---|
| 0-3 | doctor, ingest (Telugu ASR, word snapping, faces, diagnostics), captions (te-mixed, tenglish, te-script, english), plan + approval gate, one-pass FFmpeg render, QA + fix loop, hooks |
| 4 | `reels-edit` and `reels-style` skills, any-footage guide |
| 5 | presets (editorial default), HyperFrames inserts on word IDs never on a face, push-in, Reference Intelligence v1 |
| 6 | Earshot SFX on words, music licence gate, cards, caption suppression during cards |
| creative pass | tighten pauses, one key word per caption card, retention QA |
| 7 | text behind the head: RVM matte in an isolated GPU worker, MediaPipe fallback |
| 8 | `reels learn` + `/reels-learn`, learned glossary, plan history, `tools.lock.yaml`, golden fingerprints, security review, cover |
| director pass | seamless audio on picture-only cuts, eased zoom moves, moments (one beat drives zoom, music, sound, type), voice-first mix, speaker circle on cards, adaptive look; art-review fixes; captions may give way to a CTA chip (`band`) |
| 9 | theme from the footage (whole hue wheel, harmony with the backdrop, vignette on flat light), device library + `reels devices`, 10 word-timed device templates, serif/colour key-word treatment, captions dock on cards, alert-red tag, flash transition |
| 10 | Reference Intelligence v2: technique library, `reels profile`, `reels techniques select/check/search`, `reels refs extract`, soft-transition measurement, outcomes in `reels learn` |
| 11 | Creative Compatibility Engine: technique character (energy, attention, register), footage direction (picture motion, picture-led, faceless), combination memory, attention cap, motion consistency, tiers (core > demanded > generic), decision log; evaluated learning (`techniques rate`, `promote`, capped +-25%); references store decisions (at, reason, with, applies_when); 7 cinematic techniques |
| 12 | Creative Intelligence Schema v2 (`docs/creative-intelligence-schema.md`): recipe atoms per reference (`library/recipes/`, `source_reference_id`), reference index, typed relation graph with per-dimension scores and basis (validated/observed/curated/predicted), `reels techniques blueprint`; on branch `phase-12-recipes` |
| 13 | Kinetic text animations: `kinetic-text` template + builder (`8` built + `12` candidates in `library/techniques/text_animations.yaml`, `slot: text.animation`), `latin_only` script guard (`profile`, `devices`, `techniques`, `kinetic_text`), `insert_effect` matching; on branch `phase-13-kinetic-text` |
| 13b | Whole-pipeline test on Video_2 (unseen clip) to an approved final; 18 generalisation fixes (loanwords, tutorial cues, metric gate, chapter units, script guard, demo card length, slow push, relations, punch room under the chin, icons, cursor, kinetic default, cover mouth + theme, learning baseline, evidence labels). Record: `docs/test-runs/2026-12-video-2.md` |

### Commands (`uv run reels <command>`; full table in `CLAUDE.md`)
doctor · new · ingest · plan validate · captions · approve (user only) · render --draft/--final · qa [--fix]
[--no-drift] · sheet · clean · reference · insert · cutout · setup --cutout · cover · golden · lock · look ·
moments · devices · profile · techniques (select, check, search, rate, promote...) · learn ·
refs analyze/sheet/extract/aggregate/promote · asr.

### How a reel is made now
`reels ingest` → `reels look` (theme) → `reels techniques select` (profile + recipe) → `reels moments` and
`reels devices` (beats and graphics the words earn) → Claude writes `plan.md` + `edit_plan.json` following the
recipe → `reels techniques blueprint` (recipe atoms to adapt, word windows, relations) →
`reels techniques check` (combination holds together, visual checklist) → `reels plan validate` →
(when the user asks) `reels insert` for each device, `reels render --draft`, `reels qa --fix`, frame-qa →
`reels techniques rate --source review` (frame-review verdicts) → user approves in their terminal →
`reels render --final` → `reels learn` (corrections) and `reels techniques rate --source human` (the creator's verdict).

### Repo map
```
src/reels/  cli doctor env ff paths project winenv maintain look golden lockfile
            asr/     base faster_whisper refine bench registry
            ingest/  run audio transcribe faces diagnose pack
            plan/    schema load approval qa_patch captions_review inserts moments sfx music devices
            render/  run graph captions_ass loanwords translit insert cover icons devices_html
            qa/      checks drift sheet run
            refs/    measure cut_sheet aggregate profile techniques recipes relations blueprint
            cutout/  setup run rvm_worker
            learn/   history corrections glossary
.claude/    settings.json, hooks/, agents/ (frame-qa, insert-builder, ref-analyst), skills/ (reels-plan, reels-edit, reels-style, reels-learn)
hyperframes/templates/  19 templates (cards, overlays, devices, kinetic-text); each has template.json (size, mode, builder, zone)
library/    techniques/ (the technique library), recipes/ (creative atoms per reference), relations.json (graph),
            references.json (reference index), schema/ (JSON Schemas), devices.yaml, moments.yaml, refs/ (cards), patterns.md, TEMPLATE.md
presets/ platforms/ fonts/ sfx/ music/ learnings/ refs/ (reference media, gitignored) docs/ tests/ scripts/
```
Not in Git: `projects/*` except `_template`, `refs/*/` media, `models/`, `.cache/`, `.env`, `.platform.json`.

### Projects
| Slug | What | State |
|---|---|---|
| `my-first-reel` | The creator's real clip + `raw/My_Editing_ideas_on_original_video.mp4` (their own hand edit) | 41 confirmed caption fixes; not approved; no renders kept |
| `preset-test` | A copy of the creator's clip used for demos | Director-pass plan; `director-demo.mp4` is the only rendered video kept; insert files were removed (rebuild with `reels insert` before a render) |
| `video-2` | Second real clip (credit card to bank transfer tutorial), whole-pipeline test 2026-12-05..10 | **Approved by the creator and rendered final**: `renders/final/video-2.mp4` (49.6 s, QA PASS), cover `covers/video-2-cover.jpg`, golden fingerprint; 14 caption fixes proposed in `plan.md`, not applied; creator's verdict not yet rated |
| `real-nasa`, `real-portrait`, `demo-synthetic`, `demo-telugu`, `tight-test` | Test footage (NASA public domain, synthetic) | Raw only |

References in `refs/`: `santosh-after`, `santosh-chips`, `santosh-claude` (the creative reference's examples),
`creator-edit` (the creator's hand edit, the richest card), `creator-tips` (the unedited take; not a style reference).

### Disk housekeeping
2026-12-02: all draft renders, work folders, old demos, matte caches and insert renders were deleted at the user's
request (about 1.3 GB). Since then: `projects/video-2/` holds its final, cover, inserts, the last two drafts
(`reels clean` ran) and `video-2-test-draft.mp4` (the pre-approval test draft sent to the user).

### Latest video findings (Video_2, details in `docs/test-runs/2026-12-video-2.md`)
- Same speaker and room as the first reel, but a teal patterned shirt, a lower seated posture and a different topic
  (payments). The theme engine chose orange against the teal shirt with the halo on; the result held up.
- The first clip's vocabulary did not generalise: loanwords, step cues and demo icons were Settings-shaped. Fixed.
- A speaker who sits low leaves little room under the chin: enlarged captions must adapt (`punch_room`).
- This speaker talks with lips apart and the jaw nearly closed: jawOpen alone cannot pick a closed-mouth cover.
- 14 English words were misheard by the Telugu model; they stay wrong in the final until the creator confirms fixes.
- Music under the voice blocks tightening, so the reel stays 49.6 s against a 45 s target.

---

## 4. Key decisions (settled, with evidence; do not re-open without new evidence)

| Area | Decision | Why (measured or set by the user) |
|---|---|---|
| Architecture | One `reels` CLI + coarse skills | Anthropic skill guidance; the user's review |
| Dependencies | stdlib argparse, pyyaml core, extras `asr`, `vision`; uv with `uv.lock` | No dependency without need |
| Telugu ASR | IndicWhisper medium, 10 s windows overlapping 5 s, handed over at pauses | Creator's clip 129 → 197 words; FLEURS CER 10.6% (ADR 0001) |
| English ASR | faster-whisper large-v3-turbo, `condition_on_previous_text=False`, hallucination guard | Without it a warm run invented ~50 words |
| Word timing | snap edges to silences | after-pause words were ~360 ms early; now ~30 ms |
| Framing | per-segment crop on the talking face, tiled detection | detection 30% → 96% on wide frames |
| Captions | editorial: Inter SemiBold + Noto Sans Telugu SemiBold, 1-2 words, as spoken, soft shadow, size 1.15, one key word per card (serif italic for Latin, colour for Telugu), halo when white would read under 4.5:1 | creative reference + art reviews |
| Colour | theme measured per video (`reels look`); brand colours only as a brief preference | user: colours must adapt; engine picks the creator's own orange on their footage |
| Audio | no fades on picture-only cuts; voice polish; SFX sidechained under the voice; whooshes peak 180 ms before the word | seam dips -25.4 → -17.3 dB (source -19.7) |
| Motion | zoom changes glide 0.33 s on continuous speech; moments drive zoom, music, sound and type together | user: "separate clips glued together" |
| Cards | speaker kept in a circle (radius 240) or blurred behind (chapter card); captions hidden or docked | user note; art review |
| Inserts | never on a face or hair; render refuses and prints a free spot; CTA chips may take the caption band | user rule |
| Behind the head | RVM fp16 in an isolated `uv run --isolated` worker, 720x1280, ~25 fps; MediaPipe fallback; pre-roll + frame parity | Phase 7 guardrails |
| HyperFrames | 0.10.2, CSS-only templates, telemetry opt-outs always set | security review |
| Technique selection | relevance gates → evidence (one vote per source) + specificity + pairs + outcomes → slots, conflicts, requires, density budget (1 unit per 6 s) | Phase 10; recipe rebuilds the creator's edit |
| Reference measurement | hard cuts plus soft visual changes (spread over the frame) and cutaway share | creator edit: 1 hard cut, 15 visual changes, 50% cutaways |
| Compatibility | judge the combination against the input footage: energy filter, register fit, 1 primary per 12 s, camera moves within one energy step, combinations from references and ratings | generalisation check on unseen clips (Phase 11) |
| Learning | only explicit evaluations and manual corrections move rankings; shrink n/(n+3); cap +-25% of base; promotion is advice the creator approves | user: avoid style lock-in, no self-confirming learning |
| Learning baseline | corrections are diffs from the first rendered draft to the approved plan; Claude's planning before the first draft never counts; no rendered draft, nothing recorded | Video_2: the provisional scaffold was misread as 6 creator additions |
| Testing | every phase is proven on an unseen real clip (whole chain, final only after approval); clips the library learned from are training data | Video_2 found 18 gaps a familiar clip could not show |
| Sizes near faces | enlarged captions and graphics take the room the face leaves in that moment, never a fixed scale | Video_2 QA failure (punch captions into the chin) |
| Approval | the creator runs `reels approve` even when they ask Claude to; Claude explains and prepares | hard rule 1; hook + console check |

---

## 5. How I think about this project

- Measure against ground truth, not proxies; when a number looks too good or too bad, suspect the measurement.
- Isolate variables; prefer the smallest change at the root cause; record the finding in the code comment.
- Check the look, not just the numbers (but as still pages and unit tests now; no renders unless asked).
- Read the user's examples as principles: what is the editor's reason behind it, and what measurable signal
  should trigger it on any video?
- Fail loudly, never silently.

---

## 6. Windows / tooling pitfalls already hit

- `sys.stdin.isatty()` is True for NUL; the approval guard also requires `GetConsoleMode`.
- PowerShell pipes a UTF-8 BOM to native programs; hooks decode `utf-8-sig`. Always `encoding="utf-8"`.
- Bash heredocs and Python escapes corrupt `\f`, `\t`, `\b` in ASS tags and regexes: write patch scripts with the
  Write tool, use raw strings, and re-read the changed line.
- FFmpeg 9.1: `-/filter_complex` (no `-filter_complex_script`); filter paths relative with `cwd=work`.
- NVENC needs NVIDIA driver ≥ 610 (current 581.95): libx264 fallback.
- onnxruntime-gpu needs `preload_dlls()` and the NVIDIA bin folders on PATH; it runs in an isolated uv env.
- YAML 1.1 reads `on:` as `true` (moment recipes use `land`). Quote YAML values containing `: `.
- The desktop browser pane opens `file://` pages as static snapshots: serve previews over a local http server.
- The shell refuses `rm` with directory-traversing globs: list exact paths, then delete those.
- Project agents need the session started in the repo; fallback: a general-purpose subagent told to follow the
  agent file.
- A plan snapshot is skipped when the hash is unchanged; renders now mark the existing snapshot (`reason` gets
  "draft render") so learning knows what the creator saw.
- `reels learn` rewrites `learnings/glossary.yaml` even with 0 changes (line endings only): restore it with
  `git checkout -- learnings/glossary.yaml` when nothing was learned.

---

## 7. Pending

### Waiting on the user
0. Their additional insights, feedback and corrections on the Video_2 final (they said they will send them);
   then: fold them into this file, `docs/plan.md` and the test-run record, and rate:
   `uv run reels techniques rate video-2 --source human --good ... --bad ... --recipe good|bad --note "..."`.
0b. Tick the 14 Video_2 caption fixes in `projects/video-2/plan.md` and answer its three questions (the spoken code,
   "ఫైపస్", the cut aside). Any change to the plan needs a new approval and a new final.
0c. Merge and push: `phase-12-recipes` and `phase-13-kinetic-text` into `main` (ask before pushing).
1. Rate the first real reels (`reels techniques rate`) so the ranking starts learning from explicit verdicts.
2. Caption questions in `projects/my-first-reel/plan.md` (w_0063, w_0195, w_0092, w_0153).
3. Decide the reel length (64.6 s vs the 55-60 s target) and plan my-first-reel with the new recipe when they ask.
4. Add `handle` (and optionally `brand_colors`) to briefs for the follow-profile and handle-mark devices.
5. Permission to download an OFL condensed display face (e.g. Anton) for headers and numerals.
6. Golden clips (clean, retake-heavy, noisy) and a corrected reference transcript.
7. More references, including the media of "Reference Reel #001" (luxury real estate): each goes through
   `refs analyze` → `refs sheet` → ref-analyst card (technique ids with at, reason, with, applies_when) → `refs extract`.

### Engineering backlog (by value)
0. From the Video_2 run (`docs/test-runs/2026-12-video-2.md` section 4): near-miss caption fix proposals in
   `reels captions`; payoff detection for moments; currency detection for count-ups; UI demos show only spoken labels
   plus neutral filler; music-aware tightening or voice-only recording advice; automatic punch-in cap on 1080p
   sources; mark Claude's own QA re-renders apart from drafts handed to the creator; insert render cache; NVENC
   driver update.
1. Candidate techniques not built (14): whip/slide and directional reveal transitions, lock-screen demo, waveform
   prop, floating cards around the head, condensed display and minimal serif type, slow cinematic reveal, parallax,
   warm-neutral grade intent, atmospheric riser, speed ramps (never on speech).
2. Vision-based profile signals (gestures, energy, objects in frame).
3. Toggle device suggestions sometimes come as two nearby windows: merge clusters that share a strike word.
4. Noisy-room silence threshold clamp (docs/creative-audit.md): measure on a noisy golden clip first.
5. Loop ending (`ending: loop` in presets is unused).
6. Telugu decoding speed (~real time).

---

## 8. Constraints and rules (non-negotiable)

- Never run `reels approve` or touch `approved.json`; `render --final` only after the user approved.
- Never put seconds in `edit_plan.json`; never edit `analysis/words.json`; caption fixes only as confirmed
  `word_overrides` with `was` copied from words.json.
- Never read, print or commit `.env`.
- No GPL / non-commercial code or weights in the repo; every font, sound and track needs a `LICENSES.csv` row.
- Downloads: state source, size and licence, and ask first.
- GPU steps one at a time (RTX 3050 6 GB). FFmpeg via argument lists.
- No video renders during development; one phase at a time with the user's approval.
- Keep CLAUDE.md under ~100 lines; SKILL.md under 500 lines with hard rules at the top.

---

## 9. Machine and environment

Windows 11 Home · RTX 3050 6 GB Laptop (driver 581.95) · i5-13450HX · 16 GB RAM.
Python 3.11.9 (uv `.venv`), Node 22.x, FFmpeg 9.1 full (gyan.dev), uv 0.11, HyperFrames 0.10.2.
Speeds (Video_2, 51.7 s source): ingest 91 s; two HyperFrames inserts 62 s; draft render ~25 s; final render 76 s
(libx264); full QA with re-transcription 2-3 min; cover ~40 s. English ASR RTF ~0.04; RVM matte ~25 fps.

## 10. Related files outside the repo (`E:\Editing`)

- `PRD_AI_Video_Editing.md` (original product plan), `AI_Video_Editing_Research_and_Toolchain.md` (tool research),
  `My_suggestions.md` (the user's architecture review), `reports/` (the deep-research report; `docs/plan.md` is
  the in-repo copy), `.claude/launch.json` (local preview server for template stills).
