---
ref_id: santosh-claude
judged:
  hook: {value: "Opens on a fan of phone-screen cards behind the speaker, then a huge white headline (LOOK THE SAME.) builds word by word behind his head while he speaks to camera", confidence: 0.6, evidence: ["0.00s", "0.75s", "1.00s", "1.25s"]}
  structure: {value: "Single continuous talking-head shot: cards backdrop first, then big behind-the-head headline, plus a small spoken-word caption line at chest height. Only 3 s, so nothing beyond the hook is visible", confidence: 0.5, evidence: ["0.00s", "1.25s", "2.75s"]}
  pacing_feel: {value: "No cuts in 3 s (one 3.0 s shot, 0 cuts per 10 s), so energy comes from on-screen type building in, not from editing. Feels calm in the picture but busy in the text", confidence: 0.6, evidence: ["0.75s", "1.00s", "1.25s", "2.75s"]}
  transitions: {value: "none visible; the first look is a fan of cards that gives way to the headline, how it moves can't be judged from still frames", confidence: 0.3, evidence: ["0.50s", "0.75s"]}
  typography:
    value: {class: "heavy condensed sans, all caps, white, one large headline behind the head (the last word set bigger) plus a small separate spoken-word caption line below", case: upper, words_per_card: 3, position: "headline upper third behind the head; small caption at chest height", animation: pop}
    confidence: 0.55
    evidence: ["0.75s", "1.00s", "1.25s", "1.50s", "2.25s"]
  colour_grade: {value: "Dark, near-black background (about half the frame), warm muted skin and beige shirt tones, white type. Contrasty and slightly warm; no purple is visible in this clip despite the note", confidence: 0.5, evidence: ["0.00s", "1.50s", "2.75s"]}
  sfx_music: {value: "can't tell from the sheet; the clip has no audio and measured tempo is null with confidence 0.0, so no clear beat", confidence: 0.1, evidence: []}
  replicability: {value: "medium: the head-occluding headline needs a person matte (planned for phase 7 cutout); the type and dark grade are easy", confidence: 0.4, evidence: ["1.25s", "1.50s", "2.00s"]}
techniques:
  - {id: hook-behind-head-headline, confidence: 0.6, evidence: ["0.75s", "1.25s"], params: {words: 3, case: "upper", last_word: "bigger", position: "upper third behind the head", build: "word by word"}, at: "0.75-1.5s", reason: "the headline reads while the speaker stays in front"}
  - {id: caption-small-sentence-case, confidence: 0.55, evidence: ["2.25s"], params: {position: "chest", case: "as-spoken", separate_from_headline: true}, at: "1-3s", reason: "two layers read at once"}
  - {id: colour-dark-ground-white-type, confidence: 0.5, evidence: ["0.00s", "1.50s"], params: {ground: "near-black", type: "white"}, at: "0-3s", reason: "maximum contrast for big type"}
  - {id: typography-type-roles, confidence: 0.55, evidence: ["1.00s", "2.25s"], params: {headline: "heavy condensed caps", caption: "small sans"}, at: "1-2.25s", reason: "hierarchy by role"}
  - {id: hook-floating-cards-around-head, confidence: 0.6, evidence: ["0.00s"], params: {cards: "phone screens fanned behind the speaker"}, at: "0-0.5s", reason: "topic shown before it is said"}
---

# santosh-claude

Why the creator picked it (from note.md): big type behind the head and a purple beat, studied locally only and never used in output.

What to borrow (one line each, each tied to a field above):
- hook / typography: a large all-caps headline that builds a word at a time behind the speaker's head, last word bigger (0.55-0.6).
- typography: keep a small spoken-word caption separate from the big headline so both read at once (0.55).
- colour_grade: a dark near-black ground with white type for strong contrast (0.5).

What not to borrow:
- The purple beat: not visible in this 3 s clip, and there is no audio or tempo data.
- The fan-of-cards backdrop: it is specific to this creator's topic.
- Anything about cuts, transitions or sound: the clip has none that can be measured.
