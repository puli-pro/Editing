---
ref_id: santosh-chips
judged:
  hook: {value: "Opens on a full-screen purple card with the single word 'expensive' and white sparkle accents, before any face appears", confidence: 0.8, evidence: ["0.00s", "0.25s", "0.50s", "0.32s before"]}
  structure: {value: "Four blocks: purple word card (0-0.6 s), talking head with a white 'Claude' prompt box typing 'just copy this' (0.6-2.3 s), light-grey board where spec chips (30 fps, 4 frames, 6,094, -75, 0.1s, -14 LUFS, 1.5 frames) float in around the words 'but give it' (2.3-5.6 s), then a purple '/' icon over 'one skill' leading back to the speaker with a 'Comment RAW' call to action (5.6-7 s)", confidence: 0.75, evidence: ["0.61s CUT", "2.37s CUT", "2.73s after", "5.35s before", "5.64s CUT", "6.00s after"]}
  pacing_feel: {value: "Fast and punchy: 3 hard cuts in 7 s (shot mean 1.75 s, shortest 0.57 s, longest 3.27 s), two of them in the first 3 s. The 0.57 s opener is a flash, then it settles; the long middle shot is carried by on-screen motion rather than cuts", confidence: 0.7, evidence: ["0.61s CUT", "2.37s CUT", "5.64s CUT"]}
  transitions: {value: "hard cuts", confidence: 0.55, evidence: ["0.61s CUT", "2.37s CUT", "5.64s CUT"]}
  typography:
    value: {class: "geometric bold sans, mixed case as spoken, up to 4 words per card, centred just above the lower third on the speaker; separate large type (word card, 'RAW') and small white chips on the board", case: as-spoken, words_per_card: 4, position: "lower third", animation: pop}
    confidence: 0.5
    evidence: ["0.97s after", "2.08s before", "5.64s CUT", "6.00s after"]
  colour_grade: {value: "Warm, dim, slightly low-key room footage (brown and dark tones) set against one saturated violet brand colour (#613CAB) and a light grey board; white text and white cards. Palette is violet plus neutral, not a grade on the footage", confidence: 0.7, evidence: ["0.32s before", "0.97s after", "2.37s CUT", "5.35s before"]}
  sfx_music: {value: "can't tell from the sheet; the clip has no audio track and no clear beat (tempo confidence 0)", confidence: 0.1, evidence: []}
  replicability: {value: "medium: the chip board and prompt box are simple flat graphics and fit an insert, but the speaker footage has to be shot to leave room for text, and the whole look depends on a fixed violet and grey brand system", confidence: 0.5, evidence: ["2.73s after", "0.97s after", "5.35s before"]}
techniques:
  - {id: hook-flash-word-card, confidence: 0.8, evidence: ["0.00s", "0.25s"], params: {duration_s: 0.6, words: 1, ground: "solid brand colour", accents: "white sparkles"}, at: "0-0.6s", reason: "one word stops the scroll before the face"}
  - {id: graphics-spec-chip, confidence: 0.75, evidence: ["2.73s after"], params: {values: "30fps, 4 frames, -14 LUFS", style: "small tiles", motion: "float in around the words"}, at: "2.4-5.6s", reason: "numbers are the proof"}
  - {id: structure-claim-cutaway, confidence: 0.75, evidence: ["2.37s CUT", "2.73s after"], params: {board: "light grey paper", duration_s: 3.3}, at: "2.4-5.6s", reason: "a run of numbers needs its own stage"}
  - {id: caption-small-sentence-case, confidence: 0.5, evidence: ["0.97s after"], params: {words_per_card: "up to 4", case: "as-spoken"}, at: "0.6-2.3s", reason: "captions stay out of the way"}
  - {id: colour-theme-from-footage, confidence: 0.5, evidence: ["2.37s CUT"], params: {accent: "one saturated violet", against: "neutral grey and white"}, at: "0-7s", reason: "chips read instantly on neutral"}
---

# santosh-chips

Why the creator picked it (from note.md): Santosh's Spec Chips look, where numbers fly in as chips while he talks. Studied locally, never used in output.

What to borrow (one line each, each tied to a field above):
- hook: open on one big word on a solid brand-colour card for about half a second before the face (0.8).
- structure: swap the talking head for a plain light board when a run of numbers is spoken, and let each number appear as its own small card (0.75).
- pacing_feel: few cuts, and let motion inside a long shot do the work instead of cutting (0.7).
- typography: short as-spoken caption cards of up to 4 words, with one oversized word for the call to action (0.5).
- colour_grade: one saturated accent colour against neutral white and grey so the chips read instantly (0.7).

What not to borrow:
- The purple brand colour, sparkle accents and the 'Claude' prompt box: they belong to Santosh's identity.
- The full-screen board as a replacement for the face when it would cover the speaker for long; our rules keep graphics off the face and inside the safe zone.
- Any claim about sound: the clip has none to learn from.
