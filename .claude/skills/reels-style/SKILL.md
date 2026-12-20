---
name: reels-style
description: Defines and applies the look of a 9:16 reel for any language or footage: presets (Clean Punch, High-Energy, Calm Story), caption mode (Telugu script, mixed English words, Tenglish, English), fonts, colours, accent word, backing box, punch-in rhythm, animated inserts, slow push-in, and reference-reel analysis. Use when the user asks for a style, preset, font, caption colour or size, "make it more energetic or calmer", a title or motion graphic, or to match another reel's look, even when the user only says 'make it pop' or 'more like X'. Not for cutting, take selection, or fixing a draft's timing or wording (reels-plan, reels-edit).
---

# reels-style

## Hard rules (read first)
0. **Creative reference: https://santoshclaudeskill.pages.dev/** — every look aims at it; read `docs/creative-direction.md` first. The `editorial` preset is the default for new work. Our rules below win where they conflict.
1. **Never run `reels approve`, never touch `approved.json`.**
2. **Any look change after approval needs a new approval.** `reels approve` records the preset file's hash and `render --final` refuses if it changed; plan-level looks (`preset`, `captions.mode`, `words_per_card`, `zoom`) change the plan hash. Tell the user: "This changes the look of what you approved; watch a new draft and approve again." 
3. Edit looks only in `presets/*.yaml` or the plan's caption fields. A new preset stays `status: draft` until the user approves it on a real draft.
4. Fonts, sounds, music: each needs a row in its folder's `LICENSES.csv` and an OFL or permissive licence. No GPL or non-commercial assets in the repo.
5. Captions stay inside the platform safe zone with enough contrast: verify with `reels qa`, not by eye alone.
6. Restraint: one change per idea change. Do not stack effects.
7. **Inserts never cover a face or hair, on any video.** The render refuses an insert on a face and prints a free spot (x, y and, if needed, a smaller scale); QA re-checks it (`insert on face`). Never override this: if nothing fits, use shorter text, other words (a wider shot), or no insert.
8. **Pipeline first, not just the video.** Any correction or input from the creator must go into the pipeline (code, rules, presets, templates, skills) or into the learning we have built (`reels learn` → glossary and LESSONS.md, `reels techniques rate` → technique stats, the technique library and relations), not only into one video's plan. Fix the video too, but the fix that matters is the one every future video inherits. A look note becomes a preset, template or rule change, not a one-off tweak.

