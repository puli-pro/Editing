# Story understanding: links, importance, viewer effect (2026-12-19)

Brief: `My_suggestions.md` lines 600-943 (Objective 1). Extend the one Story Graph (`plan/story.py`,
`analysis/story.json`) so it knows how ideas connect and which ones the reel cannot lose, without a second story or
meaning layer. Objective 2 (automatic visual selection) is not started.

## What the four repositories actually do (checked 2026-12-19)

| Repo | Licence (GitHub API) | Story understanding in the code | Taken |
|---|---|---|---|
| kurbaitaev/ghost-editor | MIT | None as a model. `references/take-selection.md` picks one take per script sentence (meaning over wording, later takes over earlier, keep a fluent run whole); beats are planned by the agent from prose rules | Nothing new: take choice and punchline-on-face rules are already in `library/resources/rules.yaml` from this repo |
| OpenMontageInc/OpenMontage | AGPL-3.0 (study only) | Prompt guidance: `beat-direction.md` (per-beat concept, a named rhythm), `narrative-patterns.md` (wrong -> right, build-up -> payoff, curiosity -> clarity -> aha emotional arc). No relation model, no validator for story | Ideas only: the viewer-effect vocabulary (curiosity, surprise, clarity) echoes its emotional arc. No code or text copied |
| lemomo-ai/lemo-opuscar | MIT code, `DIRECTOR.md` CC BY-NC 4.0 | Directing guidance: "one subject, one goal, one turn", an ending that echoes, cut the extras | Ideas only (non-commercial text): "cut the extras" became the `trimmable` importance; nothing copied |
| openfilm/openfilm | MIT | An agent studio: editable project history, `plugins/cut/src/lib/transcript-cut.ts` cuts by transcript. No narrative model | Nothing: editable history already exists (`projects/<slug>/history/`, `reels learn`) |

None of the four has cross-segment narrative relationships in code. The gap had to be built here, small.

## Gap analysis (what reels lacked)

1. Ideas carried a role but no relation to each other beyond the hook's `open_loop_id`/`payoff_id`. A turn did not
   know which belief it overturned, a restatement looked like a new idea, so pacing punched in on it.
2. Nothing said which ideas the reel cannot lose. A re-cut could take most of an essential idea's words and pass
   `reels story --check` as long as its first word survived.
3. Pacing marked only the role `turn`; a reveal or punchline (often `payoff`) got no entry accent.
4. Multi-topic videos: two `claim` ideas in different topics never counted as a topic shift.
5. The draft guessed silently: a default `claim` looked as sure as a cue-read `turn`.
6. Claude's story review was not recorded, so the draft heuristics could never learn from it.

## What changed (all optional fields; an old graph reads exactly as before)

