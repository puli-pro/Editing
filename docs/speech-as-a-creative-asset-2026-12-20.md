# Speech as a creative asset: reference study, gap audit and architecture

> Copied into the repo on 2026-12-21 from the Claude Doc of the same name (written 2026-12-20, sravan's review
> included), so the plan of record lives with the code. What was built from it: `docs/speech-design-2026-12-20.md`;
> how it reaches live runs: `docs/wiring-audit-2026-12-21.md`.

2026-12-20 · sravan

**Status, 2026-12-24: most of this plan is built.** The Phrase Map, Speech Design, text behind the head, the sequence
pass, picture moves on the peak and the QA row are in the code, and the look of each reel now follows a mood measured
from the video. The rest of this page is the study and plan as written on 2026-12-20, so "today", "nothing is built yet"
and the approval requests describe that day.

- **Since 2026-12-26 the number of large words is not fixed** (creator): "one hero per phrase" below is the original
  study; one, several or all words may be large (`docs/speech-design-2026-12-20.md`).
- **Different from the plan:** quiet lines set every other confident phrase too, so plain captions are only a fallback;
  text behind the head uses the matte engines already in the pipeline.
- **Not built:** pictures per noun and idiom cutaways, a multiplied speaker, reaction shots from another take, reading a
  reference's on-screen words, Hindi captions.

Current rules: `docs/speech-design-2026-12-20.md` and `docs/art-direction-2026-12-24.md`.

## Summary

In all four references the edit is designed phrase by phrase from what is said: each phrase gets one hero word, its own size, place, depth and face, and often its own picture, cut or pause. Our pipeline already hears emphasis (prosody, Story Graph, caption impact) but spends it mostly on colour and a 1.15x size inside a fixed caption band, so the gap is not hearing but designing.

The proposal adds one new layer between the Story Graph and the renderers: a **Phrase Map** (what each phrase is and which word carries it) and a **Speech Design** plan (what the viewer sees, reads and hears for each phrase), resolved into geometry by a placement engine and rendered as designed lockups instead of subtitles. Nothing here is built yet; it waits for your approval.

- Studied: four videos in `projects/videos` (15.5 s, 16.7 s, 22.0 s, 42.1 s), measured with `reels refs analyze`, transcribed word by word, and read at 4 frames a second.
- Two of the four were transcribed in the wrong language (Telugu and Hindi heard as English), which is itself a gap: the language probe only knows English and Telugu.
- Everything in this doc is read from frames by eye; sizes are estimates from the frames, not pixel measurements.

## Reference study, video by video

### A powerful conversation (Telugu podcast, 15.5 s, 7 cuts)

Spoken: “Devudu ninnu raju cheyyali anukunte, neeku kireetam ivvadu, yudhanni isthadu. Kiritam yudham gelichina taruvatha vastadhi. Sooo, nenu raju aypovali anagane ting, kiritam raadhu. First yudham osthadhi. Aa yudham lo nuvvu win aithe nuvvu raju avthavu. That’s my philosophy.”

| Time | Spoken | What the edit does with it |
|---|---|---|
| 0.0-0.7 s | Devudu **ninnu** | Lockup on the chest: “Devudu” small above, “ninnu” large. Each word fades in from ghosted to solid on its own onset (about 0.25 s). |
| 0.7-2.0 s | **raju** cheyyali anukunte | Frame pulls back to show cream space above. “raju” (king) is the hero; the modifiers sit small to its right and below. A black and white film still of a king appears in a torn-paper mask in the free space above the shoulder, on the word. |
| 2.0-2.75 s | neeku **kireetam** ivvadu | Same lockup shape. The picture in the mask swaps to a crown. |
| 3.0-3.75 s | **yudhanni** isthadu | Picture swaps to a battle shot. Three nouns, three pictures, one slot: the slot stays, only its content changes. |
| 3.75-5.5 s | **Kiritam** yudham gelichina taruvatha **vastadhi** | Hard cut to a full-frame film character wearing a crown (a meme cutaway). “Kiritam” sits above his head and the turban covers its lower edge: the word is behind the subject. The small words type in one by one along the top; the hero swaps to “vastadhi” in the same spot. |
| 5.5-6.5 s | **Sooo**, nenu raju aypovali anagane | New layout: the speaker shrinks into a rounded card on cream. The drawn-out “Sooo” is split around his head, letters on both sides. Small words stack down the card’s right edge. |
| 6.5-7.0 s | **ting** | A sound word for a hand flourish, set small and light: an onomatopoeia that matches the gesture. |
| 7.0-8.7 s | kiritam raadhu. first **yudham** osthadhi | “yudham” sits on the card’s top edge, overlapping the frame: type anchored to an element, not to the screen. |
| 8.75-10.8 s | Aa yudham lo nuvvu **win** aithe nuvvu **raju** avthavu | The payoff. Hard punch-in to a tight close-up (scale jumps about 1.6x). Words move to the free space right of the face; “win” and “raju” are italic heroes. |
| 11.0-11.75 s | (end of payoff) | Cut to the listener smiling: a reaction shot lands the line. |
| 11.75-14.25 s | that’s my **philosophy** | Cut to a film swami (the cultural picture of “philosophy”); “philosophy” sits behind his turban. |
| 14.5-15.5 s | (silence) | Back to the listener, no text. The pause is given a picture and room. |

