# Why the two-tutorials reel looked generic: root causes (2026-12-14)

Each cause was traced in the code and checked against the project's own logs (`projects/two-tutorials/logs/build.log`, `analysis/*.md`).

## 1. The same person shows twice
- `render/layout.py` `resolve()`: `lower_stage` and `blur_chapter` defaulted to `background: "blur"`, which is the frame itself (216x384, sigma 5). That leaves a recognisable second speaker behind the window. **Fixed:** the default is now `wall`, the footage's wall colour; `blur` is used only when named.
- `render/devices_html.py` `surface_css()`: full UI cards put a 36 px blur of the speaker under a 66-80% scrim, with a sharp speaker window on top, so a ghost showed through. **Fixed:** the scrim is opaque once in, and the blur remains only as the bridge in and out. Test updated (`tests/test_storytelling.py`).
- `plan/compose.py`: the cut-out layouts were offered (`aside-left`, `aside-right`, `cutout-below-title`; matte model present) but never won. The score is technique score + `FIT_WEIGHT 4.0 x slot scale`, and the window-below stage is the largest, so it gets about 0.84 and wins every time. `REPEAT_PENALTY 0.75` cannot overcome that, so all 4-5 layouts were window-below. **Fixed:** cap the fit term at a readable size (about 0.7), raise the repeat penalty with each use, and favour the cut-out on hook, turn and payoff ideas.

## 2. No real, contextual pictures (bank, Play Store)
- `assets/` is empty (only README and LICENSES.csv), and web stock (`plan/fetch.py`) is off by design (`visuals.allow_web_media: false`, no key). The sources ladder can only list requests (`capability_gaps.md`). It never retrieves or generates anything.
- There is no entity-to-visual resolver. Entities become generic SVG icons (`render/icons.py`: bank, card, store).
- An existing Play Store pill (`search-pill` kind `app`, n03 "Housing") was planned in round 1 of `plan build`. In round 2 it was **evicted by the planner's own caption emphasis**: `focal_events` counts automatic `captions.emphasis` pops as fixed, and `_clear_of` sends the graphic back to the face. This is a feedback loop inside `plan build`. **Fixed:** caption pops must never evict a graphic.

## 3. The banking UI looks like phone settings
- `plan/beats.py` `read_window`: the ui_mockup rows are "the nearest English noun before a UI verb" ("App", "Credit"), with no app name and no domain.
- `plan/visuals_apply.py` `_template_data`: it keeps only `tap` steps and writes an empty title.
- The `ui-steps` builder defaults to the placeholder "Search settings" and coloured settings tiles.
- Policy constraint: `reels-plan` says to never imitate a real app's screens. The right fix is a *domain* screen (payment: amount field, payee, Pay button) under the app's spoken name, not a copy of the app.

## 4. No typing animation
- `ui-steps` already supports `do: "type"`, with character-by-character typing. **Built, never connected:** `_template_data` drops everything except taps, so "enter amount / enter details" never becomes a type step. The builder can also only type into a search field, not into form fields.

## 5. HSF100 not prioritised
- ASR: IndicWhisper heard "హెచ్ఎస్ అన్నింటం" and lost "F100". The letters-plus-digits code is not in the transcript.
- `beats.spoken_letters` accepts only a whole word of letter names, never the digits that follow. Nothing matches a spoken prefix ("HS") against a code-shaped glossary or brief term.
- The pipeline did choose a code pill (n07), but its text was "HS?". I then replaced it by hand with "0%", because the code was unknown. **Fixed:** a brief or glossary `codes` entry resolves the letters by prefix, the code word becomes forced caption emphasis, and the pill is protected from restraint.

## 6. No money moving
- `beats_html.flow_diagram`: the nodes pop and the arrows draw, but nothing travels along them. **Fixed:** add a payload token (₹ coin) that travels each arrow when `MOVE_WORDS` and a money entity are spoken.

## 7. No Follow button
- `visuals.plan` CTA path: `_cta_pill` offers only `follow-profile`, which needs a handle. The brief has none, so the engine rejected it (`beats.md`: "needs has_handle") and the CTA went to the face.
- **Built and chosen, never connected:** `graphics-follow-chip` (template `follow-cta`, no handle, pops and taps) is in this reel's recipe but has no planner path. The same holds for `prop-tap` (like, save, share).
- **Fixed:** fall back to `follow-cta` with the spoken verb ("Follow", "Subscribe").

## Broader causes
- Understanding is lexical: cue-word sets plus Telugu prefixes (`beats.TE_CUES`). No model reads meaning at plan time; Claude's story review is the only semantic step.
- Several components are built but not wired: typing steps, `follow-cta`, `prop-tap`, cut-out compositions (wired but out-scored), web stock fetch (opt-in, off).
- Restrictive rules: `MIN_TAPS 2`, the focal rule against the planner's own caption pops, and the fit-dominated composition score.

## Models: planned, configured, actually executed
| Model | Task | Status on this reel |
|---|---|---|
| IndicWhisper te medium (CT2, `models/ct2/indicwhisper-te-medium`) | Telugu ASR | **Ran.** `words.json` engine/model fields |
| Whisper large-v3-turbo (HF, faster-whisper) | language probe when `speech_language: auto`; default for English/Hindi | Ran on the first ingest (auto, misdetected English); not used after te-en was set |
| vasista22 whisper-telugu-large-v2 (HF + CT2, 3 GB) | alternative Telugu ASR | Configured and downloaded, **never used** (needs brief `asr.model`) |
| MediaPipe BlazeFace + Face Landmarker | faces and eyes | **Ran** (`faces.json`) |
| MediaPipe Hand Landmarker (HF litert-community, pinned) | hands | **Ran** (`hands.json`, 167 sightings) |
| RVM mobilenetv3 (GPL, `models/rvm`) | person matte for cut-out layouts and text behind the head | Wired (`render/run._layout_mattes`), **not run**: no cut-out layout was ever chosen (see 1) |
| MediaPipe selfie_multiclass | CPU matte fallback | Wired, not run |
| Demucs (voice/music separation) | would let music-bed footage be tightened | Planned in `library/resources/tools.yaml`, **not implemented** |
| WhisperX, sparse vision pass, any semantic or LLM model | alignment, gestures and screen content, meaning | Not implemented (deferred in `docs/plan.md` Rev. 7) |
| Image or video generation, stock search | contextual pictures | Not implemented / opt-in off |

## After the fixes (2026-12-15, plan only, nothing rendered)
`reels visuals two-tutorials` and `reels layouts two-tutorials`, read without `--apply`, with `HSF100` added to the brief glossary:
- n03: the Play Store "Housing" pill is back (caption pops no longer evict pictures).
- n02: the flow diagram carries `payload: rupee`, so a ₹ token rides the Credit card → Bank arrow.
- n04 and n06: payment screens titled "Housing"; "enter details" is now a typing step into a masked field.
- n07: the code pill reads HSF100, is completed from the brief and marked priority.
- n12: a Follow button pressed on "follow" (no handle needed).
- Layouts: the cut-out moves now win (aside-right for the flow diagram, aside-left for the toggles) instead of window-below every time.

Still lexical, so still open:
- n04's rows are "App" and "Credit" (the nearest English nouns), where the speaker means "Pay on Credit". Better labels need a meaning-level read of the transcript: Claude's story review, or a language model in the loop.
- Real photos and logos still need a library or web stock (opt-in, needs the creator's OK and a key in `.env`).
