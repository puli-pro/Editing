# Speech drives the edit: steps 1 to 5 and the creator's refinements (2026-12-20)

The creator asked for spoken words to be a creative asset, not a transcript that becomes captions: their size, place
and use should change with what is said, as in the four reference reels they chose (`projects/videos`, studied in
`refs/talk-*`). The study, the gap audit and the full architecture are in "Speech as a creative asset" (`docs/speech-as-a-creative-asset-2026-12-20.md`).
This note records what was built from it, step by step; each "Checked" list is as of its day.

**Current rules (2026-12-26), where they differ from the steps below:** every confident phrase is set, large or as a
quiet line ("Speech design is the caption system", at the end); at most 2, 3 or 4 designs in 10 s with 0.3 s between
them; one confident design is enough in a clip of six phrases or fewer; a design stays whole long enough to be read;
how words enter, leave and are inked comes from the reel's mood (`docs/art-direction-2026-12-24.md`). The grammar file
`library/playbook/speech_grammar.yaml` holds the live numbers.

## What the references do, in one paragraph

The phrase (a breath group of two to seven words) is the unit of design. The references set one word per phrase three to five
times larger than the rest (we let the scene decide how many, see 2026-12-26 below); the other words stay, small, as one lockup round it. The hero's face follows the meaning
(handwriting for writing, an italic for feeling, a heavy grotesque for a claim). Each phrase finds its own place in the
free space of that moment (over the head, beside the face, on the chest), and the place keeps moving. Each word appears
when it is said; the lockup clears as the next thought starts.

## Step 1: hearing and the Phrase Map

- `plan/prosody.py` (version 2) adds, per word and still numpy only: pitch (autocorrelation, Hz) and its distance from
  the speaker's own median in semitones (`pitch_peak` at +2.5 st), the pitch slope inside the word (a rise or fall),
  `pause_after`, and `lengthened` (a word held far longer than its letters need). `plan build` re-measures an older file.
