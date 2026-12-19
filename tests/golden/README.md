# Golden clips and fingerprints

**Fingerprints** (`reels golden snapshot <slug>` / `reels golden check <slug>`): a reel's cuts, captions,
filtergraph, inserts and sound, fingerprinted so a code or skill change can be proven not to alter it. Stored in
`fingerprints/` (gitignored, machine-local). On this machine (2026-12-19): `preset-test`, `my-first-reel`, `video-2`;
their projects are no longer in `projects/`, so `golden check` cannot run on them until they are restored. Snapshot
`two-tutorials` (approved final) once the creator accepts it as the new baseline.

**Golden clips** (still to record, by the creator). Three short clips kept locally (media gitignored):

| File | What to record | Tests |
|---|---|---|
| `clean.mp4` | 30-45 s, one clean take per line, quiet room, still camera, 4K 9:16 | Baseline cut, captions, loudness |
| `retakes.mp4` | 45-60 s, flub and repeat at least 5 lines | Take selection |
| `noisy.mp4` | 30 s near a fan or traffic | Speech-to-text and loudness under noise |

Speak the way you will on camera (Telugu or Tenglish). Also useful: a 2-minute `bakeoff.mp4` with names, numbers
and English words. Until these exist, real clips (`two-tutorials`, and the raw `original`, `video-two` and `telugu`
takes) are the regression set.
