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
| "Telugu / Mix / Tenglish captions" | `captions.mode` (tenglish is the default; te-mixed, te-script, english; english only for English speech). One format per video; `reels captions <slug> --formats` previews the three | caption review |
| "Louder / quieter" | Not a plan change: `reels qa --fix` sets gain within ±3 dB; larger is the user's decision | Loudness in the report |
| "Use the other take" | Replace the word range with the alternative named in plan.md | `plan validate` text |
| "Remove that graphic" / "move the chip" | a hand-written entry: delete or edit it; for overlays change `x`, `y`, `scale` (the render prints a free spot if it lands on a face). An entry with `"source": "auto"` comes back on the next `plan build`: record it in `visual_overrides.json`: `use: face` to drop it, `use: asset:<id>` to swap a clip (the runner-ups are in `analysis/visuals.md`), `reject: [ids]` to rule a clip out (and, if it is a general mistake, fix the planner) | rebuild with `reels insert <slug> <id>`; `techniques check` |
| "Wrong word is big" / "more (or fewer) words big" / "move or drop that big text" | the phrase's `hero`, `hero_words`, `emphasis` (`hero`, `pair`, `unit`, `several`, `line`, `none`) or tiers in `analysis/phrases.json` (`reels phrases <slug> --check`), then `plan build`; a `source: speech` insert edited by hand is rewritten. Off for the whole reel: `"speech_design": false` | `analysis/speech_design.md` |
| "Music is too loud under me" (music in the footage) | `reels separate <slug>`, listen with `reels render <slug> --draft --audio separated`, then plan `audio.separation: {"use": true, "music_db": ...}` | `reels sound`; the approval covers the stems |
| "That number is wrong, I corrected myself" | the Story Graph keeps the slip off screen (`story.superseded`); never emphasise or draw it. Check `reels qa` `slip shown` | QA `slip shown` |
| "The demo shows the wrong steps" | edit the `ui-steps` insert's `data.screens` / `data.steps` (labels the speaker names, `at` word IDs) | rebuild the insert; frame review |
| "Bigger / smaller reveal" | the moment's `captions` override, or remove the moment; punch size is capped by the room under the chin | QA face overlap |
| "Different font / colour / style" | Not here: reels-style | |

Record every change in plan.md (one line: segment, what, why) and keep its table in step with edit_plan.json.
