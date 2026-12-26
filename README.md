# reels

Raw talking-head takes in, a finished 9:16 Reel or Short out, edited the way an expert human editor would, with
Claude Code as the editor and you approving every final render.

You film on your phone. `reels` measures the footage (transcript, pauses, faces, hands, colour, how each word was
said). Claude reviews what each idea is for and what it means, `reels plan build` turns that into an edit plan
(style, a picture for every idea, pacing, layouts, designed words) from a growing technique library, and Claude checks the plan.
**You approve the plan.** Then FFmpeg renders it, the program checks its own work, and Claude reviews a single
contact sheet before you see the result.

> **Status (2026-12-24):** Phases 0-19.5 and the later passes up to 2026-12-21 are on `main`; art direction (2026-12-24)
> is on the branch `claude/project-thread-v3w1hm`. What it does: spoken phrases designed as type (the words that matter
> large, be it one, several or all of them, the rest small, placed in the free space of the moment), with the faces, colours, word motion and transitions chosen
> from a mood measured in each video, captions in one of three
> formats per video (Tenglish by default for Telugu speech, or Telugu script, or Mix), animated in a type system of
> contrasting faces, typed transitions chosen by what each cut means, a creative library that grows as data
> (`reels creative`; `library/creative/README.md`),
> approval gate, render and QA, presets, word-timed graphics and devices, sound design, text behind the head, adaptive
> theme, a learning loop, a technique library with a compatibility engine, a Story Graph (what each idea is for, how
> it links to earlier ideas, how important it is, what the viewer should feel, how it was said), a meaning layer
> (`reels semantics`), a Visual Plan (a picture for every idea, chosen from what the content needs, clips and web stock
> ranked against the idea's meaning), a style chosen from the content (`reels style`), one command that builds the plan
> (`reels plan build`), a compositor that frames the speaker on the eye-line and keeps captions and graphics off faces
> and gesturing hands, sound (cues, take leveling, room tone, optional voice/music separation), story and motion QA
> whose findings feed the next build, and an autonomy layer (`reels status`, `reels next`, `reels journal`,
> `reels insights`). Details: [docs/phases.md](docs/phases.md); current state: [HANDOFF.md](HANDOFF.md); latest
> runs: [docs/test-runs/](docs/test-runs/).

## How it works

```mermaid
flowchart LR
    you1[/"your takes"/] --> measure("reels measures:<br/>words, pauses, faces, colour")
    measure --> claude["Claude plans:<br/>cuts, a picture for every idea,<br/>captions, motion"]
    claude --> draft("draft + self-check")
    draft --> you2{{"you approve"}}
    you2 --> final("final reel")
    you2 -. "your notes improve the pipeline<br/>for every next video" .-> measure
```

Every stage in detail, as editable Mermaid diagrams: [docs/architecture.md](docs/architecture.md).

## Make a reel

```powershell
uv run reels new morning-routine
```

Put your takes in `projects/morning-routine/raw/`, fill in `brief.yaml` (set `speech_language`; add `handle` for
follow graphics), then ask Claude Code to plan the reel. `uv run reels status` shows what every project needs and who
owns the next step; `uv run reels next morning-routine` runs the safe steps (ingest, plan build, QA) and stops at the
first one that needs judgment. Claude reviews the story and its meaning, checks what `plan build` decided, and
renders a draft when you ask. When you like the draft:

```powershell
uv run reels approve morning-routine
```

```powershell
uv run reels render morning-routine --final
```

## What decides the edit

| Decision | Made by |
|---|---|
| Takes, cuts, story | Claude, from the transcript (`takes_packed.md`) |
| The whole plan, in one order | `reels plan build`: caption fixes, then (when missing) prosody, story, meaning, look and hands, then profile, style, visuals, pacing, layouts and speech design until the plan stops changing, then the enhancement stage; it renders nothing |
| What each idea means | `reels semantics`: exact UI labels, codes, things, a stock query; Claude reviews it, `visuals` reads it before keywords |
| Colour theme, halo, vignette, grade | `reels look`: measured from this footage |
| Concrete recipes to adapt | `reels techniques blueprint`: the best creative atom from the reference library for each chosen technique, placed on word windows |
| Which techniques to use | `reels techniques select`: the video's measured profile matched against `library/techniques/`, judged as a combination against this footage (energy, attention, register, motion) |
| What each idea is for, how it was said | `reels story` + `reels prosody`: hook, claim, step, proof, turn, cta; links to earlier ideas (proves, answers, corrects...), importance, viewer effect, sections; stressed words; Claude reviews the draft. A corrected slip never goes on screen |
| Which picture each idea gets | `reels visuals`: the need found in the content, matched to what the pipeline can show (`library/capabilities.yaml`); library clips and web stock are ranked against the idea's meaning (runner-up and reason recorded, each clip once per reel, crops that lose the picture refused) and the Story Graph keeps the face on slips, restatements, trimmable ideas, payoffs and surprises (`docs/visual-selection-2026-12-19.md`); your `visual_overrides.json` wins (`use`, `reject`, `accept`, `from_word`) |
| How the spoken words look | `reels phrases` finds each breath group and the words that matter in it (one, several or all: no fixed number); `reels speech` sets it as a lockup (face, size, place, motion) in the free space, or as a quiet line in the caption band; plain captions carry only unsure words, corrected slips and reels it stood aside from (`docs/speech-design-2026-12-20.md`) |
| Art direction: faces, word entrances and exits, hero ink, accent, transitions | `reels style`: the video is placed on six mood axes (energy, weight, drama, warmth, play, polish) from its own evidence and the nearest entries of the creative library win (`docs/art-direction-2026-12-24.md`) |
| Look: preset, caption words, motion, type and size, cut rhythm, zoom cap, sound level | `reels style`: from the format and pacing the content earns, the speaker's pace, the source resolution, a music bed and the brief's tone and audience |
| Pace of cuts, glides and zoom | `reels pacing`: from the clip's own energy, within the style's punch cap; the cuts that mean something (a warning, a surprise, a new section, a reveal, a turn) get a transition from `library/creative/transitions.yaml` |
| Caption format | one per video: Tenglish by default for Telugu speech; `caption_mode: telugu` or `mix` in the brief to choose; `reels captions --formats` previews the three |
| Layout, framing and placement | `reels layouts`: speaker compositions (`library/compositions.yaml`) chosen by the Compatibility Engine and placed by eye-line; with `reels hands`, faces and hands decide where captions and graphics go; a square or landscape source plays whole, as a framed card, when a 9:16 crop would ruin it |
| Beats and devices (secret, reveal, chapter cards, props...) | `reels moments` and `reels devices` are reports of what the words earn; the Visual Plan inside `plan build` decides what is used |
| Colour correction, grade, voice clean-up, steadying | `reels enhance`: measured per take (scenes, colour and face exposure, camera shake, the voice's level, noise and spectrum); a correction per continuous stretch and a separate look from `library/creative/grades.yaml`, a measured voice chain with take balance and tone match, ducking keyed on the cleaned voice, steadying through the crop; only what the footage needs, your edits in the plan win (`docs/enhance-2026-12-20.md`) |
| Motion | `render/keyframes.py`: keyframes and named moves with easing curves from `library/creative/` for the speaker, graphics, stage clips and captions; `reels plan validate` warns on whip pans, jumps and framing steps at invisible cuts |
| Sound | `reels sound`: cues by graphic, take leveling, room tone, music dip; `reels separate` (optional) splits voice and music when music sits under the voice |
| Placement | the face rule: nothing ever sits on a face or hair; graphics and captions also avoid gesturing hands |
| Whether it holds together | `reels techniques check` + `reels qa` (with a release call) + the frame review; QA's story and motion findings feed the next `plan build` |
| What needs doing next | `reels status` (every project, owner, exact command), `reels next` / `reels watch` (safe steps only, never a render or approval), `reels journal` (what ran), `reels insights` (patterns across videos) |
| What to do better next time | `reels learn` (your corrections, including what the story review changed) and `reels techniques rate` (explicit verdicts), capped so early reels never lock the style |

## How it is built

| Part | Job | Never does |
|---|---|---|
| `reels` CLI (Python) | Measures, caches, renders, checks | Creative decisions |
| Claude Code skills | Plans from the recipe, applies styles, turns notes into plan changes | Renders finals without approval |
| You | Approve the plan, judge the result | Edit timelines by hand |

Rendering is FFmpeg (one pass, burned-in captions, NVENC when the driver allows). HyperFrames renders animated
graphics as transparent overlays or cards. Details in [docs/architecture.md](docs/architecture.md).

## Quick start (Windows 11)

```powershell
uv sync --extra asr --extra vision
```

```powershell
uv run reels doctor
```

`--extra vision` adds MediaPipe (faces, eyes, hands). `uv sync --all-extras` also adds `meaning` (the optional
Claude or Gemini pass of `reels semantics --model`). Voice/music separation (`reels separate`) needs no extra: it runs
Demucs in its own isolated uv environment on first use.

`reels doctor` checks FFmpeg, the encoder, caption support, Node, the GPU, disk space, text encoding, the tool
lock and the skills, and writes `.platform.json`. Fix whatever it marks `FAIL` using
[docs/windows-setup.md](docs/windows-setup.md).

Run the tests:

```powershell
uv run python -m unittest discover -s tests
```

## Folder map

```
src/reels/            the CLI: ingest (faces, hands, shots), asr, plan (build, story, semantics, style, art direction, visuals,
                      pacing, layouts, phrases, speech design, placement, sound), enhance, render, qa, audio (separation), refs, cutout, learn, look, and the autonomy
                      layer (status, autopilot, journal, insights)
.claude/              skills, subagents and hooks Claude Code loads
hyperframes/          animated templates (cards, overlays, devices) rendered by HyperFrames
library/              technique library, creative library (type, motion, transitions, looks), playbook, resources, capabilities, compositions, devices, moments, reference cards
logs/                 run journal and cross-video insights (gitignored)
presets/ platforms/   looks, and the Reels/Shorts specs and safe zones QA enforces
fonts/ sfx/ music/    assets, each with a licence record
refs/                 reference reels you add (media stays out of Git)
learnings/            lessons, glossary and technique outcomes learned from your corrections
projects/<slug>/      one folder per video (footage stays out of Git)
assets/               licensed B-roll and screen recordings the Visual Plan can use
tests/  docs/         unit tests; plan of record, architecture, phases, creative direction, setup, audits, test-run records
```

## Licences

The code is MIT. Some tools it can use are not: RVM is GPL-3.0 and is downloaded at setup, never committed; Demucs
weights are fetched into `models/` on first use. See
[THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) before adding any model, font, sound or track.