All sources, film clips included, share one maroon and cream duotone with a cream vignette, so seven sources read as one piece.

### Before_After (Hindi podcast, 16.7 s, the After panel)

Spoken, read from the screen: “All of us will make mistakes. I have made many many mistakes in life. Koi doodh ka dhula nahi hai. Abhi bhi apne aap ko improve kar raha hu as a human. There’s a lot of work going on to be a good human being, but wo work hona jaruri hai, uss pe kaam karna bahut jaruri hai.” The speaker is cut out and the ground behind him changes colour by sentence.

| Time | Spoken | What the edit does with it |
|---|---|---|
| 0.0-2.0 s | All of us **will** make **mistakes** | Maroon ground. A thin bracket line draws from “All of us” over the head to “Make”, tying the sentence together. “will” is a huge script word and “Mistakes” a bold word, both behind his head. |
| 2.0-4.3 s | I have made many **mistakes** in life | Ground changes to cream ruled paper with red margin lines (mistakes, as in a school notebook). “I have made many” in a small red tab, “mistakes” in large red script, “in life” tiny below. |
| 4.5-5.0 s | many, many | The repeated word fills the frame, many copies, motion-blurred, behind and over him: repetition shown as repetition. |
| 5.25-6.75 s | Koi doodh ka dhula nahi | An idiom gets a cinematic cutaway: three stacked strips of film footage, a red censor bar over eyes, chapter words in each strip. The idiom is set as “KOI DOODH ... KA” with its small gloss words under each part. |
| 7.0-9.75 s | Abhi bhi apne aap ko **IMPROVE** kar raha hu as a human | Cream ground. Small words left and right at shoulder height, “IMPROVE” large across the chest; a red disc grows behind his head while he holds the thought. |
| 10.0-11.75 s | There’s a lot of work going on | The speaker leaves: full-frame microscope and cell imagery (work going on inside), then “GOING ON” large on a textured ground. Voice over B-roll. |
| 12.0-13.0 s | to be a good **HUMAN BEING** | Maroon ground again, the hero across the chest. |
| 13.25-16.5 s | but wo work hona **jaruri hai** (said twice) | A red label card slides in at the top left; when he says it again the second card enters at the lower right. The repeat changes position, it does not reprint in place. |

Across the top, three section words (MISTAKES, HARDWORK, CONSISTENCY) stay on screen as a quiet map of the talk.

### From a rough timeline to a polished final cut (English two-person podcast, 22.0 s, 16:9 final)

The post shows three rows: a pencil storyboard, the final cut, and the editing timeline. The storyboard proves the method: every phrase was given a designed composition before anything was animated.

