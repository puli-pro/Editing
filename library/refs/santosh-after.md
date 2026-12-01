---
ref_id: santosh-after
judged:
  hook: {value: "No cut in the first 3 s (measured). Speaker on camera with small phone-style cards floating around his head, then big white caps words pop on one after another (LOOK, THE, SAME, SAME) while small lowercase captions run underneath. Energy comes from overlays, not edits.", confidence: 0.75, evidence: ["0.50s", "1.00s", "1.25s", "1.50s", "1.75s", "2.75s"]}
  structure: {value: "Talking head alternating with full-screen designed graphic scenes: a grey paper board with card thumbnails (3.54s CUT, 7.77s CUT), a purple Claude chat window (16.47s CUT) and a Rule Book panel (26.58s before). Each graphic illustrates the line being spoken, then cuts back to the speaker.", confidence: 0.7, evidence: ["3.25s before", "3.54s CUT", "3.90s after", "7.77s CUT", "8.13s after", "16.47s CUT", "26.58s before", "26.87s CUT"]}
  pacing_feel: {value: "Measured mean shot 2.57 s, median 2.5 s, 3.59 cuts per 10 s, longest 5.17 s: a steady, unhurried explainer pace, not frantic. The first 3 s hold on one shot, so the opening is carried by the text and cards.", confidence: 0.7, evidence: ["3.25s before", "3.54s CUT", "7.77s CUT", "16.47s CUT"]}
  transitions: {value: "hard cuts", confidence: 0.6, evidence: ["3.54s CUT", "7.77s CUT", "16.47s CUT", "26.87s CUT"]}
  typography:
    value: {class: "two classes: hook cards in heavy geometric sans, all caps, 1 word per card, upper area, white; running captions in small lowercase sans, 1-3 words, lower middle, white on the face footage and dark on the light graphics, one key word tinted purple", case: as-spoken, words_per_card: 2, position: "lower third", animation: pop}
    confidence: 0.5
    evidence: ["1.00s", "1.25s", "1.50s", "16.47s CUT", "16.83s after", "26.58s before", "26.87s CUT"]
  colour_grade: {value: "Face footage is warm, dark and low key (dim room, soft contrast). Graphic scenes are light paper grey, with one saturated purple (#46209D, 7 percent of frames) used for a full-screen background and for the accent word. Measured palette is mostly near-black, light grey and warm taupe.", confidence: 0.7, evidence: ["0.00s", "3.90s after", "16.47s CUT", "26.58s before"]}
  sfx_music: {value: "can't tell from the sheet. Measured tempo confidence is 2.58 (under 3), so there is no clear beat; loudness is -14.2 LUFS.", confidence: 0.1, evidence: []}
  replicability: {value: "medium. Overlay captions, hook words and a spoken-line-matched insert are easy; the polished paper-board and UI-mock graphic scenes need custom HyperFrames inserts built per video. Cards in the hook sit around the face, not on it, which fits our nothing-on-the-face rule.", confidence: 0.55, evidence: ["0.50s", "2.75s", "3.90s after", "16.47s CUT"]}
techniques:
  - {id: hook-uncut-opening-with-word-cards, confidence: 0.75, evidence: ["0.50s", "1.25s", "1.75s"], params: {cuts_first_3s: 0, words: "LOOK / THE / SAME, one per card, last bigger", captions: "small lowercase underneath"}, at: "0-3s", reason: "energy from overlays, not edits"}
  - {id: structure-claim-cutaway, confidence: 0.7, evidence: ["3.54s CUT", "16.47s CUT"], params: {boards: "grey paper board, chat window, rule book", back_to_face: "hard cut"}, at: "3.5-4s, 7.8-8.1s, 16.5-17s, 26.6-27s", reason: "each claim gets a picture"}
  - {id: caption-key-word-only, confidence: 0.5, evidence: ["16.83s after"], params: {tint: "one purple key word"}, at: "16.8s", reason: "one word carries the point"}
  - {id: pacing-change-every-hold-limit, confidence: 0.7, evidence: ["3.54s CUT", "7.77s CUT"], params: {shot_median_s: 2.5, cuts_per_10s: 3.6}, at: "0-31s", reason: "steady explainer pace"}
  - {id: hook-floating-cards-around-head, confidence: 0.75, evidence: ["0.50s", "2.75s"], params: {cards: "small phone cards around the head"}, at: "0.5-2.75s", reason: "topic shown around the face"}
---

# santosh-after

Why the creator picked it (from note.md): Santosh's edited before/after example from the creative reference site, the main look; studied locally, never used in output.

What to borrow (one line each, each tied to a field above):
- hook: hold one shot for the first 3 s and drive it with stacked one-word caps cards plus small floating elements beside the face (confidence 0.75).
- structure: back every key claim with a full-screen designed insert, then cut back to the speaker (confidence 0.7).
- colour_grade: light paper-grey graphic scenes with a single saturated purple accent, repeated on one caption word (confidence 0.7).
- typography: split big caps hook cards from small lowercase running captions, tinting one key word (confidence 0.5).
- pacing_feel: aim for about 2.5 s shots, with hard cuts timed to the insert changes (confidence 0.7).

What not to borrow:
- The footage, the speaker, the on-screen products and the exact layouts of the graphic scenes.
- Any claim about sound or music (not visible on the sheet).
- Caption position and timing as measured: the caption detector found no band (confidence 0.36), so use the sheet only as a loose guide.
