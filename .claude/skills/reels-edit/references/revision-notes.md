# Turning notes into plan diffs

Always the smallest change. Afterwards validate, then draft. Any change voids approval and the QA patch.

| User says | Plan change | Check |
|---|---|---|
| "Cut the follow ask" | Delete that segment. If neighbours were contiguous, audio now jumps: confirm they end and start on sentence edges | New length; `plan validate` text of both neighbours |
| "Too long, get to 60 s" | Propose the lowest-value segments by reason (asks, repeats) with their seconds; delete only what the user picks | Length vs `target_seconds` |
| "Tighten the hook" | Lower the first segment's `pad_ms` before (e.g. `[0, 100]`), or move `from_word` forward past lead-in words | Hook warning gone; first word under 0.3 s |
| "Cut starts early / ends too soon" | `pad_ms` on that segment, 0-300 ms each | Padding never reaches a neighbouring word |
| "Caption says X, should be Y" | `word_overrides`: `{"w_0042": {"text": "Y", "was": "<copied from words.json>"}}`; find the id with `reels captions <slug>` | caption_review.md |
| "Hide that word" | override with `"text": ""` | |
| "More / less zoom on this line" | segment `zoom` 1.0-2.0 (1.10-1.20 is normal). Soft on 1080p sources; say so | Same-zoom neighbours merge into one hold (pacing) |
| "Wrong person framed" | segment `center: {"x":..,"y":..}` | frame-qa verdict |
| "Too many words on screen" | `captions.words_per_card` 1-4 | |
| "English / Tenglish captions" | `captions.mode` (te-mixed, tenglish, te-script, english; english only for English speech) | caption review |
| "Louder / quieter" | Not a plan change: `reels qa --fix` sets gain within ±3 dB; larger is the user's decision | Loudness in the report |
| "Use the other take" | Replace the word range with the alternative named in plan.md | `plan validate` text |
| "Remove that graphic" / "move the chip" | delete or edit that `inserts` entry; for overlays change `x`, `y`, `scale` (the render prints a free spot if it lands on a face) | rebuild with `reels insert <slug> <id>`; `techniques check` |
| "The demo shows the wrong steps" | edit the `ui-steps` insert's `data.screens` / `data.steps` (labels the speaker names, `at` word IDs) | rebuild the insert; frame review |
| "Bigger / smaller reveal" | the moment's `captions` override, or remove the moment; punch size is capped by the room under the chin | QA face overlap |
| "Different font / colour / style" | Not here: reels-style | |

Record every change in plan.md (one line: segment, what, why) and keep its table in step with edit_plan.json.
