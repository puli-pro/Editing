# library/playbook

How to choose an edit for a new video, as data the pipeline reads. The technique library (`library/techniques/`) says **what** each move is and when it is earned; the playbook says **which shape of video this is** and **how to decide**.

Run `uv run reels playbook <slug>`: it reads the video's profile (`analysis/profile.json`, computed if missing) and writes `analysis/playbook.md` and `playbook.json` with the likely format, three story spines to compare, hook archetypes and a pacing mode. It is a starting point for `reels-plan` step 8, never an order. Techniques still come from `reels techniques select`.

| File | Holds | KB sections |
|---|---|---|
| `formats.yaml` | 13 content formats: how to detect them from profile signals, the evidence they need, their visual grammar, nearest preset, pacing, spines, hooks, techniques to reach for and to avoid, captions, sound, fallback and what QA watches. `clean-talking-head` is the default. | 10, 19, 26.1 |
| `structures.yaml` | 9 story spines, each as Story Graph roles (hook, claim, step, proof, turn, cta) with fit signals, a cliché score and the payoff test | 9.2, 11 |
| `hooks.yaml` | 12 hook archetypes with the Story Graph `hook_formula` and the techniques that draw them | 9.1, 9.3 |
| `pacing.yaml` | 6 pacing modes, 12 cut types (built or candidate in reels) and the 0-4 motion intensity scale | 12, 16.4, 27.3 |
| `sfx_cues.yaml` | 18 visual events and the sound role for each, and whether reels places it today | 17 |
| `qa_checklist.yaml` | 32 release checks with severity and where reels checks each (automated, partial, review, not yet) | 21, 28.3, 30.1 |
| `decision_policy.md` | Priority order, stage contract, mandatory constraints, selection sequence, scoring rubric, combination limits, timing and frame math, captions and accessibility, type and colour roles, fallbacks, retrieval map, evidence labels, evaluation loop and per-area craft rules | 9 to 17, 20, 24, 26 to 31 |

Check it: `uv run reels playbook validate` (signals in `profile.py SIGNALS`, presets exist, technique ids exist, roles and hook formulas match the Story Graph). Browse it: `uv run reels playbook show formats|structures|hooks|pacing|cuts|cues|checklist`.

## Adding to it

- A new format, spine or hook needs `fits`/`detect` signals from the closed vocabulary, and technique ids that exist. A technique the library lacks is written as a `candidate` first.
- `label: source_fact` only when a named source states it; otherwise `synthesis`.
- When a format keeps being wrong for a video, fix its `detect` block, not the one plan (CLAUDE.md "Pipeline first").
- Nothing here locks a house style: the format's preset is the nearest one, and the planner may depart with a reason in plan.md.

## Evidence gaps and backlog

What the knowledge base itself says is missing (KB 22, 32), and what this repo still lacks after this pass. Keep these visible rather than filling them with guesses.

| Gap | Status here | Next step |
|---|---|---|
| Font family and size scale per script | presets name fonts; no tested Telugu/Tenglish specimen sheet | render a specimen sheet per preset; add the `font-glyph-coverage` check (fontTools) |
| Measured timing per transition and caption animation | reading hold is enforced; durations elsewhere are preset values | measure from references with `reels refs analyze` and record in technique `params` |
| Behind-person vs in-front text examples | `behind text` check exists; few frame examples | capture examples from references into `library/refs/` cards |
| Shot-level reference manifest | `library/refs/` cards are per reel; `TEMPLATE.md` now has source, story and shot-log fields | fill them for each new reference |
| SFX file-level map for wyzowl | loader reads its metadata; presets still use crisp | calibrate wyzowl gain by role, then switch a preset |
| Pacing benchmarks by genre | presets carry `visual_change_every_s`; no per-genre distribution | measure cut rates across references per format |
| Colour swatches (HEX/OKLCH) and contrast pairs | grades are named; `contrast` checks the render | measure swatches from references; add to presets as tokens |
| Licence re-check before adoption | `reels resources show` lists the licence at research time | re-read the LICENSE at the commit adopted (rule `licence-before-reuse`) |
| Render manifest (renderer, fonts, LUT, seeds, fallbacks) | `diagnostics.json` holds part | rule `render-manifest`, not built |
| Frame-snapped junctions and one time helper | word-id anchoring; no frame snapping | rules `frame-snapped-junctions`, `one-time-convention` |
| Per-effect purpose and fallback in `plan.json` | in technique entries and plan.md | add `purpose` and `fallback` to inserts in `plan/schema.py` |
| J-cuts and L-cuts | not in the render | an audio offset per segment join in `render/graph.py` |
| Opening-line lint (10-15 words, no weak openers) | `qa/story.py check_opening_line` warns (English and Tenglish openers) | add Telugu-script weak openers as the creator spots them |
| Cover crop for the 3:4 grid | rule `cover-grid-crop`, not built | `render/cover.py` |
| Benchmark set and experiment log (31.4) | `reels techniques rate` records verdicts | a fixed set of 5-10 varied videos re-run after each major change |

## Provenance

- Source: `E:\Editing\research_notes\Claude video editing repo plan\Knowledge_base_for editing.md`, Part II (sections 9 to 23) and Part III (24 to 32), snapshot dated 2026-12-12; consolidated into this folder on 2026-12-13. Part I (sections 1 to 8, the repo catalogue) went into `library/resources/` and `library/techniques/` in the previous pass.
- The knowledge base's own note applies: external repos were not cloned for it, so shot-level claims about a repo's previews are leads until a reference card records them.
- Rules adopted as project policy are in `library/resources/rules.yaml` (with `reels.status`); technique evidence cites `research:resources/<id>`.
- Keep source facts apart from interpretation: `label` in `structures.yaml`, evidence `kind` in techniques.
