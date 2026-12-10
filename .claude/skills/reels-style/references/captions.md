# Caption and look parameters

| Request | Where | Value |
|---|---|---|
| Telugu script, English words in English | plan `captions.mode` | `te-mixed` (default for te-en) |
| All Latin letters | plan `captions.mode` | `tenglish` |
| Everything as spoken | plan `captions.mode` | `te-script` |
| English speech only | plan `captions.mode` | `english` (no translation exists) |
| Words per card | plan `captions.words_per_card` | 1-4 (Telugu words are long: try 2) |
| Accent colour | preset `captions.accent` | `auto` (editorial: measured per video by `reels look`) or a hex; QA checks contrast |
| Key-word treatment | preset `captions.emphasis_style` | `auto` (italic serif for Latin words, colour for Telugu), `serif`, `colour`; plan `captions.emphasis` picks the word |
| Halo | preset `captions.halo` | `auto` (on when white reads under 4.5:1 on the shirt) or true/false |
| Text and stroke colour | preset `captions.colour`, `captions.stroke` | hex |
| Case | preset `captions.case` | `as-spoken` (editorial), `upper` (classic), `lower` |
| Caption style | preset `captions.style` | `shadow` (editorial: soft shadow, no outline) or `outline` (classic 7 px stroke) |
| Fonts | preset `captions.font_latin` / `font_telugu` | `{file, family}`; family as stored in the file (see `fonts/README.md`); SemiBold files need `bold: false` |
| Caption size | preset `captions.size_scale` | editorial 1.15; 1.0 = 86 px Latin, 82 px Telugu; QA checks the safe zone. A reveal's punch is up to 1.45x, limited to the room under the chin |
| Pop animation | preset `captions.animation` | `pop` or `none` |
| Whole look | plan `preset` | `editorial` (default), `clean-punch`, `high-energy`, `calm-story`, `santosh-inspired` (draft) |
| Punch-in strength | preset `punch_in.zoom`; segment `zoom`, `push` | editorial: 1.00 baseline, slow push ≤ 1.12 on the hook, punch 1.18-1.22 on topic shifts (1080p sources upscale: stay lower); never alternate small zooms; max 2.0 |
| Cut rhythm | preset `pacing.visual_change_every_s` | editorial [2.0, 3.5]; hold limit `allow_hold_up_to_s` 6 |
| Names and brand words | brief `glossary` | helps ASR and loanword matching; re-ingest with `--force` |

Loanwords: te-mixed writes English words spoken in Telugu in English automatically (card, bank, store, app,
transfer...); near misses are fixed by `reels asr-fix --apply` when sure (marked `auto`), asked when not.
What shows is `captions.display` (`hybrid` default, `key_phrases`, `full`); where is the platform `caption_band`
(~73% of the height). Fonts live in `fonts/` (Inter SemiBold, Noto Sans Telugu SemiBold, Instrument Serif Italic, Montserrat ExtraBold, Noto Sans Telugu Bold; all OFL). A new font needs the file, its licence text and a `LICENSES.csv` row, and Telugu must still render with the complex shaper (golden image test).
