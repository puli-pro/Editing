# Pipeline architecture and integration audit (2026-12-15)

**Question (creator, 2026-12-15).** Which parts of the pipeline exist but are not connected, unused, broken, missing a
connection, duplicated or still manual, and how do we make it one coordinated system? Plus two asks: the planner
should read meaning instead of words, and web stock (approved) should be connected to the pipeline.

**Method.** I mapped every `reels` command, every analysis file and every model against what actually runs. For each
file I listed which modules read it (grep across `src/reels`). For each model I checked its call sites and the logs of
the two-tutorials test. A component counts as **connected** only if something on the path `plan build → insert →
render → qa` reads its output.

**Fixed in this change.** Items marked ✅ are done. Items marked ○ are open, with a recommendation.

---

## The path as it runs now

```
ingest ─► words, faces, silences, takes_packed
           │
plan build ┤ asr-fix ─► prosody* ─► story* ─► semantics* ─► look* ─► hands*      (* only when missing)
           │ rounds until the plan stops changing:
           │   profile ─► style ─► visuals ─► pacing ─► layouts
           │ web stock (brief OK + key in .env) ─► fetched clips ─► rounds again
           ▼
insert (per graphic) ─► render --draft ─► qa ─► creator approves ─► render --final
```

New in this change: `semantics`, `look`, `hands` and the web-stock fetch inside `plan build`.

---

## 1. Disconnected components (exist, nothing on the path reads them)

