# Speech drives the edit: steps 1 and 2 (2026-12-20)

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

## Not built yet (later steps)

- Text behind the head as a speech place (`behind`, needs the person matte at render; the yaml lists it, the composer
  does not use it yet) and a split lockup around the head for a drawn-out word.
- Kinetic forms per phrase form (count-up for numbers, chips for a list, a written-on stroke for writing), sound on the
  hero, cut and punch decisions driven by the Phrase Map, reaction shots, and OCR of a reference's on-screen words.
- On tight close-ups most phrases stay in the band: there is no free room off the face. The references are mostly
  medium shots; behind-the-head text is the answer for close-ups.
