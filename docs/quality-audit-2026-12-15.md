# Production quality audit, layer by layer (2026-12-15)

**Ask (creator, 2026-12-15).** Audit every layer of the pipeline end to end, find the root cause of each weakness
in code, config, logs and real renders, benchmark it against professional editing, fix it in the pipeline, add
checks between stages, and prove the result with test videos compared against earlier outputs.

**Method.** The two-tutorials reel was the test bed (Telugu-English, two recordings, 52 s). I kept draft 6
(`renders/draft/two-tutorials-20261214-021401.mp4`) as the baseline, then re-planned the reel from scratch with
the current pipeline (the hand-made graphics were removed so the pipeline had to decide alone). Each round was
rendered, run through `reels qa`, and read frame by frame on a contact sheet. Every weakness was traced to its
code, fixed there, covered by a test, and the reel was rendered again. Four test drafts followed (7, 8, 9, 10).

The companion report on how the parts connect is `docs/pipeline-audit-2026-12-15.md`.

## Results across the test drafts

| Draft | When | QA release | Fails | Warnings | Sound cues |
|---|---|---|---|---|---|
| 6 (baseline) | 2026-12-14 | needs review | 0 | 2 | 10, all pops and whooshes |
| 7 (new pipeline, before fixes) | 14:25 | **blocked** | 2 (caption on a face, Follow too brief to read) | 5 | 10 |
| 8 | 14:57 | blocked | 1 (caption on a face at a cut) | 2 | 19 |
| 9 | 15:02 | needs review | 0 | 1 (the known transcript gap) | 19, 9 kinds |
| 10 (docked captions above the larger panel) | 15:09 | needs review | 0 | 1 (the known transcript gap) | 19, 9 kinds |

QA passing is not the same as good, so each draft was also judged as a viewer would see it (contact sheets in
`qa/sheet.jpg`). What changed on screen between draft 7 and draft 9:

- The app cards are about 15% larger, with 46 px row text instead of 38 px.
- The flow diagram (Credit card to Bank) shows at full size instead of 54% and no longer clips at its edges.
- The Follow button arrives 1.6 s before the word "follow" and is pressed on that word.
- The bank-details step, which was missing, now types into its field.
- Captions no longer sit on the speaker's mouth after a cut.
- The demo sounds follow the actions: a tap, a key, a switch, a confirm.

## Layer by layer

Each layer below says what a professional editor does, what the pipeline did, the root cause, and the status.
✅ means fixed in this change and covered by a test. ○ means still open.

### 1. Idea interpretation and planning
- **Pro standard.** The editor reads what each moment means, then decides what to show.
- **Finding.** This was fixed earlier in a87b607 (the meaning layer, `reels semantics`). Three leaks remained, found on the re-plan:
  - The Wi-Fi screen was titled "Housing", the app from the other topic. **Root cause:** `_name_screens` took one app name for the whole reel.
  - The recap ticked payment steps over the Wi-Fi tip. **Root cause:** `_recap` read steps from every topic.
  - Large words that the meaning never named ("situation", "process") went up as word moments.
- **Status.** ✅ Screens and the recap are now scoped to the topic, split where the story turns. Word moments must be named by the idea's meaning (`wordplay.meant_words`).

### 2. Script and storytelling
- **Finding.** The Story Graph (reviewed roles, claims, emphasis) holds. The visual plan now follows it idea by idea.
- **Open.** Spoken words in two places were not transcribed (6.0-6.7 s and 18.6-19.8 s), so those words have no caption. The engine cannot recover them; the creator has to type them. ○

### 3. Scene breakdown
- **Finding.** Draft 7 dropped the bank-details idea (n06): one typed field was refused as "fewer than two rows". A form with one field is still a demo.
- **Status.** ✅ A single typing step is allowed (`visuals_apply`). QA's beat coverage now passes.

### 4. Visual selection, media sourcing, relevance
- **Finding.** Every graphic now comes from meaning: flow, app search, demo screens, code, Follow.
- **Open.** The stock shot for "phone battery low" was not fetched because no stock key is set. Add `PEXELS_API_KEY` or `PIXABAY_API_KEY` to `.env` and `plan build` fetches it. ○

