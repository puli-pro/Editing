# Phases

Each phase ends with an exit test and your approval before the next one starts. Numbers inside a phase section are
as of that phase (the library has grown since); the current numbers and state are in `HANDOFF.md` §3.
Durations are estimates. Full detail: [plan.md](plan.md), "Phased build plan".

```mermaid
flowchart TB
    subgraph A["Foundations (0-8)"]
        direction LR
        P0["0 setup + ASR bake-off"] --> P1["1 one reel +<br/>approval gate"] --> P2["2 Telugu captions"] --> P3["3 QA loop + hooks"] --> P4["4 skills"]
        P4 --> P5["5 presets, inserts,<br/>reference intelligence v1"] --> P6["6 sound"] --> P7["7 behind-the-head matte"] --> P8["8 learning + hardening"]
    end
    subgraph B["Creative intelligence (director pass, 9-14)"]
        direction LR
        DP["director pass"] --> P9["9 adaptive theme + devices"] --> P10["10 technique library"] --> P11["11 compatibility engine"]
        P11 --> P12["12 recipe atoms + relations"] --> P13["13 kinetic text"] --> P13b["13b Video_2 test"] --> P14["14 visual storytelling"]
    end
    subgraph C["Story, pictures, compositor, sound (14.5-18)"]
        direction LR
        P145["14.5 quick wins"] --> P15["15 story graph + prosody"] --> P16["16 visual plan + primitives"] --> P165["16.5 primitives 2 +<br/>caption impact"]
        P165 --> P166["16.6 auto-discovery"] --> P167["16.7 tiers + opt-ins"] --> P17["17 compositor + hands"] --> P18["18 sound"] --> P19["19 story + motion QA"] --> P195["19.5 words, compositions,<br/>one build + one selector"]
    end
    subgraph E["Content, meaning, autonomy, story (2026-12-14 to 12-19)"]
        direction LR
        CP["content pass:<br/>reels style"] --> SEM["meaning layer +<br/>web stock"] --> AUT["autonomy layer +<br/>QA feedback"] --> SEP["voice/music<br/>separation"] --> SU["Story Understanding<br/>(Objective 1)"] --> VS["visual selection<br/>(Objective 2)"]
    end
    subgraph F["Words, type and footage (2026-12-20 to 12-24)"]
        direction LR
        CL["caption formats +<br/>creative library"] --> EN["enhancement +<br/>keyframes"] --> FC["film clips:<br/>framed card, holds"] --> SD["speech design +<br/>typography"] --> WA["wiring audit"] --> AD["art direction"]
    end
    subgraph D["Planned"]
        direction LR
        NEXT["next: creator watches a draft with<br/>speech and art direction; Phase 20 go-ahead"] -.-> P20["20 notes ledger, variants"]
    end
    A --> B --> C --> E --> F --> D
    classDef done fill:#E6F7EC,stroke:#2E9B57,color:#0C2E19
    classDef next fill:#FFF6D6,stroke:#C9A23C,color:#3A2E0B
    class P0,P1,P2,P3,P4,P5,P6,P7,P8,DP,P9,P10,P11,P12,P13,P13b,P14,P145,P15,P16,P165,P166,P167,P17,P18,P19,P195,CP,SEM,AUT,SEP,SU,VS,CL,EN,FC,SD,WA,AD done
    class NEXT,P20 next
```

