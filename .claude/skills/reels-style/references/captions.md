# Caption and look parameters

| Request | Where | Value |
|---|---|---|
| Tenglish: all Latin letters ("Nenu meeting ki velthunna") | plan `captions.mode` / brief `caption_mode` | `tenglish` (**default for any Telugu speech**) |
| Mix: Telugu script, English words in English ("నేను meeting కి వెళ్తున్నా") | plan `captions.mode` / brief `caption_mode` | `te-mixed` (or `mix`) |
| Telugu: everything in Telugu script | plan `captions.mode` / brief `caption_mode` | `te-script` (or `telugu`) |
| Compare the three before choosing | `uv run reels captions <slug> --formats` | preview only; a video burns one format |
| How words arrive | plan `style.captions.motion` (`reels style` picks it) | `static`, `build`, `karaoke`, `stack`, `dynamic`, `rise`, `burst`, `glide`, `snap`; new ones in `library/creative/caption_motions.yaml` |
| How a card leaves before a pause | plan `style.captions.exit` (`reels style` picks it) | `none`, `fade`, `quick`, `blur-out`, `shrink`, `sink` |
| How designed phrases look | `style.art` and `library/playbook/speech_grammar.yaml` | chosen by `reels style` and `reels speech`; these captions are their fallback |
| Faces per role | plan `style.captions.fonts` (`reels style` picks it) | body / key / punch / hook / note per script, from `fonts/catalog.yaml` by the reel's mood (each face has a `feel`) |
| English speech only | plan `captions.mode` | `english` (no translation exists) |
| Words per card | plan `captions.words_per_card` | 1-4 (Telugu words are long: try 2) |
| Accent colour | preset `captions.accent` | `auto` (editorial: measured per video by `reels look`) or a hex; QA checks contrast |
| Key-word treatment | preset `captions.emphasis_style` | `auto` (italic serif for Latin words, colour for Telugu), `serif`, `colour`; plan `captions.emphasis` picks the word |
| Halo | preset `captions.halo` | `auto` (on when white reads under 4.5:1 on the shirt) or true/false |
| Text and stroke colour | preset `captions.colour`, `captions.stroke` | hex |
| Case | preset `captions.case` | `as-spoken` (editorial; Tenglish words start upper case), `upper` (classic), `lower` |
| Caption style | preset or plan `captions.style` (`reels style` picks it) | `shadow` (editorial), `outline` (classic 7 px stroke), `thin`, `none`, `glow`, `box`; `backing` and `halo` are QA's fixes (`library/creative/text_treatments.yaml`) |
| Fonts | preset `captions.font_latin` / `font_telugu` | `{file, family}`; family as stored in the file (see `fonts/README.md`); SemiBold files need `bold: false` |
| Caption size | preset `captions.size_scale` | editorial 1.15; 1.0 = 86 px Latin, 82 px Telugu; QA checks the safe zone. A reveal's punch is up to 1.45x, limited to the room under the chin |
| Pop animation | preset `captions.animation` | `pop` or `none` |
| Whole look | plan `preset` | `editorial` (default), `clean-punch`, `high-energy`, `calm-story`, `santosh-inspired` (draft) |
| Punch-in strength | preset `punch_in.zoom`; segment `zoom`, `push` | editorial: 1.00 baseline, slow push ≤ 1.12 on the hook, punch 1.18-1.22 on topic shifts (1080p sources upscale: stay lower); never alternate small zooms; max 2.0 |
| Cut rhythm | preset `pacing.visual_change_every_s` | editorial [2.0, 3.5]; hold limit `allow_hold_up_to_s` 6 |
| Names and brand words | brief `glossary` | helps ASR and loanword matching; re-ingest with `--force` |

Loanwords: te-mixed and tenglish write English words spoken in Telugu in English automatically (card, bank, store, app,
transfer...); near misses are fixed by `reels asr-fix --apply` when sure (marked `auto`), asked when not.
What shows is `captions.display` (`hybrid` default, `key_phrases`, `full`); where is the platform `caption_band`
(~73% of the height). Fonts live in `fonts/` (16 faces: Inter SemiBold, Montserrat ExtraBold, Instrument Serif Italic, Anton, Bebas Neue, Poppins Black, Playfair Display Italic, Permanent Marker; Telugu: Noto Sans Telugu SemiBold and Bold, Ramabhadra, NTR, Mandali, Suranna, Gidugu, Tenali Ramakrishna; OFL except Permanent Marker, Apache 2.0), listed in `fonts/catalog.yaml`. A new face: `uv run reels creative add-font <fontsource-id> --subset latin|telugu --roles ... --mood ...` (a download: ask the creator first) brings the file, its licence text, the `LICENSES.csv` row and the catalogue entry; `reels creative check` proves it. Telugu faces are measured and scaled to stand as tall as Noto (libass sizes by line span), and Telugu must still render with the complex shaper (golden image test).
