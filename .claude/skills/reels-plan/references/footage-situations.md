# Any footage: what ingest tells you and what to do

Classify the footage from `takes_packed.md`, `analysis/diagnostics.json` and `analysis/probe.json` before planning.
Never assume the creator's usual setup (4K, Telugu, one take, a face in frame). Say what you found in plan.md.

## Language
| Speech | `speech_language` | Engine and captions | Watch for |
|---|---|---|---|
| English | `en` | faster-whisper turbo; `english` captions | none special |
| Telugu + English words | `te-en` | IndicWhisper windows; `tenglish` by default (or `te-mixed`, `te-script`) | misheard English words: run `reels captions` |
| Telugu in Latin letters | `tenglish` | same engine; `tenglish` captions | transliteration is approximate |
| Telugu only | `te` | same engine; `te-script` | |
| Hindi / Hinglish | `hi-en` | turbo with language `hi` (Whisper writes Devanagari) | **Captions are not supported yet.** The bundled fonts cover Latin and Telugu only (QA `glyph coverage` fails on Devanagari), and there is no Hindi transliteration. Tell the user before ingesting; options: plan and cut with `captions.enabled: false`, or ask them to add a licensed Devanagari font (its licence text, a `LICENSES.csv` row, a preset font entry and a shaping test) |
| Any other language | not in the defaults (ingest refuses an unknown value unless `asr.language` is set) | Set `asr: {language: "<code>"}` in the brief only if the user accepts unverified accuracy | say plainly that it is untested; captions only if the script has a bundled font |
| No speech / music only | any | `(no speech found)`: there are no word IDs to cut on | Stop and tell the user; this tool edits speech |
| Unsure | blank | ingest probes up to 30 s of the spoken stretches, prefers Telugu when it hears any, and the pipeline uses what it found | when unsure (or when the transcript repeats itself) it prints ACTION REQUIRED with the exact commands and `plan validate` keeps warning: ask the user which language it is, then `reels ingest <slug> --language <L> --caption-mode <M>` |

Translation is never done: captions show what was said.

## Footage shape
| Situation | How you see it | Do this |
|---|---|---|
| Landscape or square source (16:9, 4:3) | probe width > height | `plan build` shows the whole picture as a `framed` card when a 9:16 fill would enlarge it past 2x (a 1080p or smaller landscape clip) or when it is finished film; a 4K landscape source is cropped to 9:16 around the face. Say which, and check the framing on the sheet |
| A film scene or an already edited clip | cuts inside the take (`analysis/shots.json`), signals `finished_footage`, `edited_source`, `dialogue` | It keeps its own light and camera. Use `hold` for a reveal before or after the words, `captions: false` for a sung line |
| 1080p or lower source | renderer warns about softness | Keep zoom near 1.0-1.1; tell the user punch-ins will look soft; suggest 4K for next time |
| Variable frame rate phone clip | `VFR` in the take header | Fine: the render forces constant 30 fps. Do not plan around frame numbers |
| No audio stream | ingest stops with a clear error | Ask for a file with sound; do not guess |
| Several takes (retakes) | many takes, repeated lines | Follow [take-selection.md](take-selection.md). Word IDs run across all takes; a segment lives in one take |
| One long continuous take | one take, no repeats | Select by idea, cut visually (contiguous segments keep all audio) |
| Already-edited video with music | `Audio: music bed` | Prefer contiguous segments and sentence-end cuts; cuts also cut the music. The flag can be a false positive: `reels separate <slug>` (optional, Demucs in an isolated worker) measures the music stem; if the music is real and the creator wants it lower, set `audio.separation.use` in the plan (needs approval like any change) |
| Several speakers | multiple faces | Framing follows the person whose jaw moves; verify on the sheet and set `center` if wrong |
| No face found | "no face found (centre crop)" | Centre crop is used and `face overlap` passes with 0 samples (proves nothing): check the sheet for headroom and caption placement yourself |
| Screen recording, slides, B-roll only | no face, speech over visuals | Works like no face; zoom adds little, prefer 1.0 and let content changes pace it |
| Noisy room | many `word?` marks | Judge takes by pauses and context; list doubtful lines for the user to confirm |

## Length
| Footage | Do this |
|---|---|
| Under 15 s | Warns below the 15-60 s target; fine if the user wants a short loop |
| Over 3 minutes of source | Read `takes_packed.md` take by take (grep for the take header) instead of whole; plan the best one idea per segment |
| Output over the platform maximum | Validation fails: cut until it passes; the target (15-60 s) is a warning, the maximum is a rule |
| Long-form (10+ min) | Out of scope. Say so; offer to clip a 15-60 s highlight if the user names the moment |

## When the tool cannot do it
Say what is missing and what you tried. Never invent words, translate silently, or approximate a feature that does not exist (a command from an unbuilt phase prints which phase builds it and exits with code 2).
