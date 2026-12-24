# Reading `reels qa`

Every row of `qa/qa_report.json` is `pass`, `warn` or `fail`. The report also carries a **release call** (`blocked`,
`needs review` or `ready`) from `library/playbook/qa_checklist.yaml`, and `reels qa` writes the story and motion
findings the planners can act on to `analysis/qa_constraints.json`: the next `uv run reels plan build <slug>` uses
them (a still 10 s window or an uncovered idea becomes a strong need for `visuals`, framing at too many cuts
lengthens the `pacing` dwell). The rest are Claude's to judge.

## Delivery and picture

| Check | Fails when | Who fixes it |
|---|---|---|
| spec | not 1080x1920, constant 30 fps, H.264 yuv420p, AAC 48 kHz, or over the platform length | render settings or plan length |
| loudness | outside -14 LUFS ±1 or true peak above -1 dBTP | `qa --fix` (gain, ±3 dB) |
| safe zone | caption outside x 65-1015, y 270-1250 | `qa --fix` (nudge ≤ 40 px, fewer words per card) |
| face overlap | caption across a face | plan: lower zoom, or `center` so the face sits higher; with `framing.grid: "eyes"` and caption routing this is rare. Punch (reveal) captions already shrink to the room under the chin |
| insert on face | an overlay graphic touches a face or hair in its window | the render refuses first and prints a free spot (x, y, scale); use it, `place: auto`, or the caption band for a CTA chip (`band`) |
| insert clipping | painted pixels touch the edge of a graphic's own canvas (text cut off) | shorter text, `--compact`, or a smaller `scale`; rebuild the insert |
| contrast | 25% or more of cards low contrast | `qa --fix` (caption backing box); the look's halo usually prevents it |
| glyph coverage | a caption character is in no bundled font (Devanagari, some symbols) | a word override, or a licensed font with a `LICENSES.csv` row |
| reading time | a graphic's words are held too short to read | longer word window, fewer words |
| opening frame | frame 0 is blank | start on picture: trim the first segment's lead pad or move the first graphic |
| flicker / frame integrity | a stray one-frame flash between two cuts | a real fault in the cut list or an insert window: report it |
| flash safety | more flashes per second than the limit | fewer `flash` transitions close together |
| seek determinism | frames differ when the file is read from different points | a render fault: report it, never patch around it |
| grade seams (warn) | the colour steps at a picture-only cut (same take, zoom and layout) well above the clip's own frame-to-frame change | `enhance.color` (a manual `correct: off` or look change), or accept it when the light really changed there |
| behind text | under 70% of a behind-the-head word visible, or matte frames ≠ picture frames | a 1.0x shot with headroom; shorter word |
| sfx timing | a cue's peak more than one frame off its word, cut or insert | plan `sfx` cue or the kit's alignment |
| retention | nothing to read in the first second, or a hold past the preset's limit | split the segment, punch in, or let `plan build` add a picture |
| uncaptioned speech | audible speech with no caption (missed words) | ask the user for the words; add overrides only if confirmed |
| caption sync | offset > 40 ms or median > 50 ms | real fault: report it. Scatter on a few short words is a jitter warning (re-transcription noise) |
| speech design (warn) | too few phrases designed, or the same place three running | Claude: review `analysis/phrases.json`, then `plan build` |

## Story and motion (`qa/story.py`)

| Check | Fails or warns when | Who fixes it |
|---|---|---|
| beat coverage | an idea that asks for a picture has none and the Visual Plan recorded no reason (a recorded gap or face hold only warns) | `plan build` (via `qa_constraints.json`), or Claude adds the picture |
| change density | nothing on screen changes for a 10 s window, or fewer changes than the preset floor | `plan build` (strong need for `visuals`) |
| variety | the same graphic type runs too long or dominates | Claude: swap a picture type in `visual_overrides.json` |
| hook payoff | the hook opens a loop whose payoff is missing or comes first | Claude: story review (`open_loop_id`, `payoff_id`) or the cut |
| opening line | the hook opens with a weak word, a bare number, or runs long before the idea lands | Claude: the hook's take or first word |
| story judgment | story calls are still open (uncertain fields, unreviewed draft) | Claude: `reels story <slug> --check`, then review |
| slip shown | a corrected slip ("99... sorry, 49") is emphasised or drawn | Claude: remove the emphasis or graphic; never show the wrong value |
| pacing arc | delivery speed does not match the story's energy targets | Claude: the cut or the energy targets |
| caption impact | no word, or nearly every word, is picked out | `captions.emphasis` or the story's emphasis words |
| persistent title | a series title the Visual Plan asked for is missing | Claude: add or drop the title |
| eye line | the eyes jump more than 60 px between neighbouring cuts | `framing.eye_line`, `center`, or `pacing` (fewer reframes) |
| speaker position | the speaker jumps inside one segment | `framing.follow` or the segment's `center` |
| cut rhythm | the framing changes at 80% or more of the cuts | `plan build` (pacing dwell via `qa_constraints.json`) |
| skin tone | the face's hue shifts after the grade | the grade (`grade` in the style, or `enhance.color` look/strength) |

Warnings (length outside 15-60 s, over `target_seconds`) are the user's call: state them, never "fix" them by cutting
silently. `--fix` runs at most 2 loops and writes only `qa_patch.json`. `--no-drift` skips the 2-3 min
re-transcription while iterating; run the full check once before handing over and on the final.
