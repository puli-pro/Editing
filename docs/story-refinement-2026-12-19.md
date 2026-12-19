# Story understanding refinement (2026-12-19)

Branch `claude/story-graph-relations`, after `docs/story-validation-2026-12-19.md`. Same Story Graph, no second
engine, no new dependency, approval gates untouched. Not merged, no render, Objective 2 not started.
Regression tests: `tests/test_story_refinement.py` (24); updated: `tests/test_story_validation.py`,
`tests/test_phase15.py` (one test asserted the old first-word rule).

## What changed

**Relationships read in context** (`src/reels/plan/story_reading.py`, called by `story.draft`). A cue only counts
with what it does to the idea before it:

| Relation | Needs | Effect on the draft |
|---|---|---|
| `corrects` (new) | a repair cue ("sorry", "I mean", "no wait") AND a replaced value or a repeated frame, AND no sign of an intended change ("was / now / from / used to") | the slip is `trimmable` (its wrong value must not reach the screen; a slip in the hook is flagged `uncertain: claim` instead); the fix is a `claim` with `clarity`, never a turn. A slip and its fix in one breath ("20 grams, sorry, 30") are split into two ideas |
| `qualifies` (new) | "but only / unless / except / as long as / not always" | not a contradiction: the role is `claim`, no flash |
| `refines` (new) | "more precisely / specifically / to be exact" | narrows the idea before it |
| `exemplifies` (new) | "for example / for instance / like when / imagine" | points at the nearest earlier point that shares a word stem (an example or explanation is not a point) |
| `explains` | "because / which means / the reason" (Telugu "ఎందుకంటే") | the why of the idea before it |
| `proves`, `results_from` | a number, a study, a result; after a step it is that step's result | points at the claim, not at its example |
| `contradicts` | a turn cue at the start that overturns ("but actually", "the truth is"), not a limit or a repair | `surprise` |
| `restates` | most word stems already said, or "in other words / again / like I said" | `trimmable` |
| payoff (`answers`, `delivers` when the hook promised) | in the second half of the reel, not a step or the cta, not a summary ("in other words"); 2 shared word stems, or 1 plus a shared phrase or a conclusion cue ("that's why", "in the end"). Stems meet across tenses: lost ~ losing ~ lose | the best-scoring later idea, not the first echo |

**Sections drafted automatically** (`draft_sections`): only on reels with 6+ ideas and 25+ s. A boundary needs a
structural sign (a new-topic phrase such as "next tip", "another thing", "moving on"; a closing line before it such
as "process complete"; or a new problem opened like a hook, including the Telugu conditional "...తే") AND a
vocabulary change (at most 20% shared word stems across it, at least half of what follows new to the reel) AND no
link across it. Low overlap alone never splits (short ideas rarely share words), nor do pauses or ordinals
("second step"). Named by the section's most repeated topic words ("bank fees", "credit transfer"); each boundary is
`uncertain: section`, and the reviewer renames or deletes them.

