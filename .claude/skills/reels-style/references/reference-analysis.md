# Reference Intelligence: from a reel you like to a preset you approved

References are studied, never rendered into an output, and never downloaded automatically.

| Step | Who | Command / file | Output |
|---|---|---|---|
| 1 Add | user | put the reel in `refs/<id>/` with `note.md` (one line: why) | media (gitignored) |
| 2 Measure | code, no tokens | `uv run reels refs analyze <id>` | `refs/<id>/measured.json`: cuts, shot lengths, cuts in the first 3 s, LUFS, BPM + confidence, palette, caption band |
| 3 See | code | `uv run reels refs sheet <id>` | `refs/<id>/sheet.jpg`: hook frames + cut triplets, one image |
| 4 Judge | `ref-analyst` subagent (one per reference; never open the sheet in the main conversation) | follows `.claude/agents/ref-analyst.md` | `library/refs/<id>.md` technique card: every judged field has confidence and frame evidence |
| 5 Aggregate | code | `uv run reels refs aggregate` | `library/patterns.md`: shared (3+ references agree) vs seen once; cards without evidence are skipped |
| 6 Promote | user decides, code drafts | `uv run reels refs promote <id> --name <preset>` | `presets/<preset>.yaml`, `status: draft`, never overwrites |

Rules:
- Promote only after the user picks the pattern. Then render a draft with the new preset and let them approve it.
- One reference is a one-off, not a pattern. Say how many references back a claim.
- Measurement limits: hard cuts only (dissolves and cuts between equally bright shots are missed); a tempo
  confidence under 3 means no clear beat; the caption band is a guess from changing edges.
- Frames show stills, not motion: transitions and animation are inferred, so their confidence stays low.
