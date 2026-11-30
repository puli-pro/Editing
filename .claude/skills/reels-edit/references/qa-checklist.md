# Reading `reels qa`

| Check | Fails when | Who fixes it |
|---|---|---|
| spec | not 1080x1920, constant 30 fps, H.264 yuv420p, AAC 48 kHz, or over the platform length | render settings or plan length |
| loudness | outside -14 LUFS ±1 or true peak above -1 dBTP | `qa --fix` (gain, ±3 dB) |
| safe zone | caption outside x 65-1015, y 270-1250 | `qa --fix` (nudge ≤ 40 px, fewer words per card) |
| face overlap | caption across a face | plan: lower zoom, or set `center` so the face sits higher |
| contrast | 25% or more of cards low contrast | `qa --fix` (caption backing box) |
| uncaptioned speech | audible speech with no caption (missed words) | ask the user for the words; add overrides only if confirmed |
| caption sync | offset > 40 ms or median > 50 ms | real fault: report it. Scatter alone is a jitter warning |

Warnings (length outside 15-60 s, over `target_seconds`) are the user's call: state them, never "fix" them by cutting silently.
`--fix` runs at most 2 loops and writes only `qa_patch.json`.
