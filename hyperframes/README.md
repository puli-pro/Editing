# hyperframes

Animated graphics for reels, rendered offline by HyperFrames 0.10.2 (pinned in `package-lock.json`; telemetry
opt-outs always set) as transparent ProRes overlays or opaque full-frame cards, then composited by FFmpeg.

`templates/<name>/` holds `index.html` (pure CSS animation, theme tokens from `reels look`) and `template.json`
(`size`, `mode`: overlay | card | behind | cover, `builder`, `zone`, `scale`, `dock_y`). 19 templates:
hook-card, section-card, section-chip, follow-cta, spec-chip, breadcrumb, behind-word, cover, and the data-driven
devices title-header, word-swap, chapter-card, prop-meter, prop-toggles, prop-tap, checklist, follow-profile,
ui-steps, handle-mark, kinetic-text (8 effects). Builders live in `src/reels/render/devices_html.py`; icons are
hand-drawn in `src/reels/render/icons.py`.

Install once: `npm ci` here, then `npx hyperframes browser ensure`. Build one insert: `uv run reels insert <slug> <id>`
(template, text and data come from the plan entry). Check a template without rendering: fill it with sample data and
view it as a still page in the browser (see HANDOFF §0).
