# Decision policy for the editor

How the planner chooses an edit. It applies to every video. `reels playbook <slug>` lists the options, `reels techniques select` and the plan stages choose the details, and QA checks the result. This file says how to choose among them.

Source: `Knowledge_base_for editing.md` sections 14, 15, 20, 24, 26 to 29 and 31 (research notes, 2026-12-12), adapted to this repo. Labels follow 31.2 (see "Evidence labels" below). Where the knowledge base and this repo differ, the line says so.

---

## 1. Priority order when rules conflict

1. **The creator's brief and factual correctness.** Keep the message, claims, names, numbers and disclosures. Never invent footage, statistics, quotes or results.
2. **Comprehension.** The viewer understands the subject, the spoken message, the evidence and the order.
3. **Accessibility and legibility.** Speech is intelligible, captions are readable, Telugu shapes correctly, contrast holds, nothing sits under the platform UI.
4. **Narrative and emotional intent.** Structure, pacing and emphasis serve the story.
5. **Visual polish.** Motion, transitions, grade, texture and SFX only when they help 1 to 4.
6. **Technical delivery.** Spec, loudness, deterministic render, QA pass.

An impressive effect never overrides accuracy, legibility or continuity. (`pipeline_policy`)

## 2. Stages stay separate

| Stage | Here | Consumes | Emits | Must not |
|---|---|---|---|---|
| Ingest | `reels ingest`, `asr` | media, brief | manifest, transcript candidates | cut before media is indexed |
| Analyse | `reels profile`, `prosody`, `story`, `moments` | transcript, audio, frames | signals, beats, candidate moments | treat model confidence as certainty |
| Story plan | `reels story`, `reels playbook` | transcript, profile | hook, spine, beats, payoff map | add unsupported claims |
| Edit plan | `reels plan`, `techniques select`, `visuals`, `layouts`, `sound` | beats, assets, preset | `plan.json` (word-id anchored) | apply every available effect |
| Validate plan | `plan/schema.py`, `plan/capabilities.py`, `visuals --check` | plan, capabilities | pass or repairs | silently drop an unsupported operation |
| Render | `reels render` (FFmpeg, HyperFrames 0.10.34) | validated plan | video, captions, cover | depend on wall-clock or playback history |
| Final QA | `reels qa`, `qa/framecheck.py`, `qa/sheet.py` | render, source | findings, release call | call it ready with an unresolved blocker |

## 3. Mandatory editorial constraints

- Every visual effect has a declared purpose: **focus, explain, compare, reveal, identify, mood or continuity**. No purpose, no effect.
- Every hook promise maps to a payoff beat (`qa/story.py check_hook_payoff`).
- Every claim that needs proof maps to a real asset, or is presented as opinion or narration. Never synthesise missing evidence: use a text explanation, a neutral graphic, or drop the claim (`plan/needs.py` records a gap rather than inventing a picture type).
- Least complex treatment that does the job. One dominant visual idea per beat.
- Dialogue captions stay stable by default; kinetic captions need a reason.
- Hard cut is the default transition. A transition must say time, space, direction, mood or a deliberate reveal.
- Every animation is a pure function of the frame time (`seek determinism` check).
- Every decision is written into the plan, not held in prompt state or an implicit default.

## 4. Selection sequence (KB 20.1, with where it happens here)

