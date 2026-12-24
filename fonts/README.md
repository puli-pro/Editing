# fonts

Caption and insert fonts, each with its licence text next to it. Only SIL OFL 1.1 or similar licences that allow
commercial use; every file has a row in `LICENSES.csv`. Presets name a font as `{file, family}`, where `family`
is the name stored in the file (libass matches on it).

| File | Family (as stored) | Script | Use |
|---|---|---|---|
| `Inter-SemiBold.ttf` | Inter SemiBold | Latin | `editorial` captions (open stand-in for SF Pro, which is Apple-licensed) |
| `NotoSansTelugu-SemiBold.ttf` | Noto Sans Telugu SemiBold | Telugu | `editorial` captions, matching Inter's weight |
| `InstrumentSerif-Italic.ttf` | Instrument Serif (Italic) | Latin | the italic key word in captions (`emphasis_style: auto`), serif moments in cards and covers |
| `Montserrat-ExtraBold.ttf` | Montserrat Thin ExtraBold | Latin | `clean-punch`, `high-energy`, `calm-story` captions |
| `NotoSansTelugu-Bold.ttf` | Noto Sans Telugu (Bold) | Telugu | `clean-punch`, `high-energy`, `calm-story` captions |
| `Anton-Regular.ttf` | Anton | Latin | heavy condensed punch and hook words |
| `BebasNeue-Regular.ttf` | Bebas Neue | Latin | cinematic hook and punch words |
| `Poppins-Black.ttf` | Poppins Black | Latin | playful punch, key and hook words |
| `PlayfairDisplay-Italic.ttf` | Playfair Display (Italic) | Latin | dramatic, polished key words and notes |
| `PermanentMarker-Regular.ttf` | Permanent Marker | Latin | handwritten notes and key words (Apache 2.0) |
| `Ramabhadra-Regular.ttf` | Ramabhadra | Telugu | heavy punch, hook and key words |
| `NTR-Regular.ttf` | NTR | Telugu | light key words and notes |
| `Mandali-Regular.ttf` | Mandali | Telugu | calm body text |
| `Suranna-Regular.ttf` | Suranna | Telugu | dramatic serif key words and notes |
| `Gidugu-Regular.ttf` | Gidugu | Telugu | handwritten notes and key words |
| `TenaliRamakrishna-Regular.ttf` | Tenali Ramakrishna | Telugu | playful key words and notes |

The SemiBold files store their weight as style "Regular": presets using them set `captions.bold: false`, or libass
adds fake bolding.

No bundled face has the rupee sign (U+20B9): the fontsource Latin subsets leave it out. Captions write `Rs 500`
instead (`qa/glyphs.safe_text`); designed phrases draw the sign by hand to match their face
(`render/lockup_html.rupee`). A face with ₹ needs an OFL download (ask first).

`catalog.yaml` lists every face with its script, roles (body, key, punch, hook, note), mood words and `feel` (its place on the six mood axes); `render/fonts.py` builds each reel's type system from the faces present that sit nearest the reel's mood (`plan/art_direction.py`), so a new OFL file (with its LICENSES.csv row and licence text) is used as soon as it is here. The family name is read from the file.

Sixteen faces are bundled (2026-12-20): six Telugu display faces (Ramabhadra, NTR, Mandali, Suranna, Gidugu, Tenali Ramakrishna) and five Latin ones (Anton, Bebas Neue, Poppins Black, Playfair Display Italic, Permanent Marker) beside the original five. libass sizes a face by its whole line span, and the Telugu display faces have tall spans, so `render/fonts.py` measures each Telugu face's consonant height and stores a `scale` that makes it stand as tall as Noto Sans Telugu; the caption writer applies it whenever it switches to that face.

To add a face: `uv run reels creative add-font <fontsource-id> --subset latin|telugu --roles key,punch --mood bold`
(downloads the file and its licence text, adds the LICENSES.csv row and the catalogue entry; ask the creator first),
then `uv run reels lock` and `uv run reels creative check`. See `library/creative/README.md`.