## What exists now
- **The look from the content** (`uv run reels style <slug>`, also run by `reels plan build`): picks the base preset and writes a `style` block into the plan (words per card, caption motion `pop`/`punch`/`fade`/`focus`/`none`, type voice, emphasis, case, display, size, cut rhythm, punch cap, sound level, ending), each with its reason in `analysis/style.md`. A look note is usually a change to how `reels style` decides (pipeline first), not a hand edit of the block. A brief that names a preset, or `"style_source": "manual"` in the plan, keeps the creator's taste; fit decisions (punch cap from the source's pixels, sound under a music bed) always apply. Allowed `style` keys: `.claude/skills/reels-plan/references/edit-plan-schema.md`.
- **Presets** (table in `presets/README.md`; bases under `style`): `editorial` (default: Inter SemiBold + Noto Sans Telugu SemiBold, 1-2 words, sentence case, soft shadow, size 1.15, accent/halo/grade `auto`, serif-or-colour key word, captions.display hybrid, natural zoom: 1.00 / punch 1.2 / push 1.12), `santosh-inspired` (draft, rhythm measured from the reference), `calm-story` (3-4 words, eased 8% push-in), `high-energy` (both completed 2026-12-14, accents `auto`), `clean-punch` (classic upper case + yellow; dated, keep for old projects).
- **Switching preset** = set the plan's `preset` (or the brief's `preset`; `auto` lets `reels style` choose). The look changes at once; the cut rhythm does not: pacing warnings against the new hold limit mean a re-cut (reels-edit).
- **Caption formats** (plan `captions.mode`, one per video): `tenglish` (default for Telugu speech), `te-mixed` (Mix), `te-script` (Telugu), `english`. Parameters: [references/captions.md](references/captions.md).
- **Type system, caption motion, transitions**: `reels style` gives each reel a set of faces per role (body, key, punch, hook, note) from `fonts/catalog.yaml` by its voice, and a caption motion from `library/creative/caption_motions.yaml`; `reels pacing` puts a transition on the cuts that mean something, from `library/creative/transitions.yaml`. All three are data: a new font, caption reveal or transition is one library entry (see `library/creative/README.md`), checked with `uv run reels creative check --ffmpeg`. A look note about any of them goes into those files or their `choose`/`menu` rules, not one plan.
- **Backing box** for low contrast comes from `reels qa --fix`, never by hand.
- **Slow push-in**: segment `push` (1.0-1.15) or the preset's `punch_in.push_in`.
- **Inserts** on word IDs (`inserts/` folder, plan `inserts`): `overlay` graphics (alpha, never on a face; the render prints a free spot) or full-frame `card`s (captions hidden during them). Make one with `uv run reels insert <slug> <id> --template <name>` (HyperFrames, about 25 s) or the `insert-builder` subagent. Templates in `hyperframes/templates/`: `hook-card` and `section-card` (paper cards, `--emph` word in Instrument Serif, `pip` keeps the speaker in a circle), `section-chip`, `follow-cta`, `spec-chip`, `breadcrumb`, and the data-driven devices `title-header`, `word-swap`, `chapter-card`, `prop-meter`, `prop-toggles`, `prop-tap`, `checklist`, `follow-profile`, `ui-steps` (UI rows get money/app/settings icons; show only labels the speaker names plus neutral filler), `handle-mark`, `kinetic-text` (`data.effect`: fade-up, blur-in, split-reveal, marker-highlight, word-stagger, number-count-up on a real metric only; tracking-expand and typewriter only for Latin captions) (plan entry `template` + `data` with word IDs in `at`; `reels insert <slug> <id>` reads them; shapes in `library/devices.yaml`). All colours come from the measured theme. Overlays are placed off the face by the render; a CTA chip may take the caption band (`"band": true`); a card may dock captions (`"captions": "dock"`).
- **Cover**: `uv run reels cover <slug> --text "<hook line>" --emph <word>`: the best-framed single-face frames are checked in the image for a closed mouth (no teeth, no open cavity), the line goes above the head or below the chin (never on the face) in the reel's measured theme, an image in `projects/<slug>/covers/`.
- **Text behind the head** (Phase 7): plan insert `mode: behind` with the `behind-word` template (one short word in caps, auto-fitted to one line; `--emph` tints it). Put it on a 1.0x shot with headroom, 1-6 s: on the creator's close-up it kept 84% visible at 1.0x and 67% at 1.12x (QA needs 70%). The render mattes the window (RVM on the GPU, MediaPipe fallback); `uv run reels cutout <slug> <id> [--engine]` mattes one window to check it first. Needs `uv run reels setup --cutout` once.
- **Adaptive look**: `editorial` sets `accent: auto`, `halo: auto`, `grade: auto`: `uv run reels look <slug>` measures the caption band and frame (accent chosen across the whole hue wheel: 4.5:1 on what is behind the words, rich not neon, never the shirt's own hue, in harmony with the wall; one theme hue carried into every card and device; halo when white text would read under 4.5:1; card paper warm/cool/neutral; a bounded grade; a vignette only on flat light). A brand colour goes in the brief's `brand_colors` (a preference). Set a hex instead of `auto` only when the creator asks for a fixed colour.
- **Moments and motion**: beats in `library/moments.yaml` coordinate zoom, music, sound and caption style; zoom changes on continuous speech glide; cards keep the speaker in a circle with `pip`.
- **Sound**: `uv run reels sound <slug>` shows what the render will do. Graphics sound by their family (beat cues: card or stage whoosh, number lands, notice rings, mark snaps; nothing under 1 s, at most 2 per second), takes are leveled from prosody, room tone sits at the footage's floor (never on a music bed), the music gets a 2 kHz dip; options in the preset `audio:` / `sfx.auto:` and the plan `audio:`. Kit `crisp` (wyzowl is installed, in no preset until the creator has listened). Plan `sfx` cues on words for anything extra; QA `sfx timing` must pass. Music only from `music/` with a licence row, 18 dB under the voice. Music already under the voice in the footage: optional `uv run reels separate <slug>` (Demucs stems), used only when the plan sets `audio.separation.use`.
- **Match a reel the user likes**: Reference Intelligence, [references/reference-analysis.md](references/reference-analysis.md) (`reels refs analyze | sheet | aggregate | promote`, `ref-analyst` subagent).

## Script and language limits (check before promising a look)
| Captions in | Status |
|---|---|
| Latin (English, Tenglish) | Inter SemiBold (editorial) or Montserrat ExtraBold (classic): works |
| Telugu script | Noto Sans Telugu SemiBold / Bold with the complex shaper: works |
| Devanagari (Hindi) and any other script | **No bundled font, so not supported.** Needs an OFL font, its licence text, a `LICENSES.csv` row, a preset font entry and a golden shaping test |

- **Techniques**: `uv run reels techniques search <words> --for <slug>` finds what the library knows (with evidence); `reels techniques select <slug>` is the recipe for this video. A look change should come from the recipe or a reason in plan.md.
- **Transitions**: segment `transition` `ease` (default glide), `cut` (snap on a punchline) or `flash` (theme colour into a new chapter).

## Not built yet (say so, do not fake it)
69 candidate techniques in `library/techniques/` (status `candidate`, excluded from selection unless
`--include-candidates`; list them with `uv run reels techniques list --status candidate`), for example whip/slide and
directional reveal transitions, speed ramps, match cuts, floating cards around the head, lock-screen demo, a condensed
display face, minimal serif titles, slow cinematic reveal, parallax, warm-neutral grade intent, atmospheric riser and
12 kinetic effects; typed transitions; full background replacement (only windowed mattes for text behind the head and
the `cutout_foreground` layout are built).

## Steps
1. Read the brief (`tone`, `goal`) and `presets/`. Ask only what changes the look.
2. Map the request to one parameter in [references/captions.md](references/captions.md). Change the fewest values.
3. `uv run reels plan validate <slug>`, `uv run reels render <slug> --draft`, `uv run reels qa <slug> --fix --no-drift`, then `frame-qa` on the sheet.
4. Report the parameter, old and new value, QA result and draft path. Ask the user to watch and approve.