1. **Classify the content**, and each important beat separately. `reels profile` gives signals; `reels playbook` ranks formats (`library/playbook/formats.yaml`). A video can mix formats. The lead format then steers `reels techniques select`: it raises the techniques the format reaches for (a format's pick wins a slot over the core default, so an energetic list gets caps captions and a premium story keeps small ones) and leaves out the ones it avoids unless the footage demands them. Fix a wrong guess with `reels playbook <slug> --format <id>` (or `none`); the choice is stored in `analysis/format.json`.
2. **Name the promise**: the question, problem, change or claim the opening sets up.
3. **Compare three story spines** (`library/playbook/structures.yaml`). `reels playbook` lists three; consider Before/After, Countdown and Twist-list whenever they fit. Pick the clearest, least clichéd one and write the choice and the reason in `plan.md`.
4. **Find the proof assets**: face, hands, product, screen, chart, B-roll, comparison, still.
5. **Format and crop**: 9:16 by default, subject tracking (`plan/tracking.py`), safe zones.
6. **Visual grammar**: editorial, minimal tech, filmic, paper or collage, kinetic type, clean talking head. The format's `preset` is the nearest preset, not a rule.
7. **Only the motion the beat needs**: camera, subject, text, card or transition.
8. **Captions**: stable baseline first, word emphasis only when it helps understanding or energy.
9. **Sound**: voice first, then music, room tone and event-synced SFX (`library/playbook/sfx_cues.yaml`).
10. **QA**: hook and payoff, reading, safe zones, contrast, overflow, matte edges, frame snapping, sync, loudness, a full watch (`library/playbook/qa_checklist.yaml`).

## 5. Decision examples (KB 20.2)

- **Podcast with one strong sentence**: podcast lead-in hook, clean or word-highlight captions, a modest punch-in. No card system unless evidence is needed.
- **A numerical claim**: oversized-number pull-back, count-up or graph, a proof beat; the number stays on screen long enough to read.
- **A transformation**: Before/After or over-the-shoulder cards and one clear reveal transition; the strongest SFX goes on the reveal.
- **A screen tutorial**: focus zoom, numbered callouts, cursor focus. No face-centred camera effects.
- **A premium story**: clean type, a controlled grade, slow camera, silence. No karaoke captions, no constant whooshes.
- **Telugu or Tenglish**: keep grapheme clusters whole, check the font's glyph coverage, pad masks, check wrapping after fonts load. Techniques tagged `latin_only` are not used on Telugu words.

## 6. Restraint

A technique is not valuable because it is available. Use the least complex treatment that makes the idea easier to notice, understand, feel or remember. Every effect has a job and a fallback. The Compatibility Engine's density budget and primary cap enforce part of this; the rest is the planner's judgement.

## 7. Scoring candidate edits (KB 26.2)

When the footage allows more than one concept (usually the three spines), score each 0 to 3 (fails, weak, acceptable, strong) on:

| Criterion | Question |
|---|---|
| Message fidelity | Does it keep the brief and the source meaning? |
| Evidence fit | Can the assets we have support the claims and visuals? |
| Comprehension | Easy to follow without unexplained metaphors? |
| Hook and payoff | Does the opening promise have a clear, supported answer? |
| Legibility | Captions, text and visuals stay understandable? |
| Asset fit | Does the footage allow the crop, tracking and motion? |
| Style fit | Does it suit the creator and the tone asked for? |
| Render feasibility | Is every effect built (`status: built` or `proven`) and every asset present? |

A score never excuses a factual, rights or accessibility failure. On a tie, take the simpler edit with fewer unbuilt dependencies. Write the scores in `plan.md` next to the spine choice.

## 8. Every effect states (KB 26.3)

For each effect the plan records, or can derive: `purpose` (from section 3), `target` (word ids, beat or object), `start`/`end` (word-anchored), bounded `parameters`, `dependencies` (tracking, matte, font, asset), a `fallback` (simpler effect or none) and how `qa` will tell it worked. Missing any of them, prefer none. Inserts carry `purpose` (one of focus, explain, compare, reveal, identify, mood, continuity; validated in `plan/inserts.py`) and `fallback`. `reels visuals --apply` fills both on every auto insert from the idea's role and the picture's intent; a hand-written insert may add them, and its `reason` is required either way. The sound plan reads `purpose`: a `reveal` gets the loudest entry sound.

## 9. Combination constraints (KB 26.4)

- One primary motion event per beat; anything else is low amplitude. (Compatibility Engine: primary cap, motion energy consistency.)
- No fast camera move, multi-line animated caption, card entrance and whip at the same instant, unless the beat is a deliberate high-energy montage.
- **One emphasis system per caption phrase**: colour OR scale OR pill, not all three.
- One principal accent colour per scene or beat; any other colour must encode different information.
- Behind-subject graphics only with a reliable matte that passes edge QA (`behind text` check); otherwise text goes to a safe foreground or background region.
- Beat-synced cuts only when the speech timing stays natural; never cut speech to fit the beat grid.
- Save the loudest SFX for the most important reveal; repeated impacts stop meaning anything.
- The voice always wins: music and SFX duck under dialogue.

## 10. Timing (KB 27.1, 27.2)

- Speech-led edits cut on phrase and sentence boundaries first, music beats second.
- Never cut mid-word, and do not remove a breath if it changes meaning, tone or performance.
- Holds follow measured reading time (`reading time` check, `qa/readcheck.py`), not a universal duration: word count, line count, language, size and visual complexity all count. Charts, UI and comparisons hold long enough to inspect.
- The opening is visually active, but constant motion is not retention.
- A silence or a reduced-motion beat before a big reveal when it builds anticipation (`structure-silence-before-turn`).
- Frame math: frame `n` is at `n / fps`. One conversion helper and one rounding mode for every cut and transition boundary; intervals are half-open `[in, out)`. Times in one field are all seconds or all frames, never mixed.
- No render-time randomness. If variation is wanted, a seed stored in the plan.
- Render frames out of order and compare (`seek determinism`); check the first and last frame of every animation for one-frame flashes and missing tails (`frame integrity`, `flicker`).

## 11. Motion intensity (KB 27.3)

| Level | Means | Engine energy |
|---|---|---|
| 0 none | static, hard cut | 0 |
| 1 subtle | small fade, slow push, slight parallax | 1 |
| 2 moderate | clear punch-in, card reveal, short spring, masked headline | 2 |
| 3 strong | whip, large scale move, 3D flip, major reveal | 3 |
| 4 extreme | several high-amplitude events, distortion | none on purpose: several energy-3 moves in one beat, only with a creative reason written in plan.md |

Dialogue and dense teaching sit lower than montage or a deliberate reveal. The scale is in `library/playbook/pacing.yaml` (`intensity`); techniques carry it as `character.energy`.

## 12. Captions, language and accessibility (KB 28)

**Transcript integrity**
- Keep word timestamps and the speaker. Mark low-confidence words for review rather than silently keeping one that changes meaning (`plan/asr_fix.py`, `reels learn` glossary).
- Check proper nouns, numbers, units, product names and Tenglish against the audio.
- Every caption cue maps to a source time and a transcript word id.
- After speech is cut, re-check sync against the final audio (`caption sync`).

**Layout**
- Phrase captions by default; word-by-word karaoke only when the format and pace benefit.
- Inside the safe zone, off faces, hands and UI (`safe zone`, `face overlap`).
- Same line count and alignment within a scene.
- Re-measure width after fonts load and after any crop or scale. Test the longest cue, widest word, all-caps word, punctuation, emoji and mixed-script lines.
- Caption animation must not eat the time needed to read the phrase.
- Behind-subject text needs the project's matte-confidence threshold and an edge check; otherwise move it.

**Accessibility**
- Captions for all speech unless the creator says otherwise.
- Strong contrast (`contrast`); meaning never by colour alone.
- No rapid flashing: `flash safety` in `qa/framecheck.py` fails more than 3 general flashes a second over a quarter of the frame.
- No disorienting motion or motion that hurts reading.
- Essential information is never only in a small label, only in audio, or only in colour.
- Speaker labels when who is speaking matters and is not obvious.

## 13. Typography and colour (KB 14)

No canonical font family or pixel sizes are prescribed; they are preset and brand tokens, tested with the actual copy.

**Type roles**: display or hero (hook, key number, central claim; largest, strongest weight), beat heading, caption (stable, legible, no decorative faces), emphasis word (weight, colour, marker, pill or a short accent; one per phrase), metadata or label (smallest; never essential information).

**Fonts**: support every script in the copy; check Telugu vowel signs, conjuncts, punctuation and numerals. Use font metrics for predictable wrapping. A display face can pair with a legible text face. Never split characters in a way that breaks Indic shaping.

**Colour roles**: background, foreground, surface, primary accent, secondary accent, muted text, highlight. Keep the primary accent scarce (key word, number or action). Check contrast on the rendered frame, including gradients. Skin stays natural (`skin tone` check, 12 degree hue limit; a pipeline threshold, not a standard). Film looks in a controlled chain (negative, optional halation and grain, print) in 16-bit RGB with tetrahedral LUT interpolation. Record the LUT name, source, licence and mix with the render.

## 14. Design-system layers (KB 15)

| Layer | Holds | Here |
|---|---|---|
| Brand | palette roles, font roles, mark, radius, texture, motion personality | `presets/*.yaml` |
| Layout | grid, spacing, safe zones, obstacle boxes, crop behaviour | `plan/placement.py`, `plan/layouts.py`, `library/compositions.yaml` |
| Component | captions, title cards, lower thirds, proof cards, charts, markers, device frames, counters | HyperFrames templates, `library/capabilities.yaml` |
| Motion | durations, easing, entry and exit, camera, transitions | `library/techniques/motion.yaml`, presets |
| Audio | voice priority, bed, SFX families, ducking, loudness | `plan/sound.py`, `sfx/kit.json` |
| QA | overflow, safe zone, contrast, matte, junctions, loudness, playback | `src/reels/qa/` |

Layout rules: one grid and spacing scale; cards and text in non-overlapping boxes; track face and gesture obstacles as the camera reframes; one world-to-screen projection for camera and overlays; components read theme tokens rather than hard-coded colours; never assume a 16:9 layout works in 9:16.

A reusable recipe (`library/recipes/`, technique entries) states: purpose, content it suits, inputs, ratios and safe-zone profile, anchors, type roles and tokens, entry, hold and exit, tracking needs, caption behaviour, sound hooks, a fallback, QA checks and known failures, and its source with licence.

## 15. Fallbacks (KB 29)

Every fallback is explicit in the plan and logged. A fallback is not a pass if it damages the story.

| Failure | Fallback | QA |
|---|---|---|
| Face or subject tracking unavailable | static crop or a manual focal point | warn; fail if the subject is cropped |
| Matte missing or poor | keep the background; graphics to a safe layer | warn; fail if edge artefacts show |
| Font missing glyphs | an approved script-compatible fallback, re-measure | fail on any missing or clipped glyph |
| Caption timing uncertain | phrase cues, flag the words | fail release while critical words are unresolved |
| No B-roll | supplied footage, a neutral graphic, or drop the visual claim | fail if the edit implies evidence that does not exist |
| Chart data missing | no numeric chart; qualitative text only if supported | fail on fabricated values |
| SFX missing | omit, or an approved generic cue | warn; never an unrelated sound |
| LUT or shader unavailable | neutral grade or a standard transition | warn; no black frames |
| Effect cannot seek | a seek-safe version or a static treatment | fail determinism |
| Safe-zone profile missing | conservative margins, flag | warn; fail if critical text is covered |
| Output profile missing | stop before render | block |

## 16. QA report fields and the release call (KB 30.1, 30.3)

`reels qa` labels every finding with its checklist item and severity (`qa_checklist.yaml` `findings:`) and writes a release call into `qa/qa_report.json`: **blocked** (a check failed), **needs review** (a blocker or warning item warned, or a blocker item is checked only by eye), or **ready**. `human` lists the items no automated check covers yet, so the frame review and the creator know what is still theirs. Each render also writes a `manifest` (renderer versions, preset, platform, fonts, seeds, fallbacks taken) into its `.render.json`.


For each failure: check id and severity (blocker, warning, polish as in `qa_checklist.yaml`), time or frame range, affected beat, insert or caption, what was seen against what was expected, the measurement, the suggested repair, and whether it was repaired automatically or needs the creator. `reels qa` findings carry the check name, status and detail; times and repairs are added where the check knows them.

## 17. Where to look (KB 31.1)

Do not load everything for every video. Retrieve by task:

| Task | Look in |
|---|---|
| Hook | `library/playbook/hooks.yaml`, `structures.yaml`, `reels techniques search hook`, this file sections 3 and 7 |
| Format and reframing | `library/playbook/formats.yaml`, `library/compositions.yaml`, `library/techniques/composition.yaml` |
| Structure and pacing | `structures.yaml`, `pacing.yaml`, this file sections 10 and 11 |
| Captions and type | `library/techniques/caption.yaml`, `text_animations.yaml`, this file sections 12 and 13 |
| Motion and transitions | `library/techniques/motion.yaml`, `pacing.yaml` cuts, this file sections 9, 11 and 15 |
| Sound | `library/playbook/sfx_cues.yaml`, `library/techniques/look_sound.yaml`, `sfx/kit.json` |
| Templates and recipes | `library/recipes/`, `library/capabilities.yaml`, `library/TEMPLATE.md` |
| Tools, repos, licences | `reels resources search`, `library/resources/rules.yaml` |
| Release checks | `library/playbook/qa_checklist.yaml` |

A retrieved rule comes with its evidence label, when it applies and its fallback, not just prose.

## 18. Evidence labels (KB 31.2)

| KB label | Here |
|---|---|
| `source_fact` | technique evidence `kind: observed` or `research` with a source; playbook `label: source_fact` |
| `synthesis` | playbook `label: synthesis`; technique evidence `kind: research` without a single source |
| `pipeline_policy` | `library/resources/rules.yaml`, CLAUDE.md, this file |
| `experiment` | technique `status: candidate` |
| `verified_implementation` | technique `status: built` (renders, with a test) or `proven` (measured or the creator approved it) |

Never promote a candidate or an unverified repo claim to built without a test or a render.

## 19. Evaluation loop (KB 31.4)

- Keep a small benchmark set of varied videos (formats, Telugu and Tenglish, lighting, audio quality, movement).
- Score story fidelity, hook and payoff, caption accuracy, crop safety, legibility, audio intelligibility, determinism and the creator's preference separately.
- Compare with a human edit when one exists. Do not optimise for edit density.
- Record the reason for every creator correction; turn repeats into a rule, test or recipe (`reels learn`, `reels techniques rate`, CLAUDE.md rule 5).
- Change one major variable at a time when testing a technique.
- Re-check licences before adopting code or assets (`reels resources show <id>`).

## 20. Craft rules by area (KB 9 to 17)

The per-area rules the sections above point to. Each says where reels does it, or that it is still a judgement call.

**Hook (9.2, 9.3)**
- Open on a concrete subject plus a change, result, count or problem. Aim for a 10 to 15 word opening line (a scoring target from `shorts-skills`, not a hard limit).
- No weak openers: a date, a format label, a bare number, "in this video".
- A readable hook phrase on frame 1; a cover-only hook is not enough (`opening frame` check, `hook-text-in-first-second`).
- The hook promise names its payoff beat (`open_loop_id` → `payoff_id` in `story.json`).
- Assemble it in order: frame-0 image, claim (spoken plus headline), one motion accent, evidence, a bridge to what comes next, payoff tracking.
- Hold the hook text for `max(1, 0.3 × words, 1 + 0.25 × max(0, words − 3))` seconds (`reading time`). Test it at the platform crop and at thumbnail size.

**Format and reframing (10)**
- 9:16 is the master. Reframe 16:9 by tracking the speaker, never a blind centre crop. Keep face, eyes, mouth and meaningful hands in frame through camera moves.
- 1:1, 4:5 and 3:4 are recomposed, not shrunk. Design the cover separately: the Instagram grid crop is 3:4 (1080×1440 from the centre) and differs from a YouTube search card. `reels cover` warns when the line or the face leaves the grid crop and writes `covers/<slug>-cover-grid.jpg` to look at.
- When the source cannot fill the frame, use a designed background, a rounded inset, a gradient fill or a split, never a stretch.
- Safe zones come from versioned platform data (`platforms/*.yaml`); the all-platform intersection is about x 120 to 888, y 288 to 1248 on 1080×1920. Re-check before release.
- Delivery specs (fps, codec, bitrate, loudness) live in `platforms/`, not in this file.

**Scene arrangement (11.2)**
- One idea per sentence and per beat.
- Plan the hardest visual beat first; check the hardest cut-out, chart or transition is feasible before building around it.
- J-cuts and L-cuts on purpose: audio leads into the next picture, or carries the thought over evidence. (Not built in the render yet; a backlog item.)
- Silence is a structural event: before a reveal, after a heavy line, at a turn. Never an accidental dead patch.
- Change visual world only when the beat changes. Return to the speaker after graphic proof. Close the loop in the payoff.

**Beat record (11.3)**: what each beat should carry, and where it lives here.

| KB field | Here |
|---|---|
| beat_id, purpose, script_span, voice_span | `story.json` idea `id`, `role`, `claim`, word ids |
| visual_type, evidence_asset | `story.json need`, `visuals.json` picture and source |
| caption_text, emphasis, style | `edit_plan.json` words and `word_overrides`, `caption_impact`, preset `captions` |
| camera_move, subject_move, transitions | `plan.json` segment `push`/`punch`, `moments`, `transition` |
| sfx_cues, music_state, silence_intent | `plan/sound.py` cues, music duck, `moments` pause |
| safe_zone_profile, obstacle_boxes, readability_hold | `platforms/*.yaml`, face boxes in `faces.json`, `qa/readcheck.py` |
| hook_id, payoff_id | `story.json open_loop_id`, `payoff_id` |

**Pacing and cutting (12)**
- Reading: at least 1 s and about 0.25 to 0.3 s a word; the `bbc-vertical` caption profile is 25 characters a line, 180 words a minute, a 2-frame gap between cues.
- Snap junctions with `floor(t × fps + 1e-4) / fps`: `plan/schema.py frame_snap` and `frame_window` (half-open `[in, out)`) place every overlay and behind-text window on whole frames; segments are whole frames already.
- Measure beats and onsets with librosa and shot changes with PySceneDetect's adaptive detector; never force a cut onto a beat if it hurts speech.
- Every cut has a reason: remove a pause, change evidence, start a new idea, reveal a result, shift energy. The cut vocabulary and when to use each is in `pacing.yaml`.
- Review once with the sound off and once with the picture hidden: each story should still make sense.
- When speech onsets, scene changes and music beats disagree, cut on the narrative boundary.

**Captions and text animation (13)**
- Families and when to use them are techniques in `library/techniques/caption.yaml`; animations are in `text_animations.yaml`.
- Masked rises and per-word reveals need overflow padding for descenders and Telugu vowel marks.
- Per-letter motion only on short emphasis text, never on running captions. Scramble locks each glyph cell's width.
- Captions sit in a stable lower-middle zone from platform data, move only between stable positions (hysteresis about 70 px, no chasing the head), and the whole animated box is checked over time, not just its first frame.
- Text in front of the speaker only when the word must win; never over eyes, mouth or a key hand action. Products, props and charts are obstacle boxes: label beside them or use a pointer.
- No dangling article or conjunction at a line end. Shrink an unusually wide all-caps word rather than letting it spill.
- Telugu: never split code points; keep words whole or split at grapheme clusters.
- Animations are a pure function of time with fixed seeds; overflow is tested on the real box, not alpha bounds alone (`text-clipped-inside-its-box`, not built).

**Motion (16.5)**
- Every move has a reason: focus, reveal, emphasis, continuity or space.
- Camera and overlays share one projection; tracked overlays use hysteresis and smoothing.
- Eased curves, not linear, unless the mechanical feel is the point.
- Keep one stable anchor (face, object or headline) during complex animation.

**Sound (17)**
- Event-to-sound mapping and when not to use it: `library/playbook/sfx_cues.yaml`.
- Sync the transient to the meaningful frame (contact, whip peak, marker landing), not the start of the animation.
- Short fades and clean handles; a looped room-tone bed under edits (`plan/sound.py`, `render/graph.py`).
- Duck music under speech, restore it between phrases.
- Calibrate each SFX pack by measured role and peak; wyzowl measured about 24 dB quieter than crisp.
- Check loudness with a meter against the platform target (`loudness` check), never from the waveform peak. -14 LUFS is a reference to validate per platform.
- A post-mix speech-recognition round trip catches slipped cuts (`qa/drift.py`).
- Keep source, licence and gain calibration for every SFX file (`sfx/kit.json`).
