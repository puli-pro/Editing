---
ref_id: <ref-id>
judged:
  # value: what you saw. confidence: 0-1 (0.5 = a guess you would bet on, 0.9 = obvious on the sheet).
  # evidence: frame labels from refs/<ref-id>/sheet.jpg (e.g. "0.50s", "12.34s CUT"). No evidence, no claim;
  # if the sheet cannot show it, say so in value with confidence <= 0.2 and evidence [].
  hook: {value: "", confidence: 0.0, evidence: []}
  structure: {value: "", confidence: 0.0, evidence: []}
  pacing_feel: {value: "", confidence: 0.0, evidence: []}        # read measured.json pacing first
  transitions: {value: "hard cuts", confidence: 0.0, evidence: []} # frames show cuts, not motion: be modest
  typography:
    value: {class: "condensed bold sans", case: upper, words_per_card: 2, position: "lower third", animation: pop}
    confidence: 0.0
    evidence: []
  colour_grade: {value: "", confidence: 0.0, evidence: []}
  sfx_music: {value: "", confidence: 0.0, evidence: []}           # measured.json tempo: confidence < 3 = no clear beat
  replicability: {value: "high | medium | low, and why", confidence: 0.0, evidence: []}
# Techniques this reel shows, by id from library/techniques (`uv run reels techniques search <words>`).
# Store the decision, not a tag: WHEN (at: time range), the visual EVIDENCE (frame labels), WHY the editor did it
# there (reason), WHAT it was composed with (with: technique ids used together on screen) and WHEN it applies
# (applies_when: profile signals, src/reels/refs/profile.py). `reels refs extract <ref-id>` turns each into evidence
# and relations (library/techniques/combinations.json). A technique the library lacks goes in "What to borrow"
# without an id; extract queues it in library/techniques/inbox.md to be written up.
# `params:` holds the concrete values an editor would copy (sizes, durations, words, colour roles, motion): they
# become the parameters of the recipe atom (library/recipes/<ref-id>.json) extracted from this link.
techniques:
  - {id: "", at: "0-3s", evidence: [], confidence: 0.0, reason: "", with: [], applies_when: [], params: {}}
---

# <ref-id>

Why the creator picked it (from note.md):

What to borrow (one line each, each tied to a field above):

What not to borrow:
