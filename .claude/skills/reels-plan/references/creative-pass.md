# Creative pass: plan the reel a viewer keeps watching

Do this with the cut, not after it. The target look is `docs/creative-direction.md` (the Santosh reference).
Every choice gets a reason in plan.md. The hard rules still win: nothing on a face, captions in the safe zone.

## 1. Hook: the first second decides the scroll
- Something to read inside 1 s: a `hook-card` (mode card, 0.8-1.2 s) or the first caption. QA checks this.
- The hook line states the payoff, ideally with a number or a concrete claim ("3 settings for every phone"),
  in the creator's words or a faithful compression of them. Never promise what the reel does not deliver.
- The face by 1.5 s at the latest: a card longer than that delays the person viewers came for
  (face in the first 3 s measurably lifts 10-second retention; docs/plan.md).
- Put the strongest line first if a later take says the promise better than the opening.

## 2. Length and structure
- Tips and explainers: aim for 30-45 s. Cut repeats, warm-ups ("so guys today"), and any ask that comes before
  the payoff (a mid-reel "follow first" is where people leave). Respect the brief's `target_seconds`.
- Numbered content: one `section-card` per item at its first word (0.7-1.2 s), with the item's name in 1-3 words
  and one word in the serif (`--emph`). This is the reference's "light board when numbers are spoken".
- End on the payoff or one ask (`follow-cta`, compact beside a close-up). One ask, not two.

## 3. Rhythm
- Tightening is on in `editorial`: pauses over 220 ms are cut to about 90 ms and jump cuts alternate zoom
  (automatic; off on music beds; a segment can set `"tighten": false` to keep a dramatic pause).
- Something changes at least every hold limit (6 s in editorial): a punch-in on an idea change, a card, a cut.
  QA's `retention` line reports the longest unchanged stretch.

## 4. Captions: one key word per card
- `editorial` tints one key word per card: numbers, names, the tech term. If the automatic pick is wrong or a
  card's real point is another word, list the word IDs in `captions.emphasis` (from `reels captions`).
- Keep captions sentence case, 1-2 words. Fix misheard words first (step 9); a tinted typo is worse.

## 4b. Moments: direct the beats, every channel together
A human editor choreographs: on "can I tell you a secret?" the music drops out, the picture eases closer, sounds go
quiet and the type softens, at once. Run `uv run reels moments <slug>` (cue words in English, Telugu and Tenglish,
questions, numbers, asks; it reads your caption fixes), then choose the few that carry the reel (about one a
minute plus the numbered items) and add them to `moments` with a reason. Types and their full recipes:
`library/moments.yaml` (secret, reveal, question, warning, number, ask, pause). Override a channel only when the
moment asks for it (`"zoom": {"kind": "snap", "to": 1.15}`). A moment that keeps its pause (secret, pause) switches
tightening off for its segment.

## 4c. Seams and motion
- Cuts on continuous speech change only the picture; the audio is never touched. Zoom changes there glide (0.33 s
  eased). Use `"transition": "cut"` on a segment only where a snap adds energy (a punchline, a reveal).
- Cards keep the speaker on screen: set `"pip": true` on hook and section cards (a ringed circle that shrinks in and
  grows back); cards may then run up to 4 s. Use a full cutaway (no pip) only for a deliberate breath.
- The look adapts: `editorial` measures the footage (`uv run reels look <slug>`): accent against what is behind the
  captions, halo when white text would not read, card paper to the footage's temperature, a gentle grade.

## 5. Sound
- The voice comes first: it is cleaned (high-pass, compression, de-ess), sounds duck under it, and a card's whoosh
  peaks before the word it introduces, never on it. Moments add their own sounds (a lift into a reveal, a hit on it)
  and silence the rest (a secret, a question). Add an explicit `sfx` cue only where a word lands a point and no
  moment covers it. Never on plain cuts, never two in 120 ms.
- Music only from `music/` with a licence row; most creators add it in the app instead.

## 6. Before handing over
`reels plan validate` (pacing, tightening saved, emphasis IDs), draft, `reels qa` (retention, sfx timing,
insert on face), frame review. In plan.md, list the creative choices in one line each: hook, cards, emphasis
overrides, sound cues, ask, and what was cut for length.
