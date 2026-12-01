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

## Not done yet (worth doing, ranked)
1. **Loop ending** (`ending: loop` in presets is unused): end on a frame and line that flow into the first.
2. **Cover frame**: export a Reels grid cover (hook line on the best face frame).
3. **Spec chip / UI breadcrumb** templates (numbers flying in while talking).
4. **Speed ramps and transitions**: only where an idea turns; restraint first.
5. **Text behind the head**: Phase 7 matte (guardrails in `docs/phases.md`).
6. A **pacing check that sees inserts** at plan time (QA sees them; `plan validate` does not yet).