| Time | Spoken | Phrase layout |
|---|---|---|
| 0.0-1.75 s | How can someone **BUILD** | “How can someone” stacked small at left behind a red bar, “BUILD” huge on a red slab at right. |
| 1.75-3.0 s | a **main character** energy? | The four words spread across the frame in separate tiles at different heights; red blocks grow between them. |
| 3.0-4.7 s | **write the story** down | A boxed lockup (WRITE / the / STORY / down) over a red dot grid behind the speaker. |
| 4.75-5.6 s | and you don’t have to | Handwritten face in a box: a quiet aside gets a quiet, personal voice. |
| 5.75-6.6 s | **believe** it in the **beginning** | “BEGINNING” huge and grey behind her head, a red ring behind the head. |
| 6.75-7.5 s | just **trust** me | “TRUST” on a red bar in the middle of the two-shot, between the two people. |
| 7.75-10.3 s | get a piece of paper and a pen and write out | Handwriting font, revealed as if written: the type does what the words say. |
| 10.5-12.75 s | even if in the **beginning** you have to say | Red letterbox bars; the small words in tiles across the top, the hero across the middle. |
| 13.0-16.25 s | this would be believed, and this would be written | Two parallel clauses become two red labels, left and right of a small window of the speaker, over a black and white two-shot with a grid. Parallel speech, symmetric layout. |
| 16.5-18.6 s | by a **version of me** that doesn’t exist | The speaker is multiplied into a grid of many copies; the words sit in red bars between the rows. “Versions” shown as versions. |
| 18.75-20.0 s | that does believe in **themselves** | Window of the speaker, hero below it in red. |
| 20.25-22.0 s | and they are **successful** | “SUCCESSFUL” huge in red behind her head; the hand gesture comes in front of it. |

### Wajid (English, 42.1 s, the After panel)

Already studied in `library/refs/wajid-before-after.md`; this pass looked again at the words. The speaker is cut out on paper and moves aside to make room for what he says. The hero word sits under a small serif italic lead (“a professional video / **Editor**”, “across different / **Industries**”). Numbers count up as he says them (3+ to 6+ years, 0+ to 2,000+ customers, 297+ to 5,000+ videos). A spoken list (businesses, brands, creators) pops one chip per word, on the word. “Industries” brings a ring of small icons, and “Reels, TikTok, Shorts” three labelled pills.

## The shared grammar: what the speech triggers

The four editors follow one grammar: the **phrase** (a breath group of 2 to 7 words) is the unit of design, not the caption card and not the idea. Each phrase gets exactly one hero; everything else about it is chosen from what kind of phrase it is.

### Inside a phrase: hierarchy, not highlighting

- **One hero word per phrase**, about 3 to 5 times the height of the words around it (estimated from frames). It is the content word the phrase turns on, usually a noun or verb, usually the stressed one: raju, kireetam, BUILD, IMPROVE, Editor.
- **The other words stay, but quiet**: function words and modifiers at about a quarter to a third of the hero’s size, tucked above-left and below-right so the phrase reads as one lockup.
- **Two faces per lockup**: a heavy condensed or grotesque hero against a light sans or a small serif italic lead. The contrast in face does what our accent colour tries to do.
- **Reveal on the onset**: each word appears on its own first syllable (ghosted to solid in about 0.25 s), the lockup holds to the end of the phrase, then clears. A hero can swap in place when the next phrase has the same shape.

### Where the phrase goes: decided per phrase, never per video

- In the free space the shot leaves: chest, beside the face, above the head, in a letterbox bar.
- **Behind the subject**: the strongest word of a section goes behind the head (Kiritam, will / Mistakes, BEGINNING, SUCCESSFUL), with a shape (red disc, ring) behind the head for the held thought.
- **Around the subject**: a drawn-out word splits around the head (Sooo).
- **On an element**: on a card’s edge, between two people, between rows of a grid.
- Position changes at least every phrase; no reference sits in one band for more than about 2 s.

### What the phrase is decides how it looks

| Signal in the speech | Treatment in the edit | Seen in |
|---|---|---|
| A concrete noun (king, crown, war) | A picture of it, masked into the free space while the speaker stays on; one slot that swaps content noun by noun | Conversation 0.7-3.75 s |
| A cultural reference or meme-able word | A full-frame cutaway to a well-known character who embodies it, word behind his head | Conversation 3.75 s, 11.75 s |
| An idiom | A cinematic cutaway with the idiom as a title | Before_After 5.25 s |
| A word said twice or more | Repetition on screen: many copies, or the second saying in a new position | Before_After 4.5 s, 13.25-16.5 s |
| A drawn-out word or a sound word | Letters spread around the head; onomatopoeia set as type | Conversation 5.5 s, 6.5 s |
| Parallel clauses | Symmetric layout, one label each side | Rough-to-final 13 s |
| “Many versions”, plurality | The speaker multiplied in a grid | Rough-to-final 16.5 s |
| Words about writing | Handwriting face, revealed as if written | Rough-to-final 7.75 s |
| A quiet aside | Small, personal face, in a box | Rough-to-final 4.75 s |
| A number | Counts up as it is said | Wajid 6.5-12.5 s |
| A spoken list | One chip per item, on its word | Wajid 14-15 s |
| A section or topic | A quiet persistent map of sections | Before_After, top bar |
| An abstract process (“work going on”) | Full-frame abstract imagery, voice over | Before_After 10 s |

