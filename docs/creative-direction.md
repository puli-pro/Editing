# Creative direction: the look every final export aims for

**Primary creative reference: https://santoshclaudeskill.pages.dev/** ("Editor Skill" by Santosh, @mp4santosh).
Set by the creator on 2026-11-30: the finished reels from this pipeline should follow its editing style, visual
aesthetic and presentation. It is a paid product's page: we study it for taste, we never copy its code, assets,
footage or exact designs ("inspired by, never a copy", as the page itself says of references).

Read this before choosing a look, writing a preset, building an insert template or reviewing a demo.

## What the reference does (studied 2026-11-30: page text, CSS tokens, frames of its example edits)

| Area | Reference | How we do it |
|---|---|---|
| Captions | SF Pro, 2 words at a time, small, white, sentence case, no heavy outline | `editorial` preset: Inter SemiBold (SF Pro is Apple-licensed), 1-2 words, `as-spoken`, soft shadow, `#F4F4F5` |
| Accent | one purple beat when the point lands; brand `#491AB1`, light `#7B5CFF` | one accent beat, but the hue is measured per video (`reels look`): a theme accent for captions plus a deep tone for chips, cards and numerals; purple only when the brief asks for it (`brand_colors`) |
| Big type | giant bold words and numbers behind the speaker's head ("Claude Editing", most used look) | built (Phase 7): `behind` inserts with the `behind-word` template, matted with RVM; one short word, on a 1.0x shot |
| Full-screen cards | light grey paper, black bold lowercase word, small purple sparkles; "editorial serif moments" | `hook-card`, `section-card` (paper tinted to the footage, Instrument Serif italic for one word, speaker in a circle), `chapter-card` (speaker blurred behind), `ui-steps` (themed surface) |
| Spec chips | numbers flying in as chips while talking ("30fps", purple tile) | `spec-chip`, plus props that move on their word (`prop-meter`, `prop-toggles`, `prop-tap`) |
| Pacing | "cut every pause and breath", "graphics land on the word" | word-ID cuts and inserts already land on words; `editorial` pause cuts at 120-200 ms |
| Zoom | "Zoom in 104%" | Revision 6 replaced the copy: 1.00 baseline, slow push ≤ 1.12 on the hook, punch 1.18-1.22 on topic shifts; micro-zooms read as wobble on a locked shot |
| Sound | "music 18 dB under the voice", "a sound on every move" | Phase 6 (SFX cue sheet, music gate, mix at -18 dB) |
| Workflow | send 3-4 loved reels, it learns the taste; nothing exports without your OK | Reference Intelligence (Phase 5) + approval gate (Phase 1-3): same idea, already ours |
| Page system | background `#0B0B0C`, text `#F4F4F5` / 66% / 42%, SF Pro 600 with tight tracking, SF Mono labels, ease `cubic-bezier(.22,1,.36,1)` | use these tokens in insert templates and any review page |

## What the 3 reference cards added (library/refs/santosh-*.md)

- Hook: one uncut opening shot carried by one-word caps cards beside the face (LOOK / THE / SAME), last word larger.
- Body: each claim backed by a full-screen paper-grey card with one purple accent, then a hard cut back to the face, about 2.5 s shots.
- Captions: two layers: big caps hook words vs small sentence-case running captions with one tinted key word.

## Rules for our output

1. **Our hard rules win over the reference.** Its signature look puts big type "over my face"; ours never puts an
   insert or caption on a face. Big type goes behind the head (Phase 7 matte) or on a full-screen card. When a
   graphic needs the whole frame, the speaker moves into a shaped window of their own in the free space (rounded,
   circle, pill or arch; `ui-steps` data `speaker`), sharp, never hidden under the card (creator, 2026-12-10).
   A reference gives layout, never paint: its colours and surfaces stay with that video (Revision 6).
2. Captions stay inside the platform safe zone and pass QA contrast; the accent (whatever hue the footage gets) must read at 4.5:1 and as a colour, not a paler white.
3. Licence-clean only: OFL or Apache fonts (the 16 faces in `fonts/catalog.yaml`), our own templates, no assets from the
   reference site in the repo or in any output.
4. Telugu and English captions share one weight and colour system (each voice pairs a Latin and a Telugu face, scaled to stand equally tall).
5. Restraint: one bold idea per beat, one accent colour, a graphic only when a word earns it.

## Gaps between our output today and the reference (tracked in docs/phases.md)

Closed since Phase 5: title and section cards, breadcrumb and spec chip, caption suppression and docking, music at
-18 dB and a sound on every move, text behind the head, adaptive theme, devices. Open (candidate techniques in
`library/techniques/`): floating cards around the head, lock-screen demo, loop ending. Closed since: condensed display
faces (Anton, Bebas Neue), whip transitions (2026-12-20) and the waveform (Phase 16.5).

## Adaptive, never fixed (creator's direction, 2026-12-02)

The effects and graphics that hold or touch the speaker's video must feel like one composition. Shape, layout,
proportion, motion, transition, colour and type are **chosen per video** from its subject, motion, words and colour.
Examples the creator gives are principles to generalise, not specs to copy. Where code makes a creative choice, it
measures or scores; it does not pick a constant:

