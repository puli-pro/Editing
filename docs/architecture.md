# Architecture

The full reasoning and sources are in [plan.md](plan.md). If this page and `plan.md`
disagree, the "Revision 1" section of `plan.md` wins.

## The one rule

**Code measures and executes. Claude judges and plans. You approve.**
Anything that must hold every time lives in the CLI or a hook, not in skill prose.

## Flow of one reel

```
raw takes (4K 9:16)
  │  reels ingest            no tokens: CFR proxy, words.json, silence, faces, takes_packed.md
  ▼
reels-plan skill            Claude picks takes, writes plan.md + edit_plan.json (word IDs)
  │  reels plan validate
  ▼
YOU: reels approve          writes approved.json with the plan's SHA-256
  │
  ▼
reels render --draft        always allowed
  │  reels qa               no tokens: spec, loudness, safe zone, face/caption overlap, drift
  │  frame-qa subagent      one contact sheet, at most 2 auto-fix loops → qa_patch.json
  ▼
reels render --final        refused unless approved.json matches edit_plan.json
```

## Files that carry state (per project)

| File | Written by | Rule |
|---|---|---|
| `analysis/words.json` | ASR adapter | Immutable. Same schema for every engine |
| `edit_plan.json` | Claude (reels-plan / reels-edit) | Times are word IDs, never seconds. Caption fixes go in `word_overrides` |
| `approved.json` | `reels approve`, run by you | Claude may not write it (hook + `permissions.deny`) |
| `qa_patch.json` | QA loop | Only whitelisted mechanical fields. Never changes the approved hash |
| `qa/qa_report.json` | `reels qa` | Lists every check and every patch applied |

## Skills, subagents, hooks

| Name | Kind | Arrives |
|---|---|---|
| `reels-plan` | Skill | Minimal in Phase 1, complete in Phase 4 |
| `reels-edit` | Skill | Phase 4 |
| `reels-style` | Skill (includes reference analysis) | Phase 4, references in Phase 5 |
| `reels-learn` | Manual skill (`/reels-learn`), zero cost until run | Phase 8 |
| `frame-qa` | Subagent, reads one contact sheet | Phase 3 |
| `insert-builder` | Subagent, one HyperFrames insert per spawn | Phase 5 |
| `ref-analyst` | Subagent, one reference reel per spawn | Phase 5 |
| `require_approval.py` | PreToolUse hook | Phase 3 (the CLI already refuses from Phase 1) |
| `reinject_state.py` | SessionStart hook after compaction | Phase 3 |

## Rendering

One FFmpeg filtergraph from the 4K CFR source: per segment `trim`/`atrim` → `crop` +
`scale` (punch-ins) → `afade` 30 ms → `concat` → `overlay` (inserts, mattes) → `ass`
captions last → one `h264_nvenc` encode at 1080x1920. Expensive inputs (transcripts,
mattes, overlays) are cached by content hash in `.cache/`.

## GPU budget (RTX 3050, 6 GB)

GPU steps run one at a time. Whisper is unloaded before matting. Face detection runs on CPU.
