# reels

Raw talking-head takes in, a finished 9:16 Reel or Short out, edited the way an expert human editor would, with
Claude Code as the editor and you approving every final render.

You film on your phone. `reels` measures the footage (transcript, pauses, faces, colour). Claude reads those
measurements, retrieves the editing techniques this video earns from a growing technique library, and writes an
edit plan. **You approve the plan.** Then FFmpeg renders it, the program checks its own work, and Claude reviews a
single contact sheet before you see the result.

> **Status (2026-12-12):** Phases 0-19 are on `main`. What it does: Telugu/English captions, approval gate, render
> and QA, presets, word-timed graphics and devices, sound design, text behind the head, adaptive theme, a learning
> loop, a technique library with a compatibility engine, a Story Graph (what each idea is for, how it was said), a
> Visual Plan (a picture for every idea, chosen from what the content needs), and a compositor that frames the
> speaker on the eye-line, follows them, and keeps captions and graphics off faces and gesturing hands, sounds its graphics and levels the takes (Phase 18), and checks its own story and motion, with an opt-in draft cache (Phase 19). Details:
> [docs/phases.md](docs/phases.md); current state: [HANDOFF.md](HANDOFF.md); latest runs:
> [docs/test-runs/](docs/test-runs/) and [docs/phase-17-compositor-audit.md](docs/phase-17-compositor-audit.md).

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

Put your takes in `projects/morning-routine/raw/`, fill in `brief.yaml` (add `handle` for follow graphics), then
ask Claude Code to plan the reel. Claude ingests, measures the look, selects techniques, plans moments and
graphics, and renders a draft when you ask. When you like the draft:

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
| Colour theme, halo, vignette, grade | `reels look`: measured from this footage |
| Concrete recipes to adapt | `reels techniques blueprint`: the best creative atom from the reference library for each chosen technique, placed on word windows |
| Which techniques to use | `reels techniques select`: the video's measured profile matched against `library/techniques/`, judged as a combination against this footage (energy, attention, register, motion) |
| What each idea is for, how it was said | `reels story` + `reels prosody`: hook, claim, step, proof, turn, cta; stressed words; Claude reviews the draft |
| Which picture each idea gets | `reels visuals`: the need found in the content, matched to what the pipeline can show (`library/capabilities.yaml`); your `visual_overrides.json` wins |
| Look: preset, caption words, motion, type and size, cut rhythm, zoom cap, sound level | `reels style`: from the format and pacing the content earns, the speaker's pace, the source resolution, a music bed and the brief's tone and audience |
| Pace of cuts, glides and zoom | `reels pacing`: from the clip's own energy, within the style's punch cap |
| Layout, framing and placement | `reels layouts`: speaker compositions (`library/compositions.yaml`) chosen by the Compatibility Engine and placed by eye-line; with `reels hands`, faces and hands decide where captions and graphics go |
| Beats (secret, reveal, warning...) | `reels moments`: one beat drives zoom, music, sound and caption style |
| Graphics (chapter cards, props, UI demo, recap, follow) | `reels devices`: what is said, timed on its words |
| Placement | the face rule: nothing ever sits on a face or hair; graphics and captions also avoid gesturing hands |
| Whether it holds together | `reels techniques check` + `reels qa` + the frame review |
| What to do better next time | `reels learn` (your corrections) and `reels techniques rate` (explicit verdicts), capped so early reels never lock the style |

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
uv sync --extra asr
```

```powershell
uv run reels doctor
```

`reels doctor` checks FFmpeg, the encoder, caption support, Node, the GPU, disk space, text encoding, the tool
lock and the skills, and writes `.platform.json`. Fix whatever it marks `FAIL` using
[docs/windows-setup.md](docs/windows-setup.md).

Run the tests:

```powershell
uv run python -m unittest discover -s tests
```

## Folder map

```
src/reels/            the CLI: ingest (faces, hands), asr, plan (story, visuals, layouts, placement), render, qa, refs, cutout, learn, look
.claude/              skills, subagents and hooks Claude Code loads
hyperframes/          animated templates (cards, overlays, devices) rendered by HyperFrames
library/              technique library, devices, moments, reference cards and patterns
presets/ platforms/   looks, and the Reels/Shorts specs and safe zones QA enforces
fonts/ sfx/ music/    assets, each with a licence record
refs/                 reference reels you add (media stays out of Git)
learnings/            lessons, glossary and technique outcomes learned from your corrections
projects/<slug>/      one folder per video (footage stays out of Git)
assets/               licensed B-roll and screen recordings the Visual Plan can use
tests/  docs/         unit tests; plan of record, architecture, phases, creative direction, setup, audits, test-run records
```

## Licences

The code is MIT. Some tools it can use are not: RVM is GPL-3.0 and is downloaded at setup, never committed. See
[THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) before adding any model, font, sound or track.