| Choice | Decided by |
|---|---|
| Type, word motion, hero ink, transitions | `reels style` art direction: the video's place on six mood axes, and the nearest entries of the creative library (`docs/art-direction-2026-12-24.md`) |
| Which spoken words are large, and where | `reels phrases` and `reels speech`: the word each phrase turns on, set in the free space of that moment (`docs/speech-design-2026-12-20.md`) |
| Theme colour, deep tone, card surface, ink | `reels look`, with the mood's own pull on the hue (`style.art.palette`): candidate hues around the wheel scored for contrast on the caption band, distance from the subject's own colours, and harmony with the footage temperature (cool footage → warm accent and the reverse). A brand colour in the brief or preset is a preference, not an override |
| Placement and framing (Phase 17) | Eyes on a configurable eye-line (default 35.5%), the window follows the speaker; captions and graphics are placed from the detected faces, eyes and hands in each frame, with one obstacle list (`docs/phase-17-compositor-audit.md`) |
| Vignette and grade | `reels look`: a bounded vignette only when the frame edges are as bright as the subject (flat light pulls the eye nowhere); a gentle lift or calm, never a "look" filter |
| Key-word treatment in captions | the script: an italic serif accent word for Latin text (English, Tenglish), a colour accent for Telugu script (no italic Telugu face exists); a tag (boxed label) only for a warning beat |
| Which picture or device appears | the Visual Plan (`reels visuals`, inside `reels plan build`): what each idea needs (from the Story Graph and `semantics.json`: a number of steps, a setting toggled, a battery draining, a follow ask), matched to `library/capabilities.yaml` and allowed by the Compatibility Engine; `reels devices` reports the cue words |
| The overall look (preset, caption words and motion, rhythm, zoom cap, sound level) | `reels style`: from the format and pacing mode the content earns, the speaker's pace, the script, the source resolution and the brief |
| Where it sits | the face rule and the free space (`free_spot`), each template's natural zone (above the head, chest, caption band, full card) |
| Transition at a jump | what the cut means and the reel's mood (`reels pacing`, 20 in `library/creative/transitions.yaml`), within a budget; by default the beat: an eased glide on continuous speech, a hard cut on a jump, a flash of the theme colour into a new chapter |

## Reference Intelligence v2: the technique library (2026-12-02)

The aim: every reference makes the system's creative vocabulary bigger and better ranked, and every new reel draws
only what it needs from it. Descriptions alone do not improve editing, so knowledge is stored as data:

1. **Techniques** (`library/techniques/*.yaml`, 69 at start): one reusable decision each, with the profile signals
   that make it relevant, what rules it out, an exclusive slot, a density cost, how the pipeline applies it, what a
   frame review must see, what it pairs with, conflicts with or requires, and evidence. Validation refuses a
   technique without evidence, with an unknown signal, or whose template, moment, transition or preset key does
   not exist. Seeded from everything learned since Phase 1: the Santosh site and three reference cards, the
   creator's own hand edit, the creator's notes, our art reviews and measurements.
2. **Evidence that compounds**: `reels refs analyze` measures a reference (hard cuts, soft visual changes,
   cutaway share, pacing, loudness, tempo, palette); the ref-analyst links what it sees to technique ids on the
   card; `reels refs extract` turns both into evidence rows. One vote per source, capped, so fifty references
   rank techniques by how widely and how strongly they are seen. Ideas that match no technique queue in
   `library/techniques/inbox.md` to be written up.
3. **Profile** (`reels profile`): the new video as measured signals: content (list, steps, question hook, levels
   spoken, asks), speech (pace, pauses, music bed), footage (close-up, flat light, backdrop) and intent.
4. **Selection** (`reels techniques select`): relevance gates (all/any/avoid), then evidence, specificity, pairs,
   outcome history and proven status rank; one technique per slot; conflicts and requirements resolved; a density
   budget of about one unit per 6 s keeps restraint. Core craft (seamless audio, nothing on the face, one key word)
   is always in. On the creator's footage the recipe rebuilds the creator's own edit.
5. **Suitability** (`reels techniques check`): does the plan carry the recipe, does the combination conflict, is it
   too dense, one ask, a bookend that returns, accent contrast; and a visual checklist from each used technique's
   `verify` lines that the frame review must confirm in the frames.