### 5. Voiceover, music, sound design
- **Voice.** The voice is the speaker's own recording. Takes are leveled from their measured loudness, and the room tone comes from the footage's own noise floor. Loudness is exactly -14.0 LUFS.
- **Music.** The footage has music recorded under the voice, so pauses cannot be tightened without chopping the music. Separating the voice from the music (Demucs) is not built yet. The recommendation stands: record voice only. ○
- **Sound design.**
  - Pro standard: a sound means an action. A tap sounds like a tap, typing clicks, a switch snaps.
  - Draft 6 and draft 7 played the same pop on every graphic (10 cues, 2 kinds). **Root cause:** `sound.beat_cues` knew only when a graphic came and went, not what happened inside it.
  - ✅ Each graphic now lists its actions (`inserts.actions_of`: tap, type, toggle, press, timed from the plan's word IDs). `sound.ACTION_SOUND` gives each action its own sound: a finger tap, a key, a switch snap, a confirm click.
  - ✅ Word moments land softly instead of popping.
  - ✅ A Follow button shorter than 1 s still sounds its press.
  - Draft 9 has 19 cues in 9 kinds.

### 6. Transitions and animation
- **Finding.** Draft 7 showed a dark, empty half-second before each app card. **Root cause:** the panel started 180 ms after the blur.
- **Status.** ✅ The panel now enters 80 ms after the blur and arrives faster.
- **Finding.** "Retention: the picture holds 6.1 s" fired over the code being typed into its pill. **Root cause:** QA counted only cuts and graphics coming and going, not motion inside a graphic.
- **Status.** ✅ An action inside a graphic now counts as a visual change. Render info stores each graphic's actions.

### 7. Motion graphics
- **Finding.** The graphics read as thumbnails on a phone:
  - **Root cause 1:** `compose` shrank a graphic to fit a layout down to any size (flow and code at 0.54, labels about 23 px).
  - **Root cause 2:** the app panel was 780 px wide with 38 px rows.
- **Status.**
  - ✅ A layout that would show a graphic below 72% of its designed size is refused (`MIN_DESIGN_SIZE`). The engine then picks a layout with more room, or none.
  - ✅ The panel is now 900 px wide, with a 76 px title and 46 px rows.
  - ✅ The flow diagram keeps 28 px of air at its edges. This was a clipping warning on every draft since the start.

### 8. Typography and captions
- **Finding.** Draft 7 and draft 8 had a caption on the mouth at 15.2 s.
  - **Root cause:** a caption spot was chosen for the speaker in one shot and carried across the cut into a full-frame shot.
  - The first fix split those windows at each cut. Draft 8 showed one more case: a face sample that lands exactly on the cut belonged to the shot that was ending.
- **Status.**
  - ✅ Captions choose a new spot at every cut, and a sample on the cut stays with the ending shot.
  - ✅ Docked captions over an app card sit above its larger panel (dock 360 px, was 430).

### 9. Timing, pacing, sync
- **Finding.** The Follow button was on screen for 0.74 s; QA needs about 1.4 s to read it.
  - **Root cause:** it entered on the ask word itself, and its press was set to 45% of a tiny window.
- **Status.** ✅ It now enters up to 1.6 s before the ask (`CTA_LEAD_S`) and is pressed on the word "follow". The press sound uses the same time.
- **Finding.** "Eyes jump 156 px" at the cut into the second recording.
  - **Root cause:** QA treated a new recording like a jump cut, though the render itself only matches eye lines within one source.
- **Status.** ✅ A change of recording counts as a new scene.
- **Sync.** All sounds land within one frame (worst 6 ms).

### 10. Rendering and export
- **Finding.** The draft 8 render crashed: the cut-out matte for the last segment was 2 frames short, because the segment ended on the take's last frame.
- **Status.** ✅ A window clip may hold the last frame for up to 6 frames. A bigger gap still fails loudly.
- **Speed.** `--segment-cache` brought a re-render from 58 s to 44 s.

### 11. Final composition
- One focal graphic at a time. The speaker is never covered: QA checks all graphics against faces, and all pass.
- The speaker steps aside (cut-out or window) only where a graphic needs the room.
- **Open.** One cut-out layout uses a source resolution that makes the 1.16 punch-in slightly soft. Filming in 4K would make punch-ins sharp. ○

## Checks between stages (new or tightened)
- `compose`: refuses a layout that would make a graphic unreadable (stops it before render).
- `qa` retention: counts motion inside graphics; `qa` eye line: ignores a change of recording.
- `caption_routing`: one window per shot; the sample on the cut belongs to the ending shot.
- `cutout`: tolerates a short end of take, and still fails on a real mismatch.
- Tests: `tests/test_quality_audit.py` (new), `tests/test_phase17b.py` (routing at cuts). The full suite passes.

## Still open
- The missing words at 6.0-6.7 s and 18.6-19.8 s need the creator's text.
- A stock key in `.env` for the battery shot.
- Voice-music separation (Demucs) for footage with music under the voice.
- The final render needs the creator's approval: `uv run reels approve two-tutorials`.