- `plan/phrases.py` (`reels phrases <slug>`) writes `analysis/phrases.json` and `phrases.md`:
  - breath groups over the kept words, never across a Story Graph idea, a sentence end or a real pause; a run longer
    than a glance splits where the speaker breathes, never after a grammar word; a parallel ("gang lo okadu, gang tho
    okadu") splits into its limbs; a phrase too quick to read joins its neighbour inside the same idea
  - each word's tier: `hero` (what it turns on: one word or more, scored from the story's emphasis, numbers, glossary names, the
    caption picks, the meaning layer, stress, pitch, lengthening, a pause before), `support`, `whisper` (grammar words,
    kept small) or `drop` (fillers); `hero_words` lists every large word
  - `form` (question, number, name, list, parallel, repetition, sound word, drawn out, aside, callback, payoff, quote),
    meaning `tags` (writing, tender, warning), `feeling`, `job` (the idea's role)
  - a corrected slip or a phrase with an unsure word gets no hero; Claude reviews the draft and sets `status: reviewed`,
    which is never overwritten
- All the words, lists and weights are data in `library/playbook/speech_grammar.yaml`.

Correction to the gap audit: the ingest language probe already returns `hi-en` for Hindi speech. The gap that remains is
downstream (Hindi has no caption format of its own and the ASR on the Hindi reference was poor), not the probe.

## Step 2: lockups and placement

- `plan/speech_design.py` (`reels speech <slug> [--apply]`) decides per phrase:
  - voice: the first rule in `voices` that matches (writing takes the `note` face, a payoff the `punch` face in the
    accent, a hook the `hook` face), using the reel's own type system (`style.captions.fonts`, render/fonts.py)
  - size: the hero's ideal size from its job (payoff and hook largest, an aside smallest), small words a third of it
  - place: the preference order for its form or job, the room each place leaves around the face zone (hair and margin
    included) on the OUTPUT frame while the phrase is said (the render's own crop), clear of gesturing hands and every
    other graphic, inside the safe zone; never the same place three phrases running (the band takes the third instead)
  - typesetting: real advance widths from each font file (fontTools); two arrangements, `stack` (lead above flush
    left, tail below flush right) and `side` (small words in a column hung from the hero's cap line or standing on its
    baseline) for wide, short rooms; a mixed-script line carries a face for each script
  - the band, with the reason, when the phrase has no hero, is a slip, holds an unsure word, is under 0.7 s, sits under
    a full-frame picture or in a composed layout, has no face measured while a person is in the reel, or fits nowhere
- `--apply` writes the `speech_design` block (`source: manual` keeps the creator's) and one overlay insert per designed
  phrase: `source: "speech"`, template `speech-lockup`, canvas sized to the typeset lockup, every word timed by its
  word ID. `plan build` runs it last in each round; visuals, pacing and layouts ignore speech inserts, wordplay is off
  while speech design is on, and the running captions step aside under every lockup in any display mode.
- `hyperframes/templates/speech-lockup` + `render/lockup_html.py`: each word arrives out of a slight blur on its own
  onset, the hero rises further (a payoff slams from 1.12x, a drawn-out word opens its letter spacing), grammar words
  settle dimmer, the lockup lifts away at the end. `reels insert <slug> say-pNNN` builds the file.
- QA: a `speech design` row (designed share, a third phrase in one place) and the release checklist item
  `speech-designed`. `plan validate` checks the block and each speech insert.

## Checked

- 21 unit tests in `tests/test_speech_design.py`; the whole suite passes.
- Still pages at 9:16 over real frames cropped as the plan frames them (story-sample-18, two-tutorials). Two faults found
  and fixed there: Latin words in a Telugu-face line fell back to the browser's default face, and a lockup landed on a
  forehead where no face had been measured (a missing measurement is now never treated as free space).
- No video was rendered.

## Step 3: depth (text behind the head, a word split around it)

The grammar's `depth` and `split` blocks (`library/playbook/speech_grammar.yaml`) say when; `plan/speech_design.py` decides.

- **Behind the head** (`place: behind`, `mode: behind`, full 1080x1920 canvas, the render's person matte puts the
  speaker in front). Only the hero goes behind; the caption band keeps the sentence running under it (the references'
  "LOOK THE SAME." look), because a small word half hidden by hair is a word lost. It is used for the strongest line of
  a stretch (`jobs: hook, payoff, turn`) or to rescue a strong hero on a close-up with no room off the face, and only
  when: a matte model is on disk (`engine`: MediaPipe on the CPU first, so the GPU stays free, else RVM), the plan's
  `speech_design.depth` is not false, the phrase sits in one shot at 1.05x or wider, nothing else is on screen, and the
  last behind moment was at least `every_s` (8 s) earlier. The fit looks for the largest hero whose base the head cuts
  into by about `target_overlap` (16%) while `min_visible` (78%) of its ink stays readable; visibility is counted on a
  grid against a silhouette built from each measured face (head and hair, neck, shoulders). The word drifts 4% larger
  over its window, so it reads as a layer of the room.
- **Split around the head** (`place: around_head`, lockup `split`): a drawn-out one-word hero ("Sooo") is cut at a
  grapheme boundary (a Telugu conjunct never splits) and set as two graphics either side of the head at eye level,
  each parting outward from it; both halves stay off the face zone. A phrase with support words is never split.

## Step 4: kinetic forms and sound on the hero

- `kinetic` rules in the grammar, first match wins: a whole number **counts up** to its value as it is said, then the
  number as written ("₹4,900", grouping and all) takes over; a list item lands as a **chip** in the reel's colour (the
  tab's padding is counted when the lockup is typeset); words about writing are **written on** left to right, then
  underlined; a word said again keeps two **echoes** stacked behind it; a sound word lands with a **jolt**. A form the
  phrase does not earn is never used (`1.5x` is not counted).
- `sound` rules: one action sound on the hero's word (`land` for a payoff or turn, `hit` for a sound word, `tick` for a
  count, `write` for a written word, `swell` for depth), never two within `gap_s` (4 s). The lockup itself makes no
  entry pop (`plan/sound.py` family `speech`), so a run of designed phrases never becomes a string of pops; the kit
  roles each kind maps to are in `ACTION_SOUND`.

## Checked (steps 3 and 4)

- 27 unit tests in `tests/test_speech_design.py` (6 new: behind placement and its budgets, the split, kinetic choice,
  sound spacing and wiring, each form on the page); the whole suite passes (1164).
- Still pages over real frames with a real MediaPipe matte of each frame (two-tutorials): "5%" and "SETTINGS" behind
  the head, 86% and 79% of each word visible by the real matte (QA fails under 70%). That review changed the design
  twice: the first silhouette was 8-15 points too optimistic (hair now rises 0.6 of the face height), and small words
  set under the hero vanished behind the face (only the hero goes behind now).
- Each kinetic form drawn mid-entrance and settled by the real builder. The review moved the echoes from above the word
  (they ran into the lead line) to behind it, and let the written number replace the counter when it lands.
- On story-sample-18 nothing goes behind: its close-ups fill the frame (face boxes ~1000 px wide), so there is no
  headroom. That is the honest answer; the band carries those phrases.
- No video was rendered.

## The creator's refinements (A to D)

The engine designs the sequence as one editorial composition and optimises for the quality of the whole edit, not the
number of designed moments.

- **A. Emphasis has a shape** (`plan/phrases.py` `_shape`, grammar `emphasis`): `hero`, `pair`, `unit` (a number with its unit, a
  name of several words), `several` (three or more), `line` (every word, the accent on the last full one) or `none`.
  How many words go large is not fixed: the rules are under 2026-12-26 below.
- **B. Intent first, treatment second**: the Phrase Map records the intent (job, feeling, tags and a `delivery` of
  soft, even or loud) and nothing about type. `treatments` in the grammar choose the type from that intent AND the
  context: the reel's energy (the creator's preset, else measured pace and stress), the delivery, the shot (close,
  medium, wide, from the face) and the arc (build, peak, after, flat). A peak slams in an energetic reel and becomes a
  firm serif in a calm one or when it was said quietly; conviction takes the accent only when it was said with force.
- **C. Fall back gracefully**: every design carries a `confidence`, the lowest of the transcript's confidence in its
  words, the share of the phrase a face was measured over, and the room the fit had, times 0.92 for an unreviewed
  Phrase Map. Under 0.55 the phrase goes back to the captions with the reason. Fewer than two confident designs in the
  reel (one, in a clip of six phrases or fewer) and speech design steps aside (`speech_design.stood_aside`): no lockups, no picture changes, word play back.
  Quiet lines still run (2026-12-24).
- **D. The sequence**: `arcs` finds each idea's peak (its most strongly delivered phrase) and the build before it;
  the hero's ideal size rises through the build (72% to 92%) and the peak is full size. One type system (at most two
  hero faces; a rarer face takes the kept face of its own weight), each kinetic form at most twice and never twice
  running. Then `compose` keeps the most valuable designs first (peaks, the hook) under a budget per 10 s by energy
  (2, 3, 4 since 2026-12-24; 1, 2, 3 before), with 0.3 s of band captions between designs (0.6 before), drops a build that would outsize its peak, and never lets
  two designs run in the same place and arrangement. `speech_design.sequence: false` turns the pass off.