| Field on a node | Values | Read by |
|---|---|---|
| `links: [{type, to, why?}]` | contradicts, proves, answers, explains, results_from, delivers, restates; `to` is an EARLIER node | pacing (a restatement is not a new idea), QA hook payoff (an `answers`/`delivers` link pays the hook), validation |
| `importance` | core, supporting, trimmable (default from role, brief `must_keep` and a `restates` link) | validation (a core idea that loses its emphasis word or keeps under 70% of its meaningful words in the cut is an error, see `docs/story-validation-2026-12-19.md`; trimmable cannot be the hook, the cta, a must_keep line, the hook's payoff or something a later idea proves from), QA story judgment |
| `viewer_effect` | curiosity, surprise, clarity, reassurance, urgency (default from role) | pacing: a surprise entry gets the flash transition (was: only the role `turn`) |
| `section` | short topic name, multi-topic videos only | pacing: a change between two NAMED sections is a topic shift even when the role repeats |
| `uncertain` | role, claim, links, importance, viewer_effect, boundaries | `story.md` marks them `?`, `reels story --check` lists them; on a reviewed graph a field left uncertain is deliberate, so QA only counts it |

Deliberately not added: a secondary role (a link says the same thing and a planner can act on it), sentiment tags,
stored seconds (`start`/`end` stay derived), a multi-pass section planner (one optional field covers 15-90 s reels).

- `plan/story.py`: constants, `links_of` / `importance_of` / `viewer_effect_of` (defaults for old graphs),
  `draft_relations` (cue-word and word-overlap guesses, each marked uncertain), `_validate_narrative`,
  `review_notes`, richer `story.md`; a fresh draft is also saved as `analysis/story.draft.json`.
- `plan/pacing.py`: section shifts, restatements, surprise flash.
- `qa/story.py` + `qa/run.py`: `check_story_judgment`; hook payoff accepts links. `plan/qa_feedback.py` lever
  `claude`; `library/playbook/qa_checklist.yaml` row `story-calls-made` (warning).
- `learn/corrections.py`: `story_diff` (draft -> reviewed: merges, splits, role / importance / effect / energy / need
  changes, links added or removed, claims rewritten, keyed by first word id); `reels learn` writes them into
  `learnings/corrections/<slug>.json` and prints a candidate lesson.
- `cli.py`: `reels story --check` prints the calls still open; `reels learn` counts story corrections.
- `.claude/skills/reels-plan/SKILL.md` step 9 and `CLAUDE.md`: how to review the new fields.

Approval gates are untouched: nothing here edits `edit_plan.json`, cuts words or approves; a trimmable idea is a
suggestion Claude acts on by re-planning the cut, which then needs approval as before.

## Before and after (draft on real-shaped transcripts, `tests/test_story_understanding.py`)

Belief, contradiction, promise:

```
before  n01 hook  | n02 turn                                   | n03 claim
after   n01 hook  core curiosity
        n02 turn  core surprise  contradicts n01 (?links)
        n03 claim supporting clarity (?role: no cue word; Claude sets setup + explains)
```

Tutorial with a restatement:

```
before  n01 hook | n02 step | n03 step | n04 step | n05 cta
after   n04 step trimmable (?) restates n02  -> story.md "Still to judge: n04 trimmable (restates n02)"; pacing
        no longer treats it as a new idea; the cta and hook are core
```

## Tests

`tests/test_story_understanding.py` (14): contrast turn, restatement, Telugu-English loanword turn, brief must_keep,
old graphs still valid, dangling / forward / conflicting links, trimmable protections, core idea cut, pacing reads
sections, restatements and surprise, hook paid by a link, QA judgment only on reviewed graphs, review corrections
recorded (role, effect, link, claim, merge).

## End-to-end review (2026-12-19, same day)

Every field traced through its readers on the real `two-tutorials` project (reviewed graph, 12 ideas): validation
errors and the pacing plan are identical before and after the branch, so existing graphs are unaffected. Fixed:

1. A section on one idea only (the neighbour unnamed) counted as a topic shift; now both must name a section.
2. When the brief made an idea the cta or a must_keep line, the draft's `uncertain` role/importance stayed;
   the brief now settles them (`_settle`).
3. QA warned on every field left `uncertain` after review, which would hold the release at "needs review" for a
   call the reviewer made on purpose; it now warns only for editing calls (a trimmable idea still in the reel, a
   restatement kept as core) and counts the uncertain fields.
4. Learning called a trimmed idea "merged"; a draft idea inside no reviewed idea is now `story_removed`.
5. The trim workflow is spelled out: cut the words in the plan AND delete the node (the cut needs approval again).

Remaining risks, not changed here:
- `validate` checks node order and overlap against transcript order. A reel that reorders takes (two-tutorials:
  n09 starts at w_0099, before the node ahead of it) fails `--check` with or without this branch; the draft itself
  produces that order. Worth its own fix: order by output time, not transcript position.
- Draft links are cue-word and word-overlap guesses (all marked uncertain). A restatement worded differently is not
  found; a turn word mid-idea is not read as contradicts. Claude's review is what makes them true.
- `proof` defaults to supporting, so essential proof is protected only once the reviewer marks it core.
- needs.py, beats and visuals do not read links, sections or importance yet: that is Objective 2 territory.
