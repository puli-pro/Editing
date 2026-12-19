# Story Graph validation pass (2026-12-19)

Branch `claude/story-graph-relations`, after `docs/story-understanding-2026-12-19.md`. Scope: validate the new
fields; fix only what the validation exposed; no new features, no render, no merge, no Objective 2.
Scenario tests: `tests/test_story_validation.py` (19). Assertions marked LIMITATION record what the draft cannot do
yet, so improving it later is a visible test change.

## Results by area

| Area | Verdict | Evidence |
|---|---|---|
| 1. Relationships | Works for belief -> turn, claim -> proof, step -> result, promise -> delivery. Merge and split keep links valid; a merge that removes a linked idea or the hook's payoff fails loudly (dangling / payoff_id). | `RelationshipTests` |
| 1. Corrections vs contradictions | **Limitation.** A speaker's self-correction ("actually sorry, thirty grams") is drafted as `contradicts`, marked uncertain. A refinement ("well, more precisely") is correctly not a contradiction. | `test_self_correction_is_a_guess_not_a_contradiction` |
| 2. Core protection | **Fixed.** It counted all words, so trimming fillers failed a core idea while cutting "sleeping eight hours" (the meaning) passed. Now: the emphasis word must stay and at least 70% of meaningful words (fillers, function words not counted). Supporting ideas shorten freely; a paraphrase lives in `claim` and never touches the spoken words. | `CoreProtectionTests` |
| 3. Viewer effect and pacing | **Fixed.** Every idea marked surprise flashed, back to back. A surprise now flashes at most once per dwell (about 4-6 s). Curiosity, clarity, reassurance and urgency do not move the picture (verified identical to no effect): only surprise acts in pacing today. Punch-ins still obey the dwell. | `ViewerEffectPacingTests` |
| 4. Sections | **Fixed.** A restatement counted as "not a new idea" only when it repeated the idea just before; now any earlier idea, unless the section changed (a callback into another section still shifts). Section change between two named sections = topic shift. | `SectionTests` |
| 5. Uncertainty | Draft flags guessed roles and every cue-word link; a reviewed graph may keep a field uncertain on purpose (QA counts it, passes). A draft is never judged by QA. | `UncertaintyTests` |
| 6. Learning | Merges, splits, rewritten claims, role / effect / link changes recorded by transcript word id; inputs and the transcript are byte-for-byte unchanged. | `LearningTests` |
| Compatibility | The real `two-tutorials` reviewed graph: validation and the pacing plan identical to the code before the branch, after all fixes. | run 2026-12-19 |

## Real-world drafts, before and after

"before" is the draft on the commit before the branch (`425c797`), "after" this branch. The draft is only the
starting point for Claude's review; these show what it gets right and wrong on its own.

### Educational

| idea | words | before: role | after: role | importance | viewer effect | links | unsure |
|---|---|---|---|---|---|---|---|
| n01 | most diets fail within the first three months | hook | hook | core | curiosity | - | - |
| n02 | but actually the diet is rarely the real problem here | turn | turn | core | surprise | contradicts n01 | links |
| n03 | studies show eighty percent of people quit because of hung | proof | proof | supporting | reassurance | proves n02 | links |
| n04 | for example my client cut sugar and felt starving every ni | claim | claim | supporting | clarity | - | role |
| n05 | so the fix is eating more protein at breakfast | claim | claim | supporting | clarity | - | role |
| n06 | follow for the full meal plan next week | cta | cta | core | urgency | - | - |

validate (after): ok; still to judge: 4

### Motivational

| idea | words | before: role | after: role | importance | viewer effect | links | unsure |
|---|---|---|---|---|---|---|---|
| n01 | nobody is coming to save you and that is good news | hook | hook | core | curiosity | - | - |
| n02 | because it means you get to decide what happens next | step | step | supporting | clarity | - | - |
| n03 | every morning you wake up with a choice to make | claim | claim | supporting | clarity | - | role |
| n04 | you can scroll for an hour or you can move for an hour | step | step | supporting | clarity | - | - |
| n05 | nobody is coming to save you so decide today | payoff -> payoff of hook | payoff | core | reassurance | answers n01 | links |
| n06 | share this with someone who needs it | cta | cta | core | urgency | - | - |

validate (after): ok; still to judge: 2

### Storytelling