### How speech drives the picture and the time

- **New sentence, new composition**: the ground colour or the layout changes at sentence edges (Before_After: maroon, cream, film, cream, black, maroon, cream).
- **Build-up then payoff**: the build-up gets a smaller, framed speaker (the card); the payoff gets a hard punch-in to a close-up with the hero words beside the face.
- **The payoff is landed by someone else**: a reaction shot of the listener right after the line.
- **Pauses get a picture**: the last second is a silent reaction with no text; a held thought gets the disc behind the head.
- **Rhythm**: a composition change about every 1.5 to 2 s, each one starting on a word onset, never mid-word.
- **One look over everything**: a shared grade or duotone pulls film clips, cut-outs and grounds into one piece.

## Gap audit of main (ad93fa8)

(As of 2026-12-20, before the build; see the status at the top.)

Main hears the speech well and understands ideas well; it has no unit between the idea and the caption card, so emphasis never becomes design. Eleven gaps, ranked by how much of the reference look they block.

| # | Capability | What main does today | Gap | Blocks |
|---|---|---|---|---|
| 1 | Phrase as the unit of design | Story Graph nodes are ideas of several sentences (`plan/story.py`); caption cards are cut by word count (`render/captions_ass.py cards()`) | No phrase or breath group with a head word, modifiers and a type of phrase | Everything below |
| 2 | Word hierarchy | `plan/caption_impact.py` picks about 3.5 words per 10 s; they get the accent colour, 1.15x size or a serif italic | Binary emphasis. No hero / support / whisper tiers, no lockup per phrase; the `stack` motion is the nearest thing and it is band-bound | The core look |
| 3 | Placement per phrase | Captions bottom-anchored in the caption band (about 73%); `plan/caption_routing.py` moves them only when a face collides; `plan/wordplay.py` sets one English word above the head | No free-space choice per phrase, no anchors to elements (card edge, between people), no variety rule | The core look |
| 4 | Text behind the subject | `cutout/` mattes one behind-the-head insert window, RVM (GPL-3.0, optional) | Captions and word moments can never go behind the head; no matte over a whole stretch | The strongest moments |
| 5 | Type that follows meaning | A type system per reel (`render/fonts.py`, `fonts/catalog.yaml`, 16 faces); faces have roles (hook, punch, key) | No face chosen by what a phrase means (handwriting for writing, script for feeling, mono for code); no onomatopoeia | Distinctive phrases |
| 6 | Rhetorical forms | Story links (contradicts, restates, corrects...), semantics key_items and ui_steps | Repetition, parallel clauses, idioms, drawn-out words, sound words, quotes and callbacks are not detected as forms, so nothing can answer them | Repetition, symmetry, idiom cutaways |
| 7 | Words summon pictures | `plan/visuals.py` and `plan/semantics.py` pick one picture per idea from its meaning; stock and library clips ranked by meaning | One picture per idea, not per noun; no metaphor or cultural reference (king, swami); no masked slot in the free space that swaps noun by noun | The Telugu reference’s whole first half |
| 8 | Speech drives framing and cuts | `plan/pacing.py` holds 1.00 and punches only on a topic shift or a jump cut; viewer_effect never adds a punch-in | No payoff punch, no build-up framing, no layout or ground change per sentence, no reaction shot (multi-camera sources are not modelled), no picture for a pause | Rhythm |
| 9 | How words are said | `plan/prosody.py`: loudness, pause before, pace; no pitch on purpose | No pitch, no lengthening (“Sooo”), no pause after; no emotion per phrase (story has viewer_effect per idea only) | Accurate hero choice, emotion-led type |
| 10 | Languages | `ingest/diagnose.py probe_language` chooses English or Telugu | Hindi and Telugu clips here were transcribed as English nonsense when left on auto; hero words in Telugu or Hindi script are not supported by `wordplay.py` (Latin only) | Any non-English reel |
| 11 | Learning this from references | `reels refs analyze` measures cuts, pacing, palette and one caption band | Blind to on-screen words: two of these videos measured “0 cuts” and the Telugu one “captions band None”, although words change every second. We cannot learn typography timing from refs today | Learning |

