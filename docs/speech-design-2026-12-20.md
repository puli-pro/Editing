# Speech drives the edit: steps 1 to 4 (2026-12-20)

The creator asked for spoken words to be a creative asset, not a transcript that becomes captions: their size, place
and use should change with what is said, as in the four reference reels they chose (`projects/videos`, studied in
`refs/talk-*`). The study, the gap audit and the full architecture are in the Claude Doc "Speech as a creative asset".
This note records what steps 1 and 2 of that architecture built, and what they leave for later steps.

## What the references do, in one paragraph

The phrase (a breath group of two to seven words) is the unit of design. One hero word per phrase is set three to five
times larger than the rest; the other words stay, small, as one lockup round it. The hero's face follows the meaning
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
  - each word's tier: `hero` (the one word it turns on, scored from the story's emphasis, numbers, glossary names, the
    caption picks, the meaning layer, stress, pitch, lengthening, a pause before), `support`, `whisper` (grammar words,
    kept small) or `drop` (fillers); a two-word name is one hero (`hero_words`)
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

## Not built yet (later steps)

- Cut and punch decisions driven by the Phrase Map, reaction shots, and OCR of a reference's on-screen words.
- The matte at render time is still per window; a lockup behind the head has not been rendered through it yet.
