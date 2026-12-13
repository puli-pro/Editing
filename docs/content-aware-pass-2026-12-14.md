# Content-aware pass: hardcoded choices made dynamic, loose parts wired in (2026-12-14)

Asked by the creator: review the whole pipeline for fixed defaults that stop it choosing from the content, replace
them where it makes sense, wire in what was built but unused, check that every stage can get the assets it needs,
update the docs, test, then merge to `main`. Branch `content-aware-pipeline`, built on `library-consolidation`.
Starting point: the architecture review (`E:\Editing\Reels editor architecture review against Main_Idea.md`) and the
pipeline audit (`docs/pipeline-audit-2026-12-13.md`). Nothing was rendered.

## Hardcoded before, decided from the content now

| What | Before | Now | Where |
|---|---|---|---|
| The look of a reel | every brief said `preset: editorial`; one house style | `preset: auto` in new briefs; `reels style` picks the preset from the format and pacing mode the content earns | `plan/style.py`, `projects/_template/brief.yaml` |
| Words per caption card | the preset's fixed range | the pacing mode's range, narrowed for fast speakers (>= 3.3 words/s), widened for slow ones, capped at 3 for Telugu script | `plan/style.py` |
| Caption entry motion | one animation (`pop`) or none | `pop`, `punch`, `fade`, `focus` or `none`, from the pacing mode; a format that avoids pop-in captions gets `fade` | `render/captions_ass.CARD_IN`, `plan/style.py` |
| Caption type voice | the preset's fonts | heavy display type (Montserrat ExtraBold) for fast, punchy or playful delivery; Inter SemiBold for measured delivery | `plan/style.VOICES` |
| Key-word treatment, case, display | the preset's | from the mode and format; serif never forced on Telugu; upper case only for a fast Latin-script list; every word on screen for interviews, stories, quotes and a beginner audience | `plan/style.py` |
| Caption size | fixed per preset | from words per card, the type voice and the face size (close-up smaller, wide shot larger) | `plan/style.py` |
| Cut rhythm (pause floor, change interval, hold limit) | the preset's | the pacing mode's `style` block in `library/playbook/pacing.yaml` (data, not code) | `library/playbook/pacing.yaml` |
| Punch-in strength | 1.15-1.22 in code whatever the source | capped by how many pixels the source has (1.10 under 0.95x, 1.18 under 1.4x, 1.30 above) and by the mode; pacing reads the cap | `plan/style.ZOOM_CAP`, `plan/pacing.plan(punch_max=)` |
| Sound level | the preset's -4 dB | the mode's level; -6 dB or lower under a music bed; beat cues off where the format avoids a sound on every move | `plan/style.py` |
| Accent colour in `high-energy` and `calm-story` | fixed lime and lilac | `auto`, measured from the footage like `editorial` (the settled colour decision) | `presets/*.yaml` |
| Story roles | six tutorial roles | plus `setup`, `payoff`, `aside`; planners read them through `story.core_role()`; the draft marks a later idea that returns to the hook's words as its payoff | `plan/story.py` |
| Brief `tone`, `audience`, `call_to_action`, `must_keep` | read by no code | profile signals (`tone_*`, `audience_*`, `has_cta`, `has_must_keep`) that the playbook, the engine's energy and the style read; the call to action marks its idea `cta`; a cut must_keep line fails validation | `refs/profile.brief_signals`, `plan/brief_check.py`, `story.apply_brief` |

TASTE and FIT. A preset named in the brief (anything but `auto`) or `"style_source": "manual"` in the plan keeps the
creator's taste: only FIT decisions apply (zoom cap from resolution, sound under a music bed). Existing projects keep
`editorial` because their briefs name it; set `preset: auto` to let the content decide.

## Built but disconnected, now wired

| Component | Was | Now |
|---|---|---|
| Playbook format `preset` and pacing mode `preset` | shown in `analysis/playbook.md`, never applied | `reels style` applies them (with the measured adjustments) and `reels plan build` runs it every round, before visuals |
| Brief fields | ignored (audit finding 6) | see above |
| `high-energy` and `calm-story` presets | no voice polish, take leveling, room tone, grade or sound kit; font names without files; no pause tightening | complete presets: the style can choose them without losing sound quality |
| Every place that read a preset file | read the bare preset | read `style.effective()` (preset + plan `style`): validation, render, QA, pacing, technique rating and checking, cover accent |
| Stock requests (tier 3) | listed, never served | `reels assets <slug> --fetch` (below) |

## Assets: can each stage get what it needs?

| Need | Source | State |
|---|---|---|
| Graphics, cards, kinetic text | HyperFrames templates, drawn locally | available |
| Screen recordings, product shots | the creator's files in `projects/<slug>/assets/` | available when supplied; a request is listed otherwise |
| Real-world B-roll | `reels assets <slug> --fetch`: Pexels and Pixabay video, portrait first, long enough for the idea, sidecar and LICENSES.csv row, then placed by `reels visuals` as a library asset | **built, not run against the live APIs** (no keys on this machine); needs `visuals.allow_web_media: true` and `PEXELS_API_KEY` or `PIXABAY_API_KEY` in `.env` |
| A diagram no template draws | a generated-insert spec (tier 4) for Claude to author | unchanged: authored on request |
| Fonts | 5 bundled OFL faces | no bundled face has the rupee sign: captions now write `Rs 500` instead of a missing-glyph box (`qa/glyphs.safe_text`); a face with ₹ needs an OFL download (ask first) |
| Sound effects | `crisp` kit; `wyzowl` installed | unchanged: wyzowl waits for the creator to listen (HANDOFF §7) |
| Music | none by design (`music/README.md`) | unchanged |

## Still fixed, said plainly

- Output size 1080x1920 is a constant in about 38 places in `render/`; both platform files use it, so nothing is wrong
  today, but 4:5, 1:1 or 16:9 output needs that refactor.
- Meaning is still found from English and Telugu cue words (`plan/beats.py`, `plan/needs.py`, `library/moments.yaml`);
  Claude's reviewed story is the way past them. No vision pass (objects, expressions, camera motion) yet.
- The caption band (y 1340-1470) still sits below the safe zone's floor (y 1250): it is the creator's choice from
  real drafts and needs a check on a real upload.
- Two type voices only: more need OFL downloads. Graphics (HyperFrames) do not use the rupee fallback yet; QA's
  glyph check reports them.
- `reels style` decisions are rules over measured signals; ratings (`reels techniques rate`) do not tune them yet.
- No draft with this pass has been watched.

## Tests

`tests/test_content_style.py` (21): style per content (fast list vs calm premium vs beginner), brief taste vs fit,
validation, effective merge, manual style kept, every pacing mode's style valid, brief signals and energy, must_keep
found through a misheard word and failed when cut, wider roles and the brief's CTA, caption motions, the rupee
fallback, the punch cap in pacing, the fetcher's gate and choice of clip. Full suite: see the commit message.