## Step 5: the picture listens too (`plan/speech_cuts.py`)

Written by `reels speech --apply` after the lockups, through existing engines only:

- **Punch on the peak**: segment `keyframes` anchored on the hero's word (flat to the word, an expo punch to 1.05,
  1.08 or 1.12 by energy, settling to 60% of it by the phrase's end), never on a creator's segment, a shot already past
  1.05x, a shot with a word behind the head, or within 12 s of the last punch. The punched phrase's lockup drops its
  slam (one primary motion per beat), and the shot keeps its timing whole (its keys are on its words).
- **Hold the landing**: a peak followed by 0.35 s or more of silence keeps it when pause tightening is on.
- **Reaction beat**: a peak or punchline that ends a cut keeps the speaker 300 ms longer when the take has the silence
  and the next cut does not use it.
- Every change is recorded on the segment (`speech_cut.was`), so a re-run restores the creator's values first.

## Checked (refinements and step 5)

- 37 unit tests in `tests/test_speech_design.py` (10 new); the whole suite passes (1174).
- Both test reels end to end on a copy of each plan (nothing in the projects changed): the copies validate with no new
  errors. two-tutorials keeps its 3 designs (high energy, peak at "settings") and gets no punch, honestly: one peak
  shot is at 1.16x and the other has its word behind the head. story-sample-18's close-ups leave one placeable phrase,
  so speech design steps aside there and the reel stays as it was.
- Still pages of a pair ("BOUGHT this STORE") and a whole line ("YOU'RE FIRED", accent on the last word).
- A fix found on the way: the Phrase Map's order check rejected a reel cut from two takes; it now checks overlaps only.
- No video was rendered.

