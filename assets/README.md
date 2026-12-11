# assets/: B-roll, screen recordings and product shots

Shared, licensed assets live here; a video's own recordings live in `projects/<slug>/assets/` (never committed).
Each file `name.mp4` (or `.mov`, `.png`, `.jpg`) has a sidecar `name.json`:

```json
{"kind": "screen_recording", "tags": ["settings", "accessibility", "android"], "licence": "own",
 "source": "recorded by the creator", "notes": "Settings > Accessibility, 8 s, no personal data on screen"}
```

- `kind`: `screen_recording` | `product_shot` | `broll`.
- `tags`: lower-case words the planner matches against what the speaker says (English; Telugu words allowed).
- `licence`: `own` (the creator made it) or a licence id. Every shared file also needs a row in `assets/LICENSES.csv`.
- Duration and size are measured by `reels assets check`, never typed.
- Placement is never on a face: `reels visuals --check` rejects a plan that covers the speaker.

`reels assets <slug>` lists what a video can use; `reels assets <slug> --check` validates.
