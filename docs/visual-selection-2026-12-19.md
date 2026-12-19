# Objective 2: automatic visual selection (2026-12-19)

Brief: `E:\Editing\My_suggestions.md` lines 948-1215. Branch `claude/visual-selection` from `main` 8291ff3.
Scope: extend the Visual Plan (`plan/visuals.py`), its asset matching (`plan/assets.py`), source and query building
(`plan/sources.py`), stock fetch (`plan/fetch.py`) and the pre-compose check. No new layer, no parallel engine, no
render, approval gates unchanged.

## 1. What was there, and what was missing

| Area | Before | Gap |
|---|---|---|
| What to look for | the idea's longest single words (`sources.queries`), or Claude's `broll_query` | one transcript word ("money") stood for an idea ("impulse shopping") |
| Library clip choice | `assets.match`: the clip with most tag overlaps, any overlap wins | no threshold, no reason, no runner-up; mood tags ("money", "people") matched anything |
| Stock fetch | one clip per request, the most portrait one | portrait loses ~70 % in the landscape stage a clip plays in; relevance never checked |
| Repetition | none for clips | the same clip could play twice |
| Story Graph | slips only | links, importance, viewer effect, section, uncertainty unread |
| Creator control | `visual_overrides.json`: `use` a primitive or face | no clip swap, no reject, overrides silently lost when the story is re-drafted |
| QA | coverage, focal pile-up, slideshow risk | no check for a clip on a held idea, a repeated clip, a crop that loses the picture, an unsure fit |

## 2. Reference repositories (studied 2026-12-19)

| Repo | Licence | Taken (as ideas, re-written) | Left |
|---|---|---|---|
| ghost-editor | MIT | every shot must show its line; no picture beats a weak one (flag, never force); one author's series reads as one world | Gemini vision scoring of every frame (cost, a second model) |
| OpenMontage | AGPL-3.0 (study only, no code copied) | one normalised candidate across providers; exclude clips already used; diversify neighbours | CLIP ranking (heavy model, GPU), its pipeline layer |
| OpenFilm | MIT | per-shot overrides; stale overrides reported, keyed by something stable | its YAML shot list |
| lemo-opuscar | code MIT, `docs/DIRECTOR.md` CC BY-NC 4.0 (ideas only) | one frame language per film; a reason for every shot | no candidate scoring exists there |

No code was copied, so `THIRD_PARTY_LICENSES.md` is unchanged.

## 3. What was built, stage by stage

**Stage A: the concept comes from meaning** (`sources.concept`). Trust order: the reviewed meaning's `stock_query`
(sure), Claude's `broll_query` (sure), the claim's first named things (a draft), the spoken English loanwords (a
draft). Fillers, numbers and mood words never lead. A draft concept is marked so every pick made from it is flagged
for Claude's review. Telugu lines search through their reviewed English meaning; without one, a single loanword is
never enough.

