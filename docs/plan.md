# Build one CLI, then let Claude direct

> Plan of record. Revisions at the end (1 to 12) refine it in order; the latest wins on conflicts. Revision 8 records
> what Phases 14.5-19 built, Revisions 10 to 12 what was built from 2026-12-14 to 2026-12-26. Current state and pending work: `HANDOFF.md`; latest real-clip records: `docs/test-runs/`.

The best realistic plan is your own architecture, sharpened by new evidence: **a small MIT-licensed Python `reels` CLI that owns state, word-ID timing, caching and every measurable check, driven by three model-invoked Claude skills plus one manual skill, rendering with FFmpeg/NVENC and burned-in ASS captions, and adding HyperFrames overlays, SFX and a windowed background cutout only after a plain FFmpeg reel passes on your own footage.** None of the existing repos can be adopted whole. The three real "raw takes in, finished reel out" pipelines (tenfoldmarc/video-edit-skill, browser-use/video-use, nateherkai/herk-edit-kit) are all Mac-first. Each has a blocker: tenfoldmarc has **no licence file**, video-use needs a paid **ElevenLabs** key for transcription by default, and herk is a 1,050-file kit that also defaults to ElevenLabs and Kie.ai ([GitHub API](https://api.github.com/repos/tenfoldmarc/video-edit-skill), [video-use README](https://github.com/browser-use/video-use/blob/main/README.md), [herk tree](https://api.github.com/repos/nateherkai/herk-edit-kit/git/trees/main?recursive=1)). So you study tenfoldmarc for workflow, reuse video-use's rules and herk's validators (both MIT), and build the engine yourself on Apache, MIT and BSD parts. On the RTX 3050 the plan is realistic for 15-60 s talking heads if GPU steps run one at a time, because 6 GB cannot hold Whisper and a matting model together. Background cutout is feasible only on short 2-6 s windows, and it belongs in Phase 7 (Revision 1 numbering), not V1. Two facts reshape the earlier files: claude-video-effects switched to a **PolyForm Shield no-compete licence on 2026-11-28**, so it drops out as a template, and stock Whisper is unusable for Telugu speech (about **82.65 CER** on FLEURS Telugu), so the language you speak on camera decides the transcription stack ([LICENSE](https://github.com/Vibha-Ramprakash/claude-video-effects/blob/main/LICENSE), [BuzzASR](https://huggingface.co/BuzzASR/telugu)). The evidence also has a hard limit. **No tool in this plan has been run on your laptop, and every RTX 3050 speed below is an estimate scaled from other GPUs**, so Phase 0's first job is to measure them.

How to read numbers in this report: **(measured)** means a published benchmark, on the hardware named. **(est.)** means scaled or inferred, not measured on your machine. Star counts are live GitHub API values from 2026-11-29.

## Three pipelines exist, and none can be cloned and trusted on Windows

The new repo survey replaces the earlier snapshot figures, which conflicted by 5-80x. Where the earlier toolchain file and the new notes disagree, the new API values win: rea-video has **14,450 stars** (not 161), claude-video-effects **1,262** (not 174 or 925), claude-shorts **604** (not 324), PySceneDetect is at **0.7.3** (not 0.7.2) and Kinocut at **2.2.0** (not 1.16.5/2.0.1) ([rea-video API](https://api.github.com/repos/JuneYaooo/rea-video), [claude-video-effects API](https://api.github.com/repos/Vibha-Ramprakash/claude-video-effects), [claude-shorts API](https://api.github.com/repos/AgriciDaniel/claude-shorts), [Kinocut](https://github.com/KyaniteLabs/kinocut)). The earlier file called claude-video-effects "MIT code". That is now wrong. It also described tenfoldmarc's repo only second-hand. It has now been read directly: it ships **three** looks (Bold, Cool girl, Cool dude), not two, and its licence request (issue #2) is still open ([README](https://github.com/tenfoldmarc/video-edit-skill/blob/main/README.md), [issue #2](https://github.com/tenfoldmarc/video-edit-skill/issues/2)).

The **tenfoldmarc/video-edit-skill** workflow is closest to your goal. It builds contact sheets and word-level transcripts of every take, keeps "the LAST complete clean take", starts each cut 0.05-0.07 s before the first word, adds 1.3-1.9x punch-ins from 4K when two segments share an angle, and makes a HyperFrames background cutout so text sits behind the head. It also runs safe-zone checks and a frame-by-frame cut check ([SKILL.md](https://github.com/tenfoldmarc/video-edit-skill/blob/main/SKILL.md)). Its Windows notes describe exactly your machine. Its closed PR #1 fixes a **cublas64_12.dll crash on NVIDIA Windows PCs** by forcing CPU transcription. Windows 11 Smart App Control can block the unsigned `sharp` library HyperFrames uses. The cutout runs on CPU on Windows, and "nothing has been measured on a Windows PC yet" ([gotchas.md](https://github.com/tenfoldmarc/video-edit-skill/blob/main/references/gotchas.md), [issues](https://github.com/tenfoldmarc/video-edit-skill/issues?q=is%3Aissue), [cutout.py](https://github.com/tenfoldmarc/video-edit-skill/blob/main/scripts/cutout.py)). With no licence it is all rights reserved: read it, re-implement its ideas, copy nothing.

**browser-use/video-use** (31,733 stars, MIT) has the best architecture to borrow. Claude reads a ~12 KB packed transcript instead of frames and pulls a filmstrip PNG only at decision points. It follows hard ffmpeg rules: subtitles last, per-segment extract then `-c copy` concat, a 30 ms fade at every cut, never cut inside a word, pad cuts 30-200 ms. After rendering it reviews ±1.5 s around every cut, with at most three fix loops ([README](https://github.com/browser-use/video-use/blob/main/README.md), [SKILL.md](https://github.com/browser-use/video-use/blob/main/SKILL.md)). **nateherkai/herk-edit-kit** (3,254 stars, MIT, brand assets excluded) has the strongest public quality evidence. Its README embeds a 51-second reel the agent edited from one raw take. It is PowerShell-aware ("No Windows symlink privileges are needed"), and it ships validators for caption timing, source mapping and scene coverage worth porting ([README](https://github.com/nateherkai/herk-edit-kit/blob/main/README.md), [SETUP.md](https://github.com/nateherkai/herk-edit-kit/blob/main/docs/SETUP.md)). Even herk warns: "review the actual motion and audio before publishing". No independent Windows success report exists for any of the three.

### What to adopt and what to reject

| Candidate | Verdict | Reason |
|---|---|---|
| tenfoldmarc/video-edit-skill | **Study first, copy nothing** | Closest workflow (take selection, punch-ins, behind-head text, safe zones, `.platform.json` Windows record). No LICENSE file |
| browser-use/video-use | **Reuse rules and patterns** (MIT) | Packed transcript, hard ffmpeg rules, self-eval loop. Swap ElevenLabs Scribe for local faster-whisper. Unix-only install |
| nateherkai/herk-edit-kit | **Cherry-pick** `short-form-edit` validators, cut-silences, cut-mistakes (MIT) | Best demos, Windows-aware. Too big to adopt. Default ElevenLabs/Kie.ai keys. AIS brand assets not licensed |
| heygen-com/hyperframes | **Adopt for overlays only** (Apache-2.0) | No per-render fees. HTML/GSAP is easy for Claude. Overlays only, never the main 4K cut ([README](https://github.com/heygen-com/hyperframes/blob/main/README.md)) |
| Earshot | **Adopt, offline** (MIT, outputs free for any use) | Render a SFX kit once. Each CLI call reloads models (20-40 s), so it is never called during an edit ([README](https://raw.githubusercontent.com/Leonxlnx/earshot/main/README.md)) |
| skill-creator plugin | **Adopt** | Measures trigger hit rate and tunes descriptions ([Skills docs](https://code.claude.com/docs/en/skills)) |
| Remotion + its skills | Reject as default | Free for solo use, but a company licence ($25/seat/month) applies above 3 people, and ~950 MB node_modules in the vendor test. One renderer is enough ([licence FAQ](https://www.remotion.dev/docs/license/faq.md), [vendor comparison](https://hyperframes.heygen.com/guides/hyperframes-vs-remotion)) |
| claude-video-effects | Reject as template; personal use only | PolyForm Shield 1.0.0 since 2026-11-28 bans building it into a competing plugin or app. Effects layer only, no cutting |
| claude-shorts | Ideas only (boundary snapping, scoring table) | Long-to-short clipper. WSL-only on Windows. Breakage issue #12. Under-maintained |
| openshorts | Concept only (per-scene reframe modes) | Docker, Gemini key, YOLO. `cloud/` under a commercial licence. Render crash issues #199/#203 |
| rea-video | Optional later, for analysing reference reels | Analysis only, never edits. BandIt weights CC BY-SA |
| ClipsAI | Reject | Last push 2024-01-17 |
| Kinocut MCP | Reject for core; optional utilities | Centre-crop reframe, no NVENC mention. 208 tools you would mostly not use |
| video-use's ElevenLabs Scribe, WhisperX | Reject for V1 | Paid cloud. WhisperX wants CUDA 12.8, can swap your CUDA torch for CPU torch, and needs a HF token for diarization you don't need (single speaker) |
| MoviePy | Reject | Its own PyPI page says it is slower than FFmpeg used directly ([PyPI](https://pypi.python.org/pypi/moviepy)) |
| Motionmaxxing, "3DViz", "ShortCraft" | Reject | Brand-film tool in early release. Uncertain identity. "ShortCraft" does not exist |
| Gemini semantic scan, yt-dlp trend scraping | Defer | Not needed for 15-60 s self-shot clips. ToS and quota risk |
| andrebrito16/skill-reels-editor, FableCut, aigent-talking-head, heditor, mrpaidsocial | Not used | Unverified, tiny, or unlicensed ([GitHub search](https://api.github.com/search/repositories?q=reels+editor+agent+ffmpeg)) |

## Three coarse skills plus a CLI is the right shape, with sharper boundaries

Your 1-CLI-plus-3-skills direction matches Anthropic's own guidance. Only each skill's name and description sit in context every turn. A SKILL.md body loads once when invoked and stays in the conversation. Scripts cost only their output ([Claude Code skills](https://code.claude.com/docs/en/skills), [Anthropic engineering](https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills)). The guidance is to split skills only along **mutually exclusive contexts**, keep SKILL.md under **500 lines** with references one level deep, and put deterministic work in scripts ([best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)). The earlier ten numbered skills (00-brief to 09-learn) are one workflow that shares state, and nobody types "03-patterns", so the reasons to collapse them hold. Two refinements follow from the docs. First, after compaction Claude Code re-attaches only the **first 5,000 tokens** of each invoked skill, so hard rules go at the top of each SKILL.md. Anything that must hold every time goes in the CLI or a hook, not prose. Second, `disable-model-invocation: true` removes a skill's description from context entirely, so the learning skill costs nothing until you type `/reels-learn` ([Skills docs](https://code.claude.com/docs/en/skills)). A router skill is not needed. The skill listing already routes, and a CLAUDE.md under ~100 lines can map intents to commands more cheaply ([Memory docs](https://code.claude.com/docs/en/memory)).

Your skill split needs one correction. My_suggestions has `reels-edit` only "apply natural-language tweaks" and leaves rendering and QA to the CLI. That is right for execution, but Claude still needs one place that tells it how to run render, read QA and revise. So `reels-edit` owns everything after approval: render, QA, notes, plan diffs, re-render. `reels-plan` owns everything before approval. `reels-style` owns looks and inserts.

### Skills, subagents and hooks

| Item | Type | Example description (third person, keywords first, disjoint) |
|---|---|---|
| `reels-plan` | Skill (model-invoked) | "Plans a 9:16 talking-head reel (Instagram Reels, YouTube Shorts) from raw takes: runs `reels ingest`, reads the packed transcript, picks the best take of each line, writes the hook and beat list, and produces an edit_plan.json anchored to word IDs, validated by `reels plan validate`. Use when the user drops new footage, a script or a brief, or asks for a hook, structure or take selection. Stops for approval. Not for rendering or styling." |
| `reels-edit` | Skill (model-invoked) | "Renders and revises an approved 9:16 reel with the `reels` CLI: render, deterministic QA, contact-sheet review, and turning user notes ('tighten the hook', 'caption says cloud, should be Claude') into edit_plan diffs and re-renders. Use when the user asks to render, export, fix, trim, recaption or review a draft. Requires approved.json." |
| `reels-style` | Skill (model-invoked) | "Defines and applies a reel's look: presets (Clean Punch, High-Energy, Calm Story), caption fonts and colours, Telugu or English caption mode, SFX rules, and animated HyperFrames inserts. Use when the user asks for a style, preset, font, motion graphic, title card, insert, or to match a reference reel's look. Not for cuts or take selection." |
| `reels-learn` | Skill, `disable-model-invocation: true` | "Records what the user corrected on the last approved reel as short rules in learnings/LESSONS.md. Run manually with /reels-learn." |
| `insert-builder` | Subagent, `model: sonnet`, `skills: [reels-style, hyperframes]`, tools limited to Read/Write/Bash(`reels insert*`) | One animated insert per spawn (fixed size, duration, word-ID beats). Returns only the output path and a one-line QA result. 2-4 in parallel at most |
| `frame-qa` | Subagent, `model: haiku` (sonnet if misses) | Reads the one contact sheet plus `qa_report.json` and returns at most 10 lines of verdict, so images never enter the main context |
| `ref-analyst` | Subagent, `model: sonnet`, `skills: [reels-style]`, tools limited to Read/Write/Bash(`reels refs*`) | *(Added in Revision 1.)* Analyses one reference reel per spawn: reads `reels refs analyze` measurements plus one cut-triplet sheet, then writes a technique card. Returns only the card path and a 3-line summary, so reference frames never enter the main context |
| `require_approval.py` | PreToolUse hook on Bash | Denies `reels render --final` (and raw final ffmpeg) unless `approved.json` matches the current plan's SHA-256. `reels render --draft` is always allowed. QA fixes go in `qa_patch.json` and never change the approved hash (Revision 1, edge case 1). Returns `permissionDecision: "deny"` with `continueOnBlock: true` so Claude asks you instead of stopping. Deny holds even in bypass mode ([Hooks guide](https://code.claude.com/docs/en/hooks-guide)) |
| `reinject_state.py` | SessionStart hook, `compact` matcher | Prints the current project slug, stage and last QA status so state survives compaction |
| `permissions.deny` | Settings | `Edit(**/approved.json)` and `Write(**/approved.json)` so Claude cannot approve itself. Only `reels approve` (which you run) writes it |

Subagents start with a fresh context and bill against the same usage limits, so they are worth it only for self-contained, verbose work such as inserts and image-heavy QA ([Subagents docs](https://code.claude.com/docs/en/sub-agents)). Images are the biggest usage risk. A full 1080x1920 frame costs about **2,691 visual tokens**, and an image is capped at **4,784 tokens** however large it is ([Vision docs](https://platform.claude.com/docs/en/build-with-claude/vision)). So one 3x4 contact sheet costs at most ~4.8k tokens (est.), while 20 full frames cost ~54k (est.), and those tokens are re-sent on every later turn. For HyperFrames, install only its core skill at project scope and set the other pack skills to `name-only` or `off` with `skillOverrides`. Every enabled plugin's descriptions are in context on every turn ([Plugins docs](https://code.claude.com/docs/en/plugins)). Use `/clear` between reels and keep all state in files, so a fresh session resumes from disk ([Manage costs](https://code.claude.com/docs/en/costs)).

## Your engine design holds, with five corrections from the new evidence

The **word-ID timeline** and **CFR-at-ingest** ideas are confirmed. tenfoldmarc assembles at 30 fps CFR with a `segments.json` of exact frames. It also has to hand-maintain a `SHIFT`/`S(t)` helper to re-time hard-coded word times after a trim, which is the exact bug word IDs remove ([SKILL.md](https://github.com/tenfoldmarc/video-edit-skill/blob/main/SKILL.md), [gotchas.md](https://github.com/tenfoldmarc/video-edit-skill/blob/main/references/gotchas.md)). **Deterministic-first QA, then one contact sheet** is confirmed by the image-cost maths above and by video-use's "12 KB text + a handful of PNGs" pattern.

The corrections:

1. **Cache the expensive work, not every scene encode.** video-use applies subtitles last over the whole timeline, so the final 15-60 s 1080x1920 pass is one composite encode anyway. NVENC should finish that in seconds to tens of seconds (est.; no RTX 3050 benchmark exists). The slow, cacheable work is transcription, face tracking, cutout mattes and HyperFrames overlays. Key each of those by content hash. *(Revised, see Revision 1, edge case 2.)* The main cut is **one FFmpeg filtergraph from the 4K source straight into one NVENC pass**, not per-segment `-c copy` concat. `-c copy` cannot apply the punch-in crop or the 30 ms fades.
2. **Skip WhisperX in V1.** It wants CUDA 12.8, can replace CUDA torch with CPU torch, and its diarization needs a Hugging Face token. A single speaker needs none of that. faster-whisper's own word timestamps plus a silencedetect cross-check are enough.
3. **Use CUDA, not DirectML, on this NVIDIA laptop.** The MediaPipe Windows wheel appears to be CPU-only (issue #5385, unconfirmed). Run GPU models through `onnxruntime-gpu` with CUDA. Keep `onnxruntime-directml` only as a fallback, and never install it next to `onnxruntime`.
4. **Pick the cutout model by licence and VRAM, not just by name.** The options are compared in the next section.
5. **Plan for Telugu.** Your suggestions assumed Whisper handles your speech. If you speak Telugu or code-mixed Telugu-English on camera, it does not (next section).

### Tool per stage

| Stage | Default tool | Licence | Speed on this laptop | Fallback |
|---|---|---|---|---|
| Probe, CFR proxy, cut, crop, encode | FFmpeg gyan.dev full build, `h264_nvenc -preset p5 -tune hq -rc vbr -cq 19-21` | GPL build (fine locally; matters only if you redistribute the binary) | Encode faster than real time (est.) | libx264 on CPU |
| English / Hinglish transcription | faster-whisper `large-v3-turbo` (or `large-v3`), `int8_float16`, `word_timestamps=True`, `vad_filter=True` | MIT | 60 s clip: GPU ~8-20 s, CPU ~1-2 min (est.); 13 min on RTX 3070 Ti large-v2 int8: 59 s, 2,926 MB (measured) ([README](https://raw.githubusercontent.com/SYSTRAN/faster-whisper/master/README.md)) | CPU `small`/`medium` int8 |
| Telugu transcription | IndicWhisper (Vistaar), Telugu WER 25 Kathbath / 25.4 FLEURS | MIT ([vistaar](https://github.com/AI4Bharat/vistaar)) | Unmeasured | Sarvam `saaras:v4` API for code-mixed (API-only, price not found) ([Sarvam docs](https://docs.sarvam.ai/api/getting-started/models/saaras.md)) |
| Take / retake selection | *(Revised.)* **Phase 1: Claude picks takes from `takes_packed.md`** (≤ ~12 KB) and states a reason for each. Add deterministic rapidfuzz pre-clustering (`token_set_ratio > 80` or shared first 3+ words) only if Claude misses retakes on the golden clip. Never depend on `avg_logprob`, because other ASR engines may not emit it | MIT (rapidfuzz, if added) | Seconds plus one LLM call (est.) | rapidfuzz pre-clustering |
| Silence / dead air | Word gaps + `silencedetect=noise=-35dB:d=0.35` | — | Seconds | auto-editor (Unlicense) `--edit audio:-30dB --margin 0.15s,0.25s` |
| Angle change between takes | PySceneDetect 0.7.3 AdaptiveDetector on the proxy (0.7 renamed APIs) | BSD-3 | Seconds (est.) | — |
| Face box for crop and caption collision | MediaPipe Tasks FaceDetector on CPU every 2-3 frames, smoothed | Apache-2.0 | Analysis total ~1-3 min per 60 s clip (est.) | OpenCV YuNet (MIT). Avoid Ultralytics YOLO (AGPL-3.0, from memory, unverified) |
| Captions | Own `words.json → .ass` generator, `\kf` + `\t` pop, burned with the `ass` filter (`shaping=complex`) in the same pass | — | Part of the encode | pycaps (MIT, Playwright) later ([pycaps](https://github.com/francozanardi/pycaps)) |
| Motion inserts, titles | HyperFrames, pinned exact version, rendered as overlay and composited in FFmpeg | Apache-2.0 | 1 to several minutes per insert set (est.). Windows uses the less deterministic screenshot capture ([HeyGen research](https://www.heygen.com/research/html-to-video)) | Skip inserts |
| SFX | Earshot kit rendered once (`earshot kit init --preset crisp`) + hand-picked Freesound CC0 / Pixabay with `LICENSES.csv` | MIT; CC0; Pixabay licence | Offline | — |
| Background cutout (Phase 7) | RVM MobileNetV3 FP16 via ONNX Runtime CUDA, on marked 2-6 s windows of the 1080p 9:16 crop | **GPL-3.0** | 1080p: 172 fps RTX 3090, 134 fps RTX 2060 Super (measured); ~15-35 fps end-to-end, <2 GB VRAM on the 3050 (est.) ([RVM](https://github.com/PeterL1n/RobustVideoMatting)) | MediaPipe Selfie Segmenter (Apache-2.0, coarser edges) |
| Fonts | Montserrat/Anton (Latin), Noto Sans Telugu + Ramabhadra (Telugu) | SIL OFL 1.1 ([Noto Sans Telugu](https://fontsource.org/fonts/noto-sans-telugu/about), [Ramabhadra](https://fonts.google.com/specimen/Ramabhadra/about)) | — | — |

## Cutout works on this laptop only as a short, windowed GPU job

Background cutout is feasible, but not the way tenfoldmarc does it. His `cutout.py` runs HyperFrames `remove-background --quality best` over the whole a-roll. That takes **~7 s per second of footage on Apple Silicon** (measured by the author), downloads a ~170 MB model, and runs on CPU on Windows. HyperFrames lists a `--device cuda` flag, but tenfoldmarc says it needs a CUDA onnxruntime build, and HyperFrames' docs **do not name the model or its licence** ([cutout.py](https://github.com/tenfoldmarc/video-edit-skill/blob/main/scripts/cutout.py), [remove-background guide](https://hyperframes.heygen.com/guides/remove-background)). Over a full 40 s reel on an i5 CPU that is many minutes (est.), so it breaks the ~2-minute revision loop. Over a 4 s window it is tolerable, but you would be shipping a model whose licence you cannot check.

The decision is to process **only the windows the edit plan marks for text-behind-head**, with ~1 s of pre-roll so RVM's temporal memory settles. Unload Whisper first. Output a matte and composite in FFmpeg. Assert, as tenfoldmarc does, that the matte's frame count equals the a-roll's. At an estimated 15-35 fps end to end, a 4 s window plus pre-roll is about 150 frames, or **roughly 5-10 s of GPU time (est.)**.

RVM has the temporal stability and the speed, but it is GPL-3.0. Using it on your own laptop to make your own videos is fine. GPL governs distributing the code, not the videos you render (this is a general reading, not legal advice). The trap appears if your GitHub repo vendors RVM code or weights: then the repo must be GPL. So `reels setup --cutout` downloads RVM into a gitignored `models/` folder, and the repo itself stays MIT. If you ever sell the tool, switch the default to MediaPipe Selfie Segmenter (Apache-2.0, coarser edges). The higher-quality options fail on licence or VRAM. **MatAnyone** is NTU S-Lab non-commercial, a **BiRefNet** checkpoint is non-commercial and per-frame only, and **SAM 2.1** is too heavy for 6 GB in V1.

tenfoldmarc's rule that behind-head words show at least ~70% of each letter also lowers the edge-quality bar. Hair edges matter less when the text is mostly visible ([SKILL.md](https://github.com/tenfoldmarc/video-edit-skill/blob/main/SKILL.md)). Run HyperFrames remove-background on the same window once, as a quality comparison only.

## The open decisions, answered

| Decision | Default | Realistic alternative | Basis |
|---|---|---|---|
| Default style | **"Clean Punch"**: dead air cut at ~250-400 ms pauses, first word by 0.3 s with face from frame 1, punch-in alternating 100% / 110-120% on idea changes (visual change every ~2.5-4 s, allow ~8 s when a shot develops), 1-3-word animated captions in white with dark stroke and one accent colour on 1-2 keywords, no music, a subtle whoosh only on punch-ins, loop ending | Secondary presets: **High-Energy** (cuts every 1.5-2.5 s, caps emphasis, more SFX) and **Calm Story** (4-8 s shots, 4-6-word captions, slow push-in, low music bed) | Captions on 80.2% of 13.5M clips, 78.6% animated, B-roll 6%, music <2% (vendor data) ([Opus Clip](https://www.opus.pro/blog/video-editing-tips)). Face in the first 3 s lifted 10 s retention ~10.1% ([Emplifi](https://emplifi.io/resources/facebook-reels-data/)). Cut on content change, not a timer ([Async](https://async.com/blog/how-to-edit-instagram-reels/)). The preset numbers are synthesis, so make them tunable parameters |
| Content-type focus | **Single-speaker talking head, 15-60 s, multiple takes, still camera, 4K 9:16 phone** | Two-speaker podcast clips and B-roll-heavy faceless reels in V2 | Fully transcript-drivable, and what all three reference pipelines target |
| Speech language and captions | **Assumed Telugu/Tenglish (Revision 1); confirm.** Phase 0 bake-off picks the engine: faster-whisper for English/Hinglish, or IndicWhisper (local) or Sarvam saaras:v4 (code-mixed, API) | Caption mode per project: Telugu script, English, or Romanised Tenglish | Whisper large-v3 ~82.65 CER on Telugu ([BuzzASR](https://huggingface.co/BuzzASR/telugu)). IndicWhisper ~25 WER ([vistaar](https://github.com/AI4Bharat/vistaar)). Sarvam claims Telugu-English code-switching ([Sarvam](https://www.sarvam.ai/apis/speech-to-text/telugu)). No benchmark compares them on code-mixed speech |
| Music source | **Export voice-only; add music in-app** (Instagram in-app audio, or YouTube Audio Library "attribution not required" for Shorts). Baked-in tracks come only from a local `music/` folder with a licence sidecar; QA blocks any track without one | Paid: Epidemic Sound Personal/Creator ~$9.99/mo for own channels. Client work needs Epidemic Commercial ~$16.99/mo, Artlist Pro or Uppbeat Business ([Epidemic plans](https://epidemicsound.com/our-plans), [Uppbeat blog](https://uppbeat.io/blog/royalty-free-and-copyright-free-music/commercial-music-licensing-for-client-videos-what-freelancers-need-to-check)) | No API permits automated production fetching. Epidemic's free developer licence is evaluation-only ([Epidemic docs](https://developers.epidemicsound.com/docs/overview)) and Freesound's API is non-commercial ([terms](https://freesound.org/docs/api/terms_of_use.html)). INR prices not found |
| Build order | **Option A first**: setup, ingest, plan, approval gate, FFmpeg-only render with ASS captions and punch-ins, then QA, on one real clip of yours. Add polish only after that reel is one you would post | — | Matches your own "ship Option A on one real clip" and the PRD's V1 |
| Background cutout | **Not V1.** Phase 7, windowed 2-6 s, RVM ONNX CUDA (personal use, fetched at setup, not vendored) | MediaPipe Selfie Segmenter (licence-safe) | See the cutout section above |
| Reference repo to study first | **tenfoldmarc/video-edit-skill** (SKILL.md, gotchas.md, cutout.py, transcribe_cut.py), read-only | Then video-use's SKILL.md (copyable, MIT), then herk's `short-form-edit` validators | claude-video-effects, the other earlier candidate, is now a PolyForm Shield effects layer |
| Renderer for motion | **HyperFrames**, overlays only | Remotion (free while you are solo) | Licence and footprint (above) |
| Trend scraping, automated learning | **Defer scraping.** References come from a `refs/` folder you fill yourself. *(Revision 1.)* The **Reference Intelligence System** turns those files into technique cards and a pattern library, and you choose what becomes a preset. `/reels-learn` writes to LESSONS.md | rea-video as an optional analyser | Your suggestion; API quota and ToS limits in the earlier research |

QA must enforce these platform rules. Output is exactly 1080x1920, CFR at least 30 fps, H.264 High yuv420p with AAC 48 kHz, and 8-16 Mbps (the bitrate is a judgement, not a platform figure). Loudness is -14 LUFS ±1 with true peak ≤ -1 dBTP (secondary-source target; no platform publishes one). Captions and the face stay inside the **x 65-940, y 270-1250** rectangle, the intersection of Meta's ad zone percentages and the Shorts right column ([Socialync](https://www.socialync.io/tools/safe-zones/instagram-reels), [PostEverywhere](https://posteverywhere.ai/blog/youtube-shorts-aspect-ratio)). QA also warns hard on any third-party music in a Short over 60 s, because YouTube blocks such a Short globally on any copyright claim ([YouTube Help](https://support.google.com/youtube/answer/15424877?hl=en)). Keep the safe-zone values in a per-platform config file, because the sources disagree.

### Licence traps to keep out of the default path

| Trap | What it means for you |
|---|---|
| tenfoldmarc/video-edit-skill has no LICENSE | All rights reserved. Study only and re-implement. Watch issue #2 |
| claude-video-effects moved to PolyForm Shield 1.0.0 (2026-11-28, retroactive) | Fine in your own videos. Never fold its code into your repo or a plugin. Get the selfie segmenter from Google's source, not from this repo |
| RVM GPL-3.0 | Download at setup, never commit. Switch to MediaPipe if the tool becomes a product |
| MatAnyone (NTU S-Lab 1.0), a BiRefNet checkpoint | Non-commercial. Do not use |
| Remotion | Company licence above 3 people ($25/seat/month). Not installed |
| openshorts `cloud/` | No SaaS, resale or white-labelling ([cloud/LICENSE](https://github.com/mutonby/openshorts/blob/main/cloud/LICENSE)) |
| video-use and herk default to ElevenLabs (herk also Kie.ai) | Paid keys, and ElevenLabs free-plan output has no commercial licence ([ElevenLabs](https://elevenlabs.io/docs/help-center/legal/can-i-publish-the-content-i-generate-on-the-platform)) |
| herk AIS brand assets | Not licensed for reuse, even though the code is MIT |
| HyperFrames remove-background model | Model and licence unnamed. Comparison only |
| Ultralytics YOLO (AGPL-3.0, unverified), tscaps (AGPL-3.0) | Avoid. pycaps itself is MIT |
| Freesound CC BY-NC, Mixkit per-clip labels, Instagram general music library, Suno free tier | Not for monetised or client posts. Log every asset in `LICENSES.csv` |
| FFmpeg full build (GPL) | Irrelevant to your videos. Matters only if you ship the binary |

## Ship a plain FFmpeg reel in two weeks, then earn each upgrade

```
reels/                              # MIT. Raw footage, renders and models gitignored
├─ CLAUDE.md                        # <100 lines: CLI cheat sheet, state files, "never render without approval", skill map
├─ pyproject.toml                   # Typer + Pydantic; installs the `reels` command
├─ tools.lock.yaml                  # exact versions / commit SHAs: ffmpeg, faster-whisper, ctranslate2, hyperframes, earshot, models
├─ .platform.json                   # written by `reels doctor`: python path, DLL dirs, GPU, NVENC/libass checks (tenfoldmarc idea)
├─ src/reels/
│  ├─ cli.py                        # doctor | ingest | plan validate | approve | render | qa | sheet | insert | cutout
│  ├─ state.py  cache.py            # project.json state machine; content-hash cache in .cache/
│  ├─ ingest/  {probe, proxy_cfr, transcribe, takes, silence, scenes, faces, pack}.py
│  ├─ asr/     {base.py, faster_whisper.py, indicwhisper.py, sarvam.py, align.py}   # one engine-neutral words.json
│  ├─ plan/    {schema.py, resolve_words.py, qa_patch.py}   # edit_plan.json (word IDs + word_overrides) → frame-exact segments
│  ├─ refs/    {measure.py, cut_sheet.py, card_schema.py, aggregate.py}   # Reference Intelligence
│  ├─ render/  {crop_reframe, captions_ass, overlay, audio_mix, encode_nvenc}.py   # argv lists, no shell strings
│  ├─ qa/      {spec, loudness, safezone, face_caption_iou, drift_retranscribe, contact_sheet}.py
│  └─ cutout/  {rvm_onnx.py, mediapipe_seg.py}   # Phase 7, optional extra
├─ presets/   clean-punch.yaml  high-energy.yaml  calm-story.yaml
├─ platforms/ reels.yaml  shorts.yaml            # safe zones, specs, music rules
├─ fonts/     *.ttf + OFL.txt                    # Montserrat, Anton, Noto Sans Telugu, Ramabhadra
├─ sfx/       *.wav + LICENSES.csv               # Earshot kit + CC0 picks
├─ music/     (gitignored) + LICENSES.csv
├─ hyperframes/ templates/                       # insert templates
├─ .claude/
│  ├─ settings.json                 # hooks, permissions.deny on approved.json, skillOverrides, enabledPlugins
│  ├─ hooks/ require_approval.py  reinject_state.py
│  ├─ agents/ insert-builder.md  frame-qa.md  ref-analyst.md
│  └─ skills/
│     ├─ reels-plan/  SKILL.md + references/{take-selection.md, hooks-pacing.md, edit-plan-schema.md}
│     ├─ reels-edit/  SKILL.md + references/{ffmpeg-rules.md, qa-checklist.md, revision-notes.md}
│     ├─ reels-style/ SKILL.md + references/{presets.md, captions.md, telugu-captions.md, inserts.md, sfx-rules.md, reference-analysis.md}
│     └─ reels-learn/ SKILL.md
├─ learnings/LESSONS.md
├─ refs/                            # your hand-picked reference reels (media gitignored)
├─ library/   refs/<ref-id>.md  patterns.md      # technique cards + aggregated patterns (committed)
├─ tests/golden/                    # 3 golden clips: clean talking head, retake-heavy, noisy room; Telugu shaping card
└─ projects/<slug>/                 # brief.yaml, raw/ (gitignored), analysis/{words.json, takes_packed.md, faces.json},
                                    # plan.md, edit_plan.json, approved.json, qa_patch.json, renders/{draft,final}/, qa/{qa_report.json, sheet.jpg}
```

The Windows setup is a Phase 0 work item. Nothing is installed now.

| # | Setup step (Phase 0) | Check |
|---|---|---|
| 1 | `winget install --id Gyan.FFmpeg -e` (full build, includes libass) ([wingetgui](https://wingetgui.com/apps/Gyan-FFmpeg)) | `ffmpeg -encoders \| findstr nvenc` and `ffmpeg -filters \| findstr ass` |
| 2 | Python 3.11 venv; `pip install faster-whisper nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*"`; `reels` adds their `bin` folders with `os.add_dll_directory`. Pin CTranslate2 (current needs CUDA 12 + cuDNN 9; 4.4.0 for cuDNN 8) | Transcribe a 60 s clip on CUDA with no `cublas64_12.dll` error ([CTranslate2 #1630](https://github.com/OpenNMT/CTranslate2/issues/1630)); automatic CPU int8 fallback |
| 3 | Node 22+ for HyperFrames; pin the version in tools.lock.yaml | If Smart App Control blocks `sharp`, record it in `.platform.json` and fall back to no inserts |
| 4 | `onnxruntime-gpu` only (Phase 7) | Never alongside `onnxruntime` or `onnxruntime-directml` |
| 5 | Use PowerShell, not Git Bash (it rewrites `/` arguments). Open every file with `encoding="utf-8"` (the Windows default is cp1252) | Unit test with a path containing a space, such as `E:/Editing/...` |
| 6 | Run ffmpeg with `cwd` set to the caption folder and pass a relative `.ass` name (avoids drive-colon escaping) | Telugu test card logs `Shaper: ... HarfBuzz-ng ... (COMPLEX)` ([FFmpeg-trac #8738](https://ffmpeg.org/pipermail/ffmpeg-trac/2020-June/054649.html)) |
| 7 | ~10 GB free disk (tenfoldmarc's Windows estimate) ([WINDOWS_TEST.md](https://github.com/tenfoldmarc/video-edit-skill/blob/main/WINDOWS_TEST.md)) | `reels doctor` prints green |

### Phased build plan (Revision 1: your order, with the conflicts resolved)

Durations are estimates for a solo builder working part-time with Claude Code. This table replaces the original 0-7 plan. It follows your 8-phase order. Phase 0 runs before it, and two pieces move earlier than your table had them, for the reasons in Revision 1 below.

| Phase | Scope | Exit test | Duration (est.) |
|---|---|---|---|
| 0 Setup, measure, Telugu bake-off | Repo skeleton, `reels doctor`, `.platform.json`, tools.lock.yaml, 3 golden clips recorded (at least one in Telugu/Tenglish). **ASR bake-off on 2 min of your own speech:** faster-whisper vs IndicWhisper vs Sarvam `saaras:v4`. Score accuracy, and **check whether each engine gives word-level timestamps** | Doctor green. NVENC and libass present. faster-whisper GPU/CPU time and VRAM **measured**. One ASR engine chosen in writing, with its word-timestamp source (native or forced alignment) | 2-3 days |
| 1 One working reel | CFR proxy, engine-neutral `words.json`, silence map, face boxes, `takes_packed.md`. **Minimal `reels-plan` skill** (Claude picks takes). `reels approve` plus the CLI refusing `render --final` without a matching hash. One FFmpeg filtergraph → NVENC, plain ASS captions, -14 LUFS | One of your real clips becomes a 1080x1920 reel you would post. `render --final` refuses without approval. Re-ingest is a cache hit | 6-8 days |
| 2 Telugu transcription + synced captions | Chosen ASR adapter, forced alignment if needed, Telugu-script / English / Tenglish caption modes, `word_overrides`, grapheme-safe word animation, re-transcribe drift check | Golden image of క్ష, స్త్రీ, ర్థ renders correctly (`COMPLEX` shaper in the log). No caption is more than 100 ms off its word on the golden Telugu clip. A `word_overrides` fix survives re-ingest | 4-6 days |
| 3 Editing checks + approval hooks | Deterministic QA (spec, loudness, safe zone, face/caption overlap, drift), one contact sheet to `frame-qa`, at most 2 auto-fix loops. `qa_patch.json` with whitelisted fields, `--draft`/`--final`, PreToolUse hook, `permissions.deny` on approved.json | Seeded defects all caught: caption over the face, -20 LUFS audio, a 25 fps file, a caption 300 ms late. A QA fix does not invalidate approval. Claude cannot render final or write approved.json | 3-4 days |
| 4 Three core skills complete | `reels-plan` hardened, `reels-edit` (render, QA, natural-language revisions as plan diffs), `reels-style` (presets, captions, transitions, motion), plus skill-creator trigger evals | Each skill triggers correctly on at least 90% of 10 should/should-not prompts. A one-line note re-renders in **under 2 minutes** (measured) | 3-4 days |
| 5 Styles, motion graphics, Reference Intelligence v1 | 3 presets (Clean Punch, High-Energy, Calm Story), HyperFrames inserts via `insert-builder`, `reels refs analyze` + `ref-analyst` → technique cards → `library/patterns.md` → "promote to preset" | The same clip renders in all 3 presets. An insert renders as an alpha overlay on Windows. 3 reference reels give 3 technique cards. One pattern becomes a preset you approve | 6-8 days |
| 6 Sound effects + advanced effects | Earshot kit + CC0 library with LICENSES.csv, music licence gate, SFX cue sheet tied to word IDs, speed ramps and transitions defined in presets | A track with no licence record blocks export. Every SFX cue lands within 1 frame of its word or cut | 4-5 days |
| 7 Background removal (GPU matting) | RVM ONNX CUDA on marked 2-6 s windows, frame-count assertion, MediaPipe fallback, HyperFrames comparison | A 4 s window finishes in under 60 s with no OOM after Whisper is unloaded. Behind-head text keeps at least ~70% of each letter visible. You pick RVM or MediaPipe on side-by-side frames | 3-5 days |
| 8 `/reels-learn` + hardening | `/reels-learn` into LESSONS.md, pattern library feeding presets over time, `/skill-doctor`, SHA pins, security read of every third-party skill | Golden clips re-render identically after a prompt change. Lessons from 3 reels show up in the next plan | Ongoing |

"GPU processing" is not a Phase 7 item. Whisper on CUDA and NVENC encoding are in use from Phase 0. Phase 7 adds only the matting model.

## Revision 1: your review folded in (2026-11-29)

This section records your review and what was decided. Where it conflicts with an earlier section, this section wins. **Working assumption:** you speak Telugu or Telugu-English on camera, because your review puts Telugu first. The English path stays in the plan.

### Your five priorities

| # | Recommendation | Verdict | What changed |
|---|---|---|---|
| 1 | Telugu transcription early | **Adopted, moved even earlier** | The ASR bake-off is now in Phase 0, and `words.json` is engine-neutral from day one (edge case 4). Telugu captions are Phase 2 |
| 2 | Three core skills first | **Adopted, with one change** | Your table put skills at Phase 4, but Phase 1's reel needs something to plan it. So a minimal `reels-plan` ships in Phase 1, and Phase 4 completes and tests all three. Your `reels-style` definition (styles, transitions, motion) matches the existing description. `reels-edit` also owns render, QA and revisions after approval |
| 3 | Human approval mandatory | **Adopted from Phase 1** | Your table had approval hooks at Phase 3. A gate that arrives in Phase 3 means Phases 1-2 render without approval. So the **CLI itself refuses `render --final` from Phase 1**, and Phase 3 adds the Claude-proof layers (hook, `permissions.deny`) |
| 4 | Modular engine: FFmpeg renders, HyperFrames animates | **Already in the plan, kept** | HyperFrames renders only overlay layers. FFmpeg composites them in its single pass. The 4K footage never goes through Chrome |
| 5 | References as creative intelligence, not copies | **Adopted** as the Reference Intelligence System below | — |

### Your implementation order

Adopted as the new phased plan above, with three adjustments. A Phase 0 runs first for setup, measuring speeds and the Telugu bake-off. Minimal planning and the CLI approval gate move into Phase 1 for the reasons above. "GPU processing" is relabelled, because the GPU is used from Phase 0 and Phase 7 adds only matting.

### The five edge cases: all valid, all adopted

**1. Approval hash vs QA auto-fixes.** Use both of your suggestions together.
- `reels render --draft` is always allowed and writes to `renders/draft/`.
- `reels render --final` requires `sha256(edit_plan.json) == approved.json.plan_hash`.
- QA auto-fixes never touch `edit_plan.json`. They write `qa_patch.json`, which only accepts these mechanical fields:
  - caption position nudges up to 40 px
  - cut nudges up to 150 ms that never land inside a word
  - audio gain up to ±3 dB
  - caption line-break changes
- The final render is the approved plan plus the patch. The patch is listed in the QA report so you can see every change.
- Any change outside the whitelist goes back to Claude and needs re-approval.

**2. `-c copy` concat vs per-segment filters.** The main pass is **one filtergraph**:
- Inputs are seeked from the 4K CFR source.
- Each segment goes through `trim`/`atrim`, `crop` and `scale`. That is the punch-in.
- Each segment gets `afade` 30 ms at both edges.
- Segments are joined with the `concat` filter.
- HyperFrames and matte layers are added with `overlay`, then the `ass` captions are burned in last.
- Everything goes to one `h264_nvenc` encode.

A 15-60 s output is cheap to encode whole, so this costs little (est.), and the caching stays upstream. If a graph ever gets too heavy, the fallback is per-segment intermediates at near-lossless quality (`h264_nvenc -cq 14` or similar), then the composite. video-use's `-c copy` rule is dropped, because it applies only to straight cuts.

**3. `word_overrides`.** `analysis/words.json` is immutable ASR output. Caption fixes live in the plan:

```json
{ "word_overrides": { "w_042": "Claude", "w_107": "క్లాడ్" } }
```

Overrides change caption text only, never timing. Re-ingest and cache checks never touch them. `/reels-learn` can later promote repeated fixes (names, brand words) into an ASR prompt or a glossary.

**4. Telugu bake-off in Phase 0 and an engine-neutral transcript.**
- Every engine adapter emits the same schema:

```json
{ "id": "w_042", "text": "Claude", "start": 12.48, "end": 12.91,
  "conf": 0.87, "engine": "indicwhisper", "segment": "s_07" }
```

- `conf` is optional and may be `null`. Take selection never requires `avg_logprob` or any other engine-specific field.
- **New gap the bake-off must close:** the research found **no confirmation that IndicWhisper or Sarvam return word-level timestamps**. If the chosen engine doesn't, `asr/align.py` must add forced alignment.
- **Licence trap (from memory, unverified):** popular multilingual aligners are built on Meta's MMS models, whose weights are CC BY-NC. Check the licence of any aligner before adopting it.
- IndicConformer's CTC output may provide timings natively, which is another thing to test in the bake-off.

**5. Simple take selection first.** Adopted. Phase 1 ships `words.json` + silence gaps + `takes_packed.md`, and Claude picks takes with a stated reason for each. rapidfuzz pre-clustering is added only if Claude misses retakes on the retake-heavy golden clip. The old exit test ("9 of 10 lines match your manual pick") stays as the trigger for that decision.

### Reference Intelligence System (new)

**Purpose:** each reference reel you add becomes reusable creative knowledge, never footage reused in an output.

| Step | Who does it | Output |
|---|---|---|
| 1 Add | You drop a reel file into `refs/<ref-id>/` (a screen recording or your own saved copy) with a one-line note on why you like it | Media, gitignored |
| 2 Measure | `reels refs analyze`, no tokens used. Measures cut times and average shot length (PySceneDetect), cut density in the first 3 s, loudness, BPM and cuts-on-beat (librosa), a colour palette (k-means on sampled frames), and caption-region heatmaps from frame differences | `refs/<ref-id>/measured.json` |
| 3 See | `reels refs sheet`: one contact sheet of frame triplets (before / at / after) around the most important cuts, plus the hook frames at 0.25 s spacing in the first 3 s | One image, ≤ ~4.8k tokens (est.) |
| 4 Judge | `ref-analyst` subagent reads 2 and 3 and fills a technique card. The card covers hook, structure, pacing, transitions, typography (font class, weight, case, position, animation), colour grade, SFX/music use and replicability. Each judged field carries a confidence score and the frames it is based on | `library/refs/<ref-id>.md` |
| 5 Aggregate | `reels refs aggregate` + Claude: what 3 or more references share vs one-off trends | `library/patterns.md` |
| 6 Promote | You approve a pattern before it becomes `presets/*.yaml` or a HyperFrames insert template | New preset |

**Rules:**
- References stay local and are never rendered into an output.
- No automated downloading by default. yt-dlp stays opt-in, metadata only.
- Typography is described by class (for example "condensed bold sans, all caps"), then matched to an OFL font you own.
- **Uncertain judgements are marked, not guessed.** The research found no benchmark of vision-model accuracy on classifying transitions or colour grades. Claude also sees sampled frames, not motion, so motion techniques are inferred from frame triplets plus cut timing.

**Ownership:**
- It lives inside `reels-style`, through `references/reference-analysis.md`. Its description already covers "match a reference reel's look", so no fourth model-invoked skill (and no extra per-turn context) is needed.
- rea-video (Apache-2.0) can be tried as an optional deeper analyser in Phase 8. It downloads CC BY-SA BandIt weights, and its SKILL.md requires disclosing its sponsor.

**Phase:** v1 in Phase 5, because its output is presets. `/reels-learn` and the pattern library improve it over time in Phase 8.

## Revision 3: Phase 7 guardrails (2026-12-01)

Guardrails (set by the creator, 2026-12-01), enforced in code from the first commit:
1. **VRAM handoff**: unload Whisper / CTranslate2 (and free CUDA) before `onnxruntime-gpu` loads RVM; assert free VRAM before loading; never both at once on the 6 GB RTX 3050.
2. **GPL-3.0 isolation**: RVM weights only via `reels setup --cutout` into gitignored `models/`; never committed; the repo stays MIT. MediaPipe Selfie Segmenter (Apache-2.0) is the fallback.
3. **Pre-roll + frame parity**: feed ~1 s of pre-roll into RVM for each 2-6 s window so its temporal state settles, trim it off, and assert the matte's frame count equals the a-roll window's exactly before compositing behind-head text.

## Revision 2: creative direction (2026-11-30)

The creator set https://santoshclaudeskill.pages.dev/ as the primary creative reference for every final export. Where it conflicts with the "Clean Punch" defaults above, `docs/creative-direction.md` wins on look (captions, colour, type, cards); the hard rules (approval, safe zone, nothing on the face, licences) are unchanged.

## Revision 4: adaptive direction, devices and the technique library (2026-12-01 to 2026-12-02)

Set by the creator after watching the demos; where it conflicts with anything above, this section wins.

1. **Directed, not assembled.** Picture-only cuts never touch the audio; zoom changes glide; one beat ("can I tell
   you a secret") moves zoom, music, sound and type together (`library/moments.yaml`); the speaker stays visible
   during cards (a circle, or blurred behind a chapter card).
2. **Adaptive, never fixed.** Colours (theme, halo, grade, vignette), key-word treatment, graphics and placement are
   decided from each video's content and footage. The Santosh reference remains the taste target, its purple is no
   longer a constant: the theme comes from `reels look`; brand colours are a brief preference.
3. **Graphics the words earn** (Phase 9): a device vocabulary (`library/devices.yaml`) and data-driven templates
   timed by word IDs, learned from the creator's own hand edit and generalised.
4. **Knowledge that accumulates** (Phase 10): Reference Intelligence v2 stores techniques as evidenced data
   (`library/techniques/`), matches them to a measured profile of each video, checks the combination and learns
   from outcomes. The pattern library of Phase 8 lives on as `library/patterns.md`; the technique library is now
   what planning draws on.
5. **Development rules.** No video generation during development or after each change; render only when the
   creator asks. Verify with unit tests and still previews (CLAUDE.md "Core development rules").

## Revision 5: what a second real clip taught (2026-12-10)

Video_2 (a payment-app tutorial, same creator, different shirt and posture) ran the whole pipeline to an approved
final and exposed 18 generalisation gaps, all fixed (record: `docs/test-runs/2026-12-video-2.md`). Decisions and new
requirements, where they conflict with anything above, this section wins:

1. **Every new phase is proven on an unseen real clip** before it is called done. A clip the library learned from
   (the creator's first reel, the creator's edit) is training data, not a test. Run the whole chain: ingest, look,
   profile, recipe, devices, blueprint, plan, check, inserts, draft, QA, frame review, cover; final only after the
   creator approves.
2. **Vocabulary must not come from one video.** Cue lists, loanwords, icons and row maps are written for any topic
   (settings, payments, food, travel, fitness...) and grown from every new clip's misses.
3. **Size and placement follow the person in this shot.** A fixed scale cannot know where a face is: caption
   punches, chips and text sit in the room the face leaves (`punch_room`, `free_spot`).
4. **Learning starts where the creator first looked.** Corrections are diffs from the first rendered draft to the
   approved plan; Claude's own planning before the first draft never counts; with no rendered draft nothing is
   recorded. (Open: separate Claude's own QA iterations from drafts handed to the creator.)
5. **Approval stays with the creator.** Even when the creator asks Claude to run `reels approve`, the hook and the
   console check refuse it by design; Claude prepares everything and asks the creator to run the one command.
6. **Caption fixes still need the creator's confirmation**, so misheard English words can reach a final. Requirement:
   `reels captions` proposes near-miss loanword fixes for the creator to tick.
7. **New requirements** (backlog, ranked in HANDOFF): payoff detection for moments; currency detection for count-ups;
   UI demos show only spoken labels plus neutral filler; voice-only recording advice or music-aware tightening for
   music beds; automatic punch-in cap on 1080p sources; insert render caching; NVENC driver update.

## Revision 6: from assembly engine to visual storytelling engine (2026-12-10)

The creator reviewed the Video_2 final and named the blind spot: the pipeline was a *technical assembly engine*. It
pruned techniques (one primary graphic per 12 s, one unit per 6 s) but never asked what the viewer should **see**
while each idea is said, so a 50 s tutorial carried two graphics, every word was captioned, zooms wobbled
(1.00/1.06/1.08 on every cut), full cards hard-cut over speech, and the reference's orange ribbed UI surface was
stamped on the video. Where this section conflicts with anything above, it wins.

1. **Visual Beat Script is a planning stage** (`reels beats <slug>` → `analysis/beats.md/.json`). Every 4-6 s of
   kept speech is read for what it shows and mapped to a reusable primitive: `flow_diagram`, `code_or_search_pill`,
   `comparison_strike`, `stat_split_card`, `step_checklist`, `ui_mockup`. Story rules: the hook and the call to
   action stay on the face (slow push on the hook); one focal graphic at a time; **6-10 beats per 45-60 s**
   (about one per 6-8 s, scaled by length); after 2 graphics in a row the face checks in for ~1.5 s (3 at most, else a whole bridge); adjacent
   screen steps merge into one continuous demo (up to 9 s). The engine's attention cap and density budget still
   govern *decorative* techniques; beats are the content and are counted by this stage instead.
2. **Captions are selective.** New plan/preset key `captions.display` (separate from `captions.mode`, which stays the
   script): `hybrid` (default: captions on talking-head bridges, none while a beat or card is on screen),
   `key_phrases` (only the key word of a card, larger, with the pop), `full` (every word, only when asked).
3. **Captions sit below the hands and chest, above the app's UI**: platform `caption_band` y 1340-1470 (text centre
   ~73% of the height), not on the safe zone's floor (~60%, on the mic). Graphics stay above the band.
   Fix: a card now leaves before the next card's lead-in, so two cards never draw at once (the stray "p" at 00:44).
4. **Natural zoom.** A 1.00 baseline; a slow eased push (segment `push` ≤ 1.12 across 3-5 s) on the hook or an
   emotional beat; a clean punch-in 1.18-1.22 only on a topic shift, a return from a graphic, or a jump cut
   (`JUMP_ZOOM` 1.05 → 1.18). `reels plan validate` warns on micro-zooms (1.01-1.12) and on reframing at most cuts.
5. **Bridged entries.** A full UI card no longer hard-cuts: the speaker's own clip blurs under a dark scrim
   (200 ms) and the panel slides up 180 ms later; overlay beats ease up 180 ms while captions step aside.
6. **Structure is separate from paint.** A reference teaches layout (panel, rows, cursor taps, order of steps);
   its paint (colours, surfaces, textures) belongs to that video. Surfaces are chosen per video: `glass_dark`
   (default), `clean_light` (light rooms, `look.wall_luma` > 0.72), `minimal_card`; `ribbed` (the reference's fluted
   gradient) only when a plan asks for it. `techniques blueprint` shows recipe paint as "reference paint, do not copy".
7. **ASR verification before the draft** (`reels asr-fix <slug> [--apply]`). The creator changed Revision 5 §6:
   high-confidence English near misses (select, amount, instant, details, convenience...) are applied into
   `word_overrides` marked `"auto": true` and listed in plan.md for veto; ambiguous ones (complete or computer?
   the spoken code letters) are asked. Native Telugu words are never touched (loanword shape: virama or long-vowel
   ending, not a conditional ending). In `te-script` captions every fix is a question.

8. **Round 2, the creator's motion notes** (stills confirm layout; motion reveals pacing):
   - every ASR near miss is reported with its reel time, its source time and the words around it;
   - nothing covers the face: during a full-frame card the speaker stays sharp in a shaped window (rounded,
     circle, pill, arch) in the free space; with no room the card keeps the speaker blurred behind it;
   - the run cap is 2 graphics, then a ~1.5 s face check-in before the next one;
   - `hybrid` handoffs are frame-clean: a caption leaves one frame before a graphic enters and returns on its exit
     frame with a 100 ms fade, never a pop flash or a gap;
   - glass must hold over bright moving hands without relying on backdrop blur (overlays are composited after
     rendering): denser cards and scrim, checked against pure white in tests, and in motion by the frame review.

9. **Pipeline first, not just the video** (creator, 2026-12-10): Any correction or input from the creator must go into the pipeline (code, rules, presets, templates, skills) or into the learning we have built (`reels learn` → glossary and LESSONS.md, `reels techniques rate` → technique stats, the technique library and relations), not only into one video's plan. Fix the video too, but the fix that matters is the one every future video inherits.

Not done yet (backlog): the beat script does not write inserts (Claude still fills labels and adds them to the
plan); `key_phrases` picks one key word per card, not multi-word phrases; the SFX whoosh/pop on beat entries is a
plan choice, not automatic; the new primitives are verified as still pages and unit tests, not yet in a rendered reel.

## Revision 7: from cue matching to story understanding (2026-12-10, planned; Phases 14.5-17 since built, see Revision 8)

The creator asked for a critical review of the whole pipeline against the updated research (`research_notes/Claude
video editing repo plan/end_to_end_repos.md` §6-7, `creative_and_rights.md` Q5, `PRD_AI_Video_Editing.md`) and for the
architecture, not workarounds, to change: the pipeline behaves like a captioning and assembly engine and must become a
visual storytelling system that understands the spoken content, finds its beats and draws what reinforces them.
Where this section conflicts with anything above, it wins. Roadmap and status: `docs/phases.md` (Phases 15-20).

### 7.1 Diagnosis (checked against the code, not only the research)

| # | Limitation | Evidence in the repo | Effect on the reel |
|---|---|---|---|
| 1 | **Understanding is lexical.** Beats, devices, moments and profile signals match cue words (`plan/beats.py` TE_CUES and cue families, `library/devices.yaml`, `library/moments.yaml`). There is no representation of the script's ideas, roles or relations | Phase 14's `reels beats` windows are fixed 4-6 s timers; a window is "read" by scoring cue words | A claim with no cue word gets no picture; a cue word in the wrong sentence gets the wrong one |
| 2 | **Beats follow the clock, not the idea.** 4-6 s windows cut at pauses, not at idea boundaries | `beats.windows()` | Pictures start mid-thought or span two ideas |
| 3 | **Six visual primitives, one layout.** flow, pill, strike, stat-split, checklist, UI demo, all drawn over a full-bleed speaker or a card | `render/beats_html.py`, `render/graph.py` has no per-segment layout | Every reel looks like the same reel; no B-roll, screen recording, chart, timeline, before/after, annotation, split canvas or foreground cutout |
| 4 | **The matte is used for one thing.** RVM exists (windowed, 25 fps) but only serves text behind the head | `cutout/` | No silhouette hook, no speaker in front of a card, no depth |
| 5 | **No audio understanding of emphasis.** Key words come from numbers, glossary names and English terms; nothing measures which word the speaker stressed | no pitch, energy or rate analysis anywhere in `src/` | Emphasis, punch-in timing and sound cues land on the wrong word |
| 6 | **Footage is never looked at.** All analysis is audio, transcript, faces and global colour | `ingest/`, `look.py` | Graphics cannot align to a gesture, a held object or a screen; "action-cut alignment" is impossible |
| 7 | **QA proves compliance, not storytelling or motion.** Spec, loudness, zones, faces, sync pass while the creator saw "assembled, not edited" | Video_2 final: QA PASS | No check for 1-frame flicker, clipped or too-short text, slideshow risk, share of ideas with a picture, visual changes per 10 s |
| 8 | **Learning is starved.** One review rating, `LESSONS.md` empty, corrections start only after a rendered draft; creator notes live as prose in chat and `plan.md` | `learnings/` | "Pipeline first" depends on Claude's memory of each note |
| 9 | **Hook, loop and variants are unmanaged.** The hook is "face plus slow push"; `ending: loop` unused; one plan per reel | `presets/`, HANDOFF §7 | No hook candidates, no scored alternatives, no A/B trial reels |
| 10 | **Slow, uncached iteration.** Inserts 25-45 s each, no cache; draft per change | test-run record §4 | Fewer creative iterations per session |
| 11 | **Sound is thin.** 18-role `crisp` kit, whoosh/pop chosen in the plan, music bed disables tightening | `sfx/`, `plan/sfx.py` | Beats enter silently or with the wrong weight |
| 12 | **Engine drift.** HyperFrames pinned 0.10.2 (research reports 0.10.31 with a ~450-block registry and an 18-token theme contract; not verified here) | `hyperframes/package.json` | Hand-building primitives that exist upstream |

What stays (do not rebuild): word-ID timeline, one-pass FFmpeg graph, approval gate, `reels look`, the technique
library, relation graph and Compatibility Engine, beat primitives and surfaces, ASR stack and loanword logic, QA
patch whitelist, learning rules. Every phase below adds a layer or replaces a stage's input; none changes the plan
contract in a way that breaks an approved plan (new fields are optional).

### 7.2 Target architecture: understand, intend, draw, check, learn

```
takes_packed + prosody + (optional) sparse vision
        -> STORY GRAPH (idea units on word IDs: role, entities, relations, emphasis, showable intent, hook/loop candidates)
        -> VISUAL PLAN (per idea: intent -> primitive or asset -> layout mode -> entry/exit bridge -> sound cue)
        -> COMPOSITOR (layout modes, matte layers, transitions, captions routed by zone)
        -> STORY + MOTION QA (coverage, variety, flicker, readability, slideshow risk) -> frame review
        -> CREATOR NOTES LEDGER -> pipeline change or rating -> next video
```

1. **Story Graph (`reels story`).** Claude judges from `takes_packed.md` (it is good at this; code cannot be); code
   validates and supplies priors. Output `analysis/story.json` + `story.md`:
   - idea units as word-ID ranges (never seconds), each with `role` (hook, promise, setup, step, proof, payoff,
     aside, call to action), `entities` (apps, money, numbers, names, places), `relations` to neighbours (sequence,
     contrast, cause, quantity), `emphasis` words, `intensity`, and `visual_intent` (process, comparison, quantity,
     definition, proof, place, emotion, none);
   - hook candidates (which line, which visual opening) and loop candidates;
   - code checks: every kept word belongs to exactly one unit, one hook, roles in a legal order, relations point at
     real units, no seconds. Cue families stay as priors and as the fallback when no story exists.
2. **Prosody (`reels prosody`).** Per word: energy, pitch movement, rate, pause before and after, from the speech
   wav with numpy (already a dependency; no new package). It chooses the stressed word of an idea (key word, punch
   moment, SFX landing), detects emphasis the transcript hides, and measures delivery energy for the Compatibility
   Engine (replaces the pace-only energy guess).
3. **Visual Plan (`reels visuals`, replaces `reels beats` windows).** For each idea unit: intent -> a primitive or an
   asset, a layout mode, the bridge in and out, the sound cue, and a reason. Idea boundaries decide the picture's
   length, not a 4-6 s timer. Variety and restraint rules (no same primitive twice in a row, one focal graphic, face
   check-in after two) stay, now measured against the Story Graph.
4. **Compositor.** `layout_mode` per segment: `full_bleed`, `lower_stage` (speaker in the lower band, graphic above),
   `split_50_50`, `blur_chapter`, `cutout_foreground` (matte puts the speaker in front of a card or B-roll),
   `before_after_canvas`. Caption zone routing (`torso_lower`, `top_above_head`, `suppressed_for_card`). Transitions
   as typed, frame-snapped objects (whip, zoom blur, soft wipe). The RVM matte becomes a general layer, not a
   one-trick feature.
5. **Story and motion QA.** Beat coverage (share of idea units with a picture), variety, visual changes per 10 s
   against the measured references (the creator's edit 2.32, Santosh 5.99; the raw take 0.62), slideshow-risk score
   before composing, text clipping and minimum reading time (headless browser bounding boxes), 1-frame flicker and
   seek determinism after rendering. Findings are mechanical (patch) or creative (new plan), as today.
6. **Notes ledger and evaluation.** Every creator note is stored as a typed record (`learnings/notes.jsonl`: note,
   time, target, class = caption fix | plan change | pipeline rule | technique rating | preference) with where it
   went (file, commit, rating) so "tell me where each note went" is an output of the system, not a promise. Reviews
   use a rubric (hook, coherence, emotion, value density, payoff) so ratings carry more than one bit.

### 7.3 Opportunities not yet explored

| Opportunity | What it unlocks | Source |
|---|---|---|
| Hook engineering: candidate hooks from the takes, a before/after or result-first opening, a scored choice | the first 3 s, where retention is decided | Q1 (Emplifi), Q5.3 contrast hook, `@wajidsarwar4` silhouette |
| Loop ending (`ending: loop` unused) | replays | Q1 |
| Dual-band and cutout-foreground layouts | pattern interrupts every 10-15 s; speaker in front of proof cards | Q5.3, `reports/Instagram_Reels_Editing_Analysis.md` §7 |
| User assets: screen recordings, product shots, B-roll as first-class sources | real pictures of the thing being explained | Q5.3 sketching, `@abhinavswork` |
| Registry primitives (count-up, scramble, before/after wipe, annotate, chart story, whip cut) | the 12 candidate kinetic styles without hand-coding | `hyperframes` registry (verify version first) |
| `wyzowl/sfx-kit` metadata (`sync.at`/`meets`, `under_voiceover_db`, `fits_seconds`) | automatic, speech-aware sound on beat entries; risers and UI sounds | `end_to_end_repos.md` §6.3 |
| Room-tone fill and per-take leveling across cuts | no abrupt gating at jump cuts | `ghost-editor` `voice_smooth.py` (MIT) |
| Gaze and hysteresis safe zones | graphics that keep clear of eyes and do not jitter | `ghost-editor` `safezone.mjs`, `eyestrip.py` (MIT) |
| Per-segment render and insert cache | one beat edit without a full re-render | ideas from `video-talkcraft` (clean room only) |
| `reels variants` | A/B trial reels (hook copy, layout, zoom, accent) from cached ingest | Q5.4, Tenfold trial reels |
| `reels refs fetch` | automated reference ingest (720p, 600 s cap, 16 kHz audio) | `yt-dlp` (Unlicense), with the creator's permission to install |
| Sparse vision pass | gestures, held objects, screen content as signals; "cut on the action" | Q5.3 action-cut alignment |

### 7.4 Reuse decisions (licence first; verify each LICENSE at the commit adopted; downloads need the creator's OK)

| Repo | Licence (as reported by the research) | Decision |
|---|---|---|
| `wyzowl/sfx-kit` | CC0 | Adopt as the main SFX library: a loader for `sounds.json` into `plan/sfx.py`, a `sfx/LICENSES.csv` row, lock entry; ~67 MB download, ask first |
| `kurbaitaev/ghost-editor` | MIT | Port selected modules with attribution in `THIRD_PARTY_LICENSES.md`: `framecheck.py`, `voice_smooth.py`, `transitions.py` frame-snapping math, `safezone.mjs`; skip POSIX `.sh` wrappers |
| `heygen-com/hyperframes` | Apache-2.0 | Upgrade in a branch with a parity check of the 23 templates; adopt the theme-token contract and registry primitives; keep telemetry opt-outs |
| `lemomo-ai/lemo-opuscar` | code MIT, docs CC BY-NC | Port `core/render/readcheck.mjs` and the Windows-safe cleanup idea; never copy its `.md` docs |
| `mattp68/ai-video-studio` | MIT | Study `technique_recall.py` (beat-level recall with recency rotation) and the timestamped review-feedback format; adopt ideas, not the UI |
| `yt-dlp` | Unlicense | `reels refs fetch` wrapper, when the creator agrees to the install |
| `OpenMontage` | AGPLv3 | Concepts only (composition validator, slideshow risk, short-form guardrails); clean-room, no source copied |
| `video-talkcraft` / `video-shotcraft` | PolyForm Noncommercial | Ideas only (per-shot render cache, 3x4 contact sheet); clean-room |
| `claude-video-effects`, `tenfoldmarc/video-edit-skill` | PolyForm Shield, no licence | Unchanged: study only, copy nothing |
| `remotion` | Remotion licence | Unchanged: not used |

### 7.5 Corrections to the research notes (checked against the repo on 2026-12-10)

- "The windowed RVM CUDA worker is not built yet": wrong. It is built and measured (Phase 7: 25 fps, frame parity).
- The audit cites commit `e1e8aff`; `main` is now `95e91be` (docs only).
- The caption band (y 1340-1470) lies below the platform safe zone's bottom edge (y 1250, Meta's 35% bottom
  percentage). The creator chose it on 2026-12-10 because captions at 60% sat on the mic; `platforms/reels.yaml`
  already says to confirm on a real upload. Open: verify on a real Reels upload that the caption stays clear of the
  username and caption overlay, and reconcile `safe_zone` and `caption_band` in QA wording.
- Safe-zone numbers differ between sources (900x1400 centred; 320/310/300 px bottom per platform; Meta 35%): keep them
  in `platforms/*.yaml`, never in code.
- Several repo claims (HyperFrames 0.10.31 and its registry, ghost-editor module contents, sfx-kit schema) come from
  the research notes and were not re-fetched in this pass; verify before the phase that adopts them.

### 7.6 Adjustments and real-editor craft (creator review of this roadmap, 2026-12-10; still Revision 7)

Each item was checked against the code first. Verdicts: ACCEPT (valid, added), ADAPT (valid, changed to fit what exists), SKIP.

**Sequencing and scope**

| # | Adjustment | Verdict and reason |
|---|---|---|
| A1 | Insert cache moves from Phase 19 to 14.5 | ACCEPT. `render/insert.py` has no cache, so every test in Phases 15-18 would pay 25-45 s per insert. Key = sha256 of template file bytes + data + look + duration + pinned HyperFrames version (the version matters: a bump must invalidate). The per-segment draft cache stays in Phase 19 |
| A2 | Hard checkpoint after Phases 15+16: render and rate 2-3 real clips before the compositor | ACCEPT. `LESSONS.md` is 277 bytes and `ratings.jsonl` holds one row. Rule: Phase 17 does not start until 2-3 unseen real clips are rendered with Story Graph + Visual Plan, reviewed by the creator, ratings recorded (`reels techniques rate`), and the friction written into `docs/test-runs/`. The same gate (1 clip) follows 14.5, 17 and 18. This is the one place the "no renders during development" rule yields, and only when the creator asks for the test video |
| A3 | `reels prosody` stays minimal | ACCEPT. Per-word RMS energy, speech-rate change, pause before and after, from the speech wav with numpy. No pitch tracker, no new dependency. Pitch is a later add only if the stressed-word check fails on real clips |
| A4 | Phase 20 trimmed | ACCEPT. Phase 20 = notes ledger + rubric + `reels variants` + cover/hook variants. Deferred until Phases 15-18 produce reels the creator wants to publish: `reels refs fetch` (platform terms and scraping risk, plus an install) and the sparse vision pass (with gesture/blink cut nudging) |

**Craft rules from `My_suggestions.md` (lines 190-295), with status in the repo**

| Principle | Repo status found | Placed in |
|---|---|---|
| Reading-speed hold: ~0.35 s/word + 0.5 s, min ~1.4 s; no blank opening frame | No such check | 14.5 (`readcheck`) |
| Hook formula enum (`curiosity_gap`, `contrarian`, `result_first`, `callout`, `loss_aversion`, `mid_action`) and `open_loop_id` to `payoff_id` edge | `library/techniques/hook.yaml` exists; no plan field, no check that the promise is paid | 15 (Story Graph) + QA edge check in 19 |
| Macro pacing arc (`energy_target` per idea unit: fast hook, build, slow valley on the core insight, peak, tight or loop ending) | Uniform max-hold QA only | 15 (target) + 19 (check against prosody energy) |
| One focal point per beat: no kinetic title, caption pop and punch-in peaking on the same frame | Run cap and face check-ins only | 16 (focal-point cap in the validator) |
| Eye-line lock (eyes at ~33-38% of height), eye-anchored punch-in pivot, headroom, lead-room placement | `crop_for` centres on the face with `FACE_TARGET_Y`; punch pivot is frame centre; `faces.py` runs the Face Landmarker but stores no eye points | 15 prerequisite: store eye points at ingest; 17 uses them; 19 checks eye `y` jump (> 60-80 px) between adjacent talking-head cuts |
| J-cut / L-cut (audio 150-300 ms ahead of or behind a card) | One-pass graph cuts audio and video together | 17 (`video_in`/`video_out` offsets, optional field) + 18 (audio side) |
| Room tone (-45 to -50 dB) under drops | Planned already (Phase 18) | 18 |
| Voice high-pass ~80 Hz | **Already done**: `graph.py` voice chain starts with `highpass=f=80` | nothing to add |
| Music EQ dip 1-3.5 kHz (-3 to -4 dB) | Music is ducked in volume only | 18 (one `equalizer` filter on the music path) |
| Skin-tone protection after grade | `reels look` grades, no hue check | 19 (hue shift check on sampled faces) |
| Mute test: could a viewer on mute get the topic in 3 s | Not in `frame-qa` | 19 (one rubric question in `agents/frame-qa.md`) |
| Cover frame: sharp, eyes open, hook title off the face | **`render/cover.py` exists** (clearest face frame, mouth closed, text off the face) | 20: add eyes-open (from the stored eye points) and hook-variant covers; not a new module |
| Cut on motion (gesture and blink boundaries) | Not possible without the vision pass | Deferred with the vision pass (A4) |

Notes: nothing here changes the plan contract. `hook_formula`, `open_loop_id`, `payoff_id`, `energy_target`, `video_in`/`video_out`
and `layout_mode` are all optional fields. The creator's cue, from the review: audio craft is the cheapest "feels human" win,
so Phase 18 is not to be cut when time is short; and gesture/blink cutting stays out of Phases 15-18 to keep them deterministic.

## Revision 8: what Phases 14.5-19 built, and where the build departed from Revision 7 (2026-12-12)

Revision 7 planned these phases; this section records what exists and every adjustment made while building. Where it
conflicts with Revision 7, this section wins. Per-phase checklists: `docs/phases.md`; diagrams: `docs/architecture.md`.

| Phase | Built as planned | Adjusted while building (and why) |
|---|---|---|
| 14.5 | Insert cache, `framecheck`, `readcheck`, free-space guard, wyzowl sfx-kit loader, HyperFrames 0.10.34 | The sfx-kit is installed but connected to no preset until the creator has listened. `readcheck` reads overlay clipping from the insert's alpha, not from browser text boxes. The cache key includes the HyperFrames version and the look tokens |
| 15 | `reels prosody` (RMS, pace, pauses, no pitch tracker), `reels story`, eye points at ingest, `reels eyes` backfill, story-aware `reels beats` | Story drafts are first guesses marked `draft`; Claude edits and marks `reviewed`. Profile signals (`energetic_voice`, `flat_voice`, `story_*`) move the Compatibility Engine's energy |
| 16 | `reels visuals`, six new primitives, `assets/` library, pre-compose validator | Registry blocks audited and none vendored (`docs/registry-audit.md`: CDN GSAP, 16:9, duplicates). A count-up reuses `kinetic-text` instead of a new template. The planner places entries clear of punch-ins and caption pops itself; `check` stays as the safety net |
| gate | Rendered and reviewed on real clips | Creator notes (captions must emphasise; transitions too fast on calm clips) became Phases 16.5 and the pacing slice |
| 16.5 | Four primitives, caption impact, series title | The gap map was wrong on five devices that already existed; the real gap was that the planner never chose them |
| 16.6 | Not in Revision 7 (creator note: discover, do not wait to be told) | `plan/needs.py`, `library/capabilities.yaml`, `plan/autofill.py`, `plan/sources.py`, `visual_overrides.json`; manual input is an override only |
| 16.7 | Not in Revision 7 (autonomous asset-resolution review) | Only the good parts taken (`docs/asset-resolution-review.md`): tiers 1-5, `visual_need`, requests not downloads, opt-ins in `brief.yaml`. The stock fetcher and generated inserts are not built |
| 18 | Beat cues, take leveling, room tone, music dip | Decided from the footage: levels from prosody, the floor from ingest diagnostics. Room tone refuses a music bed (every clip in the repo has one). The `editorial` preset turns the options on, so its `sfx` golden changes |
| 19 | Story and motion QA (`qa/story.py`), draft segment cache | Coverage is a fail only when the Visual Plan did not record the idea (a gap, a deliberate face hold, or a picture it could not place). The cache is opt-in and draft-only (`--segment-cache`): it re-encodes each picture once, so a draft without the flag is untouched and `--final` never uses it. "Visual changes per 10 s" uses a preset floor (`pacing.min_changes_per_10s`, default 2), not a measured reference yet. The audit (`docs/test-runs/phase-19-audit.md`) also changed the pacing hold limit to count graphic edges, made neighbouring cuts keep one eye height, and made cached clips carry graph-format audio |
| 17 | `layout` per segment, stage clips, caption zone routing, matte as a layer, eye-line grid, speaker glide, silhouette, before/after, voice-over opt-in, J/L offsets | Typed transitions are still open. The eye-line became configurable and the window follows the speaker (`plan/tracking.py`) after the audit found fixed assumptions. Captions, fixed graphics, stage clips and automatic graphics share one obstacle list. A hand landmarker (Hugging Face, pinned and sha-checked, CPU) was added so graphics and captions avoid gesturing hands |

### 8.0 Phase 18 (2026-12-12)

Sound was built as a planned set of measurable choices, not a mixing preset: beat cues by graphic family (kit-independent roles), take leveling from the speaker's own measured word levels, room tone at the footage's own noise floor (skipped on a music bed), and a speech-presence dip on the music path. The J/L audio side and music-bed crossfades were not built: a sound bridge needs the voice-over card in real use, and a crossfade chain shifts audio against the picture. Details and status: `docs/phases.md` Phase 18.

### 8.0b Phase 19 and its acceptance audit (2026-12-12)

Story and motion QA reads the reel as a viewer lives through it, and the draft segment cache reuses an unchanged segment's picture. The audit (`docs/test-runs/phase-19-audit.md`) ran it on a real project and moved four fixes into the pipeline rather than the QA thresholds: the tap-row auto-fill takes the noun spoken before a tap (`plan/autofill.py`), the pacing hold limit counts graphics as changes of picture (`plan/pacing.py`, framing changes 11 of 11 cuts became 6 of 11), neighbouring cuts keep one eye height (`render/run._match_neighbours`, worst jump 196 to 37 px, so the 35.5% eye-line is a target that continuity can override), and beat coverage reads the Visual Plan's own decisions (`qa/story.py`). Cached clips carry audio at the graph's format, so cached and normal audio are sample-identical. Measured: warm cache 28% faster, first build about 9 s slower, one edit rebuilds 2 of 12 segments, 117 MB, video SSIM 0.991.

### 8.1 Decisions made while building

- **Content-aware, never fixed.** Eye-line (default 35.5%), speaker window (0.56), caption band and `band_y` are configurable starting points; position comes from detected faces, eyes and hands in each frame. Missing data is reported, not guessed.
- **One obstacle list.** Priority: faces, then fixed graphics and stage clips, then caption strips, then automatic graphics, placed one after another. A moment that cannot be solved is a render warning, never a silent overlap.
- **Hands are a measurement, not a creative choice.** `reels hands` runs on the CPU over the kept ranges only at 3 fps, cached on model hash + source size + ranges; a gesturing hand is a hard obstacle, a resting one a soft one; the face rule still wins. The model is `litert-community/MediaPipe-HandLandmarker-Full` at one pinned revision (Apache-2.0, 7,819,105 bytes, sha256 checked, md5 equal to Google's file); no token is used and no dependency was added.
- **Backward compatibility.** Every new field is optional. With no layout, grid or hands data the render graph is the one it was (`reels golden check video-2`: graph unchanged). `reels lock` gained exactly one entry, the hand model.
- **Fixed on the way.** `reels eyes` skips takes added after ingest; stage-corner edges are fully opaque; silent clips probe cleanly; layouts reset on demotion; an asset is used once; `reels render --autoplace`.

### 8.2 Status and what is still open

693 tests pass. Real-footage evidence: three end-to-end projects (`docs/test-runs/2026-12-12-phase-16-7-e2e.md`) and a rendered draft of video-2-e2e with the grid and hand-aware placement on, inspected frame by frame (`docs/phase-17-compositor-audit.md`).
Open: typed transitions with frame-snapped junctions; zoom that protects gesturing hands; the matte's table edge; the creator's ratings of the Phase 15-19 clips (`reels techniques rate`) and listening to the Phase 18 sound; the web-stock fetcher and generated inserts (need the creator's design approval, API keys in `.env`); music-bed crossfades and sound bridges; a measured reference for "visual changes per 10 s"; Phase 20 as planned in Revision 7. Phases 14.5-19 are built and merged into `main`.

## Revision 9: words as design and speaker compositions (2026-12-13)

The creator's review: spoken words were used only as captions, and the speaker stayed in one place. Built as Phase 19.5:
word moments (`plan/wordplay.py`) and library compositions chosen by the Compatibility Engine and placed by eye-line
(`plan/compose.py`, `library/compositions.yaml`). Creative moves are added as library data, not code.

Also in Phase 19.5, from the architecture review against Main_Idea (steps 1, 2 and 4): approval covers the transcript,
brief, glossary and graphics; `reels plan build` gives the same plan on a second run; the planners ask the
Compatibility Engine (`plan/engine.py`) and `beats` is a view of the Visual Plan. Open: watching and rating a real
draft (step 3), steps 5-9, movement within a cut, and the unread brief fields.

## Revision 10: content, meaning, autonomy, separation and story understanding (2026-12-14 to 2026-12-19)

What was built after Revision 9, in order. Where it conflicts with earlier revisions, this section wins. Status per
item: `docs/phases.md`; diagrams: `docs/architecture.md`; state and pending work: `HANDOFF.md`.

| Pass | Built | Decided while building (and why) |
|---|---|---|
| Content-aware pass (2026-12-14) | `reels style` (preset and a `style` block from the format, pacing mode, speaking pace, caption script, source resolution, face size, music bed and the brief), brief signals and a `must_keep` check, wider story roles, five caption motions, completed presets, `reels assets --fetch` | Taste decisions yield to a preset named in the brief or `style_source: manual`; fit decisions (punch cap from the source's pixels, sound under a music bed) always apply. Closes Revision 9's "unread brief fields" (`docs/content-aware-pass-2026-12-14.md`) |
| Meaning layer and web stock (2026-12-15) | `reels semantics` (`analysis/semantics.json`), read by `visuals` before cue words; `plan build` makes semantics, look and hands when missing and fetches stock inside the build | The creator's review of two-tutorials found the planner matched words, not meaning. Web stock became a standing OK (`allow_web_media: true` in the template brief); it is fetched only with a key in `.env`, never music. A second model (Claude or Gemini) can draft meaning entries; Claude still reviews them (`docs/pipeline-audit-2026-12-15.md`, `docs/quality-audit-2026-12-15.md`) |
| Autonomy layer (2026-12-18) | `reels status`, `reels next` / `reels watch`, `reels journal`, `reels insights`; QA story and motion findings into `analysis/qa_constraints.json`, read by the next `plan build` | One orchestrating session and an event-driven workflow, not multi-agent: the stages are a dependent chain over shared context on one GPU. The autopilot runs only safe steps and never renders, draws graphics or approves. Approval inputs now cover the measurements and every file the plan names (`docs/autonomy-architecture-2026-12-18.md`) |
| Voice/music separation (2026-12-19) | optional `reels separate` (Demucs 4.1.0 `htdemucs`), stems with measurements, speech-aware music ducking when the plan opts in | uv only: Demucs and its PyTorch run in an isolated `uv run --isolated` worker, never in the project environment; never run by `plan build` or the autopilot. Measured on two-tutorials: ingest's `music_bed` flag can be a false positive |
| Story Understanding, Objective 1 (2026-12-19) | Story Graph links read in context, importance, viewer effect, sections, uncertainty; a corrected slip is never emphasised or drawn; `reels learn` records what the story review changed | Meaning decides, stress is only a measurement; core ideas never trim; viewer effect steers pacing; QA `slip shown` fails a hand edit that shows a slip (`docs/story-understanding-2026-12-19.md`, `docs/story-refinement-2026-12-19.md`, `docs/story-validation-2026-12-19.md`) |
| Visual selection, Objective 2 (2026-12-19) | The concept comes from the reviewed meaning; library clips and stock are ranked with gates (licence, not rejected, once per reel, names the idea, survives the stage crop) and every pick records its runner-up and why; the Story Graph decides where footage may go; overrides `use`, `reject`, `accept`, `from_word` | Extends the Visual Plan, no new layer or engine; relevance is tag and title words, not vision, so a drafted concept is always flagged for review; ideas from ghost-editor, OpenMontage, OpenFilm and lemo-opuscar, no code copied (`docs/visual-selection-2026-12-19.md`) |

Resolved from Revision 8's open list: the web-stock fetcher (built and run live), the unread brief fields, a watched
draft (two-tutorials, approved final 2026-12-18). Still open: the creator's ratings, typed transitions, hand-safe
zoom, the matte's table edge, generated inserts (tier 4), the sparse vision pass, stems correcting `music_bed`,
Phase 20. Objective 2 (visual selection) is built and merged; next: the creator's ratings, then Phase 20.

## Conclusion

The new evidence changes where the plan's risk sits. The creative layer is not the hard part: tenfoldmarc's results come mostly from careful SKILL.md rules on top of faster-whisper, ffmpeg and HyperFrames, and those rules can be re-implemented. The hard parts are the Windows plumbing (the cublas crash, Smart App Control and `sharp`, HarfBuzz shaping) and licences that change without warning, as claude-video-effects showed one day before this research. So the CLI's `doctor`, `tools.lock.yaml` and licence logs are core features, not chores.

The decision that most changes the build order is not the style, the renderer or the cutout. It is which language you speak on camera. If it is English or Hinglish, the plain FFmpeg reel is about two weeks away. If it is Telugu or a Telugu-English mix, the transcription bake-off becomes the first real test, and no published benchmark yet says which tool wins it. Revision 1 assumes Telugu and puts that bake-off, including the word-timestamp check, in Phase 0.

## Revision 11: caption formats and the creative library (2026-12-20)

What the creator asked for, and what was built (branch `claude/project-thread-vnanuz`, merged into `main`):

- **One caption format per video, Tenglish by default.** Telugu (`te-script`), Mix (`te-mixed`: Telugu script with
  English words in English) and Tenglish (all Latin letters) are the three formats; any Telugu speech gets Tenglish
  unless the brief or plan chooses. The Tenglish writer is a letter-by-letter transliterator with the conventions a
  Telugu speaker types (`render/translit.py`). Only the chosen format is burned in and written as `.srt`.
- **Font variety.** A type system per reel: body, key, punch, hook and note faces per script, chosen by the reel's
  voice from `fonts/catalog.yaml` (16 faces). Telugu display faces are scaled by measured letter height.
- **Transitions.** The "about 20 transitions" the creator remembered were a reference list, never built; three
  (cut, ease, flash) existed. Now 20 in-place transitions, each with a meaning, picked per cut by `reels pacing`.
- **Spoken text.** Caption motions (build, karaoke, stack, dynamic, rise, burst), key words and glossary phrases
  in contrasting faces and the accent colour.
- **Extensible, not hard-coded.** Fonts, transitions (with a primitive recipe language) and caption motions are
  data in the library; `reels creative check|add-font` keeps them usable. Creative finds are added to the library
  as they are found (CLAUDE.md rule).

## Revision 12: words as the design, film clips and art direction (2026-12-20 to 2026-12-26)

What was built after Revision 11. Where it conflicts with earlier revisions, this section wins. Status per item:
`docs/phases.md`; diagrams: `docs/architecture.md`.

| Pass | Built | Decided while building (and why) |
|---|---|---|
| Enhancement and keyframes (2026-12-20) | `reels enhance` as the last step of `plan build`, one keyframe engine, `reels reframe` | Correction and look are separate layers; only what the footage needs; the creator's edits win and an approved plan is never rewritten (`docs/enhance-2026-12-20.md`) |
| Film clips (2026-12-20, merged 2026-12-21) | Source cuts (`analysis/shots.json`), the `framed` card, scene `hold`, uncaptioned segments, the scripted-dialogue format | A 9:16 crop ruins a square or wide scene, so the whole picture is kept; finished footage keeps its own light and camera |
| Speech design (2026-12-20 to 12-21) | Phrase Map, lockups, depth, kinetic heroes, the sequence pass, picture moves on the peak, quiet lines | The phrase replaces the caption card as the unit of design. This supersedes Revision 6's "captions selective" for every phrase that can be set: running captions are the fallback. Intent is read first, treatment second; low confidence falls back (`docs/speech-design-2026-12-20.md`) |
| Typography and wiring (2026-12-21) | Caption exits, text treatments, motion paths, face-follow; ten disconnected parts connected | New options are library data; a feature counts as built only when a live run reaches it (`docs/typography-2026-12-21.md`, `docs/wiring-audit-2026-12-21.md`) |
| Art direction and large words (2026-12-24 to 12-26) | Six mood axes measured per video choose faces, entrances, exits, ink, accent, caption motion and transitions; reading time for designed text; stronger hero words; as many large words as the scene asks (2026-12-26) | Different videos were coming out alike because looks were picked from short lists. Nearness on measured axes replaces the lists, and a new option joins by stating its `feel` (`docs/art-direction-2026-12-24.md`) |

Resolved from Revision 10's open list: typed transitions. Still open: a watched draft with art direction on, the
creator's ratings, hand-safe zoom, the matte's table edge, generated inserts (tier 4), the sparse vision pass, stems
correcting `music_bed`, reading a reference's on-screen words, Hindi captions, Phase 20.
