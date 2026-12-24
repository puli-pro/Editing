# .claude

What Claude Code loads for this project (only when Claude Code is started in `E:\Editing\reels`).

| Path | Holds |
|---|---|
| `settings.json` | `permissions.deny` (edits to approved.json, reads of .env) and the two hooks below |
| `hooks/require_approval.py` | PreToolUse on Bash/PowerShell: refuses `reels approve` (even when the user asks Claude to run it), writes to approved.json, and `render --final` without a matching approval |
| `hooks/reinject_state.py` | SessionStart (startup, compaction, resume): one line of state per project, the `reels status` attention list (owner, why, exact command) and the lesson count; its first line proves the hooks loaded |
| `skills/reels-plan/` | plan a reel from any speech footage: status, ingest, recipe, story and meaning review, `plan build`, plan, check, captions, first draft |
| `skills/reels-edit/` | notes to plan diffs, drafts, QA (its findings feed the next `plan build`), frame review, review ratings, hand-over, final |
| `skills/reels-style/` | looks (`reels style` and its art direction from the content, presets), designed phrases, captions, inserts and devices, sound, references |
| `skills/reels-learn/` | manual only (`/reels-learn <slug>`): the creator's corrections (plan, captions, story review) into short rules in learnings/LESSONS.md |
| `agents/frame-qa.md` | Haiku subagent: judges qa/sheet.jpg, qa_report.json and qa/visual_checklist.md; returns a verdict and good/bad technique ids for `reels techniques rate --source review` |
| `agents/insert-builder.md` | one insert or device per spawn, placed off every face |
| `agents/ref-analyst.md` | one reference card per spawn, with technique links (at, evidence, reason, with, applies_when, params) |

The hooks run `python` (standard library only). Keep each `SKILL.md` under 500 lines with the hard rules at the
top: after compaction only the first 5,000 tokens come back.
