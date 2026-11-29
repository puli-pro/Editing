# .claude

What Claude Code loads for this project. Each item arrives in the phase shown; until then the folder is empty on purpose.

| Folder | Holds | Phase |
|---|---|---|
| `skills/` | `reels-plan` (minimal in 1, complete in 4), `reels-edit` (4), `reels-style` (4, references in 5), `reels-learn` (8, manual only) | 1-8 |
| `agents/` | `frame-qa` (3), `insert-builder` (5), `ref-analyst` (5) | 3-5 |
| `hooks/` | `require_approval.py`, `reinject_state.py` | 3 |

`settings.json` (hooks, `permissions.deny` on `approved.json`, `skillOverrides`) is added in Phase 3.
Keep each `SKILL.md` under 500 lines with the hard rules at the top: after compaction only the first 5,000 tokens come back.
