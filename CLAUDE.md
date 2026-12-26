# reels: Claude Code project guide

Start Claude Code in this folder: the approval hook, permission rules, skills and subagents load only from here.
New session? Read `HANDOFF.md` first: state, settled decisions, pending tasks and how to build the next phases.

This repo turns raw 9:16 talking-head takes into finished Reels/Shorts.
**Code measures and executes. Claude judges and plans. The user approves.**

## Hard rules
1. Never render final output without approval. `reels render --final` needs `approved.json`
   to match `edit_plan.json`. Never create, edit or delete `approved.json`; only the user runs `reels approve`,
   in their own terminal. Never run it, pipe input to it, or type it through a terminal tool. If the user asks Claude
   to run it, explain that the hook refuses it by design and ask them to run it themselves.
2. Never put timings in seconds into `edit_plan.json`. Reference word IDs (`w_042`).
3. Never edit `analysis/words.json`. Caption text fixes go in `edit_plan.json` → `word_overrides`.
4. QA fixes go in `qa_patch.json`, whitelisted fields only. Anything else needs a new plan and re-approval.
5. Run GPU steps one at a time (6 GB VRAM). Never commit footage, renders, models or `.platform.json`.
6. Every font, sound and music file needs a row in its folder's `LICENSES.csv`.
7. Open files with `encoding="utf-8"`. Call FFmpeg with argument lists, never shell strings.
8. Never read, print, copy or commit `.env`. Tokens reach code only through environment variables (`reels` loads `.env` itself). If a token is needed, ask the user to add it to `.env`.

## Core development rules (set by the creator, 2026-12-02)
1. **No automatic video generation during development.** No build step, test, hook or script renders a video.
2. **No re-render after every change.** Code, style or config changes never trigger `reels render` or `reels insert`.
3. **Build a universal pipeline.** Improve the architecture, logic and creative judgment so it adapts to any video,
   style, format and language, not to one example.
4. **Separate pipeline work from video work.** Render only when the user explicitly asks for a test or validation
   video. Verify templates as still pages in the browser and logic with unit tests instead.
5. **Pipeline first, not just the video.** Any correction or input from the creator must go into the pipeline (code, rules, presets, templates, skills) or into the learning we have built (`reels learn` → glossary and LESSONS.md, `reels techniques rate` → technique stats, the technique library and relations), not only into one video's plan. Fix the video too, but the fix that matters is the one every future video inherits. (creator, 2026-12-10)

## Creative principles
- **Discover, do not wait to be told** (creator, 2026-12-12): the pipeline finds what each moment needs from the content (`plan/needs.py`), matches it to what `library/capabilities.yaml` says we can show, fills the details from the transcript, and records a gap (never an invented picture type) when nothing fits. Manual input (`visual_overrides.json`, hand-written inserts) is an override, never a requirement.
- Think like an expert editor, not a developer following fixed instructions. The user's examples are principles to
  generalise, never templates to copy.
- Everything that touches the speaker's video (shapes, layout, proportion, motion, transitions, colour, type,
  timing) must read as one composition and be **decided from the content**: subject, motion, words, footage colour.
- Nothing creative is hard-coded when it can be measured or chosen: the theme comes from the footage (`reels look`),
  devices come from what is said (`reels devices`), placement comes from the face and the free space, and the style
  (preset, captions, rhythm, zoom, sound level) from the content and the brief (`reels style`, `docs/content-aware-pass-2026-12-14.md`).
