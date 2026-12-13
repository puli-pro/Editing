# Review: "Autonomous Asset Resolution Waterfall" (2026-12-12)

Creator-supplied proposal, evaluated line by line against the code and earlier decisions.

## Taken (Good)
| Idea | Why it is good | Where it went |
|---|---|---|
| `visual_need` on every idea, separate from the template | Our needs were detected after the fact; the story is where judgment belongs | story node field, validator, `reels story` table (Phase 16.7) |
| `real_world_broll` and `custom_diagram` as first-class needs | The only unserved class we had: tangible scenes and metaphors | requests with tiers 3 and 4 |
| A tier ladder shown at review | The creator approves a line, not a brainstorm | tier column in `visuals.md` |
| Opt-ins and caps in the brief; Tier 3+4 budget | Prevents a slideshow of mismatched pictures | `brief.yaml` `visuals:` and `max_external_per_60s` |
| Offline or low-relevance fallback to the face | Never stall, never place off-topic footage | tier 5 is the default until a source is approved |

## Changed
- **Tier 2, the HyperFrames registry, is not an automatic tier.** The 2026-12-11 audit (`docs/registry-audit.md`) found no per-item licence, bundled fonts and images of unstated licence, GSAP from a CDN, 16:9 canvases and fixed palettes. A block is used only as a reference we redraw in our own style (as `notification` was), never pulled in. The slot is the library tier instead.
- **"Fetch before the approval gate" needs a durable OK.** Our rule is to ask before any download. `allow_web_media: true` in the brief is that standing OK (default false), limited to Pexels and Pixabay video, photo and illustration, never music.
- **Phases 15 and 16 were accepted and merged**, so this lands as Phase 16.7, not a rewrite.
- **The need list is finer than five classes.** The five become the story's coarse `visual_need`; the 20+ needs in `library/capabilities.yaml` stay the planner's detail.

## Test cases the pipeline had not considered (now covered or recorded)
1. A Telugu idea cannot be searched: stock sites need English. `broll_query` is required for a request; without it the status says so (tested).
2. A library clip should beat a request (tested), and a request must never place anything by itself (tested).
3. An unused `must_include` asset must warn, not vanish (tested).
4. External sources must be capped together per minute (tested).
5. Not covered yet, needed before any fetcher: landscape stock cropped to 9:16 without cutting the face; clip shorter than the idea; stock audio muted; stock graded with `look.json`; licence text and URL logged per file; provider terms re-checked (they change; the rate limits quoted in the proposal are unverified here); no Pixabay music; framecheck, readcheck and face safety on every fetched or generated asset before it reaches approval; a generated insert stays in `projects/<slug>/generated_inserts/` until promoted.

## Not built, awaiting the creator's go-ahead
(2026-12-14: the Pexels/Pixabay fetcher is built as `reels assets <slug> --fetch`, gated by the brief's
`allow_web_media` and a key in `.env`; not yet run against the live APIs.) `insert-builder` generation under `generated_inserts/`, `reels insert promote` after a positive `reels techniques rate`.
