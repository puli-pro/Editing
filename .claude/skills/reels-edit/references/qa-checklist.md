# Reading `reels qa`

| Check | Fails when | Who fixes it |
|---|---|---|
| spec | not 1080x1920, constant 30 fps, H.264 yuv420p, AAC 48 kHz, or over the platform length | render settings or plan length |
| loudness | outside -14 LUFS ±1 or true peak above -1 dBTP | `qa --fix` (gain, ±3 dB) |
| safe zone | caption outside x 65-1015, y 270-1250 | `qa --fix` (nudge ≤ 40 px, fewer words per card) |
| face overlap | caption across a face | plan: lower zoom, or `center` so the face sits higher. Punch (reveal) captions already shrink to the room under the chin (`run.punch_room`) |
| insert on face | an overlay graphic touches a face or hair in its window | the render refuses first and prints a free spot (x, y, scale); use it, or the caption band for a CTA chip (`band`) |
| contrast | 25% or more of cards low contrast | `qa --fix` (caption backing box); the look's halo usually prevents it |
| sfx timing | a cue's peak more than one frame off its word, cut or insert | plan `sfx` cue or the kit's alignment |
| behind text | under 70% of a behind-the-head word visible, or matte frames ≠ picture frames | a 1.0x shot with headroom; shorter word |
| retention | nothing to read in the first second, or a hold past the preset's limit | split the segment, punch in, or add the device the words earn |
| uncaptioned speech | audible speech with no caption (missed words) | ask the user for the words; add overrides only if confirmed |
| caption sync | offset > 40 ms or median > 50 ms | real fault: report it. Scatter on a few short words is a jitter warning (re-transcription noise) |

Warnings (length outside 15-60 s, over `target_seconds`) are the user's call: state them, never "fix" them by cutting
silently. `--fix` runs at most 2 loops and writes only `qa_patch.json`. `--no-drift` skips the 2-3 min
re-transcription while iterating; run the full check once before handing over and on the final.