- **Words are design, not only subtitles** (creator, 2026-12-13): on stretches the face carries, the named thing goes up large on its word (`plan/wordplay.py`), never a word whose spelling is unsure. References: the creator's mock-up and wajidsarwar4 (`docs/creative-benchmark.md`).
- **Speech drives the edit** (creator, 2026-12-20): the unit of design is the PHRASE, not the caption card. `reels phrases` hears each breath group and the word or words that matter in it; `reels speech` sets each phrase as a lockup (what matters large, the rest small) in the face the meaning asks for, at the size its job earns, in the free space of that moment, never the same place three phrases running; the strongest line may put its hero behind the head (person matte) or split a drawn-out word around it; the hero moves as what it is (a number counts, a list item lands as a chip) and may carry one sound; every other phrase is still set, as a quiet line in the band (hero in the reel's face, the rest small): speech design IS the caption system, and plain captions carry only unsure words, slips and a reel it stood aside from (creator, 2026-12-21). **There is no fixed number of large words** (creator, 2026-12-26): one, several or the whole line, by each word's weight and what the scene asks, always leaving the composition balanced and easy to read (shapes: hero, pair, unit, several, line, none; numbers in the grammar's `emphasis`); the intent is read first and the treatment chosen from its context (energy, delivery, shot, build or peak); low confidence falls back to the existing captions; the whole reel is composed as one sequence (budget, rest, escalation to each peak, contrast, one type system); and the picture follows (a punch on the peak, the landing held, the reaction kept: `plan/speech_cuts.py`). The grammar is data (`library/playbook/speech_grammar.yaml`); it replaces wordplay while on. Design: `docs/speech-design-2026-12-20.md`.
- **Art direction is measured, not picked from a list** (creator, 2026-12-24): `plan/art_direction.py` places each video on six mood axes (energy, weight, drama, warmth, play, polish) from its own evidence and takes the nearest faces, word entrances, exits, hero ink, accent hue, caption motion and transitions; each phrase leans that mood its own way. Written to the plan's `style.art`; vocabulary in `library/creative/art_direction.yaml`. A set phrase stays whole long enough to be read (`speech_design.settle`), and a framed card leaves a stage for type. Why: `docs/art-direction-2026-12-24.md`.
- **Visual storytelling, not assembly** (Revision 6): plan what the viewer SEES for every idea (`reels beats`),
  6-10 beats per 45-60 s tutorial, one focal graphic at a time; captions selective (`captions.display: hybrid`) in
  the caption band (~73%); zoom holds 1.00 with a slow push on the hook and clean punches only on topic shifts. A
  reference gives layout, never paint: surfaces and colours come from this video.
- **Content-aware, never fixed** (creator, 2026-12-12): eyes, crop, captions and graphics are placed from what is detected in each frame (faces, eyes, free space), not from fixed positions; a default (eye-line 35.5%, speaker window 0.56) is a configurable starting point, never an assumption about the footage. Audit: `docs/phase-17-compositor-audit.md`.
- Full rules and the device grammar: `docs/creative-direction.md`. Data model (references, recipe atoms,
  techniques, relations, evaluations, decisions): `docs/creative-intelligence-schema.md`.
- **Grow the creative library, never hard-code it** (creator, 2026-12-20): a good font, caption style, transition, text
  animation or reference found while researching or building goes into the library (`fonts/catalog.yaml`,
  `library/creative/*.yaml`, a technique in `library/techniques/`, a reference via `reels refs`), with its source and
  licence, so every future reel can reach for it. `reels creative check --ffmpeg` keeps it usable. Downloads still need
  the creator's OK.
- Creative knowledge accumulates in `library/techniques/` (one structured, evidenced entry per technique). Plan from
  the recipe `reels techniques select` gives for this video, not from memory; check the result with
  `reels techniques check`. New references add evidence (`reels refs extract`), never free-form notes alone.
  Learn only from explicit evaluations (`reels techniques rate`), never from "it was generated, so it worked".
- Tools, repos, licences and production rules live in `library/resources/` (`tools.yaml`, `rules.yaml`). Before
  building a candidate technique, `reels resources show <technique-id>` lists where to build it from and under what
  licence; copy only `use: reuse` code, and keep the notice in THIRD_PARTY_LICENSES.md.
- How to choose an edit lives in `library/playbook/`: formats, story spines, hook archetypes, pacing modes, sound
  cues, the release checklist and `decision_policy.md` (priority order, one primary motion per beat, one emphasis
  system per phrase, fallbacks). `reels playbook <slug>` turns the video's profile into a format, three spines to
  compare, hooks and a pacing mode. The format steers the Compatibility Engine (what it reaches for and avoids), so
  the look follows the content; fix a wrong guess with `reels playbook <slug> --format <id>`. `reels qa` writes a
  release call (blocked / needs review / ready) from `qa_checklist.yaml`, and every render a `manifest`.

## Commands
Run everything through uv: `uv run reels <command>`. Tests: `uv run python -m unittest discover -s tests`.

| Command | Does | Phase |
|---|---|---|
| `reels status [slug] [--json]` | What needs attention in every project: why, who owns it (auto, Claude, the creator) and the exact next command; the session-start hook prints it. Read from disk, never memory | autonomy |
| `reels next <slug> [--dry-run]` / `reels watch [--every S]` | Autopilot: run the safe steps the observer found (ingest, plan build, qa without --fix) until a gate, one at a time, locked, step-capped; never renders, draws graphics or approves | autonomy |
| `reels journal [slug] [--failed]` / `reels insights` | What ran (every command: exit, seconds, error, machine vs pipeline error, environment; `logs/journal.jsonl`) / recurring capability gaps and QA findings across videos, failing or slow steps, learning debt (`logs/insights.md`); proposals, never applied | autonomy |
| `reels doctor` | Checks the machine, writes `.platform.json` | 0 |
| `reels asr bench <audio>` / `reels asr transcribe` | Time a speech-to-text engine / write words.json | 0 |
| `reels new <slug>` | Project folder from the template | 1 |
| `reels ingest <slug> [--language L] [--caption-mode M] [--no-prompt]` | Probe, speech audio, words.json, silences, faces, takes_packed.md. When the language guess is unsure (regions disagree, low confidence, a line repeated as in made-up English) it asks in a terminal, else prints the commands to confirm it; `plan validate` warns until the brief has a language. The flags save the choice in the brief (plain names like `telugu` work, unknown ones are refused); it transcribes again only when the language really changed | 1 |
| `reels plan validate <slug>` | Checks edit_plan.json against the schema; a graphic drawn before its plan entry changed is an error | 1 |
| `reels plan build <slug>` | asr-fix, then profile, style, visuals, pacing, layouts and speech in order until the plan stops changing (same plan on a second run), then `reels enhance --apply`; renders nothing | 19.5 |
| `reels style <slug> [--apply]` | The look of this reel from its content: preset, caption words/motion/type/size, cut rhythm, punch cap from source resolution, sound level; each with a reason (`analysis/style.md`); `--apply` writes the plan's `style` block. A brief `preset` other than `auto` or `style_source: manual` keeps the creator's taste | content pass |
| `reels approve <slug>` | User only. Hashes the plan into approved.json | 1 |
| `reels render <slug> --draft / --final [--autoplace]` | One-pass FFmpeg render; `--autoplace` moves `source:auto` inserts off faces | 1 |
| `reels captions <slug> [--formats\|--set F]` | Every caption word with ID, confidence and flags, for proposing fixes / `--formats`: a preview of the reel in Telugu, Mix and Tenglish side by side, for choosing / `--set`: save the chosen format in the brief (a video uses one format, burned in and written as `<render>.<format>.srt`; `render/caption_formats.py`) | 3+ |
| `reels creative list\|check [--ffmpeg]\|add-font <fontsource-id>` | The creative library: every font, transition and caption motion with its state / prove each is usable (font file, licence row and text; each transition built through FFmpeg and applied by a technique; each motion template) / bring a Fontsource face in with its licence and catalogue entry (a download: the creator OKs it) | creative |
| `reels clean <slug> [--cache]` / `reels reference init\|score <slug>` / `reels sheet <slug>` | Remove old drafts (`--cache`: also the insert cache) / score the transcript against a corrected one / rebuild `qa/sheet.jpg` for the latest render | 3+ / 14.5 |
| `reels qa <slug> [--fix] [--no-drift]` | Writes `analysis/qa_constraints.json` (story and motion findings the next `plan build` acts on: `plan/qa_feedback.py`). Spec, loudness, safe zone, captions/inserts on faces, contrast, SFX timing, behind-text, retention, flicker, seek, grade seams (colour steps at picture-only cuts), reading time, opening frame, overlay clipping, caption sync; sheet.jpg; --fix patches and re-drafts | 3+ |
| `reels refs analyze\|sheet\|extract\|atomize\|aggregate\|promote` | Reference Intelligence: measure (hard cuts, soft changes, cutaways), one sheet, evidence + relations, recipe atoms, patterns, draft preset | 5-12 |
| `reels look <slug>` / `reels moments <slug>` | Theme, halo, grade and vignette from the footage / beats (secret, reveal, warning...) the words earn | 9 / director |
| `reels insert <slug> <id> [--no-cache]` | HyperFrames insert (transparent .mov), placed by word IDs, never on a face; template and data from the plan entry; an identical insert is copied from `inserts/.cache` | 5 / 14.5 |
| `reels profile <slug>` | The video as signals (list? spoken steps? close-up? flat light? language?) in analysis/profile.json | 10 |
| `reels techniques select\|check <slug>` | Recipe of techniques this video earns (analysis/techniques.md) / does the plan's combination hold together + qa/visual_checklist.md | 10 |
| `reels techniques search\|list\|show\|validate\|index\|promote` / `reels refs extract <ref-id>` | Search the technique library, status advice / add a reference's evidence and relations | 10-11 |
| `reels resources search\|list\|show\|rules\|validate` | Search tools, repos, licences and production rules; `show <technique-id>` lists a technique's sources | library |
| `reels playbook <slug> [--format <id>\|none\|auto]\|validate\|show <formats\|structures\|hooks\|pacing\|cuts\|cues\|checklist>` | Format, three story spines, hooks and pacing for a video (`analysis/playbook.md`); browse or validate `library/playbook/` | library |
| `reels techniques rate <slug> --good --bad --recipe` | Explicit evaluation (creator or frame review) that the ranking learns from | 11 |
| `reels techniques blueprint <slug>`, `reels recipes ...`, `reels relations ...`, `reels refs atomize <ref-id>` | Editing blueprint from recipe atoms; creative atoms from references; the relation graph; extract atoms | 12 |
| `reels asr-fix <slug> [--apply]` | Misheard English loanwords: sure fixes into `word_overrides` (marked `auto`, listed for veto), ambiguous ones asked | 14 |
| `reels visuals <slug> [--check]` / `reels assets <slug> [--check]` | Visual Plan (a library clip plays in a `lower_stage` window layout, Phase 17): per idea, the picture (primitive or asset) with reasons, fallbacks and a pre-compose check (slideshow risk, focal pile-up, bad assets); clips and stock are ranked against the idea's meaning with the runner-up and why (`docs/visual-selection-2026-12-19.md`), and the Story Graph holds the face on slips, restatements, trimmable ideas, payoffs and surprises; `visual_overrides.json` takes `use` (face, a primitive, `asset:<id>`), `reject`, `accept` and `from_word`; also the caption words to pick out (colour, size, serif), a persistent series title, needs found from the content, capability gaps; `--apply` writes `source:auto` inserts (manual entries and `visual_overrides.json` win) / list and validate the B-roll and screen-recording library; `--fetch [--dry-run]` downloads Pexels/Pixabay stock for open B-roll requests (needs `visuals.allow_web_media: true` and a key in `.env`) | 16-16.5 |
| `reels pacing <slug> [--apply]` | Transition and zoom pacing from the clip's own energy: glide length (`ramp_ms`), where the framing moves, cut rhythm; `--apply` writes zoom/transition/ramp_ms (`pacing: manual` segments kept; re-approval needed) | 17 |
| `reels layouts <slug> [--apply]` | Speaker compositions from `library/compositions.yaml`: only moves the Compatibility Engine chose, placed by eye-line (aside, cut-out, window), graphic fitted to the free space; creator layouts kept | 17 |
| `reels hands <slug> [--force]` / `reels setup --hands` | The speaker's hands (and which are gesturing) over the moments the reel keeps, CPU, cached in analysis/hands.json (re-run costs nothing); captions and automatic graphics keep off them, gesturing ones first / fetch the pinned, sha-checked hand model | 17 |
| `reels sound <slug>` | What the render will do with the sound: take leveling (levels from prosody), room tone (from the footage's floor), music dip, every beat cue with its reason; says when the footage has music under the voice | 18 |
| `reels separate <slug> [--device auto\|cpu\|cuda] [--force] [--compare]` / `reels render <slug> --draft --audio original\|separated` | Optional: voice and music stems per take (Demucs in an isolated worker, model fetched on first use, GPU when free), measured (time, memory, split quality, sync); the render uses them only when the plan sets `audio.separation.use` (levels and speech-aware ducking in the same block), a draft can be heard either way | audio |
| `reels render <slug> --draft --segment-cache` / `reels qa` story and motion rows | Draft only: reuse each unchanged segment's picture from `renders/.segcache` (`reels clean --cache` empties it) / QA also checks beat coverage, variety, visual changes per 10 s, hook payoff, corrected slips never emphasised or drawn, pacing arc, eye-line jump, cut rhythm, skin tone, caption impact, persistent title | 19 |
| `reels enhance <slug> [--apply] [--stills] [--force] [--update-approved]` | Enhancement stage (last step of `plan build`): measures scenes (flash-proof), colour (frame and face), camera shake and sound per take (cached by content, `analysis/enhance.json`); decides two separate colour layers, a correction per continuous stretch toward one reference (face-led exposure, change budget, natural skin keeps the room's colour; `color.correct`) and a look from `library/creative/grades.yaml` (`look`, `strength`), the measured voice chain, take balance and tone match, ducking keyed on the cleaned voice, fades, and steadying through the crop; reasons in `analysis/enhance.md`; `--apply` writes only the decided look and strength (preset < brief < auto decision < the creator's edit, kept as `source: manual`), never into an approved plan unless `--update-approved`; `--stills` writes before/after stills. A plan without the block renders as before (`docs/enhance-2026-12-20.md`) | enhance |
| `reels reframe <slug> --aspect 1:1\|4:5\|16:9\|9:16` | Subject-keeping window per segment for another shape (eyes on the shape's eye-line, head never cut, dead-zone follow on eased keys), scored, suggests `fit: pad` when a crop would cut the person, with a still contact sheet; renders nothing | enhance |
| `reels eyes <slug>` | Re-run face detection only to add eye points (no speech-to-text) | 15 |
| `reels phrases <slug> [--check\|--redraft]` / `reels speech <slug> [--apply]` | Phrase Map: breath groups (never across an idea, split at parallels), each word's tier (hero, support, whisper, drop), form, meaning tags, feeling; Claude reviews it (`analysis/phrases.json`) / Speech Design: per phrase the voice (type system role, case, accent), hero size from its job, the place (above head, beside face, chest) from faces and gesturing hands on the output frame, typeset with real font metrics; `--apply` writes `speech_design` and `source: speech` lockup inserts (template `speech-lockup`), captions step aside under them; last step of each `plan build` round | speech |
| `reels prosody <slug>` / `reels story <slug> [--check]` | How each word was said (loudness, pace, pauses, stress, pitch, lengthening, pause after) / Story Graph: what each idea is for (hook, claim, step, proof, turn, cta), emphasis, need, how it links to earlier ideas (contradicts, proves, answers, restates...), importance (core / supporting / trimmable), viewer effect, sections, uncertainty; a corrected slip ("99... sorry, 49") is kept off screen; Claude reviews the draft; `beats`, pacing and QA follow it; `reels learn` records what the review changed | 15 |
| `reels semantics <slug> [--check\|--redraft\|--model [claude\|gemini]]` | What each idea means (show, UI steps with exact labels, entities, key items, English stock query) in `analysis/semantics.json`, drafted from the reviewed story claims; Claude reviews it and sets `reviewed`; `visuals` reads it before keywords; `plan build` drafts it when missing and fetches web stock when the brief allows it and a key is in `.env` | audit 2026-12-15 |
| `reels beats <slug>` | The Visual Plan read idea by idea, with what the Compatibility Engine rejected (analysis/beats.md) | 14, 19.5 |
| `reels devices <slug>` | Suggest editorial devices and built `kinetic-text` animations the words earn (excluding `latin_only` on Telugu); library/devices.yaml, library/techniques/text_animations.yaml | 9 / 13 |
| `reels learn <slug>` | Record the creator's corrections (from the first rendered draft to the approved plan), caption fixes into learnings/glossary.yaml; then `/reels-learn` writes LESSONS.md | 8 |
| `reels cover <slug> --text "..."` | Reels grid cover: clearest face frame, mouth closed, hook line off the face | 8 |
| `reels lock` / `reels golden snapshot\|check <slug>` | Pin tools and asset hashes (doctor checks drift) / prove a reel renders identically | 8 |
| `reels setup --cutout\|--hands\|--sfx-kit <path>` / `reels cutout <slug> <id>` | Optional models and kits into models/ or sfx/ (RVM GPL-3.0, never committed; each download needs the creator's OK) / matte one behind-the-head window | 7 / 14.5 / 17 |

A command from a later phase prints which phase builds it and exits with code 2.

## Where things are
- **Creative reference for every final export: https://santoshclaudeskill.pages.dev/** — read `docs/creative-direction.md` before choosing a look, a preset or an insert. Our hard rules (nothing on the face, safe zone, licences) win over it.
- Plan of record: `docs/plan.md` (later revisions win on conflicts; Revision 12 is the newest: speech design, film clips, typography, art direction and scene-led large words, 2026-12-20 to 12-26; Revision 11: caption formats and the creative library; Revision 10: what 2026-12-14 to 2026-12-19 built (content pass, meaning layer, autonomy, voice/music separation, Story Understanding); Revision 9: Phase 19.5; Revision 8: what Phases 14.5-19 built (all merged); Revision 7 holds the Phase 20 roadmap, planned not built). Test-run records: `docs/test-runs/` (prove each phase on an unseen real clip). Phase status: `docs/phases.md`. Architecture: `docs/architecture.md`.
- Per video: `projects/<slug>/` (brief.yaml, raw/, analysis/, plan.md, edit_plan.json, approved.json, qa_patch.json, inserts/, renders/, qa/, covers/, history/). One project per video: every file in raw/ is a take.
- Current state, numbers and pending work: `HANDOFF.md` §3 and §7.
- Captions and cuts (2026-12-20): one caption format per video, **Tenglish by default** for Telugu speech (`telugu` / `mix` in the brief's `caption_mode` to choose otherwise; `plan/schema.py caption_mode`). The creative library is data: faces in `fonts/catalog.yaml` (16, a type system per reel by `render/fonts.py`), caption motions in `library/creative/caption_motions.yaml` (9, chosen by `reels style`; glide and snap eased; each with an exit, 6 exits, used only before a pause), stroke/shadow/background treatments in `library/creative/text_treatments.yaml` (8, `captions.style`), text on motion paths (insert moves arc-in, swoop-up, orbit-drift, exit-arc) and `"follow": "face"` on an overlay (rides the head; `plan/inserts.follow_track`); the typography audit is `docs/typography-2026-12-21.md`, transitions in `library/creative/transitions.yaml` (20 incl. cut and ease, picked per cut from what it means by `plan/transitions.py` inside `reels pacing`). `library/creative/README.md` says how to add to each. Grading looks (`library/creative/grades.yaml`, 8), easing curves (`library/creative/easings.yaml`, 17) and named camera/graphic moves (`library/creative/motion_moves.yaml`, 16) are data too: `render/keyframes.py` is the one keyframe engine (segment `keyframes`/`move`, insert drift/opacity/speed ramps, eased caption reveals; `reels plan validate` warns on whip pans, jumps and framing steps at invisible cuts), and `reels enhance` the colour, sound and steadying stage (2026-12-20).
- Looks: `presets/`. Platform specs and safe zones: `platforms/`. Lessons: `learnings/LESSONS.md` (read before planning) and `learnings/glossary.yaml`. Security and pins: `docs/security.md`, `tools.lock.yaml`.

## Working style
- **Start from `reels status`** (the session-start hook prints it): do the `Claude` items, run `auto` items with `reels next <slug>`, and tell the creator the `you` items plainly. Design: `docs/autonomy-architecture-2026-12-18.md`.
- Use `/clear` between reels. All state is on disk.
- Read `takes_packed.md` before any frame. Look at images only through one contact sheet.
- State a reason for every cut, take choice and effect in `plan.md`.
