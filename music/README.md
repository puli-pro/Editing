# music

Default: export voice-only and add music in the Instagram or YouTube app.

To bake a bed into the export, put the track here (gitignored) and add a row to `LICENSES.csv`:
`file, source_url, licence, commercial_use (yes), platforms_allowed (all | reels | shorts), attribution_required, added`.
Then in `edit_plan.json`: `"music": {"file": "music/<name>", "gain_db": -18, "duck": true, "reason": "..."}`.

The gate: a track with no row, not cleared for commercial use, or not licensed for the plan's platform fails
validation, so neither a draft nor a final renders with it. The bed is levelled 18 dB under the voice (the creative
reference) and ducked under speech; a Short over 60 s with music gets a warning (one claim blocks it worldwide).
Never use Freesound CC BY-NC, Instagram's general library outside Instagram, or Suno free-tier tracks.