6. **Outcomes** (`reels learn`, `reels techniques rate`): manual corrections and explicit ratings (the creator's or
   the frame review's) move the ranking, shrunk for few outcomes and capped at +-25%; "kept" alone is not success.

### The Creative Compatibility Engine (2026-12-02)

Retrieving five popular effects is not editing. Selection judges the combination against the input video, not the
reference's style: each technique has a character (energy, attention, register); the profile gives the video's
target energy and registers (from speech pace, footage motion, picture-led or faceless video, content). Techniques
too loud or too quiet for the footage are filtered; one attention-taker per role and a cap for the length keep the
hierarchy clear; camera moves must agree in energy; combinations seen together in references or rated coherent are
preferred, ones rated as clashing are blocked; what the video demands outranks what is merely popular. Every choice
and rejection is logged with its stage and reason.

Generalisation check (unseen clips, before merging): the NASA story (fast, wide shot) and the calm Telugu story get
no number header, chapter cards, recap or UI demo; the same "reveal" cue gets a snap on the energetic clip and a slow
lean-in on the calm one; a cinematic, faceless profile gets the cinematic techniques and no talking-head rules; the
creator's list reel still gets its hand-edit recipe. Pinned by a unit test.

### Creative atoms and the relation graph (Phase 12)

References stay whole; their reusable elements are extracted as recipe atoms (`library/recipes/`, linked by
`source_reference_id`) with parameters, timestamps, characteristics and provenance. Techniques and recipes are
joined by a typed relation graph (`library/relations.json`: complements, conflicts, requires, alternative,
co_occurs) scored per dimension (pacing, typography, transition, sound, visual, emotion) with confidence, evidence
and a basis that separates validated, observed, curated and predicted. `reels techniques blueprint` turns the
recipe for a video into an editing blueprint. Model: `docs/creative-intelligence-schema.md`.

### Kinetic text animations and script safety (Phase 13)

Twenty kinetic typography animations (`library/techniques/text_animations.yaml`, shared `slot: text.animation`)
let the Compatibility Engine choose one text-motion treatment matched to the video's energy, register, and
script (`latin_only` signal from `reels profile`): 8 core built treatments render through one parameterised template
(`hyperframes/templates/kinetic-text/`, matched per `apply.insert_effect` and triggered via `library/devices.yaml` +
`reels devices`), while 12 `candidate` ideas stay excluded unless `--include-candidates` is passed. Character-splitting
and letter-spacing effects (`typewriter`, `tracking-expand`) are blocked on Telugu script (`te-mixed`, `te-script`) so
conjuncts never break.

### References store decisions, not tags

A card links techniques with when (`at`), the frames that show it, why the editor did it there (`reason`), what it
was composed with (`with`) and the footage it suits (`applies_when`). `reels refs extract` keeps all of it: evidence
rows carry time, frames, reason and conditions; relations (used together, same moment) go to `combinations.json`.
The creator's described "Reference Reel #001" (20 s luxury real estate) seeded seven cinematic techniques
(`cinematic.yaml`); adding its media to `refs/` will measure them.

## Words and position carry the edit (creator, 2026-12-13)

- A named thing is designed, not only subtitled: it goes up large as it is said, when the face holds the screen. Since
  2026-12-20 this holds for every phrase (Speech Design), not only for names.
- The speaker is not locked: they slide aside, stand cut out under a headline, or step into a window below a diagram,
  then return to full frame. Eyes land on a set line in every composition.
- Every move is a row in `library/compositions.yaml` tied to a technique, so the Compatibility Engine decides per video.
- Readability wins over the move: a graphic under half size or over the face rejects the composition.

## What the creator's own edit teaches (my-first-reel/raw/My_Editing_ideas_on_original_video.mp4, studied 2026-12-02)

The creator edited the same footage by hand. Principles drawn from it (not a template; each became an adaptive
device in `library/devices.yaml`):

1. **A topic header holds the promise.** The hook's number and noun ("3 SETTINGS") stay pinned above the head in the
   intro and return at the end: a bookend that tells the viewer where they are.
2. **Kinetic words swap on the spoken word.** "mee daggara VIVO / REDMI": a small serif lead with one big word that
   changes each time a new name is said. Names and brands land on screen exactly when spoken.
3. **Chapters are announced, then tracked.** A chapter card (speaker blurred behind, "Step" in serif, a big numeral
   in the theme colour, progress pills 01 02 03, a spaced label), then a quiet breadcrumb ("01 // LOUDER SOUND") for
   the rest of the chapter.
4. **Props make the words visible.** A volume slider fills to 100% on "volume full", a waveform when sound is heard,
   a battery drains from 80% to 19%, Wi-Fi and Bluetooth tiles switch off with a slash, like and save buttons fill
   when asked. Each prop sits on the chest, never the face, and moves on its word.
5. **Show the steps, do not just say them.** A themed full-screen surface holds a UI panel (settings rows, a search
   field, a toggle) and a cursor performs each spoken step on its word. The running captions move up and become the
   panel's heading instead of vanishing.
6. **Social proof is a little interaction.** A profile pill with the handle; a cursor taps Follow and it becomes
   "Following ✓".
7. **A recap closes the list.** Checked items stack one by one at the end, then the topic header returns.
8. **One theme colour carries everything.** Numerals, chips, toggles, the card surface and the caption accent share
   one hue, picked against cool grey footage (orange there) and graded with a vignette so the face leads.
9. **Type has roles.** A heavy condensed display for headers and numerals, a clean sans for UI and captions, an
   italic serif for the one emphasised word, a spaced mono-like label for breadcrumbs.
10. **Transitions belong to the story.** Cards enter with a blur from the speaker, chapters change with a flash or a
    whip of the theme colour, continuous speech never shows a seam.
