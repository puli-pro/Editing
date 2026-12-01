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

## 5. Sound
- The preset already sounds every graphic (pop) and card (whoosh). Add an explicit `sfx` cue only where a word
  lands a point (a `hit` or `pop` on the number, the price, the reveal). Never on plain cuts, never two in 120 ms.
- Music only from `music/` with a licence row; most creators add it in the app instead.

## 6. Before handing over
`reels plan validate` (pacing, tightening saved, emphasis IDs), draft, `reels qa` (retention, sfx timing,
insert on face), frame review. In plan.md, list the creative choices in one line each: hook, cards, emphasis
overrides, sound cues, ask, and what was cut for length.
