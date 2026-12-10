# Architecture

The full reasoning and sources are in [plan.md](plan.md); later revisions there win over earlier text.
Current state and settled decisions: [../HANDOFF.md](../HANDOFF.md).

## The one rule

**Code measures and executes. Claude judges and plans. You approve.**
Anything that must hold every time lives in the CLI or a hook, not in skill prose. Creative choices are decided
from the content (measured signals), never from constants.

## Flow of one reel

```
raw takes (9:16)
  │  reels ingest                 words.json, silences, faces, diagnostics, takes_packed.md (no tokens)
  │  reels look                   theme from the footage: accent, deep, surface, halo, paper, grade, vignette
  │  reels profile                the video as measured signals (list? steps? close-up? flat light? language?)
  │  reels techniques select      Creative Compatibility Engine: retrieve, filter by footage, complement,
  │                               evaluate (attention, motion, colour), declutter, decision log
  │  reels moments / devices      beats and graphics the words earn, as word windows
  │  reels techniques blueprint   best recipe atom per technique for this video + word windows + relations
  ▼
reels-plan skill                  Claude writes plan.md + edit_plan.json (word IDs) from the recipe
  │  reels techniques check       the combination holds together; qa/visual_checklist.md
  │  reels plan validate
  ▼
(when asked) reels insert         each device / card rendered by HyperFrames, timed on its words
reels render --draft              always allowed
  │  reels qa [--fix]             spec, loudness, safe zone, faces, inserts on faces, contrast, sync, SFX timing,
  │                               behind-text visibility, retention; qa_patch.json for mechanical fixes
  │  frame-qa subagent            one contact sheet + the visual checklist
  ▼
YOU: reels approve                approved.json with the plan's (and preset's) hash
reels render --final              refused unless the hashes match
reels techniques rate             explicit verdicts (frame review, creator) per technique and per combination
reels learn                       corrections (from the first rendered draft to the approved plan) → glossary and
                                  lessons; manual corrections → ranking (capped)
```

## Files that carry state (per project)

| File | Written by | Rule |
|---|---|---|
| `analysis/words.json` | ASR adapter | Immutable. Same schema for every engine |
| `analysis/look.json` | `reels look` | Measured theme; templates and captions read it |
| `analysis/profile.json`, `techniques.json/.md` | `reels profile`, `reels techniques select` | The recipe the plan follows |
| `edit_plan.json` | Claude (reels-plan / reels-edit) | Word IDs, never seconds. Caption fixes in `word_overrides`. Inserts carry `template` + `data` |
| `approved.json` | `reels approve`, run by you | Claude may not write it (hook + `permissions.deny`) |
| `qa_patch.json` | QA loop | Only whitelisted mechanical fields, bound to the plan hash |
| `qa/qa_report.json`, `qa/visual_checklist.md` | `reels qa`, `reels techniques check` | Every check; what the frame review must confirm |
| `history/` | validate and render | One snapshot per distinct plan, for `reels learn` |

## Knowledge that grows (repo level)

| Where | What |
|---|---|
| `library/techniques/*.yaml` | the technique library (including `text_animations.yaml` kinetic text slot/script rules): evidenced, validated, searchable; `INDEX.md` generated |
| `library/techniques/evidence.json`, `inbox.md` | evidence from references (`reels refs extract`): time, frames, reason, conditions; ideas waiting to become techniques |
| `library/recipes/<ref-id>.json`, `library/references.json` | creative atoms extracted from each reference (`source_reference_id`), and the reference index |
| `library/relations.json` | the typed relation graph (complements, conflicts, requires, alternative, co_occurs; basis validated/observed/curated) |
| `library/techniques/combinations.json` | how techniques were used together (relation, source, time, reason) and how combinations were rated |
| `library/refs/<id>.md` | one card per reference (judged fields + technique links) |
| `library/devices.yaml`, `library/moments.yaml` | device vocabulary and beat recipes |
| `learnings/` | LESSONS.md, glossary.yaml, corrections/, technique_stats.json (observed + rated), ratings.jsonl, decisions/ |

## Skills, subagents, hooks

| Name | Kind | Job |
|---|---|---|
| `reels-plan` | Skill | ingest → recipe → plan → check → validate |
| `reels-edit` | Skill | notes → plan diffs → draft → QA → frame review → hand over |
| `reels-style` | Skill | looks, presets, captions, inserts, references |
| `reels-learn` | Manual skill (`/reels-learn`) | corrections → short rules in LESSONS.md |
| `frame-qa` | Subagent | judges one contact sheet and the visual checklist |
| `insert-builder` | Subagent | one insert per spawn, placed off every face |
| `ref-analyst` | Subagent | one reference card per spawn, linked to technique ids |
| `require_approval.py` | PreToolUse hook | blocks `reels approve` and approval edits |
| `reinject_state.py` | SessionStart hook | state and lesson count after compaction |

## Rendering

One FFmpeg filtergraph: per segment `trim`/`atrim` → `crop` + `scale` → grade (`eq`) → zoom motion (`zoompan`, eased
keys from framing changes, push-ins and moments) → vignette → chapter flash (`fade` through the theme colour) →
`concat` (audio fades only at real jumps) → inserts and behind-the-head mattes (`overlay`) → `ass` captions last →
voice chain, SFX (sidechained under the voice) and music envelope → two-pass loudnorm → one encode at 1080x1920.
Expensive inputs (transcripts, mattes) are cached by content hash.

## GPU budget (RTX 3050, 6 GB)

GPU steps run one at a time. Whisper is unloaded before matting; RVM runs in an isolated worker with a free-VRAM
check. Face detection runs on CPU.