**Pacing from all five viewer effects** (`plan/pacing.py`), only where `viewer_effect` is SET (an unset effect
changes nothing, except surprise, which keeps the role turn's default flash). No rule adds a punch-in:

| Effect | Pacing | Why |
|---|---|---|
| curiosity | a framing change into the idea is held | the question hangs; the answer gets the move |
| surprise | flash on entry, at most once per dwell | the reveal lands; back-to-back flashes read as a tic |
| clarity | framing glides at least 462 ms (whole frames) | explaining wants a calm camera |
| reassurance | no punch-in; if punched and the dwell allows, settle back to 1.00 | proof lands on a steady open frame |
| urgency | a straight cut into the ask, quick glides | the ask arrives crisply |

The preset's hold limit still wins over every effect. The draft sets an effect only where the idea's job shows it
(hook curiosity, cta urgency, payoff and evidence reassurance, a contradiction surprise, an explanation, example,
refinement, qualification or correction clarity); other ideas stay unset.

**The two older issues**: both genuine correctness problems, both fixed without changing the story file format.

1. *Reordered takes.* `validate` checked idea order against the transcript, so a reel that plays take 2 before
   take 1 failed (two-tutorials: "n09 overlaps the node before it"). With segments it now checks the order in which
   each idea's kept words PLAY; without segments it keeps the transcript rule. The draft also ends an idea at every
   reorder seam, so no idea spans two places in the recording.
2. *Trimmed first word.* A cut `from_word` was an error, so tightening an idea's first word meant editing
   story.json. The idea is now the kept words inside its range: an error only when every word is cut ("drop the node
   or merge it"). Safe because every planner already reads an idea as the kept words in its range (visuals anchors
   graphics on the first kept word).

## Before and after (draft; "before this pass" = the branch at c1f8f49)

### Educational

| idea | words | before this pass: role · links | now: role · links | effect | section |
|---|---|---|---|---|---|
| n01 | most diets fail within the first three months | hook · - | hook · - | curiosity | - |
| n02 | but actually the diet is rarely the real problem her | turn · contradicts n01 | turn · contradicts n01 | surprise | - |
| n03 | studies show eighty percent of people quit because o | proof · proves n02 | proof · proves n02 | reassurance | - |
| n04 | for example my client cut sugar and felt starving ev | claim · - | claim · exemplifies n02 | clarity | - |
| n05 | so the fix is eating more protein at breakfast | claim · - | claim · - | - | - |
| n06 | follow for the full meal plan next week | cta · - | cta · - | urgency | - |

now: validate ok; before this pass: ok

### Motivational

| idea | words | before this pass: role · links | now: role · links | effect | section |
|---|---|---|---|---|---|
| n01 | nobody is coming to save you and that is good news | hook · - | hook · - | curiosity | - |
| n02 | because it means you get to decide what happens next | step · - | step · explains n01 | clarity | - |
| n03 | every morning you wake up with a choice to make | claim · - | claim · - | - | - |
| n04 | you can scroll for an hour or you can move for an ho | step · - | step · - | - | - |
| n05 | nobody is coming to save you so decide today | payoff · answers n01 | payoff · answers n01 | reassurance | - |
| n06 | share this with someone who needs it | cta · - | cta · - | urgency | - |

now: validate ok; before this pass: ok

### Storytelling

| idea | words | before this pass: role · links | now: role · links | effect | section |
|---|---|---|---|---|---|
| n01 | three years ago i lost everything i owned in one nig | hook · - | hook · - | curiosity | - |
| n02 | my business partner emptied the account and disappea | claim · - | claim · - | - | - |
| n03 | i slept on my brother's couch for six months straigh | claim · - | claim · - | - | - |
| n04 | but that couch is where i wrote my first online cour | turn · contradicts n03 | turn · contradicts n03 | surprise | - |
| n05 | last month that course made more than the old busine | step · - | step · - | - | - |
| n06 | and that is why losing everything was the best thing | claim · - | payoff · answers n01 | reassurance | - |

now: validate ok; before this pass: ok

### Self-correction in one breath

| idea | words | before this pass: role · links | now: role · links | effect | section |
|---|---|---|---|---|---|
| n01 | use twenty grams | hook · - | hook · - | curiosity | - |
| n02 | actually sorry thirty grams | (new idea: split) | claim · corrects n01 | clarity | - |
| n03 | mix it into your morning oats | claim · - | claim · - | - | - |
| n04 | do this every day for a month | claim · - | claim · - | - | - |

now: validate ok; before this pass: ok

### Price slip

| idea | words | before this pass: role · links | now: role · links | effect | section |
|---|---|---|---|---|---|
| n01 | this editing course is a great start | hook · - | hook · - | curiosity | - |
| n02 | it costs ninety nine dollars | claim · - | claim · - | - | - |
| n03 | sorry forty nine dollars | (new idea: split) | claim · corrects n02 | clarity | - |
| n04 | it covers everything about reels | claim · - | claim · - | - | - |
| n05 | link in my bio | cta · - | cta · - | urgency | - |

now: validate ok; before this pass: ok

### Example, explanation, evidence, restatement

| idea | words | before this pass: role · links | now: role · links | effect | section |
|---|---|---|---|---|---|
| n01 | consistency matters more than intensity | hook · - | hook · - | curiosity | - |
| n02 | for example exercising three times a week beats one  | claim · - | claim · exemplifies n01 | clarity | - |
| n03 | because your body adapts to what you repeat | claim · - | claim · explains n02 | clarity | - |
| n04 | studies show regular exercisers keep the habit for y | claim · - | proof · proves n01 | reassurance | - |
| n05 | in other words consistency beats intensity | payoff · answers n01 | claim · restates n01 | - | - |
| n06 | follow for the full plan | cta · - | cta · - | urgency | - |

now: validate ok; before this pass: ok

### Two tips in one reel

| idea | words | before this pass: role · links | now: role · links | effect | section |
|---|---|---|---|---|---|
| n01 | three phone settings that save your battery every da | hook · - | hook · - | curiosity | phone battery |
| n02 | first turn off background refresh for your apps | step · - | step · - | - | phone battery |
| n03 | then lower the screen brightness to half | step · - | step · - | - | phone battery |
| n04 | your battery will last almost twice as long | step · - | step · - | - | phone battery |
| n05 | next tip is about your bank account and hidden fees | step · - | step · - | - | bank fees |
| n06 | check your statement for monthly maintenance charges | claim · - | claim · - | - | bank fees |
| n07 | call the bank and ask them to waive those charges | claim · - | claim · - | - | bank fees |
| n08 | most banks remove the fees if you simply ask | claim · - | claim · - | - | bank fees |
| n09 | follow for more money and phone tips | cta · - | cta · - | urgency | bank fees |

now: validate ok; before this pass: ok

### Real project: two-tutorials (Telugu-English, reordered takes)

| idea | words | before this pass: role · links | now: role · links | effect | section |
|---|---|---|---|---|---|
| n01 | ఈ విషయం మీకు ముందే తెలిసింటే emergency situation లో  | hook · - | hook · - | curiosity | credit transfer |
| n02 | మన దగ్గానికి credit card ఉంటే direct గా ఏ బ్యాంకుకోక | proof · proves n01 | proof · proves n01 | reassurance | credit transfer |
| n03 | first అది మీరు ప్లే store నుంచి హౌసింగ్ app ని downl | step · - | step · - | - | credit transfer |
| n04 | app open చేసి పే ఆన్ credit మీద click చేయండి తరువాత  | step · - | step · - | - | credit transfer |
| n05 | తరువాత transfer చేసుకోవాలనుకునే amount ని enter చేయం | step · - | step · - | - | credit transfer |
| n06 | తరువాత ఏ bank money transfer చేయాలనుకుంటున్నారు ఆ ba | step · - | step · - | - | credit transfer |
| n07 | ఇప్పుడు మీకు ఇక్కడ code అక్కడ హెచ్ఎస్ అన్నింటం నుండి | payoff · answers n01 | payoff · answers n01 | reassurance | credit transfer |
| n08 | next credit card details enter చేస్తే process comple | step · - | step · - | - | credit transfer |
| n09 | మీ mobile ఎక్కువ battery డ్రైనే పోతుంటే simple గా మీ | step · - | step · - | - | wifi scanning |
| n10 | మిగ్రీ wifi scanning Bluetooth scanning అనిపిస్తుంది | claim · - | claim · - | - | wifi scanning |
| n11 | ఎందుకంటే మీ wifi normal గా అందుకుంటూ ఉంటారు కానీ అది | claim · - | claim · explains n10 | clarity | wifi scanning |
| n12 | ఈ settings మీకు useful అందిస్తే మనకును follow చేసుకో | cta · - | cta · - | urgency | wifi scanning |

now: validate ok; before this pass: ['n09: overlaps the node before it (starts at w_0099)']

## Deliberately skipped

- No language model in the draft: Claude's review is the reasoning step; the draft stays deterministic and free.
- No stemmer or NLP dependency: a small suffix and irregular-verb table covers the payoff and restatement cases.
- `needs.py`, beats and visuals do not read the new links, effects or sections: that is Objective 2.
- Visuals still match ideas to words by comparing ids as text (`from_word <= w.id <= to_word`), which happens to
  work because ids are zero-padded; left as is (Objective 2 territory).

## Remaining limitations

- The draft reads English and the Telugu cue words it knows; other languages get links only from numbers and word
  overlap. Every drafted link stays `uncertain` until reviewed.
- A correction without a repair cue ("twenty grams... thirty grams, that's right") is not found.
- A payoff that shares no word stem with the hook (Educational "so the fix is eating more protein") is not found.
- Sections need one of the structural signs; a topic change with no sign and no new vocabulary is missed, and a
  long single-topic reel that opens a second problem with a hook-like line may be split (marked uncertain).
- `importance` stays a review decision for proof (supporting by default).
- Two ideas whose transcript ranges overlap (a reorder that interleaves words of one take) are reported as
  overlapping; the fix is to split the idea at the seam, which the draft now does itself.