| Phase | Deliverable | Status |
|---|---|---|
| 0 | Setup, `reels doctor`, measured speeds, Telugu speech-to-text bake-off | **Done** (engine decided on the creator's clip; ADR 0001) |
| 1 | One working reel: ingest, minimal `reels-plan`, CLI approval gate, one-pass FFmpeg render | **Done** (tested on real footage) |
| 2 | Telugu transcription and synced captions | **Done** (real accuracy awaits a corrected reference transcript) |
| 3 | Editing checks, QA loop, approval hooks | **Done** |
| 4 | Three core skills complete, with trigger tests | **Built; trigger rate not yet measured** (see Phase 4) |
| 5 | Styles, motion graphics, Reference Intelligence v1 | **Done** (on `main`) |
| 6 | Sound effects and advanced effects | **Done** (on `main`) |
| 7 | Background removal (GPU matting) | **Done** (on `main`) |
| 8 | `/reels-learn` and hardening | **Done** (merged 2026-12-02) |
| Director pass | Seamless audio, eased motion, moments, speaker circle, adaptive look, art-review fixes | **Done** (merged 2026-12-02) |
| 9 | Adaptive theme and editorial devices (from the creator's own edit) | **Done** (merged 2026-12-02) |
| 10 | Reference Intelligence v2: the technique library | **Done** (merged 2026-12-02) |
| 11 | Creative Compatibility Engine and evaluated learning | **Done** (merged 2026-12-02) |
| 12 | Creative Intelligence Schema v2: recipe atoms, relation graph, blueprints | **Done** (merged 2026-12-10) |
| 13 | Kinetic text animations (`kinetic-text` template: 8 built + 12 candidates), `latin_only` guard, `insert_effect` compatibility | **Done** (merged 2026-12-10) |
| 13b | Whole-pipeline test on a second real clip (Video_2): 18 fixes, approved final | **Done** (merged 2026-12-10) |
| 14 | Visual storytelling engine (creator review of Video_2): beat script, beat primitives, surfaces, caption band and display modes, natural zoom, ASR near-miss fixes | **Done** (merged 2026-12-10; exercised in the Phase 15-16 gate and the 2026-12-12 end-to-end runs) |
| 14.5 | Quick wins: insert cache, framecheck, readcheck, free-space guard, wyzowl sfx-kit loader (installed, not yet in any preset), HyperFrames 0.10.2 to 0.10.34 | **Done** (merged; the sfx-kit is not yet connected to a preset) |
| 15 | Story Graph and prosody: `reels story`, `reels prosody`, eye points (`reels eyes`), story-aware beats and profile signals | **Done** (merged 2026-12-11) |
| 16 | Visual Plan (`reels visuals`), primitives (annotation, timeline, chart-story, before-after, definition-card, notification), asset library, pre-compose validator | **Done** (merged 2026-12-11); gate run, creator ratings not yet recorded (`docs/test-runs/2026-12-phase-15-16-gate.md`) |
| 16.5 | Primitive set 2 (counter-stack, recap-pills, device-screen, waveform), caption impact, series title | **Done** (2026-12-12) |
| 16.6 | Creative auto-discovery: needs from content, capability registry, autofill, sources ladder, `--apply` | **Done** (2026-12-12) |
| 16.7 | Picture tiers, `visual_need`, requests not downloads, `brief.yaml` `visuals:` opt-ins; end-to-end run on three real clips | **Done** (2026-12-12; `docs/test-runs/2026-12-12-phase-16-7-e2e.md`) |
| 17 | Compositor: layouts, stage clips, pacing, matte layer and glide, caption routing, content-aware placement, eye-line grid with a following window, planner layouts, silhouette, before/after, voice-over opt-in, J/L offsets, hands | **Done** (2026-12-12; typed transitions built 2026-12-20; hand-safe zoom and the creator's review are open) |
| 18 | Sound: beat cues by graphic family, take leveling, room tone, music dip, `reels sound` | **Done** (merged 2026-12-12); audio measured, not yet listened to by the creator (`docs/test-runs/phase-18-audio-acceptance.md`); the wyzowl kit is about 24 dB quieter than crisp |
| 19 | Story and motion QA (`qa/story.py`), draft segment cache (`--segment-cache`) | **Done** (merged 2026-12-12), audited (`docs/test-runs/phase-19-audit.md`); not yet seen by the creator on a watched reel |
| Content pass | `reels style` (style from the content and brief, taste vs fit), brief signals and must_keep check, wider story roles, five caption entry motions, punch cap from source resolution, completed presets, stock fetcher, rupee fallback (`docs/content-aware-pass-2026-12-14.md`) | **Built** (2026-12-14); unit tests only, no video rendered |
| 19.5 | Words as design (`plan/wordplay.py`); speaker compositions from the library, chosen by the Compatibility Engine and placed by eye-line (`plan/compose.py`, `library/compositions.yaml`); wajidsarwar4 reference card; `reels plan build`, the engine as one selector (`plan/engine.py`), fingerprints in the approval | **Built** (2026-12-13); exercised in the two-tutorials drafts and final (2026-12-14 to 12-18) |
| Meaning + stock | `reels semantics` (what each idea means: UI steps with exact labels, codes, things, a stock query; read by `visuals` before keywords; optional `--model claude\|gemini`), `plan build` makes semantics, look and hands when missing and fetches web stock (Pexels/Pixabay) when the brief allows it and a key is in `.env` | **Built** (2026-12-15, Gemini 2026-12-18); run on two-tutorials (`docs/pipeline-audit-2026-12-15.md`, `docs/quality-audit-2026-12-15.md`); a live Pixabay fetch is proven |
| Autonomy | `reels status` (observer; printed at session start), `reels next` / `reels watch` (autopilot for safe steps), `reels journal`, `reels insights`; approval inputs v2; status judges approval by the final's own gate; QA story and motion findings feed the next `plan build` (`analysis/qa_constraints.json`, `plan/qa_feedback.py`) | **Built** (2026-12-18; `docs/autonomy-architecture-2026-12-18.md`) |
| Separation | Optional `reels separate`: Demucs 4.1.0 voice/music stems in an isolated uv worker, measured; the render uses them only when the plan's `audio.separation.use` is set, or a draft asks `--audio separated` | **Built** (2026-12-19); run on two-tutorials and telugu takes; not yet heard in a reel by the creator |
| Story Understanding | Objective 1: Story Graph links read in context, importance (core / supporting / trimmable), viewer effect, drafted sections, uncertainty, corrected slips kept off screen, QA `story judgment` and `slip shown`, `reels learn` records the story review | **Built** (2026-12-19; `docs/story-understanding-2026-12-19.md`, `docs/story-refinement-2026-12-19.md`, `docs/story-validation-2026-12-19.md`) |
| Visual selection | Objective 2, inside the Visual Plan: the concept from meaning (`sources.concept`), ranked library and stock candidates with runner-ups and reasons (`assets.rank`, `fetch.rank_stock`), each clip once per reel, crop refusal, landscape Pexels search, the Story Graph gate (`visuals.story_gate`), overrides `use` / `reject` / `accept` / `from_word`, visual QA in `visuals.check` | **Built** (2026-12-19; `docs/visual-selection-2026-12-19.md`); plan-level before/after only, nothing rendered |
| Captions and creative library | One caption format per video (Tenglish by default for Telugu speech), 16 faces and a type system per reel, 20 transitions, caption motions, `reels creative` | **Done** (merged 2026-12-20; section below) |
| Enhancement | `reels enhance` (colour correction and look, voice chain, steadying), the keyframe engine, `reels reframe` | **Done** (merged 2026-12-20; section below) |
| Film clips | Cuts already in the footage (`analysis/shots.json`), the `framed` layout, scene `hold`, segments with `captions: false`, the scripted-dialogue format | **Done** (merged 2026-12-21; section below) |
| Speech design and typography | `reels phrases`, `reels speech`, lockups, text behind the head, quiet lines as the caption system, caption exits, text treatments, motion paths, text that follows the face | **Done** (merged 2026-12-21; `docs/speech-design-2026-12-20.md`, `docs/typography-2026-12-21.md`) |
| Wiring audit | Everything from 18 to 21 December reached by a live run; ten disconnected or broken parts fixed | **Done** (merged 2026-12-21; `docs/wiring-audit-2026-12-21.md`) |
| Art direction | A mood measured per video chooses type, colour, word motion and transitions; designed text stays long enough to read; stronger hero words; no fixed number of large words (2026-12-26) | **Built, merged** (2026-12-24 to 12-26; `docs/art-direction-2026-12-24.md`); still pages and unit tests only, no video rendered |

### Roadmap (Revision 7, 2026-12-10): 14.5-19 are built (rows above); 20 is planned, each starts with the creator's go-ahead

| Phase | Deliverable | Impact / cost |
|---|---|---|
| 19 | Story and motion QA (incl. eye-line jump, skin tone, mute test, hook payoff, pacing arc), per-segment draft cache | high / medium (built) |
| 20 | Notes ledger, review rubric, `reels variants` (hook formulas, cover frame). Deferred until 15-18 produce publishable reels: `reels refs fetch`, sparse vision pass | medium-high / medium |

## Phase 19.5: words as design, speaker compositions (2026-12-13)

From the creator's two references (their own mock-up and `@wajidsarwar4`): spoken words should be designed, and the
speaker should not be locked to one spot.
- [x] Word moments: the named English term goes up large above the head where no graphic is on screen.
- [x] Compositions as library data; the engine offers only the ones it chose for this video.
- [x] Placement by the eye-line; a move is rejected when the graphic would be under half size or cover the face.
- [x] Reference card and evidence (`library/refs/wajid-before-after.md`).
- [ ] Movement inside one cut (a layout still holds a whole segment).
- [ ] Creator review of a rendered draft; a warmer cut-out ground and larger graphics if asked.

Architecture review, steps 1, 2 and 4:
- [x] Approval covers transcript, brief, glossary and graphics; stale graphics fail validation; near misses reported at ingest.
- [x] `reels plan build`, identical on a second run (checked on copies of two real videos).
- [x] The planners ask the Compatibility Engine; `beats` is a view of the Visual Plan.
- [ ] Review step 3: watch and rate a real draft. The creator watched the two-tutorials drafts and approved its final (2026-12-18); the rating is still owed.
- [x] Brief fields `audience`, `tone`, `must_keep`, `call_to_action` are read (content pass, 2026-12-14). Still open: no golden plans.
- [ ] Side compositions can put a graphic partly outside the safe zone (seen on the review copy).
- [ ] Review steps 5-9: category layer, time anchors, vision pass, brief into decisions, more references.

## Phases 15-20: planned scope and exit tests (Revision 7)

Common rules: new plan and schema fields are optional (an approved plan stays valid); no video renders while
building (stills and unit tests); every phase is proven on an unseen real clip with the whole chain; a downloaded
asset, a new dependency or an upgrade is asked first; a ported file carries its licence in `THIRD_PARTY_LICENSES.md`.

### Phase 14.5: quick wins
- [x] `sfx/wyzowl/` loader (`plan/sfx_wyzowl.py`, `reels setup --sfx-kit`): `sync.at` placement, all 320 sounds as roles plus our old names as aliases, `under_voiceover_db` opt-in (`sfx.under_voice`); sha256-verified install; `LICENSES.csv` row; `reels lock` entry. **NOT YET CONNECTED:** no preset uses it until the listening tests are done (see HANDOFF §7 "Not yet done")
- [x] HyperFrames 0.10.2 to 0.10.34 on branch `hyperframes-bump`: 23 templates x 3 stills identical (max diff 5/255; baseline noise up to 21 on ui-steps); five opt-outs + scrubbed env (`hyperframes_env`); alpha path checked 2026-12-11 on `count-50` (ProRes 4444, 72 frames identical to the 0.10.2 render; `docs/test-runs/2026-12-hyperframes-0.10.34-alpha.md`); a full draft of a reel on 0.10.34 is still unrun
- [x] `qa/framecheck.py`: one-frame flicker (planned `flash` chapters excluded) and seek determinism / frame count, in `reels qa`
- [x] `qa/readcheck.py`: reading hold, blank frame 0, overlay edge clipping read from the insert's alpha (not browser text boxes; a template that clips inside its own box is not caught)
- [x] `diskguard.py`: free-space guard (project drive and temp) before every insert render and `reels render`; `doctor` already warns on the repo drive (< 10 GB)
- [x] insert cache (`render/insert_cache.py`, `inserts/.cache`, `--no-cache`, `reels clean --cache`): key = sha256(template bytes + data + look + duration + HyperFrames version); hit skips the render; `reels clean` can empty it
- [x] `readcheck` also enforces the reading hold (~0.35 s/word + 0.5 s, min ~1.4 s) and no blank opening frame
- Done since: the sfx-kit was installed with the creator's OK (CC0, ~67 MB, sha256-verified) and the HyperFrames bump was merged; still open: connect the kit to a preset after the creator listens (HANDOFF §7). A full draft on 0.10.34 ran in the 2026-12-12 end-to-end runs
- Exit (met by `tests/test_phase145.py`, 30 tests, the sfx-kit loader and the 23-template parity check): unit tests for each; QA flags a planted 1-frame flash, a clipped label and a too-short card; an unchanged insert is a cache hit and a changed `data` field a miss; the SFX timing check still passes

### Phase 15: Story Graph and prosody
- [x] `analysis/story.json` schema + validator (`plan/story.py`: every kept word in a node, one hook first, cta last, roles, emphasis inside its node, loop/payoff resolve in order, no seconds in the plan)
- [x] `reels story <slug> [--check] [--redraft]`: a draft from sentence edges, cue families and stressed words (marked `draft`); Claude edits and marks `reviewed`; `--check` validates
- [x] `reels prosody <slug>`: per-word RMS (relative to the speaker's median), local pace, pause before, `stress` and `after_pause` flags (wav + numpy, no pitch tracker); stressed words become each idea's emphasis. "Pause after" is the next word's pause before
- [x] Story Graph fields: `hook_formula` enum (curiosity_gap, contrarian, result_first, callout, loss_aversion, mid_action), `open_loop_id` to `payoff_id`, `energy_target` per unit (fast hook, build, slow valley, peak, tight or loop ending)
- [x] ingest stores eye points (iris midpoint from the Face Landmarker, `faces.json` sample `eye`; `faces.eye_point()` gives the median over a window). `reels eyes <slug>` re-runs face detection only (no ASR) to backfill older projects; checked on a Video_2 still: the point sits between the eyes
- [x] `reels beats` reads `story.json`: windows end where an idea ends, hook and cta roles come from the story; no story = the old windows
- [x] profile signals: `energetic_voice` / `flat_voice` (prosody) and `story_contrast`, `story_steps`, `story_proof`, `story_payoff` (from story.json); the Compatibility Engine's `direction().energy` moves up for an energetic voice and down for a flat, slow one
- Built 2026-12-11 on branch `phase-15`: 13 tests; Video_2 draft validates (12 ideas, stressed words found). `reels prosody` + `reels story` + `--check` also ran clean on real-portrait (1 idea), real-nasa (4), demo-telugu (8) and my-first-reel (16). Drafts are first guesses: checking roles and emphasis against the speaker's intent happens on the Phase 16 gate clips.
- Exit: on Video_2 and an unseen clip the story validates; every idea has a role and intent; the stressed word differs from the heuristic key word where the speaker stressed another

### Phase 16: Visual Plan and primitive library
- [x] `reels visuals <slug> [--check]` (`plan/visuals.py`): per story idea, intent (process, quantity, comparison, sequence, definition, lookup, emphasis) to a primitive or an asset, with a reason, a fallback chain, a layout mode and the pre-compose check; writes `analysis/visuals.{json,md}`. Follows the story, so picture length = idea length
- [x] new primitives (`render/primitives_html.py`, templates `annotation`, `timeline`, `chart-story`, `before-after`, `definition-card`; stills checked on the contact sheet, fixed a clipped tag, a crowded timeline edge and a leftover wipe edge). Key-phrase `kinetic-text` is also a planner choice (Latin only).
  - Count-up: one number said once becomes a `number-count-up` (the existing `kinetic-text` effect, `%` suffix and a label from the next words); two numbers stay a stat split or chart. No new template: that would duplicate Phase 13.
  - Registry blocks audited 2026-12-11 (`docs/registry-audit.md`): Apache-2.0 repo, but every block needs GSAP from a CDN (not an OSI licence), is 16:9 and not word-timed, and most duplicate our primitives. None vendored. The one genuine gap, a phone `notification`, is built in our own style and planned as intent `notice`. Chat thread, map, star rating and code typing are deferred until a clip needs them
- [x] `assets/` library (`plan/assets.py`, `reels assets <slug> [--check]`, `assets/README.md`, `assets/LICENSES.csv`): sidecar `kind`, `tags`, `licence`; duration and size measured by ffprobe; shared files need a licence row, a video's own recordings (`projects/<slug>/assets/`) are `own`. Empty today: no asset has been added yet. Placing an asset is Phase 17 (done): the planner marks it `lower_stage`, writes a stage insert, and the validator rejects a full-bleed asset
- [x] pre-compose validator (`visuals.check`, runs inside `reels visuals`): assets exist and are clean, durations fit, layout legal, slideshow-risk score 0-10 (repeats, one family, static holds, uncovered ideas, no pictures), focal pile-up (graphic, punch-in and kinetic title within 0.5 s of each other). Punch-ins are the plan's real ones (segment zoom of 1.15 or more at a cut, not a slow push or a flash) and caption pops are `captions.emphasis` words, both checked against graphics and kinetic titles. Caption timing itself stays Phase 17
- Built 2026-12-11 on branch `phase-16`. Exit on drafts: video-2 (tutorial) gets 5 families (flow, pill, UI demo, strike, stat split); real-nasa (a story) gets key-phrase text and a checklist; real-portrait (6 s) none; a planted slideshow scores `high`; no primitive repeats back to back (a repeat with no alternative goes back to the face: a guarantee, tested on tutorial, story, doubled and synthetic scripts). The planner now works around the plan's fixed attention grabs (segment punch-ins, `captions.emphasis` pops, kinetic inserts): a graphic's entry moves to the first word at least 0.5 s clear of them (`graphic_from_word`, later `at` words clamped), or the idea goes back to the face when nothing fits. On real-nasa (2 entries moved 0.5 and 0.7 s) and demo-telugu (1 moved 0.8 s) the punch-in overlaps are gone; `check` stays as the safety net for hand-edited plans. Face check-in entries now start on a word too. Not yet judged by you on a rendered reel: that is the gate below.
- Exit: a tutorial and a non-tutorial clip get different picture families; no primitive twice in a row; validator catches a planted slideshow
- **Gate before Phase 17:** 2-3 unseen real clips rendered with Phases 15-16, reviewed by the creator, ratings recorded, friction written to `docs/test-runs/`. Status: rendered and reviewed (`docs/test-runs/2026-12-phase-15-16-gate.md`; the notes became Phase 16.5 and the pacing work); ratings through `reels techniques rate` are still not recorded

### Phase 16.5: Primitive set 2 and caption impact (creative benchmark, built 2026-12-12 on branch `phase-16.5`)
From `docs/creative-benchmark.md` (the creator's mock-up and a before/after reel). Same rules as Phase 16: our own style, tokens from the footage, word-timed, stills checked.
- [x] primitives: four NEW (`counter-stack`, `recap-pills`, `device-screen`, `waveform`; stills checked). The gap map was wrong on five others: the Phase 9 device layer already has `title-header` (series title), `chapter-card` (progress chips), `meter`, `toggles` (icon with ON/OFF badge) and `profile` (follow pill with cursor). The real gap was that the Visual Plan never chose them: now it does (`state_toggles`, `level_meter`, `follow_pill`, `series_title` in `plan/visuals.py`)
- [x] `plan/visuals.py`: a series title for tutorials with a "N things" promise, one widget per result noun, a recap built from the video's own parts, a CTA pill when the call to action is said; all still under the restraint rules (no repeat, max 2 in a row)
- [x] caption impact (gate review, real-nasa; `plan/caption_impact.py`): the planner writes `captions.display: hybrid` and per-word emphasis (colour, size, accent face, boxed highlight) from story emphasis and prosody stress, so captions pick out the key things instead of only following the speech
- [x] tests (`tests/test_phase165.py`) and stills for each; the checks (slideshow risk, focal pile-ups) understand persistent titles (they do not count as a graphic)
- Exit: my-first-reel's plan reproduces the moves in reference A's first 17 s and last 6 s from its own words, without any hand-written entry

### Phase 16.6: Creative auto-discovery (built 2026-12-12 on branch `phase-16.5`; creator note: the pipeline must find what each moment needs, not wait to be told)
- [x] `plan/needs.py`: needs read from the content (long face stretch, topic shift, question, stress peak, number, contrast, steps, UI verbs, state change, definition, CTA), each with evidence; vocabulary lists are supporting evidence only
- [x] `library/capabilities.yaml` + `plan/capabilities.py`: what the pipeline can show and which need each picture serves; a test keeps it in step with the code; the planner never invents a picture type outside it
- [x] `plan/autofill.py`: '?' slots filled from the transcript (timeline labels, notification text, UI rows, definition term and meaning), listed as `auto_filled` for veto; what the words cannot answer stays a question
- [x] discovery in `plan/visuals.py`: a face-only idea with a real need gets a capability that serves it (budgeted and never crowding two graphics in a row); otherwise a gap
- [x] `plan/sources.py` + `analysis/capability_gaps.md`: sources ladder for gaps (library, drawn primitive, web as a request for approval with licence filter, new template proposal); nothing downloads or renders by itself
- [x] manual override: `projects/<slug>/visual_overrides.json` (`use: face|<primitive>`, `data`, `avoid`); `reels visuals --apply` writes `source: auto` entries and never touches hand-written ones
- [ ] not built: Claude authoring a new template from a gap spec and registering it (the spec and the registry are ready); web search and download (approval flow); an imagery fetcher
- Exit: a clip with no named templates gets pictures chosen from its content; a creator note in `visual_overrides.json` wins; gaps are listed with options

### Phase 16.7: Picture sources, tiers and opt-ins (built 2026-12-12 on `phase-16.5`; from the creator's "autonomous asset resolution" review)
Evaluated against what already exists; only the Good parts were taken (see `docs/asset-resolution-review.md`).
- [x] story ideas carry `visual_need` (face_only, structured_graphic, real_world_broll, custom_diagram, layout_shift), a one-line `visual_why` (required for broll and diagram) and an English `broll_query` (stock sites do not search Telugu); the draft guesses, Claude refines; the validator checks it
- [x] tiers in the Visual Plan, shown per idea: 1 drawn primitive or device, 2 library asset, 3 web stock, 4 generated insert, 5 the face or a layout shift; broll first tries the library, then becomes a request
- [x] requests, not downloads: `requests` in `visuals.json` and a section in `visuals.md` (queries, licences, status: needs your approval, or allowed by the brief); an idea with no English query is flagged
- [x] `brief.yaml` `visuals:` block: `allow_web_media`, `allow_generated_inserts` (both false by default: standing approval is the creator's to give), `max_external_per_60s` (default 3, web plus generated together), `must_include` (warns when unused), `avoid`
- [ ] not built: the Pexels/Pixabay fetcher (needs API keys in `.env`, the creator's OK, licence logging, a vertical crop, `look.json` grade, framecheck/readcheck/face safety before placement); `projects/<slug>/generated_inserts/` authoring through `insert-builder` and `reels insert promote`; both only after the creator approves the design
- Exit: a story with a broll idea and no library clip produces a tier-3 request and keeps the face; a library clip beats the request; the external budget caps requests

### Phase 17: Compositor (built 2026-12-12, merged into `main`: slices 1-6, an audit and a hand pass)
Audit report and real-footage evidence: [phase-17-compositor-audit.md](phase-17-compositor-audit.md).
- [x] **Layouts** (slice 1): `layout` per segment (`render/layout.py`, `render/graph.py`): `lower_stage` (rounded speaker window over a blurred, dimmed copy of the footage), `split_50_50`, `blur_chapter`; real-ffmpeg stills per mode in tests; faces are mapped through the window so the face rule holds in every mode; an absent layout renders the same graph (video-2 graph fingerprint unchanged)
- [x] **Stage clips** (slice 1): `mode: stage` insert (opaque library clip cover-cropped into the free stage, rounded corners), written by `reels visuals --apply` for tier-2 assets with a `lower_stage` layout on the one segment the idea fits (held with a reason if it crosses a cut)
- [x] **Transition and zoom pacing** (slice 2, from the real-nasa gate review): `plan/pacing.py`, `reels pacing [--apply]`: energy from speaking pace and stressed words; the zoom glide into a segment is `ramp_ms` (800 ms calm .. 320 ms energetic, was a fixed 333 ms); hold 1.00, punch 1.15-1.22 only at an idea shift or a jump cut, a dwell of 6 s (calm) .. 3.5 s (energetic) between changes, the preset's hold limit wins (Phase 19 audit: a graphic's entry or exit counts as a change of picture, so a still stretch is measured between framing changes and graphics, not framing alone); flash only on a `turn`; schema `ramp_ms` (150-1500) and `pacing: auto|manual`
- [x] **Matte as a layer** (slice 3): `cutout_foreground` (RVM person matte, MediaPipe fallback, windowed, cached, one GPU step at a time, frame-parity checked) over a clean background from the footage's wall colour (`background`: wall | blur | #RRGGBB), scaled with `speaker`, standing on the bottom edge with a stage above; checked with the real RVM matte on a video-2 segment. Known: the matte keeps the table edge
- [x] **Speaker glide** (slice 3): between contiguous segments with different layouts the window glides (smoothstep, full-resolution layer scaled per frame, corner radius eased) for `ramp_ms` (400 ms default); `layout.ease: false`, crops, a matte on the way in, jump cuts and `transition: cut` cut instead
- [x] **Caption zone routing** (slice 4): `plan/caption_routing.py`: where a face core sits in the caption band the captions move to the nearest free strip (below the chin, else above the hair); `captions.routing: false` stops it; a moment with no free strip is reported at render time, never covered
- [x] **Content-aware placement** (slice 4, from the gate): inserts with `place: auto` (every automatic insert) are placed at render time (`plan/placement.py`) off the faces, hands and torso, on the lead-room side, clear of caption strips and other graphics, shrinking to 60% before giving up; the note says when the result still overlaps something
- [x] **9:16 eye-line grid** (slice 4, made data-driven by the audit): `framing.grid: "eyes"`, `framing.eye_line` (default 0.355, range 0.25-0.45), `framing.follow`; the crop window puts the detected eyes on the eye-line and follows them as they move (`plan/tracking.py`: median of 3, dead band, persistence, speed limit), never crops the hair, pivots punch-ins on where the eyes really land (`Crop.eye_y`), yields to a manual `center`, and warns when eye data is missing (`reels eyes`)
- [x] **Planner-chosen layouts and `compose_slots`** (slice 5): `plan/layouts.py`, `reels layouts [--apply]`: a large graphic (>= 35% of the frame, >= 2 s) over a face moves the speaker into a window (`lower_stage`; `cutout_foreground` on a hook or turn when the matte model exists) and the graphic is fitted to the free stage; over continuous speech all spanned segments share the layout, over a jump cut it is held; a creator's layout is never replaced
- [x] **Silhouette opener and before/after canvas** (slice 5): `layout.silhouette_s` (a dark colourless shape on paper, colour returns over 0.5 s, added to the opening hook by the planner); stage inserts take `slot: left|right|top|bottom` for the raw clip small beside the result
- [x] **Voice-over card, opt-in** (slice 5): a `card` with `voiceover: true` needs plan `voiceover: {allow: true}` (the creator's OK), at most 13 s, starts and ends on the speaker (1 s each side), 1 s between such cards
- [x] **J/L-cut offsets, picture side** (slice 5): `video_in_ms` / `video_out_ms` (0-300 ms) on any insert; a stage clip stays inside its shot. The audio side (a sound bridge) waits for the voice-over card in real use (Phase 18 note)
- [x] **Audit fixes** (`phase-17-compositor-audit.md`): window follows the speaker, configurable eye-line, headroom guard, `split_50_50` aimed at the face (`band_y`), captions, fixed graphics, stage clips and automatic graphics placed against one shared obstacle list (faces first), unsolved caption moments warned at render
- [x] **Hands**: `ingest/hands.py`, `reels hands`, `reels setup --hands`: MediaPipe Hand Landmarker from Hugging Face `litert-community/MediaPipe-HandLandmarker-Full` pinned to one revision (Apache-2.0, 7.8 MB, sha256 checked, same bytes as Google's file, no token), CPU, 3 fps over the kept ranges only, cached in `analysis/hands.json`, gesturing vs resting; placement and caption routing keep clear of hands. Rendered and inspected on video-2-e2e
- [x] typed transitions with frame-snapped junctions (2026-12-20: 20 in `library/creative/transitions.yaml`, in-place, no overlap)
- [ ] open: zoom that protects gesturing hands; the matte's table edge; creator ratings of the Phase 15-17 clips (`reels techniques rate`); a watched render of real-nasa and my-first-reel with the grid and hands on; peak memory of the hand pass not measured
- Exit: golden fingerprints of existing projects unchanged when no layout, grid or hands data is present (met: `reels golden check video-2` graph unchanged); 593 tests pass; real-footage stills and a rendered draft inspected

### Phase 18: Sound (built 2026-12-12, merged into `main`)
Everything is decided from the footage and the picture plan (`plan/sound.py`) and every option is optional: with none set the audio graph is byte-for-byte what it was.
- [x] **Beat cues** (`beats` in the preset's `sfx.auto`, or `sfx_auto` per plan): each graphic sounds by its family through `BEAT_GRAMMAR` (a card or stage clip whooshes, a number or counter lands, a notification rings, a strike snaps, a meter or chart ticks, anything else pops). The grammar names roles both kits answer to (`pop`, `tick`, `whoosh.short`, `suck`, `land.light`, `bell`, `snap`), so `crisp` and `wyzowl` both work, and a role the kit lacks means silence, not a wrong sound. No sound during a graphic under 1 s; at most 2 cues in any 1 s; a quiet moment stays quiet; an explicit plan cue is never doubled. Opt-in: `beat_out` (a quiet reverse whoosh when a graphic that stayed 2 s or more leaves) and `emphasis` (a tick on the caption plan's picked words, 6 s apart, never within 0.45 s of a graphic's edge)
- [x] **Take leveling** (`audio.level_takes`): the level of each run of picture-only cuts is the median voiced word level from `analysis/prosody.json`; a run more than 1.5 dB from the reel's median moves toward it by at most 4 dB (0.5 dB steps); contiguous segments share one gain so a picture-only cut never steps. Seen on real-nasa-e2e (two speakers): gains +4, -3, -2, -2 dB; on the one-speaker clips nothing moves
- [x] **Room tone** (`audio.room_tone: auto | dB | false`): brown noise at the footage's own measured floor, clamped to -50..-45 dB, fixed seed, under everything and not ducked, so a seam dip or a tightened pause never reaches digital silence. Never on a source with a music bed, and never without a measured floor. Calibrated: FFmpeg's brown noise measures 16.8 dB under its amplitude, and a test re-checks the rendered level
- [x] **Music dip** (`audio.music_dip_db`): a narrow cut at 2 kHz on the music path only, so speech stays clear on a phone speaker; measured -3.5 dB at 2 kHz and 0.0 dB at 200 Hz
- [x] **`reels sound <slug>`** reports what the render will do (leveling per run, room tone, music dip, every cue with its reason) and prints the voice-only recommendation when the footage has music under the voice; the render uses the same functions
- [x] The plan can override per reel: `audio: {level_takes, room_tone, music_dip_db}`; the `editorial` preset turns on `beats`, `level_takes`, `room_tone: auto` and `music_dip_db: -3.5`; the other presets are unchanged
- [ ] not built: crossfade at jump cuts on a source with a music bed (an `acrossfade` chain shortens the audio against the picture; needs a compensating window per cut, so the 30 ms dips stay); sound bridges for J/L-cuts (the picture-side offsets are Phase 17; a bridge only makes sense once a card covers the speaker's lips, so it waits for the voice-over card in real use); tightening on a music bed (the bed would be cut: the recommendation is to record the voice alone)
- Exit: SFX timing is unchanged (the stem and its alignment are the Phase 6 code; the new cues use it); the new audio filters render in real FFmpeg (38 tests in `tests/test_phase18.py`, including measured levels); the Phase 18 graph ran audio-only through FFmpeg on five real projects; `reels golden check video-2`: sfx changed (the grammar picks `snap` for the strike and `land.light` for the number instead of a pop), graph unchanged. Room tone could not be heard on real footage: every clip in this repo has a music bed (floor -39 to -41 dB), which the rule correctly skips

### Phase 19: Story and motion QA, caches (built and audited 2026-12-12, merged into `main`)
`qa/story.py`: checks that read the reel as a viewer lives through it, from files the plan already made (Story Graph, Visual Plan, plan, the render's own record). Every check is a function of plain dicts, so a test plants the defect and sees it fail. `reels qa` runs them after the frame checks; nothing here edits a plan.
- [x] **Beat coverage**: every idea whose `visual_need` asks for a picture has an insert or a layout change on screen for at least 40% of it (or 1 s). Uncovered = fail, unless the Visual Plan recorded the idea: a deliberate face hold passes with its reason (warns above 6 s), a picture it drew but could not place warns with the open fields, a capability gap warns. **Variety**: three of one picture type in a row, or one type above 60% of four or more graphics, warns
- [x] **Visual changes per 10 s** (sliding window, 5 s steps): none in any window fails; fewer than the preset's floor (`pacing.min_changes_per_10s`, default 2) warns. This also covers the benchmark "no 10 s window without a visual change"
- [x] **Hook promise paid**: an idea with `open_loop_id` (or a hook with `payoff_id`) must name a payoff that exists and comes later, else fail; a curiosity-gap hook naming no payoff warns. **Pacing arc**: words per second of an idea against its `energy_target` (a `fast_hook` or `peak` slower than the reel's median by 15%, a `valley` faster) warns
- [x] **Motion**: the eyes' height between adjacent talking-head cuts (> 60 px warns; layouts excluded), the window never jumps more than 80 px inside one segment's follow path, and **cut rhythm**: framing changes at 80% or more of the cuts (with five or more) fails, 60% warns
- [x] **Skin tone**: the face's hue in a source frame and in the render at the same moment (inner half of the face box, three samples); a shift above 12 degrees warns
- [x] **Caption impact**: captions on with no emphasised word and no keyword highlight fail; more than 35% of the words emphasised warns. **Persistent title**: a promised series title missing from the reel fails, one that covers under 60% of the items warns
- [x] **Mute test** and a colour / eye-line look added to `.claude/agents/frame-qa.md` (the reviewer answers "mute test: yes / no" from the sheet)
- [x] **Draft segment cache** (`render/segment_cache.py`, `reels render <slug> --draft --segment-cache` or preset `render.segment_cache: true`): each cacheable segment's picture (crop, zoom, grade, flash) is rendered once into `renders/.segcache/` with its audio already converted by the graph's own `aformat` (48 kHz stereo, float PCM; schema 2, so cached and normal audio are sample-identical) and read back by the one-pass graph; the key is the segment's exact filter text, the source file's size and mtime, the cut window and the FFmpeg build. Segments touching a layout are never cached; `--final` never uses it; without the flag the graph is the same text as before. `reels clean --cache` empties it
- [x] **Acceptance audit** (`docs/test-runs/phase-19-audit.md`): beat coverage reads the Visual Plan's own decisions (a decided face hold passes with its reason); the tap-row auto-fill takes the noun spoken before a tap with nothing after it (n07 got a picture); the pacing hold limit counts graphic edges (framing changes 11 of 11 -> 6 of 11 cuts on video-2); `render/run._match_neighbours` keeps the eyes at one height across adjacent cuts (worst jump 196 -> 37 px); skin tone skips moments a graphic hides the face; the cached clip stores the audio after the graph's own `aformat` (cached and normal audio sample-identical). Cache measured: warm 28% faster, cold about 9 s slower, one edit rebuilds 2 of 12 segments, 117 MB, video SSIM 0.991
- [ ] not built: references measured per reel for "visual changes per 10 s" (the floor is a preset number for now); a cache for the caption, insert and audio stages (they are cheap next to the picture)
- Exit: `tests/test_phase19.py` (62 tests) plants an uncovered idea, an unpaid hook, a 10 s stretch with no change, captions that pick out nothing, a missing series title, an eye jump and a restless cut rhythm, and each fails; the cache test edits one segment and exactly one is rebuilt (the others are hits), and a real half-second FFmpeg clip keeps the source samples to 1e-4. On the first video-2 draft the new rows read: beat coverage fail (n07, n11), cut rhythm fail (11 of 11 cuts reframe), eye line warn (191 px at 15 s); the audit traced each to a real cause and fixed the pipeline (see the audit bullet); after it the rows pass or warn for a recorded reason. The cache is timed in `docs/test-runs/phase-19-audit.md`

### Phase 20: Notes ledger, rubric, variants, references (planned; none of these commands exists yet)
- [ ] `learnings/notes.jsonl` and `reels note`: every creator note typed and linked to where it went
- [ ] rubric ratings (hook, coherence, emotion, value density, payoff) feeding technique stats
- [ ] `reels variants` (hook formula, hook copy, layout, zoom, accent) from cached ingest; `render/cover.py` gains an eyes-open check
- [ ] deferred until Phases 15-18 yield publishable reels: `reels refs fetch` (terms of service, install permission), sparse vision pass (gesture, held object, screen; cut nudging off mid-gesture or mid-blink)
- Exit: three variants of one reel render from one ingest; every note in a session appears in the ledger with its destination

## Phase 0

- [x] Repository, docs, licence ledgers, `reels` CLI skeleton
- [x] FFmpeg 9.1 full build (libass), `PYTHONUTF8=1`, uv environment with `uv.lock`
- [x] `reels doctor`: ready (1 warning: NVENC needs NVIDIA driver 610+, see below)
- [x] faster-whisper measured on this laptop ([measurements.md](measurements.md))
- [x] Bake-off tooling and protocol ([asr-bakeoff.md](asr-bakeoff.md))
- [ ] **You:** record `bakeoff_te`, `bakeoff_mix`, `bakeoff_en` and the three golden clips ([tests/golden/README.md](../tests/golden/README.md))
- [ ] **You (optional):** update the NVIDIA driver to 610 or newer to turn on GPU encoding
- [x] Preliminary Telugu bake-off on FLEURS: vasista22 CER 9.9%, IndicWhisper 14.7%, stock Whisper 32.6%
- [x] Decision record ([0001](decisions/0001-asr-engine.md)): accepted after the creator's clip, IndicWhisper medium windowed
- [x] Confirmed on the creator's own clip (vasista22 dropped sentences on mixed speech; IndicWhisper chosen)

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

## Phase 2

### Built
- [x] Word timing measured against ground truth and fixed: edges snapped to the audio at pauses
  (after-pause words: 420 ms median error -> 28 ms; Telugu 195 ms -> 30 ms)
- [x] Telugu fine-tune in 10 s chunks (later replaced: IndicWhisper medium in overlapping windows, see Hardening pass)
- [x] Caption modes: `te-script`, `tenglish` (casual Latin spelling), `english`; English captions
  for Telugu speech are refused (no translation)
- [x] Cards pop in as a whole (no word jitter) and break at phrases, never on "the", "on", "to"
- [x] `word_overrides` with `{"text", "was"}` and a warning if a re-ingest moved the word
- [x] `reels qa <slug>`: caption drift check on the finished render
- [x] Golden-image test for Telugu conjuncts (క్ష, స్త్రీ, ర్థ) with the complex shaper

### Exit tests
| Test | Result |
|---|---|
| Telugu conjuncts render correctly, COMPLEX shaper in the log | Pass (golden image, checked by eye) |
| No caption drift | Pass: English -9 ms, real footage +0 ms, Telugu -1 ms offset |
| Captions within 100 ms of their word | English 97-99%; Telugu 91% with outliers both ways (ASR jitter, flagged in the report) |
| `word_overrides` survive re-ingest | Pass: IDs are stable for unchanged takes; the `was` guard warns if they shift |

## Real-footage test (Phase 1 + 2)

NASA ISS Thanksgiving message (public domain, 1280x720, 59.94 fps, 2.5 min, several speakers).
Ingest 39 s, render 4.9 s for a 22 s reel, caption drift +0 ms (99% within 100 ms).

Found and fixed:
1. One median face per take cropped between two people -> per-segment framing on the person talking (jaw movement)
2. Faces found in only 30% of frames in a wide shot -> tiled detection, 96% (100% on a portrait cut)
3. Cards ending on weak words ("UP HERE ON") and orphans ("THANKSGIVING") -> phrase-aware breaks
4. Seven identical upscaling warnings -> one

Still open: Telugu on your own recordings, and a real 4K phone clip of you (sharpness of punch-ins).

## Phase 3

### Built
- [x] `reels qa <slug>`: spec (ffprobe), loudness (ebur128), caption safe zone (measured from the
  rendered caption layer), captions over faces (faces mapped through each crop), caption sync
- [x] `qa/sheet.jpg`: 12 frames with the safe zone outlined, for the `frame-qa` subagent
- [x] `qa_patch.json`: caption nudge, gain, words per card, cut padding, within fixed limits;
  drafts and finals apply it and the approval hash never changes
- [x] `reels qa --fix`: patch, re-render the draft, re-check, at most 2 loops
- [x] `.claude/settings.json`: deny edits to approved.json and reads of .env; PreToolUse hook refuses
  `reels approve`, writes to approved.json and unapproved `render --final`; SessionStart hook restores state
- [x] `frame-qa` subagent (haiku, read-only)

### Exit test (`scripts/qa_selftest.py real-nasa real-portrait`)
| Planted defect | Result |
|---|---|
| Audio at -20 LUFS | Caught (-20.4 LUFS) |
| 25 fps file | Caught |
| Speech 300 ms late against captions | Caught (offset +302 ms) |
| Caption across a face | Caught (25 cards); confirmed by eye on the sheet |
| QA fix keeps approval | Pass: fix loop took -17.3 to -14.0 LUFS, edit_plan.json hash unchanged |
| Claude cannot approve or render final | Pass: hook denies (tested end to end), CLI refuses without a console |

Found while testing: the hook failed open on a byte-order mark in its input; a caption across the eyes
of a large face passed an area rule; the gain fix ignored the patch already in effect. All fixed.

## Hardening pass (after the first real clip)

The creator's own 64.6 s clip (Telugu-English, music bed under the voice) exposed gaps that synthetic
and public footage never did. All ten suggested improvements are in:

| # | Improvement | Result on the clip |
|---|---|---|
| 1 | `reels doctor` checks the Claude guard loads and the hook denies a test approval | Guard verified; CLAUDE.md says where to start Claude Code |
| 2 | `reels captions` + skill step: Claude proposes word_overrides, user confirms | 30 fixes proposed, 10 questions for the creator |
| 3 | Missing-caption detection (VAD gaps + stretched words), at ingest and in QA | Caught the phrase hidden in "వినిపి" (1.44 s at 99.8% confidence) |
| 4 | `te-mixed` captions: English loanwords in English | 43 of 197 words in English, all correct; native-word false matches fixed |
| 5 | Audio diagnostics and language probe at ingest | Music bed reported automatically; blank language is detected |
| 6 | Pacing and hook checks in validation | 13-21 s holds flagged; re-plan has 15 segments of 2-7 s |
| 7 | Caption contrast check; fix loop adds one translucent box per line | 20 of 40 cards low-contrast on the beige shirt; fixed automatically |
| 8 | Telugu decoding: overlapping windows handed over at pauses | 129 -> 197 words, no broken characters; batching tried and rejected (dropped words) |
| 9 | `reels reference init/score` | Ready; needs the creator's corrected transcript |
| 10 | `reels clean` | 50.8 MB of old drafts removed |

Still open: the creator's corrected transcript (#9), confirmation of the proposed caption fixes, and
Telugu decoding speed (about real time, because windows are decoded one at a time).

## After the hardening pass

- `qa_patch.json` is bound to the edit_plan.json it was made for; a patch for any other plan is set aside
  (`qa_patch.stale.json`) and never applied. `reels approve` records the patch in effect; `render --final`
  warns if it changed after approval.
- Tenglish: `speech_language: tenglish` with Tenglish captions (Telugu in Latin letters, English words in
  English spelling). The brief's `caption_mode` is now honoured (it was ignored before).
- An empty word override hides a word from captions.
- FFmpeg commands use relative input paths and stop with a clear message before the Windows command-line
  limit. The filtergraph was already passed by file (`-/filter_complex`, the FFmpeg 7+ replacement for the
  removed `-filter_complex_script`) with `setpts`/`asetpts` after every trim.
- The creator's 41 confirmed caption fixes are applied to my-first-reel.

## Phase 4

### Built
- [x] `reels-edit` skill: notes to minimal plan diffs, validate, draft, QA, frame-qa, hand-over for approval (`references/revision-notes.md`, `qa-checklist.md`)
- [x] `reels-style` skill: presets, caption modes and parameters, honest list of what is not built yet (`references/captions.md`)
- [x] `reels-plan` trimmed to planning: render, QA and revisions moved to `reels-edit`; descriptions are disjoint and point at each other
- [x] `tests/test_skills.py`: hard rules first, size limits, references exist; `tests/skills/trigger_prompts.json`: 35 should/should-not prompts

### Exit test
| Test | Result |
|---|---|
| A re-render after a note takes under 2 minutes | Pass (measured on my-first-reel, plan unchanged): validate 0.6 s + draft 12 s + `qa --no-drift` 10.5 s = about 23 s. Full QA with drift adds 2-3 min |
| Each skill triggers on at least 90% of its prompts | **Proxy only:** a blind subagent routed 52 realistic prompts (14 plan, 14 edit, 14 style, 10 near-miss negatives) from the three descriptions: 52/52. The prompts were written by the same author as the descriptions, so this is optimistic. The real skill-creator `run_loop` needs the `claude` CLI, which is not installed here |
| Skills cope with footage unlike the first clip | Tabletop (nothing executed) on 5 scenarios: Hindi 16:9 two-speaker interview, music-only recording, no-face retakes, post-approval look and SFX requests, Thai audio. All five warned about the right limits and refused to approve. Real runs on such footage have not been done |

Known gap: presets are separate files, so a preset change after approval alters the final render without changing the plan hash. `reels-style` tells the user to re-approve; enforcing it in code (hash the preset into approved.json) is a Phase 5 candidate.

### Any-footage review
- `reels-plan/references/footage-situations.md`: language, aspect ratio, resolution, face or none, retakes, music bed, several speakers, length, and what the tool cannot do.
- Known product gaps the skills now state instead of hiding: **Hindi/Devanagari and other scripts have no caption font**; unknown languages silently fall back to English transcription unless the brief sets `asr.language`; `face overlap` QA passes with 0 samples when no face is found; no speech means no plan.

## Phase 5

### Step 1: presets (done)
- [x] `presets/high-energy.yaml` and `presets/calm-story.yaml` (drafts), table in `presets/README.md`
- [x] Renderer reads `captions.size_scale` (1.0 keeps Clean Punch exactly as before)
- [x] `reels approve` records the preset file's hash; `render --final` refuses if the look changed after approval (closes the Phase 4 gap)
- [x] `reels-style` skill updated: three presets; switching preset changes the look, not the cut rhythm

Exit check "the same clip renders in all 3 presets" (copy of my-first-reel in `projects/preset-test`, the user's project untouched):

| Preset | Caption file | QA | frame-qa |
|---|---|---|---|
| clean-punch | 86/82 px, `#FFD400`, pop, upper | PASS (backing box added, length warning) | ship |
| high-energy | 93/89 px, `#B6FF00`, pop, 1-2 words, upper | PASS (same) | ship |
| calm-story | 71/67 px, `#FFE3A3`, no pop, as spoken | PASS (same) | ship |

Found: the clip's plan was cut for Clean Punch, so High-Energy reports 5 holds over its 5 s limit. A preset switch needs a
re-plan; the skill says so. All three needed the backing box (beige shirt). Not done: watching the drafts by eye.

### Step 2: inserts composited on word IDs (done)
- [x] `edit_plan.json` `inserts`: transparent video files placed from one word to another (`src/reels/plan/inserts.py`)
- [x] Validation: words kept in the reel, file inside `inserts/`, alpha channel, not invisible, fits the frame, safe-zone warning
- [x] Render: one extra input per insert, `overlay` with its own clock, under the captions
- [x] Test on preset-test with a ProRes 4444 "FOLLOW FOR MORE" pill: red pixels in the insert box at 59.8 s and 60.5 s, none at 58.6 s or 61.2 s (insert window 58.80-60.66 s); QA PASS
- Found: FFmpeg's `drawbox` leaves alpha untouched, so the first test pill was invisible; validation now warns on a nearly transparent insert

### Step 3: HyperFrames inserts, never on a face (done)
- [x] Node 22.23.5 (winget, same 22 line); `hyperframes` 0.10.2 (bumped to 0.10.34 in Phase 14.5) pinned in `hyperframes/package.json` (Apache-2.0, no `sharp`); headless Chrome 158 (284 MB, user cache)
- [x] `reels insert <slug> <id> [--text] [--compact]`: CSS-only template `follow-cta`, renders offline in about 25 s, checks alpha
- [x] **Inserts never sit on a face or hair, on any video**: the render refuses and prints a free spot (x, y, smaller scale); QA re-checks `insert on face`; the protected zone is the face box plus 0.8 face heights above (hair), 0.2 face widths each side and 60 px of air; placement uses the painted pixels
- [x] `insert-builder` subagent (one insert per spawn)

### Step 4: slow push-in (done)
- [x] segment `push` (1.0-1.15) or preset `punch_in.push_in`; eased zoompan on a 2x canvas; calm-story 1.08

### Step 5: Reference Intelligence v1 (done)
- [x] `reels refs analyze`: cuts, shot lengths, first-3-second cuts, LUFS, BPM with confidence, palette, caption band (FFmpeg + numpy, no new dependency)
- [x] `reels refs sheet` (hook frames + cut triplets), `ref-analyst` subagent, `library/TEMPLATE.md`
- [x] `reels refs aggregate` (shared = 3+ references), `reels refs promote <id> --name` (draft preset, never overwrites)

### End-of-phase demo and review
Demo: `projects/preset-test/phase5-demo.mp4` (copy of my-first-reel; calm-story, push-in, FOLLOW chip on the closing ask).
QA PASS: -14.0 LUFS, sync offset -3 ms (full check on the first demo render; audio unchanged after), 193 cards inside the safe zone, no caption or insert on a face.
Reference demo: your original upload as `refs/creator-tips` -> 0 cuts (one take), -23 LUFS, no clear beat; card `library/refs/creator-tips.md` (later dropped: the unedited take is not a style reference).

Refined after review:
| Found | Fix |
|---|---|
| The ref card was skipped for honest "can't tell" fields | allowed without evidence at confidence <= 0.2; never used in patterns |
| Caption band reported on a reel with no captions (confidence 0.4) | below 0.5 reported as none found |
| 5% linear push-in invisible on a phone | 8%, eased |
| Cream highlight nearly white | amber `#FFB547` |
| Telugu matras too small in calm-story | size 0.82 -> 0.9 |
| FOLLOW chip tiny beside a tight close-up | compact chip: scale 0.35 -> 0.45 in the same gap |

Rejected review notes: moving captions or the chip below the safe zone (app UI covers it); a much larger chip (no room off the face on this framing; the honest answer is to frame wider when an insert is planned).

### 3-reel exit test (done, 2026-11-30)
References: three edits from the creative reference site (`refs/santosh-after` 33.4 s, `santosh-chips` 7 s, `santosh-claude` 3 s; local, gitignored, studied only).

| Step | Result |
|---|---|
| analyze | after: 12 hard cuts, median shot 2.5 s, -14.2 LUFS; chips: 3 cuts in 7 s, no audio track; claude: 0 cuts in 3 s |
| sheet | 3 sheets (hook row + cut triplets where cuts exist) |
| ref-analyst | 3 cards, every judged field with confidence and frame evidence; sound "can't tell" where there is none |
| aggregate | shared: card pop animation (3 of 3); seen once: as-spoken captions, 1-2 words, lower third, paper cards, one purple accent |
| promote | `presets/santosh-inspired.yaml` (draft): rhythm 1.9-3.2 s, hold 6.3 s, from measured cuts; captions from the editorial base |

Found and fixed: `promote` built on Clean Punch, so the draft inherited the dated yellow upper-case look; it now builds on `editorial`. The creator's unedited take was dropped as a reference (not a reel they like; it skewed the numbers).
Still yours: approve or reject `santosh-inspired` after watching a draft with it.

## Phase 7 guardrails

Guardrails (set by the creator, 2026-12-01), enforced in code from the first commit:
1. **VRAM handoff**: unload Whisper / CTranslate2 (and free CUDA) before `onnxruntime-gpu` loads RVM; assert free VRAM before loading; never both at once on the 6 GB RTX 3050.
2. **GPL-3.0 isolation**: RVM weights only via `reels setup --cutout` into gitignored `models/`; never committed; the repo stays MIT. MediaPipe Selfie Segmenter (Apache-2.0) is the fallback.
3. **Pre-roll + frame parity**: feed ~1 s of pre-roll into RVM for each 2-6 s window so its temporal state settles, trim it off, and assert the matte's frame count equals the a-roll window's exactly before compositing behind-head text.

### Follow-ups (tracked, not blockers)
- **Insert templates** toward the reference's multi-beat edits, in `hyperframes/templates/`: hook title card (paper + Instrument Serif moment), numbered section chip (`01 · MONO AUDIO`), UI breadcrumb / spec chip (`30fps`)
- **`suppress_during_inserts`** caption option: hide captions while a full-width card is on screen
- Reference Intelligence exit test with 3 real creator reels (waiting for the reels)

### Later
- Devanagari caption font (Hindi), found in the Phase 4 review
- Caption and Telugu weight mismatch (Montserrat ExtraBold next to Noto Sans Telugu Bold), seen in review

## Phase 6

### Built
- [x] Earshot 1.0.0 (MIT, uv tool, CPU, outputs free for any use); kit `crisp` in `sfx/` (recipe + lock in Git, 64 takes regenerated in ~80 s)
- [x] SFX cues on word IDs (`sfx`: at a word, a cut or an insert) plus preset `sfx.auto` (pop on graphics, whoosh on cards, nothing on plain cuts, nothing on the first frame); whooshes peak and pops start on their moment; one pre-mixed stem
- [x] Music licence gate (`music/LICENSES.csv`: commercial use + platform, else validation fails); bed 18 dB under the voice, ducked; Shorts >60 s warning
- [x] Full-frame `card` inserts; `suppress_during_inserts`; templates `hook-card`, `section-card` (numbered, from the reference's "light board when numbers are spoken"), `section-chip` (overlay), `follow-cta` restyled
- [x] Soft halo instead of the hard caption box for shadow-style looks
- Not built: speed ramps and transitions (deferred: restraint, and no demo need yet); spec chip / UI breadcrumb templates

### Exit tests
| Test | Result |
|---|---|
| A track with no licence record blocks export | Pass (unit tests: no row, not commercial, wrong platform all fail validation) |
| Every SFX cue within 1 frame of its word or cut | Pass: re-measured in the mixed stem, worst 5 ms (one frame = 33 ms); unit test and demo |

### Demo and review
`projects/preset-test/phase6-demo.mp4`: first full reel in the `editorial` look: hook card, three numbered section cards, FOLLOW pill, whoosh on every card, pop on the chip.
QA PASS: -14.0 LUFS, caption sync +0 ms (full check), 177 cards in the safe zone, nothing on a face, SFX worst 5 ms.

Found and fixed: QA counted full-frame cards as "on the face" (cards hide the speaker); overlay section chips had no room beside a tight close-up (became section cards, as in the reference); hook type and sparkles too small; section card was a small caps pill in empty space; hard caption box fought the paper look (now a blurred halo); FOLLOW chip colourless (now purple); pop masked by the voice (+5 dB; peak now level with the voice, needs your ears).
Second pass: sparkles collided with letters (space now reserved), section cards drifted vertically (anchored from the top), halo too faint and highlight dim (halo 69% opaque, accent `#B9A6FF`). Checked on frames after the fix.

## Phase 7

### Built
- [x] `reels setup --cutout`: RVM MobileNetV3 fp16 (7.5 MB, GPL-3.0) and MediaPipe multiclass selfie segmenter (16 MB, Apache-2.0) into gitignored `models/` with sizes checked and a hash record
- [x] Isolated GPU worker (`uv run --isolated` with onnxruntime-gpu 1.23.2 + CUDA/cuDNN wheels): never shares a process or environment with faster-whisper; refuses to start without 1.5 GB free VRAM and names whoever holds it
- [x] Window clip framed exactly like the render (crop, scale, the same eased push-in), up to 1 s of pre-roll, trimmed off; exact frame-count parity checked on the clip and on the matte; mattes cached by content hash in `cutout/`
- [x] MediaPipe fallback when RVM is missing or fails (said in the log and the render report)
- [x] Plan `mode: behind` inserts (1-6 s, inside one shot, frame-aligned); graph: picture -> text -> speaker (picture masked by the matte), before overlays and captions; template `behind-word`
- [x] QA `behind text` (pass >= 70% of the text visible); validation warns on shots tighter than 1.05x; `reels cutout <slug> <id> [--engine]`

### Exit tests
| Test | Result |
|---|---|
| A 4 s window finishes in under 60 s with no OOM after Whisper is unloaded | Pass: 4.1 s window (122 frames + 30 pre-roll) in 6.0 s at 25.4 fps on CUDA; Whisper cannot be loaded in that process by design. nvidia-smi reported only ~170 MiB in use (Windows WDDM accounting may under-report) |
| Behind-head text keeps at least ~70% visible | Pass on a 1.0x shot: RVM 84%, MediaPipe 84% (after the levels fix). Fails on a 1.12x close-up (67%): the validator now warns |
| You pick RVM or MediaPipe on side-by-side frames | Matte comparison image provided: RVM is clean with hair strands, 3x faster; MediaPipe softer edges. Waiting for your pick (RVM recommended, MediaPipe stays the fallback) |
| Frame parity | 118 == 118 and 122 == 122 on real footage; synthetic composite keeps all 90 frames |

### Found and fixed while building (all caught by measurement or tests)
- CUDA silently fell back to the CPU: cuDNN 9 loads `cudnn_engines_*` DLLs through PATH; the worker now adds the NVIDIA wheel folders and preloads
- 3.4 fps: CPU conversion was the bottleneck; matting at 720x1280 (matte upscaled), fetching only the matte, and a reader thread -> 25 fps
- Visibility read 0%: `scale` before `alphaextract` broke 12-bit ProRes alpha
- MediaPipe matte never reached 0/1 (8% / 95%): text would ghost across the face; levels remap
- Two-line behind text always lands behind the face in a close-up: one auto-fitted line
- A "shrink until visible" fitter was tried and removed: shrinking pulls the outer letters over the head (worse, proven in a test)

Not done: no reel rendered with behind text (no video this phase, as asked); the composite is proven on synthetic layers.

## Phase 8

### Built
- [x] Plan history: every validate and render snapshots `edit_plan.json` when it changed (`projects/<slug>/history/`)
- [x] `reels learn <slug>`: diffs the versions (segments cut or trimmed, zoom, padding, look, inserts, sound), reads QA patches, merges confirmed caption fixes into `learnings/glossary.yaml`, prints candidate lessons; `learnings/corrections/<slug>.json`
- [x] `/reels-learn` skill (manual only, zero context cost until typed): turns corrections + the creator's notes into at most 5 confirmed one-line rules in `learnings/LESSONS.md`
- [x] Lessons used: `reels-plan` reads LESSONS.md first; `reels captions` marks KNOWN words and proposes the learned fix; learned English terms feed loanwords and key-word emphasis (never ASR hotwords: measured to insert words); the SessionStart hook reminds of the lesson count
- [x] Hardening: `tools.lock.yaml` + `reels lock` (FFmpeg, Node, HyperFrames, Earshot commit, GPU worker, uv.lock versions, sha256 of models, fonts and SFX recipe) and a doctor `tool lock` check; doctor `skills` check; `reels golden snapshot|check` (cuts, captions, graph, inserts, sound fingerprints); `docs/security.md`
- [x] Security finding fixed: HyperFrames sends telemetry to PostHog by default; every call now sets its opt-outs
- [x] Follow-ups from earlier phases: plan-time pacing counts inserts as changes; `spec-chip` and `breadcrumb` templates; `reels cover` (grid cover image)

### Exit tests
| Test | Result |
|---|---|
| Lessons from 3 reels show up in the next plan | Pass (unit test): fixes from 3 reels reach reel 4 as KNOWN suggestions (count 3) and as its key word; the creator's real 40 confirmed fixes are learned (39 entries) |
| Golden clips re-render identically after a prompt change | Pass: fingerprints for preset-test and my-first-reel report "identical"; any change names the part (captions, graph, cuts...) |
| /skill-doctor, SHA pins, security read | Doctor `skills` OK (4 skills), `tool lock` OK, review in `docs/security.md` |

Found while building: the cover first picked a frame with an open mouth (faces are sampled 3x a second; the mouth now has to stay closed across neighbouring samples) and set text over the hair (now placed from the face box, above the head or below the chin, with a fade behind the words).
Not done: your own golden clips (clean, retake-heavy, noisy) are still not recorded, so the golden set uses the test copy and your first reel.

## Phase 14: visual storytelling engine (2026-12-10, from the creator's review of the Video_2 final)

Why: the final was technically clean but read as assembled, not edited: two graphics in 50 s, every word captioned
on the chest, micro-zooms on every cut, cards hard-cutting over speech, and the reference's orange UI surface
copied. Decisions: `docs/plan.md` Revision 6.

### Built
- [x] `reels beats <slug>`: Visual Beat Script (`plan/beats.py`), 4-6 s windows, cue families in English and
      Telugu script (with English letter names for spoken codes), hook/CTA on the face, 6-10 beats per 45-60 s,
      2 graphics in a row then a ~1.5 s face check-in (3 at most, else a bridge), adjacent UI steps merged,
      per-beat zoom, transition and surface
- [x] Beat primitives (`render/beats_html.py`): `flow-diagram`, `search-pill`, `comparison-strike`, `stat-split`
      templates; `step_checklist` → `checklist`, `ui_mockup` → `ui-steps`
- [x] Surfaces: `glass_dark` (default), `clean_light`, `minimal_card`; the UI demo blurs the speaker's own clip behind
      it (blur-through bridge); `ribbed` opt-in; `look.wall_luma` picks clean_light for light rooms
- [x] `captions.display`: `hybrid` (default in editorial), `key_phrases`, `full`
- [x] `caption_band` in platforms (y 1340-1470); QA, look and punch-room read it; inserts stay above it
- [x] Caption overlap fix (a card leaves before the next card's lead-in)
- [x] Natural zoom: `zoom_warnings` in validate, `JUMP_ZOOM` 1.18, editorial `punch_in` 1.0 / 1.2 / push 1.12
- [x] `reels asr-fix <slug> [--apply]`: near-miss English loanwords, auto (marked) vs ask; native words protected
- [x] Blueprint splits recipe layout from reference paint ("do not copy")
- [x] 8 new icons (tag, copy, download, store, arrow, phone, percent, x)
- [x] Round 2 (creator's motion notes, 2026-12-10): ASR rows carry reel and source timestamps and the words around
      them; the speaker stays visible in a shaped window during a full UI card; face check-ins after 2 graphics;
      frame-clean caption handoffs (`handoff`: off one frame before entry, fade back on exit); denser glass
      (cards .86, scrim .66-.80, blur 36 px) with worst-case contrast tests; four motion checks added to
      `qa/visual_checklist.md` for the first rendered draft

### Verified
- 314 tests (28 in `tests/test_storytelling.py`); still pages of every primitive in three surfaces and the UI
  demo in glass/light/ribbed over a real Video_2 frame; caption band and overlap fix on two real-frame stills;
  `reels beats video-2` (6 beats: flow, UI demo x2, code pill, stat split, UI demo; face on hook, return and CTA);
  `reels asr-fix video-2` (11 sure fixes, all correct; 14 questions; no native word touched).

### Not done
- Not yet proven in a rendered reel (needs the creator's go-ahead: re-plan Video_2 with beats, new approval).
- Beats are proposals; Claude fills labels and writes inserts. `key_phrases` shows one key word per card.
- Soft whoosh/pop SFX on beat entries is chosen in the plan, not automatic.

## Phase 13b: whole-pipeline test on a second real clip (Video_2, 2026-12-05)

The creator asked for the entire pipeline to run on `projects/my-first-reel/raw/Video_2.mp4` (51.7 s, same speaker,
teal shirt, a credit-card-to-bank-transfer tutorial in Telugu-English with a music bed), as its own project
`video-2`. Every stage ran: ingest, look, profile, recipe, devices, moments, blueprint, plan, techniques check,
inserts (UI demo card, ₹50 count-up), draft render, QA with fixes, frame-qa review and rating.

### Found and fixed (all generalisation gaps the first clip could not show)
| Stage | Problem on Video_2 | Fix |
|---|---|---|
| Captions / loanwords | "స్టోర్" (Play Store) read as "story"; card, bank, app, transfer, credit, emergency, wallets missed | consonant ending never maps to a vowel ending; Telugu's added "u" after a cluster (కార్డు, బ్యాంకు) is an English consonant ending; soft g = j; word-initial యా = "a"; plural లు; money/app vocabulary. Native guards kept (మీకు, అది, తెలుసు, యాభై) |
| Devices / profile | an app tutorial was called a "story" with no steps (cues came from one Settings video) | generic app-action cues (download, select, enter, pay, store, app, details, code...) |
| Devices | count-up suggested for "3 settings", "three times", "two seconds"; "seconds" and "first two seconds" became chapter cards; word-stagger shared number cues with chapters | `spoken_metric` (10 or more, or a percentage) gates the count-up; ordinals must stand alone and not precede a unit; word-stagger cues without numbers |
| Devices | the script guard read the brief's caption mode, not the plan's | the plan's mode wins (same rule as render and profile) |
| Validation | a UI demo card (3-9 s by design) warned at 2.5 s | docked-caption cards may run 9 s |
| Techniques check | core slow push "never used" under editorial (no preset push) | `or_plan`: a segment `push` counts |
| Techniques | a demo card's lead-in whoosh was not earned by tutorials | whoosh signals include `tutorial_steps` |
| Relations | predicted "-1.00" between invisible craft (a length rule) and a camera push; techniques an editor used in one reel had no relation | no predictions for invisible craft, emotion only between registered techniques; "same reel" observed relations |
| QA (FAIL) | reveal captions at 1.45x grew into the chin of a speaker sitting low | punch size limited to the room under the chin in that moment (`run.punch_room`) |
| Frame review | every demo row showed a gear icon; the cursor covered the row label | money/app icons (card, bank, wallet, rupee, school, home, bill, gift); taps land before the chevron |
| Kinetic text | an empty kinetic insert rendered "FOLLOW" | text is only passed when given |
| Cover (Phase 8) | the "mouth closed" frame showed teeth (this speaker talks with lips apart, jaw nearly shut); the accent word was the old fixed purple | the best-framed candidates are checked in the frame itself (teeth or open cavity in the mouth area); the cover takes the measured theme |

| Learning | `reels learn` counted Claude's provisional planning scaffold as 6 techniques "added by the creator" | snapshots record every draft render; corrections start at the first rendered plan; polluted stats restored |

### Result
Approved by the creator (2026-12-10) and rendered final: `projects/video-2/renders/final/video-2.mp4` (49.6 s).
Final QA PASS (loudness -14.0 LUFS, 74 caption cards in the safe zone, no caption or insert on a face in 150 samples,
4 sounds within a frame, longest hold 5.6 s, caption sync +2 ms); frame-qa verdict "ship"; cover made; golden
fingerprint `tests/golden/fingerprints/video-2.json`; `reels learn`: 0 corrections. Full record, open issues and
bottlenecks: `docs/test-runs/2026-12-video-2.md`.
Not done: caption fixes for 14 misheard words are proposed in `projects/video-2/plan.md`, not applied (only the
creator confirms caption fixes); the creator's own verdict on the final is not yet recorded.

## Phase 13: Kinetic text animations and script safety (2026-12-04)

### Built
- [x] One parameterised HyperFrames template (`hyperframes/templates/kinetic-text/`) + offline `kinetic-text` builder
      (`src/reels/render/devices_html.py`) supporting 8 core effects: `fade-up`, `blur-in`, `tracking-expand`,
      `split-reveal`, `marker-highlight`, `word-stagger`, `number-count-up`, `typewriter` (`insert.py` passes `text`/`emph`)
- [x] `library/devices.yaml`: 8 kinetic device triggers (`kinetic_*`, 20 devices total) with word-window placement
- [x] `library/techniques/text_animations.yaml`: all 20 kinetic animations registered under `category: typography` and shared
      `slot: text.animation` (8 `built` with `apply.insert_effect`, 12 `candidate` excluded by default unless `--include-candidates`)
- [x] Script safety (`latin_only`): `profile.compute()` emits `latin_only` only on `english`/`tenglish` caption modes;
      `devices.suggest()`, `techniques.relevant()`, and `kinetic_text()` block character-splitting/tracking animations on Telugu script
- [x] Effect-level matching: `insert_effect` key in `apply` (`techniques.py`, `blueprint.py`), regenerated `library/techniques/INDEX.md` (96 techniques) and `library/relations.json` (392 relations at the time; 593 now, see HANDOFF §3)

### Verified
- Non-network unit suite (`unittest` across 29 modules excluding `test_cutout.py`: 257 tests OK, including `tests/test_kinetic_text.py` and `tests/test_devices.py`)
- `reels techniques validate` (96 techniques, 0 error(s), 0 warning(s)), `reels relations validate` (392 relations then, 0 error(s)), `reels techniques search kinetic` (returns all 20 ranked)
- HyperFrames `1.6s` PNG still previews inspected across all 8 built effects (fixed `.kt-split-reveal .block` padding/margin so shadows and trailing glyphs never clip); no video rendered (core development rules)

### Not done
- 12 candidate animations stay `status: candidate` until their CSS/SVG/JS effects are built
- Reference-backed `library/recipes/` atoms for `text-anim-*` await analyzing reference reels that link those technique IDs

## Phase 12: Creative Intelligence Schema v2: recipe atoms, relation graph, blueprints (2026-12-02)

### Built
- [x] Schema doc (`docs/creative-intelligence-schema.md`) and JSON Schemas (`library/schema/`): Reference, Recipe,
      Technique, Relation, Evaluation, Decision
- [x] Recipe atoms (`reels refs atomize`, also in `refs extract`): 40 from 4 references, each with id,
      `source_reference_id`, technique, parameters (measured, judged, carded), timestamps, frames, characteristics
      (with emotional direction), applies_when, with, reason, provenance, status and metrics; `library/references.json`
      indexes the untouched references; `reels recipes list|search|show|validate`
- [x] Relation graph (`reels relations build|show|between|validate`): 202 typed edges (complements, conflicts,
      requires, alternative, co_occurs), one per basis (validated, observed, curated) plus on-demand predictions
      scored on six dimensions; selection uses it (validated clashes block)
- [x] `reels techniques blueprint <slug>`: best recipe per chosen technique for this video, alternatives from other
      references, word windows from devices and moments, relations with their basis, verify lines
- [x] Ratings mark the blueprint's recipes adapted / validated

### Verified
- Unit tests (atomize keeps the reference untouched and links back, parameters from measured/judged/card, best
  recipe depends on the video, validation, use tracking, relation types and bases, labelled predictions, blueprint
  windows); the library's recipes and graph validate; blueprint on my-first-reel places header, chapter cards,
  demo and props on real word windows

### Not done
- Recipes exist only for the 4 analysed references; the cinematic techniques have none until Reference Reel #001
  is analysed
- No video rendered (core development rules)

## Phase 11: Creative Compatibility Engine and evaluated learning (2026-12-02)

### Built
- [x] Technique `character` (energy, attention, register) on all 76 techniques; validation enforces it
- [x] Profile: `visual_led`, `no_face`, `calm_footage`, `dynamic_footage` (picture motion measured) and a derived
      direction (target energy, registers)
- [x] Compatibility engine in `reels techniques select`: energy filter, register fit, combination memory,
      primary-attention cap, motion consistency, tiers (core > demanded > generic), decision log
- [x] Candidates excluded unless `--include-candidates`; a technique requiring only candidates fails validation
- [x] Learning capped (+-25% of base, shrunk for few outcomes); "kept" is not success; `reels techniques rate`
      (human or review, per technique and per combination) and `reels techniques promote` (advice only)
- [x] References store decisions: card links carry at, frames, reason, with, applies_when; `combinations.json`
      (95 relations from 4 references)
- [x] Cinematic techniques from the creator's Reference Reel #001 description (7, one built)

### Verified
- Unit tests (254 total): candidates, energy filter, motion consistency, primary cap, demanded beats generic, rated
  clash blocks, learning cap and shrinkage, ratings and promotion, relations, generalisation on unseen profiles
- Real projects: NASA story → snap reveal, no listicle devices; calm Telugu story → lean-in, snaps rejected as too
  loud; 6 s portrait → one primary only; the creator's reel → its hand-edit recipe

### Not done
- Cinematic techniques are user-described (confidence 0.4) until the reel itself is analysed
- No video rendered (core development rules)

## Phase 10: Reference Intelligence v2, the technique library (2026-12-02)

### Built
- [x] `library/techniques/` (69 techniques, 11 categories: hook, structure, pacing, caption, typography, transition,
      motion, colour, sound, graphics, composition; 25 proven, 37 built, 7 candidate) seeded from every idea since
      Phase 1, each with evidence; `INDEX.md` generated; validation enforces accuracy (signals, templates, moments,
      preset keys, evidence, links)
- [x] `reels profile <slug>`: 35 measured signals (content, length, speech, footage, language, intent)
- [x] `reels techniques select|check|search|list|show|validate|index`; recipe in analysis/techniques.md; plan check
      and qa/visual_checklist.md (frame-qa judges it)
- [x] `reels refs extract`: measured rules, card keywords and explicit card links -> evidence.json; unknown ideas
      -> inbox.md; ref-analyst links technique ids; card template gains `techniques:`
- [x] Reference measurement sees soft transitions: `visual.changes` and `visual.cutaway_share` (the creator's edit:
      1 hard cut but 15 visual changes and 50% cutaways; the raw take: 4 and 0%)
- [x] The creator's edit is a reference (`refs/creator-edit`, card linked to 25 techniques)
- [x] Outcomes: `reels learn` records techniques kept/removed/added; ranking uses them

### Verified
- Unit tests (validation catches bad entries, one vote per source, relevance, slots/conflicts/requires/budget,
  recipes differ for a list reel and a story, plan detection, check verdicts, outcomes, extraction)
- On preset-test the recipe rebuilds the creator's hand edit (number header + bookend, chapter cards with blur and
  flash, breadcrumb, recap, UI demo with docked captions, meters, toggles, tap actions, vignette, warm accent)

### Not done
- Retrieval is keyword and signal based (no embeddings: no new dependency); fine for hundreds of techniques.
- Profile signals that need vision (hand gestures, props on the desk, energy) are not measured yet.
- No video rendered (core development rules).

## Phase 9: adaptive theme and editorial devices (2026-12-02, from the creator's own edit)

Principles drawn from `projects/my-first-reel/raw/My_Editing_ideas_on_original_video.mp4` (docs/creative-direction.md),
built as adaptive rules, not copies. No video rendered while building (CLAUDE.md core development rules).

### Built
- [x] Theme from the footage (`reels look`): accent chosen from hues around the whole wheel (contrast on the caption
      band and halo, distance from the subject's own colours, harmony with the backdrop's temperature or hue, rich not
      neon); one hue carried into deep, two-stop surface, on-deep ink and panel white; vignette only on flat light;
      brand colours are a brief preference (`brand_colors`). On the creator's footage it picks orange (#FF9F40), the
      colour family the creator chose by hand.
- [x] Every template takes the theme (older purple tokens map onto it).
- [x] Device library (`library/devices.yaml`) and `reels devices <slug>`: title header, word swap, chapter card,
      breadcrumb, volume/battery meter, toggles, tap actions, follow profile, UI demo, recap checklist, handle mark;
      cues in English, Telugu script and Tenglish; clusters never cross a chapter. On the creator's reel it suggests
      the same devices the creator placed by hand (3 chapter cards, volume, settings demo, battery, Wi-Fi/Bluetooth,
      like/save, ambient-light demo, share, "3 settings" header).
- [x] Data-driven device templates (prop-meter, prop-toggles, prop-tap, checklist, follow-profile, word-swap,
      title-header, chapter-card, ui-steps, handle-mark) with hand-drawn icons; moves timed by word IDs in `data`;
      plan inserts carry `template` / `data` / `text` for `reels insert`.
- [x] Captions: `emphasis_style: auto` (italic serif key word for Latin script, colour for Telugu); `captions: dock`
      on cards moves captions to the card's heading; warning moments become an alert-red label.
- [x] `transition: flash`: a 3-frame fade through the theme's deep colour into a new chapter (timing unchanged).

### Verified
- Unit tests (all templates fill, timing lands on words, resolver clamps, caption treatments, docking, flash,
  suggestions); templates checked as still pages in the browser at chosen moments (no render).

### Not done
- A condensed display face for headers (Montserrat ExtraBold stands in; an OFL condensed face needs a download).
- Whip/slide transitions (need overlapping shots; flash keeps timing exact), lock-screen and phone-frame demos.
- No test video: render one only when the creator asks.

## Captions, fonts, transitions and the creative library (2026-12-20)

Asked by the creator: three caption formats (one per video, Tenglish by default), font variety, the transitions
integrated and used, more engaging spoken text, and a library that grows instead of a fixed set.

### Built
- Caption formats: `render/caption_formats.py`, `render/translit.py` (Tenglish writer), `plan/schema.caption_mode`
  (Tenglish default), per-format word overrides (`overrides_for`), one `.srt` per render, `reels captions --formats`.
- Type system: `fonts/catalog.yaml` (16 faces), `render/fonts.py` (roles per voice, Telugu optical scale).
- Caption motions: `library/creative/caption_motions.yaml` (9 since the enhancement stage added glide and snap), drawn by `render/captions_ass.py`, chosen by
  `reels style`.
- Transitions: `library/creative/transitions.yaml` (20), `render/transitions.py` (hand-built effects plus a
  primitive recipe language), `plan/transitions.py` (meaning, budget, variety, engine veto), sounds per transition.
- `reels creative list|check [--ffmpeg]|add-font` (`src/reels/creative.py`).

### Verified
- 1047 unit tests on the branch (1080 merged with the film-clip work); `reels creative check --ffmpeg` builds all 20
  transitions; still sheets of every transition and every caption motion and format.
- Nani draft (2026-12-20, Tenglish, story type system, build motion, focus pull and light burn): QA PASS with the
  footage's two pacing warnings.

### Not done
- The creator's rating of the new transitions and motions (`reels techniques rate`).
- A two-tutorials re-render: its approved final used Mix under the old default.


## Film clips and edited footage (2026-12-20, merged 2026-12-21)

The first film clip (a square 720 px scene with its soundtrack under the voice) and an edited story video.

### Built
- `ingest/shots.py` → `analysis/shots.json`: the cuts already in the footage, read by pacing, validation, the story
  draft, caption routing, Speech Design and QA; `plan build` measures them when missing.
- Layout `framed`: the whole source as a card over a gradient of its own colours. `reels layouts` proposes it when a
  9:16 fill would enlarge the source past 2x, or for finished footage. Wide sources run edge to edge, square ones fill
  the height between the safe zone and the captions, less 170 px kept for type when Speech Design is on.
- Segment `hold` (keep the scene before the first or after the last word) and `captions: false` (heard, not read).
- Signals `dialogue`, `edited_source`, `finished_footage`; the scripted-dialogue format; finished footage keeps its own
  light and camera unless the preset or brief asks otherwise.
- The speech language is the brief's, else what ingest detected, else the transcript's (`project.speech_language`);
  the probe listens to the spoken stretches only and warns when it is unsure. Since 2026-12-26 it also votes per speech
  region, checks the transcript for repeated lines, and asks for confirmation (`reels ingest --language --caption-mode`).
  English stretches inside Telugu-English are expected and do not ask; a language reels cannot transcribe is refused
  (`src/reels/languages.py`); confirming the detected language does not transcribe again.

### Not done
- A framed card ignores segment zoom; automatic graphics on it have only the ground around the card.

## Speech design, typography and the wiring audit (2026-12-20 to 2026-12-21)

Pages: [speech-design-2026-12-20.md](speech-design-2026-12-20.md), [typography-2026-12-21.md](typography-2026-12-21.md),
[wiring-audit-2026-12-21.md](wiring-audit-2026-12-21.md); the study and plan behind them:
[speech-as-a-creative-asset-2026-12-20.md](speech-as-a-creative-asset-2026-12-20.md).

### Built
- Phrase Map, lockups placed in the free space, words behind and around the head, kinetic heroes, sound on the hero,
  the sequence pass, picture moves on the peak (`plan/phrases.py`, `plan/speech_design.py`, `plan/speech_cuts.py`).
- Speech design is the caption system: every confident phrase is set, large or as a quiet line; plain captions carry
  unsure words, corrected slips, uncaptioned stretches, moments another picture owns and reels it stood aside from.
- Six caption exits, eight text treatments chosen by `reels style`, four motion paths, `follow: face`.
- Ten disconnected or broken parts found by running the pipeline, each fixed with a test.

### Verified
- Unit tests, still pages, and the Nani re-edit from raw to a draft with QA (2026-12-21).

### Not done
- Reaction shots from another take; reading a reference's on-screen words (OCR); pictures per noun; Hindi captions.

## Art direction and readable type (2026-12-24)

Page: [art-direction-2026-12-24.md](art-direction-2026-12-24.md). Merged into `main` 2026-12-26.

### Built
- `plan/art_direction.py` with `library/creative/art_direction.yaml`: six mood axes measured from the video; faces, 12
  word entrances, 6 exits, 5 inks, the accent's hue, caption motion and transitions are the nearest to it.
- Reading time (`speech_design.settle`), quiet lines that run on their own, room for type around a framed card, one
  design enough for a clip of six phrases, a drawn rupee sign.
- Hero words: light words give way to the full word they lean on; contrast, joined words and the end of an English
  phrase count for more; Telugu case words stay with their noun; faces are read per shot.
- Large words (2026-12-26): no fixed number, one, several or the whole line by weight and scene; the lightest steps down
  when they crowd each other ([speech-design-2026-12-20.md](speech-design-2026-12-20.md)).

### Verified
- Unit tests, `reels creative check`, and plans rebuilt on copies of four videos with their lockups reviewed as still
  pages on real frames.

### Not done
- A rendered draft: motion, matte edges behind the head and sound have not been watched.

## Enhancement stage and keyframes (2026-12-20)

Page: [enhance-2026-12-20.md](enhance-2026-12-20.md).

### Built
- `reels enhance` (measure, decide, explain, `--apply`, `--stills`) as the last step of `reels plan build`
- colour correction per scene toward one reference and 8 grading looks as data; measured voice chain, ducking, fades;
  steadying through the crop; scene and lighting-section detection
- `render/keyframes.py`: 17 easing curves, 16 moves (12 at first, four motion paths added 2026-12-21), segment and insert keyframes, speed ramps, eased caption reveals
- `reels reframe` for 1:1, 4:5, 16:9 and 9:16 windows with a still sheet

- second pass: flash-proof scenes, strip agreement, face-led exposure, change budget, one correction per continuous
  stretch, de-ess only when hot, take balance, duck keyed on the cleaned voice, motion warnings, soft-limited steadying,
  dead-zone reframing with `fit: pad`, a QA grade-seams row
- review round: correction and look as separate layers (`color.correct`), creator edits kept as `source: manual`,
  approved plans never rewritten unless `--update-approved`, content-hash cache, per-take tone match

### Verified
- all unit tests (90 in `tests/test_enhance.py`, among them FFmpeg evaluating the keyframe expressions frame by
  frame); `reels creative check --ffmpeg` builds every look and move; the full render graph of a copy
  of two-tutorials accepted by FFmpeg to the null muxer (no video written); before/after stills; the two-tutorials
  takes measured (no false cuts, face exposure read, steady)

### Not done
- a draft render with the stage on (needs the creator's ask); other aspect ratios end to end (`fit: pad` is only
  suggested); per-take noise reduction; rotation and rolling-shutter steadying (caption exits: built 2026-12-21)