| idea | words | before: role | after: role | importance | viewer effect | links | unsure |
|---|---|---|---|---|---|---|---|
| n01 | three years ago i lost everything i owned in one night | hook | hook | core | curiosity | - | - |
| n02 | my business partner emptied the account and disappeared | claim | claim | supporting | clarity | - | role |
| n03 | i slept on my brother's couch for six months straight | claim | claim | supporting | clarity | - | role |
| n04 | but that couch is where i wrote my first online course | turn | turn | core | surprise | contradicts n03 | links |
| n05 | last month that course made more than the old business eve | step | step | supporting | clarity | - | - |
| n06 | and that is why losing everything was the best thing that  | claim | claim | supporting | clarity | - | role |

validate (after): ok; still to judge: 4

### Real project: two-tutorials (Telugu-English, fresh draft)

| idea | words | before: role | after: role | importance | viewer effect | links | unsure |
|---|---|---|---|---|---|---|---|
| n01 | ఈ విషయం మీకు ముందే తెలిసింటే emergency situation లో 5% int | hook | hook | core | curiosity | - | - |
| n02 | మన దగ్గానికి credit card ఉంటే direct గా ఏ బ్యాంకుకోకైనా mo | proof | proof | supporting | reassurance | proves n01 | links |
| n03 | first అది మీరు ప్లే store నుంచి హౌసింగ్ app ని download చే | step | step | supporting | clarity | - | - |
| n04 | app open చేసి పే ఆన్ credit మీద click చేయండి తరువాత tuitio | step | step | supporting | clarity | - | - |
| n05 | తరువాత transfer చేసుకోవాలనుకునే amount ని enter చేయండి | step | step | supporting | clarity | - | - |
| n06 | తరువాత ఏ bank money transfer చేయాలనుకుంటున్నారు ఆ bank det | step | step | supporting | clarity | - | - |
| n07 | ఇప్పుడు మీకు ఇక్కడ code అక్కడ హెచ్ఎస్ అన్నింటం నుండి ఎంట్ర | payoff -> payoff of hook | payoff | core | reassurance | answers n01 | links |
| n08 | next credit card details enter చేస్తే process complete అయి | step | step | supporting | clarity | - | - |
| n09 | మీ mobile ఎక్కువ battery డ్రైనే పోతుంటే simple గా మీ setti | step | step | supporting | clarity | - | - |
| n10 | మిగ్రీ wifi scanning Bluetooth scanning అనిపిస్తుంది దాన్న | claim | claim | supporting | clarity | - | role |
| n11 | ఎందుకంటే మీ wifi normal గా అందుకుంటూ ఉంటారు కానీ అది backg | claim | claim | supporting | clarity | - | role |
| n12 | ఈ settings మీకు useful అందిస్తే మనకును follow చేసుకోండి | cta | cta | core | urgency | - | - |

validate (after): ['n09: overlaps the node before it (starts at w_0099)']; still to judge: 4

## Honest assessment of the drafts above

- Right: hooks, ctas, the turn in Educational, the hook's payoff in Motivational and two-tutorials, proof after the
  turn, Telugu-English cue words.
- Wrong or missing (all flagged uncertain or left for review, none silently asserted):
  - Educational n05 "so the fix is..." is the real payoff of the hook; not found (no shared hook words). n04
    "for example" should `explains` n03.
  - Storytelling n06 is the payoff ("losing everything" vs "lost everything": no stemming); n04 is a turn of fortune,
    not a contradiction of n03; n05 is drafted `step` (pre-existing cue reading of "last").
  - Motivational n05 bookends the hook; drafted as its payoff `answers n01`, which is defensible.
  - two-tutorials: the second tutorial (n09 on) is a new topic but the draft never sets `section`; Claude must.
- The draft's restatement finder needs most of the words repeated; a restatement in new words is missed.

## Remaining risks

1. Pre-existing, not this branch: `reels story --check` fails on reels that reorder takes (two-tutorials n09
   "overlaps the node before it"), because order is checked in transcript order. Needs its own small fix.
2. Pre-existing: trimming an idea's first word (often a filler) fails `--check` until the idea's `from_word` is
   moved. The planners already cope with it (they read only kept words); relaxing the rule is a separate change.
3. Proof is core only when the reviewer says so; the draft leaves it supporting.
4. Only `surprise` changes pacing; the other effects are recorded for the review, QA and Objective 2.
5. The quality of links, payoffs and sections depends on Claude's review; the draft is a cue-word starting point.
