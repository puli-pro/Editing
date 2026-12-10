# Golden clips and fingerprints

**Fingerprints** (`reels golden snapshot <slug>` / `reels golden check <slug>`): a reel's cuts, captions,
filtergraph, inserts and sound, fingerprinted so a code or skill change can be proven not to alter it. Stored in
`fingerprints/` (gitignored, machine-local). Current: `preset-test`, `my-first-reel`, `video-2`.

**Golden clips** (still to record, by the creator). Three short clips kept locally (media gitignored):

| File | What to record | Tests |
|---|---|---|
| `clean.mp4` | 30-45 s, one clean take per line, quiet room, still camera, 4K 9:16 | Baseline cut, captions, loudness |
| `retakes.mp4` | 45-60 s, flub and repeat at least 5 lines | Take selection |
| `noisy.mp4` | 30 s near a fan or traffic | Speech-to-text and loudness under noise |

Speak the way you will on camera (Telugu or Tenglish). Also useful: a 2-minute `bakeoff.mp4` with names, numbers
and English words. Until these exist, real clips (`my-first-reel`, `video-2`) are the regression set.
