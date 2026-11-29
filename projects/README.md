# projects

One folder per video: `projects/<slug>/`. Copy `_template/` to start one.
Everything except `_template/` is gitignored, so footage never enters Git.

```
projects/<slug>/
  brief.yaml          goal, audience, tone, length, must-keep moments, caption language
  raw/                your takes, untouched
  analysis/           words.json (immutable), takes_packed.md, faces.json, silence.json
  plan.md             human-readable plan with a reason for every choice
  edit_plan.json      word-ID plan Claude writes
  approved.json       written only by `reels approve`
  qa_patch.json       whitelisted QA fixes
  renders/draft/  renders/final/
  qa/                 qa_report.json, sheet.jpg
```
