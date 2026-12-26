# Art direction and the text regression, 2026-12-24

The creator re-made the Nani reel several times and saw the text design get worse after `a2d8a24`. This records what had
drifted, what was never adaptive in the first place, and what changed.

## What drifted after a2d8a24

| Symptom | Cause | Fix |
|---|---|---|
| Square clips lost their designed type | `46e5252` grew framed cards until no stage was left | `render/layout.adapt_frame(type_stage=True)` keeps room when Speech Design is on |
| No large design meant no quiet lines either, so the reel fell back to plain captions | quiet lines ran only when a design was kept, and a short clip needed two | quiet lines run on their own; a clip of six phrases needs one design |

## What was already weak

| Symptom | Cause | Fix |
|---|---|---|
| "GANG LEADER" was whole for about 0.1 s | a lockup left with the pause after it, and running speech has none | `speech_design.settle`: hold over the next phrase until something needs the place, else bring later words up to 0.25 s early |
| Telugu phrases started on a case word (lo, tho, ki) | breaks followed English word order | postpositions stay with their word (`plan/phrases.py`) |
| Different videos looked alike: one accent, one entrance, the same faces, 4 of 9 caption motions unreachable | looks were chosen by a few named voices and presets | the mood space below |
| An outlined word whose letters arrive one by one stayed hollow (found 2026-12-26) | each letter's own animation hid the fill | each letter carries its fill (`render/lockup_html.py`) |
| The rupee sign was a hairline | no bundled face has it | drawn to the stem, height and width of its face |

## The mood space

Six axes, each -1 to 1: energy, weight, drama, warmth, play, polish. Evidence from the video (voice energy, profile
signals, the feelings in its phrases, its format) gives one point. Every face, entrance, exit, ink, hue, caption motion
and transition family carries a `feel` on the same axes, and the nearest wins. Each phrase leans the point its own way
(a warning, a loud line, the peak), so the hero of one line can press in while the next comes into focus. The same video
always gets the same answer. Plans made before this have no `style.art` and draw as they did.

## Checked, and not checked

Plans were rebuilt on copies of four videos (Nani, Maharshi, two-tutorials, story-sample-18) and the lockups reviewed as
still pages on their real frames. The still review found and fixed: a wipe that kept the page's base blur, a label bar as
tall as a slab in Telugu, a line on a cheek in a shot where no face had been measured. No video was rendered, so motion,
matte edges behind the head and sound still need a draft.

## The word that carries the phrase, and where plain captions stay

Loud light words ("anyone", "way", "already", "ippudu", "sir") now give way to the full word they lean on; what follows a
"not", a joined word ("plus-size") and the last full word of an English phrase count for more. A line never breaks after
"way" or "too", nor before "me" or "them". Faces are read per shot (`faces_seen`): a face in the next shot neither blocks
this line nor vouches for it.

How many words of a phrase go large is not fixed: see "How many words go large" in `docs/speech-design-2026-12-20.md`
(2026-12-26).

Plain captions remain the better choice when a graphic or full-frame picture holds the moment (13 of the 28 phrases in
two-tutorials: a second design would compete with it), when gesturing hands fill the chest, and in close-ups where the
face fills the frame (most of story-sample-18). They still take the reel's faces, colour and motion.
