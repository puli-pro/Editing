# .claude

What Claude Code loads for this project.

| Path | Holds | Phase |
|---|---|---|
| `settings.json` | `permissions.deny` (approved.json, .env) and the two hooks below | 3 |
| `hooks/require_approval.py` | PreToolUse on Bash/PowerShell: refuses `reels approve`, writes to approved.json, and `render --final` without a matching approval | 3 |
| `hooks/reinject_state.py` | SessionStart after compaction/resume: one line of state per project | 3 |
| `agents/frame-qa.md` | Haiku subagent: reads qa/sheet.jpg + qa_report.json, returns a 10-line verdict | 3 |
| `skills/reels-plan/` | Plan a reel from takes (minimal in 1, complete in 4) | 1 |
| `skills/reels-edit`, `skills/reels-style` | Revise, QA and hand over; looks (inserts and references come in 5) | 4 |
| `agents/insert-builder.md`, `agents/ref-analyst.md` | HyperFrames inserts; reference analysis | 5 |

The hooks run `python` (standard library only). Keep each `SKILL.md` under 500 lines with the hard
rules at the top: after compaction only the first 5,000 tokens come back.
