# Test runs

One file per whole-pipeline run on a real clip the library did not learn from (plan Revision 5): what the clip is,
what every stage did, what broke and how it was fixed, what is still open, timings.

| Date | Clip | Result | File |
|---|---|---|---|
| 2026-12-05..10 | Video_2: credit card to any bank, zero fee (Telugu-English tutorial, music bed) | approved final, QA PASS; 18 issues fixed | [2026-12-video-2.md](2026-12-video-2.md) |
| 2026-12-11 | my-first-reel, real-nasa, demo-telugu through Phases 15-16 (gate) | drafts only; notes became Phases 16.5 and the pacing work | [2026-12-phase-15-16-gate.md](2026-12-phase-15-16-gate.md) |
| 2026-12-11 | one insert under HyperFrames 0.10.34 (alpha path) | 72 frames identical to 0.10.2 | [2026-12-hyperframes-0.10.34-alpha.md](2026-12-hyperframes-0.10.34-alpha.md) |
| 2026-12-12 | video-2, real-nasa, my-first-reel (`-e2e` copies) through story, visuals, insert, draft, QA | drafts only; six bugs fixed | [2026-12-12-phase-16-7-e2e.md](2026-12-12-phase-16-7-e2e.md) |
| 2026-12-12 | video-2-e2e with the eye-line grid, auto placement and hands; real-footage stills and a rendered draft | compositor audit and hands evidence | [../phase-17-compositor-audit.md](../phase-17-compositor-audit.md) |
| 2026-12-12 | Phase 18 audio acceptance on five real projects (audio-only graph runs) | measured, not yet listened to | [phase-18-audio-acceptance.md](phase-18-audio-acceptance.md) |
| 2026-12-12 | Phase 19 acceptance audit: video-2 copy, five draft renders (normal, cache cold / warm / edit) | six pipeline fixes; cache 28% faster warm, audio sample-identical | [phase-19-audit.md](phase-19-audit.md) |

| 2026-12-14..15 | two-tutorials (the credit-card tip and a battery tip combined; Telugu-English) through the content-aware pipeline: drafts 1-10 | creator's review led to root-cause fixes and the meaning layer | [../investigation-2026-12-14-visual-intelligence.md](../investigation-2026-12-14-visual-intelligence.md), [../pipeline-audit-2026-12-15.md](../pipeline-audit-2026-12-15.md), [../quality-audit-2026-12-15.md](../quality-audit-2026-12-15.md) |
| 2026-12-18 | two-tutorials final (approved plan) | QA pass / needs review: transcript gaps, two word graphics near a hand | `projects/two-tutorials/plan.md` (local), `HANDOFF.md` §3 |
| 2026-12-19 | Story Understanding on real transcripts (validation and acceptance checks) | relations, importance and slips checked; fixes folded in | [../story-validation-2026-12-19.md](../story-validation-2026-12-19.md), [../story-refinement-2026-12-19.md](../story-refinement-2026-12-19.md) |

Next run: a clip with a different speaker or setting (outdoor, two people, English, retakes) to test what Video_2
and two-tutorials could not.