| Component | Evidence | Status |
|---|---|---|
| Web stock fetcher (`plan/fetch.py`, `reels assets --fetch`) | Only a manual command. `visuals.json → requests` had no automatic consumer, and every brief said `allow_web_media: false` | ✅ `plan build` now fetches the open requests when the brief allows it and a key is in `.env`, then re-plans so each clip is matched as a library asset. `allow_web_media: true` is the new default (the creator's OK). A missing key is logged as a note, not a failure |
| `reels look` (theme, halo, grade) | The render reads `look.json`, but nothing in `plan build` made it, so a reel built without a manual `look` rendered with preset colours | ✅ `plan build` makes it when missing |
| `reels hands` | QA and placement read `hands.json`, but only a manual run made it | ✅ `plan build` makes it when missing **and** the pinned model is already on disk. It never downloads anything on its own |
| `reels moments`, `reels devices`, `reels beats`, `reels sound` | They print or write a Markdown report and **no JSON**. No module reads their output, so their suggestions reach the reel only if Claude copies them by hand | ○ `visuals._discover` already does what `devices`/`moments` suggest. Keep them as read-only reports, or fold their rules into `plan/needs.py` (see §5) |
| `techniques.json`, `blueprint.json`, `playbook.json` | Read only by `cli.py` (reports). Not a gap: the Compatibility Engine (`Engine.for_project`) recomputes the same selection from `profile.json` and the format (`format.json`) every time `visuals` and `layouts` run | ✅ connected through the engine; the files are the human-readable view |
| RVM cut-out matting | Wired (`render/run._layout_mattes`), but never ran: no cut-out layout was ever chosen | ✅ (cf46729) layouts now earn a cut-out on hook, turn, payoff and claim ideas. It runs at the next draft render |

## 2. Unused components (available, not used)

| Component | Status |
|---|---|
| **vasista22 Telugu ASR (3 GB)** | ○ Unused **on purpose**: it lost the bench on the creator's own speech (`docs/decisions/0001`: it dropped most sentences). IndicWhisper medium is the Telugu default. Recommendation: delete it from `models/` to free 3 GB, or keep it only for `reels asr bench`. It is not a missing connection |
| MediaPipe `selfie_multiclass` (CPU matte) | ○ Fallback for RVM. It runs only when RVM is absent, which is correct |
| Story claims (Claude's English reading of each idea) | ✅ Were used only as text in reports. They are now the source of the meaning layer (§4) |
| Brief glossary codes (HSF100) | ✅ (cf46729 + this change) They complete a spoken code and become the featured key item |
| `allow_generated_inserts` (tier 4) | ○ Requests are written, but no builder serves them. The `insert-builder` subagent could author them; today they stay on the face |

## 3. Broken connections (missing permission, configuration or data)

| Connection | Status |
|---|---|
| Web stock needs a key | ○ **Needs the creator:** add `PEXELS_API_KEY` (or `PIXABAY_API_KEY`) to `.env`. Checked by name only: neither is set on this machine. Until a key is there, `plan build` logs `stock not fetched: no API key` and the idea stays on the face |
| Stock endpoints | ○ `plan/fetch.py` follows the providers' public documentation, but was never run against the live APIs. The first real run is the test; failures are logged per provider and never stop the build |
| Optional model pass for meaning | ○ `reels semantics --model` needs the `anthropic` package and `ANTHROPIC_API_KEY` (not installed, not set). The default path does not need them |
| A stock query made of single words, joined | ✅ A phrase from the meaning layer is now searched as said ("phone battery low"), not as "battery phone" |

## 4. Missing connections (two parts should talk and did not)

| Connection | Status |
|---|---|
| **Meaning → pictures.** The planner chose UI rows, flow boxes and codes from keyword cues in the transcript. In Telugu-English speech that gave rows like "App" and "Credit" where the speaker meant "Pay on Credit" | ✅ New `reels semantics` writes `analysis/semantics.json` per idea: what to show, UI steps with exact labels in order, entities, key items and an English stock query. It is drafted from the reviewed story claims, which are Claude's English reading of the idea. Claude reviews it like the story, or a model pass writes it unattended. `visuals` reads it **before** keywords: UI rows take the meant labels, each step lands on the word that says it, a key item becomes the code pill, flow boxes take the named things, and `show: face/stock` stops keyword pictures competing. With no file, it plans exactly as before |
| Meaning → stock requests | ✅ `show: stock` marks the idea as needing real-world footage, and `stock_query` becomes the search |
| Story `broll_query` → fetch | ✅ It already flowed through `visuals.requests`. It is now fetched automatically |
| Capability gaps → anything | ○ `capability_gaps.md` is written but not read. It should feed `reels techniques rate` / the capability backlog, so a repeated gap becomes a build task |
| QA findings → planner | ○ QA writes `qa_patch.json` for whitelisted fields only. Story-level failures (beat coverage, variety) need a new plan run by hand. Recommendation: `plan build --from-qa` reads those rows as constraints |

## 5. Duplicate functionality

| Duplicate | Recommendation |
|---|---|
| `reels beats` (beat script) and `reels visuals` both call `beats.read_window` and pick primitives independently. Only `visuals` writes the plan | ○ Make `beats` a view of `visuals.json` (it already says "the Visual Plan read idea by idea"). Then the two can never disagree |
| `reels devices` / `reels moments` and `visuals._discover` / `plan/needs.py` all propose devices from cue words | ○ Keep one discovery: `needs.py`. Turn `devices` and `moments` into reports over it |
| Two fetch paths (`reels assets --fetch` and `plan build`) | ✅ Not a duplicate: both call `fetch.fetch`, and `plan build` only orchestrates it |
| Keyword lexicons spread across `beats.py` (`UI_VERBS`, `ENTITIES`, `TE_CUES`) and `visuals.py` (`NOTICE_WORDS`, `DEFINE_WORDS`) | ○ With the meaning layer in front, these are now the fallback only. Gather them into one `plan/lexicon.py` |

## 6. Automation opportunities (manual steps)

| Manual step | Status |
|---|---|
| Run `look`, `hands`, fetch stock before planning | ✅ in `plan build` |
| Write a meaning reading per idea | ✅ drafted automatically; Claude's review is the judgment step (or `--model` for unattended runs) |
| `insert` for every graphic before a draft | ○ `render --draft` could build missing inserts itself (cached), instead of one `reels insert` per id |
| `eyes` on older projects | ○ `plan build` could run it when `faces.json` has no eye points |
| Approval | Stays manual **by design** (hard rule 1) |

## 7. End-to-end: one coordinated system

What makes it one system now:

1. **One entry point for planning.** `plan build` makes every measurement a planner reads (story, meaning, look, hands), plans until stable, fetches what is missing, and plans again. It renders nothing.
2. **One reading of meaning.** Pictures, stock queries and featured codes all come from `semantics.json`. Keywords are only the fallback.
3. **Every output has a reader** or is marked as a report in this audit.

Next, in order of value:
- (a) Make `beats` a view of `visuals`.
- (b) Have the draft render build missing inserts.
- (c) Turn QA story rows into build constraints.
- (d) One lexicon module.

## Models: implemented, called, unused, missing

| Model | State |
|---|---|
| IndicWhisper te medium (CT2) | called: Telugu ASR |
| Whisper large-v3-turbo | called: language detection; English/Hindi ASR |
| vasista22 Telugu | downloaded, unused by decision (lost the bench) |
| MediaPipe BlazeFace + face landmarker | called (ingest, eyes) |
| MediaPipe hand landmarker | called by `reels hands`; now by `plan build` when present |
| RVM | wired; runs on the next draft with a cut-out layout |
| MediaPipe selfie_multiclass | wired fallback |
| Claude (meaning, optional) | new, optional: `reels semantics --model` |
| Demucs (music/voice split) | planned, not built. Needed for footage with music under the voice (today that footage cannot be tightened) |
| Sparse vision pass (what is on screen) | not built. The meaning layer covers what is *said*; a frame-level reading is the next gap for screen recordings |
| Image generation | not built; tier-4 requests stay on the face |
