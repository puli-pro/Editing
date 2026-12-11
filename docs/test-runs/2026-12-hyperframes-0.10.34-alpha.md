# HyperFrames 0.10.2 to 0.10.34: one controlled alpha render (2026-12-11)

Branch `hyperframes-bump`. The creator asked for one insert render to check the path stills cannot: the transparent
ProRes overlay. Project `video-2`, insert `count-50` (template `kinetic-text`, effect `number-count-up`, 2.39 s).

| Check | Result |
|---|---|
| Render succeeds | `reels insert video-2 count-50`: 1 min 48 s cold, 4.7 s on the second run (cache hit, HyperFrames skipped) |
| Output | prores 4444, `yuva444p12le`, 1000x320, 30 fps, 72 frames, decodes end to end without error |
| Alpha preserved | 81.4% fully transparent, 15.4% partial (soft edges), 3.2% opaque; 72 of 72 frames painted; nothing on the canvas edge |
| Against the 0.10.2 render of 2026-12-05 | all 72 RGBA frames identical (max difference 0); file size differs by 1 byte (container metadata) |
| Overlay composite | the insert laid on a Video_2 frame with FFmpeg `overlay` (the filter the render graph uses): changes only the overlay's own area, 0 pixels changed outside it |
| Pin | `package.json` and lock `0.10.34`, installed `0.10.34`; `git status` clean after the render |
| Updates off | the render did not touch `~/.hyperframes/config.json` (last update check 16:13Z, before the render at 16:42Z); the source honours `HYPERFRAMES_NO_UPDATE_CHECK` and `HYPERFRAMES_NO_AUTO_INSTALL` |
| Cache across versions | on the real insert, the 0.10.34 key is the cached entry and the 0.10.2 key is not (keys differ) |

Not covered: a full `reels render --draft` of video-2 (not authorised: one insert only). Earlier exploratory HyperFrames
calls (parity stills, `browser path`) ran before `hyperframes_env()` set the update opt-outs and did one npm registry
check (already at latest, no install). Every call from `reels` now sets all five opt-outs.
