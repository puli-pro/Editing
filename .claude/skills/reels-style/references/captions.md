# Caption and look parameters

| Request | Where | Value |
|---|---|---|
| Telugu script, English words in English | plan `captions.mode` | `te-mixed` (default for te-en) |
| All Latin letters | plan `captions.mode` | `tenglish` |
| Everything as spoken | plan `captions.mode` | `te-script` |
| English speech only | plan `captions.mode` | `english` (no translation exists) |
| Words per card | plan `captions.words_per_card` | 1-4 (Telugu words are long: try 2) |
| Spoken-word colour | preset `captions.accent` | hex; QA checks contrast |
| Text and stroke colour | preset `captions.colour`, `captions.stroke` | hex |
| Case | preset `captions.case` | `as-spoken` (editorial), `upper` (classic), `lower` |
| Caption style | preset `captions.style` | `shadow` (editorial: soft shadow, no outline) or `outline` (classic 7 px stroke) |
| Fonts | preset `captions.font_latin` / `font_telugu` | `{file, family}`; family as stored in the file (see `fonts/README.md`); SemiBold files need `bold: false` |
| Caption size | preset `captions.size_scale` | 1.0 = Clean Punch (86 px Latin, 82 px Telugu); 0.8-1.1 sensible; QA checks the safe zone |
| Pop animation | preset `captions.animation` | `pop` or `none` |
| Whole look | plan `preset` | `editorial` (default), `clean-punch`, `high-energy`, `calm-story`, `santosh-inspired` (draft) |
| Punch-in strength | preset `punch_in.zoom`; segment `zoom` | 1.10-1.20; max 2.0; soft on 1080p |
| Cut rhythm | preset `pacing.visual_change_every_s` | [2.5, 4.0]; hold limit `allow_hold_up_to_s` 8 |
| Names and brand words | brief `glossary` | helps ASR and loanword matching; re-ingest with `--force` |

Fonts live in `fonts/` (Inter SemiBold, Noto Sans Telugu SemiBold, Instrument Serif Italic, Montserrat ExtraBold, Noto Sans Telugu Bold; all OFL). A new font needs the file, its licence text and a `LICENSES.csv` row, and Telugu must still render with the complex shaper (golden image test).
