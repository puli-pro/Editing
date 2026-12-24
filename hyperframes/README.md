# hyperframes

Animated graphics for reels, rendered offline by HyperFrames 0.10.34 (pinned in `package-lock.json`; telemetry,
update-check and auto-install opt-outs always set, secrets scrubbed from its environment) as transparent ProRes overlays or opaque full-frame cards, then composited by FFmpeg.

`templates/<name>/` holds `index.html` (pure CSS animation, theme tokens from `reels look`) and `template.json`
(`size`, `mode`: overlay | card | behind | cover, `builder`, `zone`, `scale`, `dock_y`). 34 templates:
hook-card, section-card, section-chip, follow-cta, spec-chip, breadcrumb, behind-word, cover, and the data-driven
devices title-header, word-swap, chapter-card, prop-meter, prop-toggles, prop-tap, checklist, follow-profile,
ui-steps (surfaces glass_dark / clean_light / minimal_card / ribbed; the speaker in a shaped window), handle-mark,
kinetic-text (8 effects), and the visual beat primitives flow-diagram, search-pill, comparison-strike, stat-split, annotation, timeline, chart-story, before-after, definition-card, notification, counter-stack, recap-pills, device-screen, waveform
(builders in `src/reels/render/beats_html.py` and `primitives_html.py`), and speech-lockup, a spoken phrase set as type
(`lockup_html.py`, written by `reels speech`). Device builders live in `src/reels/render/devices_html.py`; icons are
hand-drawn in `src/reels/render/icons.py`.

Install once: `npm ci` here, then `npx hyperframes browser ensure`. Build one insert: `uv run reels insert <slug> <id>`
(template, text and data come from the plan entry). Check a template without rendering: fill it with sample data and
view it as a still page in the browser (see HANDOFF §0).