**Stage B: ranked candidates with reasons** (`assets.rank`, `fetch.rank_stock`, one set of tests for library and
stock). Gates: licence and sidecar clean, not rejected by the creator, not already in this reel, long enough, names
the idea (the whole phrase or two specific words; one word only when the concept is reviewed), survives the crop into
the stage (stock under 35 % kept is refused; the creator's own footage is only warned). Order: relevance, then how
much survives the crop, then no upscale, then own footage, then the author of a clip the reel already uses. Every
item records `candidates` (the pick and runners-up with why), `passed_over` (with why), `concept` and, when unsure,
`fit`. A stock request with nothing that shows the line downloads nothing; the face keeps the idea. Pexels is now
searched landscape (the stage is ~2.16:1).

**Stage C: placement.** Unchanged code, now protected: a clip still plays only in the `lower_stage` window, so the
face stays visible; a reel whose Compatibility Engine recipe left out `composition-speaker-below-graphic` gets no
footage at all (the face holds the idea and `engine` notes say why). Face, hand and free-space placement stay with
`reels layouts` and `--autoplace`, which already read `faces.json` and `hands.json`.

**Stage D: timing.** Unchanged: entries are anchored to word IDs; reading holds (`min_hold_s`) come from the text on
screen; the restraint pass still caps runs and repeats.

**Story Graph wiring** (`visuals.story_gate`, read only):

| Signal | Treatment |
|---|---|
| corrected slip | speaker only; a picture forced on it is a check error |
| `restates` link | speaker only (no redundant graphic); a forced picture is a warning |
| `importance: trimmable` | speaker only |
| role `payoff`, effect `surprise` | no footage: the speaker stays full frame for the landing |
| `uncertain` role or claim | no external stock or generated request (held, never fetched) |
| `contradicts` link | the comparison picture when the data supports it |
| `proves` / `results_from` link | the quantity picture when the data supports it |
| `importance: core`, effect `clarity`, role `explains` | a built primitive before footage |
| effect `urgency` | a built primitive before footage (a bold graphic reads at once) |
| effect `curiosity` (not the hook) | no footage: a tease shown as footage gives the answer away |
| `answers` / `delivers` link | keeps its picture before supporting ideas when restraint must drop one |
| `section` change | a picture type may repeat across sections (a motif), never back to back inside one |

**Review and overrides** (`visual_overrides.json`, per idea id): `use` (face, a primitive or `asset:<id>`), `reject`
([clip ids]) and `from_word` (the entry follows its idea when the story is re-drafted and its ids change; an entry
that matches nothing is reported, never dropped silently). `analysis/visuals.md` now shows for every idea the spoken
line with its word IDs, the story signals, what was looked for, the pick, each runner-up with the exact swap line,
what was passed over and why, and an unsure fit. Approved plans are never touched: `--apply` still writes only
`source: auto` entries and the approval hash catches any change.

**Visual QA** (`visuals.check`, which `reels visuals --check` and `plan build` already run): errors for a picture on a
corrected slip and a clip played twice; warnings for a picture on a restatement or trimmable idea, footage on a
payoff or surprise, a stage crop under 50 % or an upscale, and an unsure fit. QA reports; it never changes a decision.

## 4. Before and after

Spending reel (six lines, English; library: `money-stack` [money, cash, people], `cart-mall` [shopping, impulse,
sale, online, cart, late, night], `laptop-sale` [online, shopping, sale, laptop, night], `tall-sale` portrait):

| Idea | Before (`main`) | After (this branch) |
|---|---|---|
| "one late night online sale and the whole budget is gone" | `cart-mall`, no runner-up recorded | `cart-mall`, beat `laptop-sale` (both recorded with why); flagged for review because the concept was drafted from the claim |
| "so wait one full day before you buy anything online" | `laptop-sale`, on one shared word: "online" | face: one word of a guessed reading is keyword matching; Claude's reviewed meaning (`stock_query`) can accept it |
| same reel, library holds only `tall-sale` (1080x1920) | `tall-sale` on the sale line, cover-cropped to 26 % of its picture | face: refused, 26 % survives the stage crop (stock); own footage would only be warned |
| a clip tagged only with mood words (`money-stack`) | not reached on this reel (no eligible idea said "money") | refused by rule: mood words never count as naming the idea (test `test_mood_footage_never_fills_a_line`) |

Checked by running both versions on the same story and library (`git archive` of `main` vs the branch).

two-tutorials (regression, same inputs, old `main` vs this branch): every item, request, word moment and pacing value
is identical. Only n09's reason text changed: "names phone, battery (strong); 83% survives the stage crop; the only
clip that shows the line" instead of "matches what is said (battery)".

## 5. Tests

`tests/test_visual_selection.py` (28): concept building (English, reviewed meaning, Telugu loanwords and pure
Telugu), restraint (mood footage, one-word draft match, reviewed meaning), ranking (runner-up, once per reel, crop
refusal vs own footage, meaning-grounded request), stock ranking (relevance, crop, repetition, series tie-break,
nothing downloaded, held requests skipped), Story Graph wiring (restates, trimmable, payoff, surprise, uncertain,
contradicts, slip error, section motif), overrides (swap, reject, speaker only, from_word, stale and missing clip),
engine (no footage window), QA (repeat, unsure fit), review page, Telugu-English. Changed: two expectations in
`test_phase167.py` (the request query is the phrase Claude wrote; ideas Claude set a need on are reviewed) and the
stock test in `test_content_style.py` (ranked, landscape stage).

## 6. Limitations

- Relevance is tag and page-title words, not vision. A wrongly tagged clip passes; that is why a drafted concept is
  always flagged for Claude and the creator. A vision pass (ghost-editor style) stays out until a model and budget
  are chosen.
- Pixabay returns tags; Pexels returns only the page address, whose words stand in for tags.
- Face and hand placement of footage is the existing compositor's (`reels layouts`, `--autoplace`); this pass did not
  add a new placement solver.
- Stock fetching still needs a `PEXELS_API_KEY` or `PIXABAY_API_KEY` in `.env` (the creator's to add).
- Nothing was rendered; the before/after is from the plan, not from frames.

## 7. Second review pass (2026-12-19)

Re-read against the brief, the creator asked "check if anything has been missed". Found and fixed:

| Gap | Fix |
|---|---|
| No way to accept a pick flagged as an unsure fit (only swap or reject) | `visual_overrides.json` `accept: true` clears the flag and records "accepted by the creator"; a manual swap is never flagged |
| `importance: core` was read but never protected anything | restraint (graphic ceiling and three-in-a-row) now drops trimmable, then supporting pictures before a core one |
| Review page did not show the Compatibility Engine's fit per idea | each item records `compat` (the engine's verdict on its template, or whether the reel's recipe took the footage window) and `visuals.md` prints it |
| A stage clip could play under the creator's own insert on the same words | `visuals --apply` skips the clip and leaves the segment's layout alone, as it already did for graphics |
| Stock fetch searched only the first query | it tries the phrase, then up to two more of the request's queries, until a candidate shows the line (no duplicate candidates) |
| `reels beats` printed "asset" instead of the clip's id | fixed |

two-tutorials after the pass: the same picks, requests, word moments and pacing as `main`.

## 8. Open items closed (2026-12-19, "continue")

| Item | Now |
|---|---|
| A clip reserved by an idea that restraint later sends to the face was lost to later ideas | `_reoffer`: the next idea that ranked the clip and was refused only because it was taken gets it, never next to another graphic (runs and ceiling still hold); its reason names whose pick it was |
| Viewer effects other than surprise and clarity changed nothing | `curiosity` keeps footage off (the tease stays on the face); `urgency` puts a built graphic before footage |
| The `answers` link changed nothing | the answer (or the idea that `delivers` a promise) keeps its picture like a core idea when restraint drops one |

`reassurance` still changes nothing on its own: its usual home (proof, payoff) is already handled by the `proves`
link and the payoff rule. two-tutorials after this: the same picks as `main`.
