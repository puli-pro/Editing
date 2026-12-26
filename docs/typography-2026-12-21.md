# Typography, captions and text animation: audit and additions (2026-12-21)

The creator asked whether 13 typography features exist in the library or the components, and to add the ones that
do not. Nine already existed. Four were missing or only partly built, and they are now built as library data with
the code that reads them. No video was rendered: the additions are checked with unit tests, `reels creative check`
and a still sheet drawn by libass on a real frame.

Since 2026-12-24 the caption motion, faces and the entrances of designed words are chosen by the reel's measured mood
(`docs/art-direction-2026-12-24.md`), and spoken phrases are set by Speech Design first; captions are its fallback.

## The 13 features

| Feature | State | Where |
|---|---|---|
| Word-by-word highlighting | existed | `karaoke` caption motion (dimmed card, each word lights as spoken), `captions.highlight: active`; `library/creative/caption_motions.yaml` |
| Kinetic typography | existed | `kinetic-text` device (`library/techniques/text_animations.yaml`), Speech Design's kinetic hero forms (count, chip, write, echo, shake, split): `plan/speech_design.py`, `render/lockup_html.py` |
| Dynamic subtitle positioning | existed | captions move to a face-free strip when a face or a gesturing hand enters the band (`plan/caption_routing.py`), dock as a card's heading, and step aside under a lockup |
| Keyword emphasis | existed | key words in colour, size or the serif face (`captions.emphasis_style`, `emphasis_scale`, `plan/wordplay.py`), Phrase Map heroes and emphasis shapes (hero, pair, unit, several, line: as many large words as the scene asks) |
| Animated text entrances and exits | **entrances existed; exits added** | entrances: 9 caption motions and the card pops; exits: `exits` in `caption_motions.yaml` (none, fade, quick, blur-out, shrink, sink), each motion names its own, `captions.exit` in the plan. A card that hands straight to the next one always cuts; only a card followed by a pause leaves with its exit. Graphics: `exit-arc` move |
| Different typography hierarchies | existed | the reel's type system (body, key, punch, hook, note per script: `render/fonts.py`, `fonts/catalog.yaml`); Speech Design's hero/support/whisper tiers |
| Text tracking and spacing | existed, now settable | `tracking_px` (presets editorial and santosh-inspired use -1); a plan's `style.captions` may now set it, and the lockup builder tracks each voice |
| Stroke, shadow and background treatments | **existed in code; now a library** | `library/creative/text_treatments.yaml`: outline, shadow, thin, none, glow (the accent as a soft glow), box (a soft panel), and QA's low-contrast fixes backing and halo. `captions.style` names one; each names its `low_contrast` partner. The existing looks render exactly as before |
| Text following motion paths | **added** | insert moves in `motion_moves.yaml` that key x and y with different easings so the text travels a curve: `arc-in`, `swoop-up`, `orbit-drift`, `exit-arc` (`"move": "arc-in"` on any graphic or kinetic word) |
| Text attached to tracked objects | **added** | `"follow": "face"` on an overlay insert: after placement, the graphic rides the speaker's head (`plan/inserts.follow_track`: the face track on the output frame, smoothed, clamped to 15% of the frame, held at a cut so it never flies across). Not for cards, stage clips or text behind the head |
| Context-aware font selection | existed | `reels style` picks the faces from the reel's mood (2026-12-24; from the format and tone before); Speech Design picks each phrase's face from its intent and context |
| Automatic line breaking | existed | caption cards break at pauses, sentence ends and the words-per-card limit and never strand a small word (`render/captions_ass.cards`); lockups break by real font metrics (`plan/speech_design.typeset`) |
| Safe-area positioning | existed | the platform's safe zone and caption band (`platforms/*.yaml`, `caption_zone`), boxed treatments keep their padding inside it, and QA checks the safe zone and overlay clipping |

## How to use the additions

- A plan or a preset: `"captions": {"style": "box", "exit": "fade"}`. `reels style` now writes `captions.exit` from
  the chosen motion (build and rise fade, glide blurs out, snap, burst, stack and dynamic leave quickly, karaoke and
  static cut).
- A graphic on a path: `{"id": "...", "move": "arc-in"}`; riding the head: `{"id": "...", "follow": "face"}`.
- New entries need no code: an exit, a treatment or a path is one entry in its file; `uv run reels creative check`
  validates them and `uv run reels creative list` shows them.

## Checked

- `tests/test_typography.py` (6 tests): the library keeps the existing looks' exact values, exits only before a pause
  and never on labels, every motion names a real exit, every path bends, the face follow rides a drift and holds at a
  cut, and a plan entry's `follow` is validated.
- `reels creative check`: 0 problems. A still sheet of all eight treatments on a two-tutorials frame.
- No video was rendered.
