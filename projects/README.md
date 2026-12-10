# projects

One folder per video: `projects/<slug>/`, made with `uv run reels new <slug>`. Every file in `raw/` is treated as a
take of this video, so never mix videos in one project. Everything except `_template/` is gitignored.

```
projects/<slug>/
  brief.yaml          goal, audience, tone, length, language, caption mode, glossary, handle, brand_colors
  raw/                your takes, untouched
  analysis/           words.json (immutable), takes_packed.md, faces.json, silence.json, diagnostics.json,
                      look.json, profile.json, techniques.json/.md, blueprint.json/.md, devices/moments suggestions
  plan.md             human-readable plan with a reason for every choice and caption fixes to confirm
  edit_plan.json      word-ID plan Claude writes (segments, captions, moments, inserts, sfx, music)
  approved.json       written only by `reels approve` (the creator, in their own terminal)
  qa_patch.json       whitelisted QA fixes
  inserts/            rendered graphics (.mov overlays, .mp4 cards) and their filled pages
  history/            one snapshot per distinct plan (renders mark the snapshot they rendered)
  renders/draft/  renders/final/
  qa/                 qa_report.json, sheet.jpg, visual_checklist.md
  covers/             grid cover image
```
