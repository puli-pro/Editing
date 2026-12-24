# Creative pass: plan the reel a viewer keeps watching

Do this with the cut, not after it. The target look is `docs/creative-direction.md` (the Santosh reference).
Every choice gets a reason in plan.md. The hard rules still win: nothing on a face, captions in the safe zone.

`reels plan build` now makes most of these choices from the content (style and mood, pictures, designed
phrases, pacing, layouts, colour and sound). Use this page to judge what it decided and to fix what it got wrong, in the pipeline first
(CLAUDE.md core rule 5), then in `visual_overrides.json` or the plan.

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
- Tightening is on in `editorial`: pauses over 220 ms are cut to about 90 ms and each jump cut hides behind a clean 1.18 punch-in
  (automatic; off on music beds; a segment can set `"tighten": false` to keep a dramatic pause).
- Something changes at least every hold limit (6 s in editorial): a punch-in on an idea change, a card, a cut.
  QA's `retention` line reports the longest unchanged stretch.

## 4. Captions: one key word per card
- `editorial` tints one key word per card: numbers, names, the tech term. If the automatic pick is wrong or a
  card's real point is another word, list the word IDs in `captions.emphasis` (from `reels captions`).
- Keep captions sentence case, 1-2 words. Fix misheard words first (step 9); a tinted typo is worse.

## 4b. Moments: direct the beats, every channel together
A human editor choreographs: on "can I tell you a secret?" the music drops out, the picture eases closer, sounds go
quiet and the type softens, at once. `uv run reels moments <slug>` is a report of the moments the words earn (cue
words in English, Telugu and Tenglish, questions, numbers, asks; it reads your caption fixes); the Compatibility
Engine decides which kinds this reel may use. Add the few that carry the reel (about one a minute plus the numbered
items) to `moments` with a reason, when the build did not. Types and their full recipes:
`library/moments.yaml` (secret, reveal, question, warning, number, ask, pause). Override a channel only when the
moment asks for it (`"zoom": {"kind": "snap", "to": 1.15}`). A moment that keeps its pause (secret, pause) switches
tightening off for its segment.

## 4c. Seams and motion
- Cuts on continuous speech change only the picture; the audio is never touched. Zoom changes there glide; the
  glide length (`ramp_ms`) and where the framing moves come from the clip's own energy (`reels pacing`, inside
  `plan build`; a calm clip glides 0.6-0.8 s, LESSONS.md). Use `"transition": "cut"` on a segment only where a snap
  adds energy (a punchline, a reveal).
- Cards keep the speaker on screen: set `"pip": true` on hook and section cards (a ringed circle that shrinks in and
  grows back); cards may then run up to 4 s. Use a full cutaway (no pip) only for a deliberate breath.
- The look adapts: `editorial` measures the footage (`uv run reels look <slug>`): accent against what is behind the
  captions, halo when white text would not read, card paper to the footage's temperature, a gentle grade.

## 4d. Devices: graphics the words earn (library/devices.yaml; `reels devices` reports them, the Visual Plan places them)

Principles from the creator's own edit, generalised (docs/creative-direction.md). Treat every example as a principle:
- **Promise, then orientation.** A list reel can hold its promise as a `title-header` ("3 SETTINGS") above the head
  in the intro and bring it back at the end; each item gets a `chapter-card` (speaker blurred behind, lead word,
  numeral, progress pills, label), entered with `"transition": "flash"` on that segment, then a quiet breadcrumb.
- **Props make words visible** (`prop-meter`, `prop-toggles`, `prop-tap`): only when a level, a switch or an action
  is spoken, on the chest, moving on the word. Real-world colours stay (battery red, Wi-Fi struck through).
- **Show the steps** (`ui-steps`): when the speaker walks through a path in an app, rebuild the screens they name and
  time each step to its word; set `"captions": "dock"` so the running captions become the panel's heading.
- **One hue.** Never pick colours in the plan: the theme (accent, deep, surface, ink) comes from `reels look`.
  Ask for a brand colour only through the brief's `brand_colors`.
- **Restraint.** One device at a time; a 45 s reel rarely needs more than one header, one card per chapter, two or
  three props, one demo per chapter and one ask. If two devices compete for a second, keep the one the words need.
- **Kinetic text (`kinetic-text`, `library/techniques/text_animations.yaml`)**: follow `reels techniques select` for the
  one `slot: text.animation` style that matches footage energy and register (`fade-up`, `blur-in`, `tracking-expand`,
  `split-reveal`, `marker-highlight`, `word-stagger`, `number-count-up`, `typewriter` are built; the other 12 stay
  `candidate` unless `--include-candidates`). Keep `tracking-expand` and `typewriter` strictly on `latin_only` modes
  (`english` / `tenglish`); on Telugu script (`te-mixed` / `te-script`), use whole-word-safe treatments (`fade-up`,
  `blur-in`, `split-reveal`, `marker-highlight`, `word-stagger`, `number-count-up`).
- Key words: `emphasis_style: auto` sets a Latin key word in the italic serif and a Telugu one in the accent colour;
  a warning moment (`moments` type `warning`) becomes an alert-red label.

## 5. Sound
- The voice comes first: it is cleaned (high-pass, compression, de-ess), sounds duck under it, and a card's whoosh
  peaks before the word it introduces, never on it. Moments add their own sounds (a lift into a reveal, a hit on it)
  and silence the rest (a secret, a question). Add an explicit `sfx` cue only where a word lands a point and no
  moment covers it. Never on plain cuts, never two in 120 ms.
- Music only from `music/` with a licence row; most creators add it in the app instead.
- `uv run reels sound <slug>` shows every automatic cue with its reason, the take leveling and the room tone, exactly
  as the render will do them.

## 6. Before handing over
`reels plan validate` (pacing, tightening saved, emphasis IDs), draft, `reels qa` (retention, sfx timing,
insert on face), frame review. In plan.md, list the creative choices in one line each: hook, cards, emphasis
overrides, sound cues, ask, and what was cut for length.
