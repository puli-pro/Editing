# Creative benchmark: two creator-chosen references (2026-12-12)

Set by the creator after reviewing the my-first-reel gate draft. Studied from frames (contact sheets at 1-2 s steps); nothing copied: we take the moves, never the paint, and every surface and colour still comes from the footage.

## A. `My_Editing_ideas_on_original_video.mp4` (the creator's own mock-up of my-first-reel, 64.5 s)

The talking head stays the anchor; every 1-3 s something small happens around it, and the phone-step explanations are only about half the runtime.

| Time | Move | What it does for the viewer |
|---|---|---|
| 0-4 s | Word swap above the head on the spoken word ("mee daggara VIVO / SAMSUNG"): small serif lead, big condensed word | The hook is visible, not only heard |
| 3-10 s | A persistent series title ("3 SETTINGS", accent numeral) stays above the head for the whole intro | The promise stays on screen |
| 5-8 s | A red tag on the chest ("EMERGENCY"), then step chips 01 02 03 appear under it | Stakes, then structure |
| 7-10 s | In-story follow pill (@handle, cursor taps, becomes "Following ✓") | The ask lands mid-flow while the speaker says it |
| 10.5 s | Chapter card: speaker blurred behind, "Step" in serif, big numeral, progress chips, section label | Clear step boundary |
| 11-16 s | Volume widget on the chest filling 83% to 100% to "MAX+" with the words | The result is shown, not described |
| 16-29 s | Full phone-UI card (themed surface, cursor, toggles); speaker's voice continues, captions move to the top | The how-to |
| 29.6 s | Back to the speaker with a waveform across the chest ("vinipistundi") | Proof, then a face check-in |
| 31-43 s | Battery widget 80%, Wi-Fi and Bluetooth icons with red OFF badges, ripple "still scanning" | Quantity and state as icons |
| 46-48 s | Like and Save icons, lock-screen phone with a notification | Hits the spoken noun exactly |
| 58-64 s | The series title returns; recap pills (Mono audio ✓), Share icon with cursor, Follow pill with cursor | Recap plus CTA, built from the video's own parts |

Always on: a section label at the top ("01 // LOUDER SOUND"), a small handle watermark, captions in bold sans with one serif-italic accent word (Latin words), one accent colour for the whole reel.

## B. `wajidsarwar4_instagram.mp4` (before / after reel, 42 s, 25 fps)

The speaker is a cut-out on a clean paper background and is never locked: they sit centre, slide to the lower right to make room for stat chips, scale down for a wide graphic, then come back. Graphics are composed around the speaker, and each one has its own entrance (stacking counters 292+ then 2,000+ then 4,922+ then 5,000+; a name card with photo; a timeline widget; a phone-card stack; orbiting icons; a toggle row of platforms; a circled word; a progress bar; a button). A silhouette (matte shape) opens the reel. The before clip sits small beside the after panel.

## What we have, and what is missing

| Behaviour | Status | Where it goes |
|---|---|---|
| Word swap on spoken word, chapter card with blurred speaker, serif accent in captions, UI demo with cursor, notification | Built (Phases 9-16) | none |
| Persistent series title / section label above the head for a span | Missing | Phase 16.5 primitive `series-title` + Phase 17 caption/zone rule |
| Step progress chips, chapter card tied to the story's steps | Partly (chapter-card exists, no progress) | Phase 16.5 |
| Meter widgets driven by the words (volume, battery, progress, counter stack) | Missing (count-up exists) | Phase 16.5 `meter`, `counter-stack` |
| State icons with badge (Wi-Fi off, like/save, share) and recap pills | Missing | Phase 16.5 `icon-state`, `recap-pills` |
| Cursor-tap pill (follow, button) | Missing as a free primitive (cursor only inside ui-steps) | Phase 16.5 `cta-pill` |
| Lock-screen phone mockup | Missing | Phase 16.5 `device-screen` |
| Waveform on the speaker after a sound result | Missing | Phase 16.5 `waveform` (from the audio, not drawn) |
| Visual-plan rules: a series title for tutorials, one widget per result noun, a recap built from the video's own parts, a follow pill when the CTA is said | Missing | Phase 16.5 in `plan/visuals.py` |
| Speaker not locked: per-segment position and scale, animated, composed around graphics | Missing (layout modes only choose a band) | Phase 17 `speaker_transform` |
| Cut-out on a generated clean background, silhouette opener | Planned (matte layer) | Phase 17, widened |
| Graphics laid out around the speaker from free space, not fixed zones | Partly (`free_spot`) | Phase 17 `compose_slots` |
| Before / after canvas with a small raw clip | Planned (`before_after_canvas`) | Phase 17 |
| Voice-over cards with no speaker window (reference A, 16-29 s) | Conflicts with the face rule | Creator decision (below) |

## Correction after building Phase 16.5 (2026-12-12)
Five rows above marked "Missing" already existed as Phase 9 devices (`title-header`, `chapter-card`, `meter`, `toggles`, `profile`). What was missing was the Visual Plan choosing them from the words. Built: four new primitives (`counter-stack`, `recap-pills`, `device-screen`, `waveform`), planner rules for state, level, sound, counters, recap, follow pill and the persistent series title, and caption impact (`captions.highlight: keywords`, `emphasis_style: auto`, `emphasis_scale`, picked words from story and prosody).

## Words as design (2026-12-13)
Creator note: spoken words are used only as subtitles; editors design them. Built: `plan/wordplay.py` (hook and face stretches get the named term set large, "దగ్గర గాని VIVO → BRAND"). Speaker moves and scales around graphics: built (`plan/compose.py`), between cuts only. Still missing from the references: movement within one cut, a stakes tag on the chest ("EMERGENCY" box), action icons for like / save / share.

## Open decision for the creator

Reference A shows full phone-UI cards with no speaker visible while their voice continues. Our rule (2026-12-10) keeps the speaker in a shaped window. Proposed: keep the window by default, allow a **voice-over card** (no window) only for runs of at most 13 s that start and end on the speaker, and QA warns if a run is longer.