Already strong and reused as is: word IDs as anchors (hard rule 2), the Story Graph with roles, links and importance, semantics, faces, eyes and hands, the obstacle list for placement, the creative library as data (fonts, motions, transitions, easings), HyperFrames inserts and `render/keyframes.py`, and the QA and learning loops.

## Proposed architecture: Speech, Phrase Map, Speech Design, Compose

The pipeline becomes Speech, then Meaning, Emotion, Rhythm and Emphasis per phrase, then Editorial decisions, then Captions and visual storytelling. It keeps the project’s split: code measures and drafts, Claude judges and reviews, the creator approves. Every decision is anchored on word IDs, so hard rule 2 holds and nothing renders during development.

Speech Design is the new heart: everything above it hears and understands, everything below it places, draws and checks what it decided.

### 1. Hear (code, extends `plan/prosody.py` and ingest)

- Pitch contour per word from the speech audio with plain numpy (autocorrelation, no new dependency): pitch peak, rise or fall at phrase end.
- Lengthening (a word held well past its usual length, “Sooo”), the pause after a word as well as before it, and breath edges.
- Language per stretch: the probe learns Hindi beside English and Telugu, and a brief can pin it, so mixed or non-English speech is never silently transcribed as English.

### 2. Phrase Map (new `plan/phrases.py`, writes `analysis/phrases.json`)

Code drafts, Claude reviews and sets `reviewed`, exactly like the Story Graph.

- **Phrase**: a breath group of 2 to 7 words, cut at pauses, pitch resets and clause edges, never across a Story Graph node edge.
- **Word tiers**: `hero` (one per phrase, sometimes two in a parallel pair), `support`, `whisper` (function words, kept small) and `drop` (fillers and slips, never shown).
- **Form**: statement, question, list item, number, name, parallel pair, repetition, idiom, quote, sound word, drawn-out word, aside, callback, payoff line.
- **Feeling**: conviction, humour, awe, warning, tenderness, calm, from the words plus prosody; and the phrase’s job from its node (hook, build, turn, payoff).
- Anything the draft cannot decide is listed as `uncertain`, never invented; a hero whose spelling is unsure is never set large (as wordplay does today).

### 3. Speech Design (new `plan/speech_design.py` and `library/playbook/speech_grammar.yaml`)

For each phrase one decision in four channels, drafted by rules from the grammar file and reviewed by Claude, written into a new `speech_design` block of `edit_plan.json`:

| Channel | Choices | Driven by |
|---|---|---|
| Type | Lockup template (hero alone, lead plus hero, hero plus tail, stacked list, parallel pair, repeated), faces by meaning, size per tier, reveal motion | Tiers, form, feeling, the reel’s type system |
| Place | An intent, not pixels: free space, behind the subject, around the head, on an element, between people, letterbox, caption band | Form, importance, what the previous two phrases used |
| Picture | Hold, punch-in, pull-back, layout change, ground change, slot picture (noun by noun), cutaway, reaction shot, multiplied speaker, voice over imagery | Concrete nouns, idioms, references, the node’s role, sentence edges |
| Time and sound | Hold the pause, extend a beat, hit on the hero’s onset, sound word, riser into the payoff, silence | Pauses, lengthening, payoff position |

The grammar file holds the budgets as data: one hero per phrase; at most one behind-the-subject word in about 8 s; never the same place three phrases running; escalation toward the payoff; the caption band only where no phrase is designed. Each treatment is a technique in `library/techniques/` with its evidence (these four references) and its `applies_when` speech triggers, so selection and learning work as they do now.

### 4. Compose (code, generalises `plan/caption_routing.py` and `plan/placement.py`)

- A free-space map over time from faces, eyes, hands, the person matte and every graphic already placed.
- A typesetter that fits each lockup with the real font metrics, turns the place intent into a position, and checks reading time and collisions.
- A moment that cannot be solved is recorded as a gap with its reason, never covered.