## Typography around the speech (2026-12-21)

The caption band that carries every undesigned phrase gained what the creator's typography checklist found missing:
card exits (a card followed by a pause leaves with its motion's exit), stroke, shadow and background treatments as a
library (`library/creative/text_treatments.yaml`), text on motion paths (insert moves `arc-in`, `swoop-up`,
`orbit-drift`, `exit-arc`) and text attached to the speaker's head (`"follow": "face"`). Speech lockups keep their own
builder (`render/lockup_html.py`); behind-the-head text never moves or follows, because its matte is frame-exact.
Full audit of the 13 features: `docs/typography-2026-12-21.md`.

## Speech design is the caption system (2026-12-21)

- **Quiet lines** (`speech_design.quiet_lines`, grammar `quiet`): a phrase the sequence rests on is set as one small
  line in the caption band, hero in the reel's hero face at 96 px (down to 56), the rest small, no accent or slam. A
  phrase with no hero is set evenly. When a face, a gesturing hand or a graphic holds the band, the line takes the free
  spot nearest to it (within 260 px); with none, plain captions carry it.
- **Plain captions** keep only unsure words, corrected slips, moments another picture owns, a phrase with no free
  room, and a reel speech design stood aside from. Words set by a lockup never repeat in them.
- **Framed cards**: the card is the subject. Type uses the ground around it, never the film, and never goes behind a
  head there. A square card gives up 170 px of height for that.
- **Travel** (grammar `travel`): a lockup anchored to the head may ride it (`follow: face`); others may arrive on a path.

## Reading time, hero words and the reel's mood (2026-12-24)

- `settle` keeps a design whole 0.75 s after its last word starts (0.45 s for a quiet line). It holds over the next
  phrase until something needs the place (a tail of at most 900 ms); when it cannot, later words arrive up to 0.25 s early.
- Light words ("anyone", "ippudu", "sir") yield to the full word they lean on unless the Story Graph names them. What
  follows a "not", a joined word and the last full word of an English phrase count for more. A phrase never opens on a
  Telugu or Hindi case word, and a line never breaks after "way" or before "them".
- Faces are read per shot (`faces_seen`), so a face in the next shot neither blocks a line nor vouches for it.
- Word entrance, exit, hero ink and colours come from `style.art`; each phrase leans the reel's mood its own way.
- The rupee sign is drawn by hand to match the face, since no bundled font has it.

## How many words go large (creator, 2026-12-26)

The creator's rule: only what matters is large, but there is no fixed number. It can be one word, several or all of
them, by context, hierarchy, importance and the scene, and the composition stays balanced, engaging and easy to read.
The numbers are data in the grammar's `emphasis` block.

- **Importance**: every confident word has a `weight`. A word goes large when it weighs at least `near` (0.85) of the
  strongest one. Names and numbers with their unit go large whole. Distance between two large words no longer matters.
- **The scene moves that bar** (`scene`): loud delivery, a list, a parallel, a hook, a payoff or conviction lets more
  words in; calm or soft delivery keeps fewer.
- **The whole line** is large when it is a very short complete sentence ("Absolutely not"), a payoff, quote or
  punchline that is short or said loud, or a sentence whose words nearly all matter.
- **Hierarchy**: words between two large ones stay small, on their own line (`stacked`) or on one baseline (`inline`).
- **Balance**: large words share the space, so more of them plan for a smaller size (`presence`, floor `many_min_px`).
  When they still crowd each other (`room_share`), the lightest one steps down, but only if the rest grow by a quarter
  (`room_gain`). In a Phrase Map Claude has reviewed, a word steps down only when the words do not fit at all.
- **By hand**: list the words in `hero_words`, give them tier `hero`, and set `emphasis`.
- Unsure words and corrected slips are still never picked as the word a phrase turns on.
- Fixed on the way: the unaccented words of a whole large line lost their entrance and never appeared on screen.

## Not built yet (later steps)

- Reaction shots from another take, and OCR of a reference's on-screen words (`reels refs analyze` v2).
- The matte at render time is still per window.
- Pictures per noun, idiom cutaways and a multiplied speaker (the study's step 4), beyond the count, chip, write, echo and
  shake forms.
- A draft with the 2026-12-24 and 2026-12-26 changes has not been rendered or watched.
