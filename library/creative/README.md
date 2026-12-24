# The creative library

Everything creative a reel can reach for lives in data files, so the pipeline grows by adding entries, not by
changing code. The registries:

| What | File | Read by | Chosen by |
|---|---|---|---|
| Caption faces | `fonts/catalog.yaml` (files, `feel` and licences in `fonts/`) | `render/fonts.py` | `reels style`: a type system per reel (body, key, punch, hook, note per script), the faces nearest the reel's mood |
| Transitions | `library/creative/transitions.yaml` | `render/transitions.py` (build), `plan/transitions.py` (planner), `plan/sfx.py` (sound) | `reels pacing`: the cuts that mean something (warning, surprise, section, time, reveal, contrast, idea) |
| Caption motions and exits | `library/creative/caption_motions.yaml` | `render/captions_ass.py` | `reels style`: the `choose` rules in the same file; each motion names its exit |
| Text treatments | `library/creative/text_treatments.yaml` | `render/captions_ass.py` | `reels style`: the `choose` rules in the same file (a preset or the plan's `captions.style` wins); QA's low-contrast fix switches to each one's `low_contrast` partner |
| Grading looks | `library/creative/grades.yaml` | `enhance/color.py` | `reels enhance`: fits/avoid against the format, profile signals and the footage's tone; strength from the footage |
| Easing curves | `library/creative/easings.yaml` | `render/keyframes.py` (every keyframe, caption `ease`) | named in a key, a move or a caption motion |
| Moves | `library/creative/motion_moves.yaml` | `render/keyframes.py`, `render/run.keyframe_motion`, `plan/inserts.insert_motion` | a segment's or an insert's `move` in edit_plan.json |
| Art direction | `library/creative/art_direction.yaml` | `plan/art_direction.py`, `render/lockup_html.py` | `reels style`: a mood measured from the video picks how words enter and leave, the hero's ink and the palette |

**How a choice is made (2026-12-24).** Every face, entrance, exit, ink, caption motion and transition family carries a
`feel`: where it sits on six axes (energy, weight, drama, warmth, play, polish, each -1 to 1). The video's evidence
(voice energy, profile signals, feelings in the phrases, format) puts the reel on the same axes and the nearest entries
win, so there is no list of looks to pick from. To add one, give it an honest `feel`; nothing else has to change.

Each transition and caption technique also has an entry in `library/techniques/` (`apply: {transition: <id>}`, with
the profile signals that earn it), so the Compatibility Engine can choose or veto it per video and learn from ratings
(`reels techniques rate`).

## What is in it today (2026-12-24)

- **16 faces.** Latin: Inter SemiBold, Montserrat ExtraBold, Instrument Serif Italic, Anton, Bebas Neue, Poppins
  Black, Playfair Display Italic, Permanent Marker. Telugu: Noto Sans Telugu SemiBold and Bold, Ramabhadra, NTR,
  Mandali, Suranna, Gidugu, Tenali Ramakrishna. All OFL except Permanent Marker (Apache 2.0). Each carries
  a `feel` on the six mood axes.
- **20 transitions.** `cut` and `ease`, then 15 hand-built effects (flash, flash-white, dip-black, blur, zoom-blur,
  crash-zoom, whip-left, whip-right, whip-up, glitch, rgb-split, exposure, colour-bloom, iris, shake) and 3 composed in
  the file alone (spin, dream, pulse). Every one is an in-place effect on whole frames: the cut point, the frame count
  and the voice never move.
- **9 caption motions.** static, build, karaoke, stack, dynamic, two defined in the file alone (rise, burst), and two
  eased ones (glide: ease-out-cubic, snap: ease-out-expo; the `ease` field names a curve in `easings.yaml`).
- **6 caption exits** (2026-12-21): none, fade, quick, blur-out, shrink, sink. Only a card followed by a pause
  leaves with one; a card that hands straight to the next always cuts.
- **8 text treatments** (2026-12-21): outline, shadow, thin, none, glow, box, and QA's fixes backing and halo.
- **Motion paths** (2026-12-21): insert moves arc-in, swoop-up, orbit-drift and exit-arc trace curves (x and y on
  different easings); `"follow": "face"` on an overlay rides the speaker's head. Audit: `docs/typography-2026-12-21.md`.
- **8 grading looks, 17 easing curves, 16 moves** (8 for the speaker's picture, 8 for graphics).
- **Art direction** (2026-12-24): 12 word entrances, 6 exits, 5 hero inks, hue anchors for the accent and a `feel` for
  each transition family.

`uv run reels creative list` prints all of it with its state.

## Adding something

**A font.** `uv run reels creative add-font <fontsource-id> --subset latin|telugu --weight 400 --roles key,punch
--mood bold,energetic` downloads the file and its licence text, adds the `fonts/LICENSES.csv` row and the catalogue
entry (`--dry-run` shows what it would do first). Downloads need the creator's OK. Then `uv run reels lock` pins its
hash. The family name is read from the file; a Telugu face is measured and scaled to stand as tall as Noto Sans
Telugu, because libass sizes a face by its whole line span and display faces carry tall ones. Only free licences
(OFL, Apache, UFL) are taken.

**A transition.** Add an entry to `transitions.yaml` with `recipe: {head: [...], tail: [...]}` built from the
primitives listed at the top of that file (fade, blur, dblur, zoom, slide, rotate, rgbshift, noise, brightness,
saturation, vignette, shake), the meanings it serves (`means: {section: [high]}`), its sound, and a technique in
`library/techniques/` that applies it. A new meaning's words go under `cues` (any language).

**A caption motion.** Add a `per_word` entry to `caption_motions.yaml`: `word` is the ASS override block put before
each word (`$off` = ms from the card's start to the word, `$end` = `$off + ms`). To have `reels style` choose it, add
a `choose` rule (story, pacing modes, signals).

**A caption exit or a text treatment.** An entry under `exits` in `caption_motions.yaml` (`ms`, and ASS `tags` run
over the card's last `ms`), or in `text_treatments.yaml` (border style, stroke, shadow, colours, blur, padding, its
low-contrast partner, and where it reads well and where it does not).

**A word entrance, exit or ink.** An entry in `art_direction.yaml` with its CSS states (or `frames`), an honest `feel`
and a line that says what it does. `reels creative check` proves the file.

**A grading look.** An entry in `grades.yaml`: `params` at full strength (warmth, tint, shadows/midtones/highlights
colour balance, contrast, saturation, vibrance, a master curve), `fits` and `avoid` (formats, profile signals, tones)
and `skin_safe`. `reels enhance` chooses it when the content fits, at a strength measured from the footage.

**An easing curve or a move.** An entry in `easings.yaml` (a family and its parameters, or CSS bezier points), or in
`motion_moves.yaml` (tracks of keys whose `at` is start, end or a share, never seconds; `for: segment` or `insert`).
A plan then names it: `"move": "drift-right"`, or `"ease": "ease-out-back"` on a key or a caption motion.

**A reference or a look.** Use the reference pipeline (`reels refs analyze|extract|atomize`): evidence and techniques,
never free-form notes alone.

Then run `uv run reels creative check --ffmpeg` (and the unit tests). It fails on a font without its licence row or
text, a transition that FFmpeg refuses or that no technique applies, a motion without a usable template, and a
look, easing or move that does not validate or that FFmpeg refuses.
