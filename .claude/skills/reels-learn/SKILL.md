---
name: reels-learn
description: Records what the creator corrected on a finished reel as short rules in learnings/LESSONS.md and as confirmed caption fixes in learnings/glossary.yaml, so the next reel starts smarter. Run manually with /reels-learn <slug> after a reel is approved or abandoned.
disable-model-invocation: true
---

# reels-learn

## Hard rules (read first)
1. **Never run `reels approve`, never touch `approved.json`.**
2. Only the creator's own corrections become lessons: their plan edits, their caption fixes, their notes in plan.md,
   what they said in this conversation. Never a lesson from a reference reel, a tool's suggestion or a guess.
3. **Ask before writing.** Show the proposed rules; write only the ones the creator confirms.
4. A lesson is one line, specific and testable ("Cut the follow ask when it comes before the payoff"), never vague
   ("make better reels"). At most 5 new lines per reel. Merge with an existing lesson instead of repeating it.
5. Caption fixes go to the glossary through `reels learn` only (it takes the overrides in the approved plan: confirmed ones and `"auto": true` ones the creator did not veto).
6. **Pipeline first, not just the video.** Any correction or input from the creator must go into the pipeline (code, rules, presets, templates, skills) or into the learning we have built (`reels learn` → glossary and LESSONS.md, `reels techniques rate` → technique stats, the technique library and relations), not only into one video's plan. Fix the video too, but the fix that matters is the one every future video inherits.

## Steps
1. `uv run reels learn <slug>`: snapshots the plan, diffs the versions from the **first rendered draft** to the
   approved plan (Claude's own planning before the first draft never counts; with no rendered draft nothing is
   recorded), lists segments cut or trimmed, zoom, padding, look, inserts and sound, records techniques the creator
   removed or added (`learnings/technique_stats.json`), merges confirmed caption fixes into `learnings/glossary.yaml`
   and prints candidate lessons. It also lists what your story review changed from the machine draft
   (`analysis/story.draft.json` → `story.json`: roles, links, importance, viewer effect, sections, rewritten claims,
   merged or split ideas); those are Claude's corrections of the pipeline, so read them for rules about the story
   drafter, not about the creator's taste. The full record is in `learnings/corrections/<slug>.json`. If it reports 0 changes
   it may still rewrite glossary.yaml's line endings: `git checkout -- learnings/glossary.yaml`.
1b. Ask for the creator's verdict on the reel and record it:
   `uv run reels techniques rate <slug> --source human --good <ids> --bad <ids> --recipe good|bad --note "..."`.
2. Read `projects/<slug>/plan.md` for the creator's ticks and notes, and `learnings/LESSONS.md` for what is
   already known.
3. Propose up to 5 rules, each with its evidence in brackets, for example:
   `- 2026-12-01 Light shirts need the caption halo from the first draft [QA added caption_backing] (from my-first-reel)`.
   Prefer rules that change the next plan: what to cut, how strong to punch in, which look, where graphics go.
4. On the creator's yes, add the confirmed lines at the top of the list in `learnings/LESSONS.md`
   (format `- YYYY-MM-DD <rule> (from <slug>)`). Say what was added and what was left out.
5. If the same correction now appears in 3 or more projects, say so: it is a candidate for a preset change
   (`presets/*.yaml`), which needs the creator's approval on a real draft.

## How lessons are used
`reels-plan` reads `learnings/LESSONS.md` before planning; `reels captions` marks transcript words the creator
fixed before (KNOWN) and proposes the same fix; learned English terms join loanword matching and key-word emphasis.
