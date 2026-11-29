# Picking takes

The creator films every line until it feels right. Your job is to find, for each line, the take they would pick.

## Signals in takes_packed.md
| Signal | Meaning |
|---|---|
| The same words appear 2+ times close together | Retakes of one line |
| `um`, `sorry`, "let me start again", a sentence that stops mid-way | That take failed |
| `word?` | The engine was unsure: often a stumble or a mumble |
| ‖ before a repeated line | A restart |
| A long ‖ inside a sentence | Hesitation; prefer another take if one exists |

## Rules
1. Keep the **last complete** take of each line unless it has a flub that an earlier take does not.
2. A take is complete when the sentence ends naturally (punctuation, or a pause ≥ 0.6 s after it).
3. Never stitch half of one take to half of another inside a sentence; the voice and position jump.
4. If two takes are equally clean, keep the one with fewer ‖ pauses inside it.
5. When unsure, say so in `plan.md` and name the alternative word range, so the user can swap it with one note.
