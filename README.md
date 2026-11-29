# reels

Raw talking-head takes in, a finished 9:16 Reel or Short out, with Claude Code as the editor.

You film on your phone. `reels` measures the footage (transcript, pauses, faces).
Claude reads those measurements, picks the best takes and writes an edit plan.
**You approve the plan.** Then FFmpeg renders it, the program checks its own work, and
Claude reviews a single contact sheet before you see the result.

> **Status: Phases 0-3 done.** Ingest, Telugu/English captions, plan, approval gate, render and QA
> work end to end, tested on real footage. See [docs/phases.md](docs/phases.md).

## Make a reel

```powershell
uv run reels new morning-routine
```

Put your takes in `projects/morning-routine/raw/`, fill in `brief.yaml`, then ask Claude Code to
plan the reel. Claude ingests, writes the plan and renders a draft. When you like the draft:

```powershell
uv run reels approve morning-routine
```

```powershell
uv run reels render morning-routine --final
```

## How it is built

| Part | Job | Never does |
|---|---|---|
| `reels` CLI (Python) | Measures, caches, renders, checks | Creative decisions |
| Claude Code skills | Picks takes, writes the plan, applies styles, turns notes into plan changes | Renders without approval |
| You | Approve the plan, judge the result | Edit timelines by hand |

Rendering is FFmpeg (one pass, NVIDIA encoder, burned-in captions).
HyperFrames renders animated overlays only. Details in [docs/architecture.md](docs/architecture.md).

## Quick start (Windows 11)

```powershell
uv sync --extra asr
```

```powershell
uv run reels doctor
```

`reels doctor` checks FFmpeg, the NVIDIA encoder, caption support, Node, the GPU,
free disk space and text encoding, and writes the results to `.platform.json`.
Fix whatever it marks `FAIL` using [docs/windows-setup.md](docs/windows-setup.md).

Run the tests (standard library only, no installs):

```powershell
uv run python -m unittest discover -s tests
```

## Folder map

```
src/reels/        the CLI: ingest, asr, plan, render, qa, refs, cutout
.claude/          skills, subagents and hooks Claude Code loads
presets/          looks (Clean Punch first)
platforms/        Reels and Shorts specs and safe zones that QA enforces
fonts/ sfx/ music/  assets, each with a licence record
refs/ library/    reference reels you add, and what was learned from them
projects/<slug>/  one folder per video (footage stays out of Git)
tests/            unit tests and the three golden clips
docs/             plan of record, architecture, phases, setup
```

## Licences

The code is MIT. Some tools it can use are not: RVM is GPL-3.0 and is downloaded at
setup, never committed. See [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) before
adding any model, font, sound or track.