### 5. Render (HyperFrames and FFmpeg)

- One parametric lockup template family in HTML (rendered as transparent inserts, verified as still pages in the browser), with the reveal motions from `library/creative/caption_motions.yaml` and `render/keyframes.py`.
- Depth: a person matte over the designed stretch puts the word between the background and the speaker. MediaPipe is already a dependency; its selfie segmenter (Apache-2.0) avoids the GPL RVM path, but its model is a download that needs your OK.
- Band captions in ASS stay as the fallback.

### 6. Check and learn

- New QA rows: every phrase has one hero, place variety, the hero readable and never on a face, behind-the-subject edges clean, no unsure spelling set large, the design budget kept.
- `reels refs analyze` v2 reads on-screen words over time (OCR), so a reference yields size, position and timing against its own speech and these patterns are learned, not hand-typed. OCR is a new dependency (RapidOCR, Apache-2.0, is the likely pick) and needs your OK.
- `reels learn` records the creator’s changes to heroes, places and treatments into the grammar’s stats.

### What happens to today’s modules

| Module | Becomes |
|---|---|
| `plan/wordplay.py` | One treatment (hero above the head, word swap) inside Speech Design |
| `plan/caption_impact.py` | A signal for hero choice; its density cap becomes the grammar’s budget |
| `render/captions_ass.py` stack and karaoke | The caption band fallback |
| `plan/caption_routing.py`, `plan/placement.py` | The Compose free-space engine |
| `plan/visuals.py`, `plan/semantics.py`, `plan/needs.py` | Pictures per noun and cutaways, not only per idea |
| `plan/pacing.py`, `plan/transitions.py`, `plan/sfx.py` | Read the phrase decisions: payoff punch, sentence-edge layout changes, hits on hero onsets |

## Build order and decisions for sravan

Five steps, each its own branch with unit tests and still pages in the browser, no video rendered. Steps 1 and 2 already change what a reel looks like; the rest add depth.

1. **Phrase Map and hearing**: `plan/phrases.py`, word tiers, phrase forms, prosody pitch and lengthening, the Hindi language probe. Checked on the four references’ transcripts and our own projects (nani, two-tutorials).
2. **Lockups and placement**: the grammar file, `plan/speech_design.py` for the type and place channels, the Compose engine, the lockup HTML templates. Checked as still pages at 9:16 and on contact sheets of our footage.
3. **Depth and picture**: the person matte for behind-the-subject words, and the picture channel in pacing (payoff punch, sentence-edge layout and ground changes, holds for pauses).
4. **Words that summon pictures**: the noun slot, idiom and reference cutaways, repetition, multiplied speaker, sound words, count-ups and list chips on their words, sound hits on hero onsets.
5. **Learning it**: `reels refs analyze` v2 with on-screen words, these four references entered as evidence, QA rows, `reels learn` for the grammar.

Decisions that are yours (my recommendation first):

- **Captions by default**: designed phrases replace band captions wherever a phrase is designed, with the band as fallback (recommended), or keep band captions running under every design.
- **Person matte**: fetch the MediaPipe selfie segmenter model (Apache-2.0, small, CPU) for behind-the-subject words (recommended), or reuse the optional RVM path (GPL-3.0, GPU).
- **On-screen word reading for references**: add RapidOCR (Apache-2.0) to `reels refs analyze` (recommended), or keep reference typography hand-noted.
- **Cultural cutaways** (a film character for “philosophy”): allow them only from clips you put in the library (recommended), or also from web stock when the brief allows it. Film clips carry rights questions, so nothing is fetched without you.
- **Start**: approve steps 1 and 2 as the first branch.

The three new reference folders (talk-conversation, talk-before-after, talk-rough-to-final) are in `refs/`, which git ignores; their technique cards and evidence are written in step 5, or earlier if you want them on their own.

## Refinements after the creator’s review

The engine designs the whole sequence as one editorial composition, and it optimises for the quality of the edit, not the number of designed moments. Four rules follow from that, plus stage 5.

### A. Emphasis has a shape, not always one hero

One hero word stays the default, but each phrase chooses its emphasis shape from what it says:

| Shape | When | How it is set |
|---|---|---|
| hero | one word clearly outranks the rest | hero large, the rest small (the default) |
| pair | two words score within 15% of each other, or the two limbs of a parallel | both large at one size, the rest small |
| unit | a number with its unit, or a name of several words | the whole unit set as one hero |
| line | a short, complete line that lands as a whole: a punchline, a quote, an idiom, a payoff of five words or fewer | every word at one size, no small words |
| none | no word earns emphasis | the caption band carries it |

### B. Intent first, treatment second

The Phrase Map records the intent (the feeling and how strongly it was delivered) and nothing about type. A separate step chooses the treatment from that intent plus its context: the speaker’s delivery (loud and fast, or quiet and slow), the framing (close-up, medium, wide), the reel’s style (calm or energetic), and the phrase’s place in the arc (build-up, peak or after the peak). The same “conviction” can be a slammed heavy word in an energetic reel or a quiet serif line in a calm one. The candidates and their fits are data in the grammar file.

### C. Fall back gracefully

Every designed phrase carries a confidence: the transcript’s confidence in its words, whether a face was measured while it is said, how much room the fit had to spare, and whether the Phrase Map was reviewed. Under the grammar’s floor, the phrase goes back to the existing captions and edit, with the reason written down. If the whole reel earns too few confident designs, speech design steps aside entirely and the reel renders as it did before.

### D. The sequence is the unit of design

After each phrase has its candidate treatment, a sequence pass decides which ones run:

- **Budget**: a cap on designed moments per 10 s from the pacing mode, and a rest (band captions) between designs.
- **Escalation**: sizes rise through a build-up, the peak of each section is its largest moment, and nothing before the peak outsizes it.
- **Contrast**: two designs running never share both place and arrangement; a quiet design follows a loud one.
- **Continuity and identity**: one type system per reel (at most two hero faces), one accent colour, and each kinetic form used sparingly so it stays special.

When the budget is tight, the pass drops the least important designs first and keeps the peaks.

### Stage 5: the picture listens too

The Phrase Map drives the picture through the existing pacing and keyframe engine, never new render code:

- **Punch on the peak**: the hero of a payoff or turn gets a short punch-and-settle on its own word, when the shot is wide enough and no word is set behind the head in that shot.
- **Hold the landing**: a payoff followed by a real pause keeps its silence (pause tightening skips it), so the line can land.
- **Reaction beat**: after a punchline or payoff that ends a cut, the picture stays on the speaker a little longer, inside the existing padding limit.
- **Restraint**: punches share the sequence budget with type, so a reel never gets a punch and a slammed word and a sound on every line.

## Typography, captions and text animation

The creator’s checklist of 13 typography features was audited on 2026-12-21: nine already existed, and the four missing or partial ones are now built as library data. Speech lockups keep their own builder; text behind the head never moves or follows, because its matte is cut frame by frame.

| Feature | State | Where it lives |
|---|---|---|
| Word-by-word highlighting | existed | karaoke caption motion, `captions.highlight: active` |
| Kinetic typography | existed | kinetic-text device; lockup forms count, chip, write, echo, shake, split |
| Dynamic subtitle positioning | existed | captions move off faces and gesturing hands, dock under cards, step aside under lockups |
| Keyword emphasis | existed | key words by colour, size or serif; Phrase Map emphasis shapes |
| Entrances and exits | exits added | 9 entrance motions; 6 exits (none, fade, quick, blur-out, shrink, sink), used only when a pause follows the card |
| Typography hierarchies | existed | the reel’s type system (body, key, punch, hook, note); hero, support and whisper tiers |
| Tracking and spacing | existed, now settable | `tracking_px` in a preset or the plan’s style |
| Stroke, shadow and background | now a library | `text_treatments.yaml`: outline, shadow, thin, none, glow, box, plus QA’s backing and halo |
| Text on motion paths | added | insert moves arc-in, swoop-up, orbit-drift, exit-arc (x and y on different easings) |
| Text attached to tracked objects | added | `"follow": "face"` on an overlay: rides the head, smoothed, holds at a cut |
| Context-aware font selection | existed | `reels style` voice from format and tone; Speech Design face from intent and context |
| Automatic line breaking | existed | cards break at pauses and sentence ends; lockups break by real font metrics |
| Safe-area positioning | existed | platform safe zone and caption band; boxed treatments keep their padding inside it |

Full audit in the repo: `docs/typography-2026-12-21.md`.
