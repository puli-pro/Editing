# Reference Intelligence: from a reel you like to reusable creative knowledge

References are studied, never rendered into an output, and never downloaded automatically.

| Step | Who | Command / file | Output |
|---|---|---|---|
| 1 Add | user | put the reel in `refs/<id>/` with `note.md` (one line: why) | media (gitignored) |
| 2 Measure | code, no tokens | `uv run reels refs analyze <id>` | `refs/<id>/measured.json`: hard cuts, soft visual changes (blur-ins, flashes, slides), cutaway share, shot lengths, LUFS, BPM + confidence, palette, caption band |
| 3 See | code | `uv run reels refs sheet <id>` | `refs/<id>/sheet.jpg`: hook frames + cut triplets, one image |
| 4 Judge | `ref-analyst` subagent (one per reference; never open the sheet in the main conversation) | follows `.claude/agents/ref-analyst.md` | `library/refs/<id>.md`: judged fields with confidence and frame evidence, plus `techniques:` links (id, at, evidence, confidence, reason, with, applies_when, params) |
| 5 Extract | code | `uv run reels refs extract <id>` | evidence rows in `library/techniques/evidence.json`, relations in `combinations.json`, unknown ideas in `inbox.md`, and recipe atoms (runs atomize) |
| 6 Atomize | code | `uv run reels refs atomize <id>` | `library/recipes/<id>.json` (one recipe per link, `source_reference_id`) and `library/references.json` |
| 7 Graph | code | `uv run reels relations build` | `library/relations.json` (complements, conflicts, requires, alternative, co_occurs; basis validated/observed/curated) |
| 8 Aggregate / promote | code drafts, user decides | `reels refs aggregate`; `reels refs promote <id> --name <preset>` | `library/patterns.md`; a draft preset (never overwrites) |

Rules:
- One reference is a one-off, not a pattern; evidence counts one vote per source.
- Write new ideas as techniques (with evidence, signals, apply, verify, character) before relying on them;
  `reels techniques validate` refuses inaccurate entries.
- Measurement limits: soft changes are detected, but transitions and animation are inferred from stills, so their
  confidence stays low; a tempo confidence under 3 means no clear beat.
