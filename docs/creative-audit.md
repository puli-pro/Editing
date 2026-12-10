# Creative audit (2026-12-01)

Every stage, judged by one question: does it push the reel toward scroll-stopping, or only toward correct?
Target look: `docs/creative-direction.md`. Fixed in this pass unless marked otherwise.

| Stage | Before | Gap | Now |
|---|---|---|---|
| Ingest | words, pauses, faces, music bed, language | none for creativity; feeds everything below | unchanged |
| Planning (reels-plan) | cuts and takes only; graphics, emphasis, sound added afterwards by hand | the creative layer was an afterthought | **creative pass** step: hook in 1 s, 30-45 s, section cards, key words, payoff sound, one ask, planned with the cut |
| Pacing | preset said "cut every pause and breath"; no code read it (also `visual_change_every_s`, `ending`, `pattern`) | dead air stayed inside segments | **pause tightening**: pauses over 220 ms cut to ~90 ms, jump cuts alternate zoom x1.05; off on music beds; per-segment opt-out |
| Captions | every spoken word flashed the accent (karaoke) | nothing stood out; the reference tints one key word | **key-word emphasis**: one tinted word per card (numbers, names, English terms in Telugu speech), plan override `captions.emphasis` |
| Look | editorial preset, halo, cards, chips | done in Phases 5-6 | unchanged |
| Graphics | hook card, section cards, follow chip | done in Phase 6 | unchanged |
| Sound | cues on words, auto pop/whoosh, music gate | done in Phase 6 | unchanged |
| QA | technical only (spec, loudness, safe zone, faces, sync, SFX timing) | nothing measured what a viewer feels | **retention checks**: something to read in the first second; longest unchanged picture vs the preset's hold limit |
| Reference Intelligence | measures and cards | fine | unchanged |

## Not done yet (worth doing, ranked; updated 2026-12-02)
1. **Loop ending** (`ending: loop` in presets is unused): end on a frame and line that flow into the first.
2. **Candidate techniques** in `library/techniques/` (status `candidate`): whip/slide transitions, floating cards
   around the head, lock-screen demo, waveform prop, a condensed display face, speed ramps (never on speech).
3. **Vision signals** for `reels profile` (gestures, energy, objects in frame).
4. Done since: cover (Phase 8), spec chip and breadcrumb (Phase 8), text behind the head (Phase 7), pacing that
   sees inserts (Phase 8), flash transition, chapter cards, props, UI demo, recap (Phase 9), technique library
   (Phase 10).

## Demo results (2026-12-01)
- Creator's clip (`projects/preset-test/creative-demo.mp4`): tightening switched itself off (music bed), as designed.
  Key words: 43 of 91 cards carry one tinted word, all real terms (emergency, accessibility, mono, Bluetooth,
  battery, notification...). Retention caught a 7.2 s static stretch; splitting `s2-how` at its pause with a
  punch-in brought the longest hold to 5.7 s (20 changes). QA PASS.
- Tightening on real word timings (copy of the synthetic project): 46.1 s -> 41.2 s, 9 pauses cut, jump cuts on
  natural breaks; renders cleanly.

## Found, not fixed (needs a measured decision)
- **Silence threshold clamp breaks noisy rooms.** `speech_threshold_db` = noise floor + 15 dB, capped at -35 dB.
  On the NASA clip the floor is -33 dB, so the cap puts the threshold *below* the noise: no pause is ever found,
  word edges are never snapped, and tightening sees no gaps (all 0.0 s). Proposed fix: when floor + 15 is capped
  below floor + 2, use floor + 8 (about -25 dB there: 8 pauses found). It changes timing on re-ingest, so measure
  it on a noisy golden clip first.
- Jump cuts at every comma (pieces of ~1 s) alternate zoom quickly; watch whether it feels choppy on real
  footage and, if so, alternate only on pieces longer than about 1.2 s.

## Director pass (2026-12-02): the creator's notes after the creative demo, and what was underneath them

| Note | Root cause found in the render data | Fix (stage) |
|---|---|---|
| Key names of the 3 settings got lost | At 9.73 s, on "first setting", a whoosh peaked on the word, a full card hid the face and captions were off | Whooshes peak 180 ms before the word; every sound ducks under speech; cards keep the speaker in a circle (sound, graphics) |
| Felt like separate clips glued together | All 15 cuts were picture-only on continuous speech, yet each faded the voice out and in (avg seam dip -25.4 dB vs the source's own -19.7 dB) and snapped zoom 1.0/1.12 every time | No fades on picture-only cuts (now -17.3 dB, matching the source); zoom changes glide (0.33 s eased); `transition: cut` only where a snap adds energy (render) |
| Put the video in a circle while a card shows | Cards were opaque cutaways | `pip` cards: the frame shrinks into a ringed circle and grows back, framed exactly like the render (graphics) |
| Colours should adapt to each video | Accent, halo and paper were fixed per preset | `reels look`: accent scored against what is behind the words (brand purple when it reads, never the shirt's hue), halo up front, paper warm/cool, bounded grade (style) |
| Human editors coordinate music, effects, zoom, type | Isolated rules (card here, punch-in there) | Moments (`library/moments.yaml`): one beat drives zoom, music envelope, sounds/quiet and caption style together; `reels moments` suggests them from EN/TE/Tenglish cues and caption fixes (planning, render) |

Also found and fixed on the way: the music bed's loudness filter used an illegal true-peak value (every render with
licensed music would have failed); YAML read the recipe key `on:` as `true` and silently dropped landing sounds;
the moment suggester ignored caption fixes and Telugu-script loanwords; the SFX timing check read a neighbour's peak.
Voice polish (high-pass, compression, de-ess, denoise only in noisy rooms) and a 1.5-frame caption lead added.

## Second real clip (Video_2, 2026-12-10)
The whole pipeline ran to an approved final; 18 generalisation gaps were fixed and the open ones are listed in
`docs/test-runs/2026-12-video-2.md` section 4 (caption near-miss proposals, payoff moments, currency, honest demo
rows, music-bed tightening, 1080p punch-in cap, separating Claude's own re-renders from drafts handed over).
