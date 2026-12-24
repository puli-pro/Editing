# projects

One folder per video: `projects/<slug>/`, made with `uv run reels new <slug>`. Every file in `raw/` is treated as a
take of this video, so never mix videos in one project. Everything except `_template/` is gitignored.

```
projects/<slug>/
  brief.yaml          goal, audience, tone, length, speech_language, caption mode (one per video; blank = Tenglish for Telugu speech), preset (auto), glossary, handle,
                      brand_colors, must_keep, call_to_action, visuals (web stock opt-in, budget)
  raw/                your takes, untouched
  analysis/           measured: words.json (immutable), takes_packed.md, probe.json, faces.json, hands.json,
                      silence.json, shots.json, diagnostics.json, prosody.json, look.json, profile.json,
                      enhance.json/.md, stems/<take>/ (optional)
                      drafted, then reviewed by Claude: story.json (+ story.draft.json, story.md), semantics.json/.md,
                      phrases.json/.md
                      decided by the planners: playbook, techniques, blueprint, style, visuals, speech_design, capability_gaps;
                      reports: beats, moments, devices, asr_fixes.md; qa_constraints.json (from the last QA)
  plan.md             human-readable plan with a reason for every choice and caption fixes to confirm
  edit_plan.json      word-ID plan (segments, captions, style, moments, inserts, layouts, speech_design, enhance, sfx,
                      music, audio);
                      `reels plan build` writes the automatic parts, Claude reviews and edits
  visual_overrides.json  optional: your picture picks, which win over the automatic ones on every build
  approved.json       written only by `reels approve` (the creator, in their own terminal)
  qa_patch.json       whitelisted QA fixes
  assets/             this video's own clips and fetched stock (assets/stock/, each with a sidecar and licence row)
  inserts/            rendered graphics (.mov overlays, .mp4 cards), their filled pages and .src.json
  history/            one snapshot per distinct plan (renders mark the snapshot they rendered)
  renders/draft/  renders/final/  renders/.segcache/ (opt-in draft cache)
  qa/                 qa_report.json (with the release call), sheet.jpg, visual_checklist.md
  covers/             grid cover image
```

`uv run reels status <slug>` reads these files and says what is stale, what is next and who owns it.
