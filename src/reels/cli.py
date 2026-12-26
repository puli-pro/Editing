"""The `reels` command line.

Every command from the plan is registered now, so `reels --help` shows the whole
workflow. Commands that a later phase builds print that phase and exit with code 2,
which tells Claude Code (and you) the step does not exist yet rather than failing silently.
"""

from __future__ import annotations

import argparse
import sys

from reels import __version__

EXIT_NOT_BUILT = 2
BUILT = {"ingest", "plan validate", "approve", "render", "qa", "sheet", "insert", "cutout",
         "prosody", "story", "semantics", "phrases", "speech", "eyes", "hands", "visuals", "pacing", "layouts", "style", "sound", "assets", "refs analyze", "refs sheet", "refs aggregate", "refs promote", "refs extract", "refs atomize"}

# command name -> (phase that builds it, one-line help)
PLANNED: dict[str, tuple[int, str]] = {
    "ingest": (1, "Probe, speech audio, words.json, silences, face boxes, takes_packed.md"),
    "plan validate": (1, "Check edit_plan.json against the schema"),
    "approve": (1, "Hash edit_plan.json into approved.json (you run this, never Claude)"),
    "render": (1, "One-pass FFmpeg render: --draft is always allowed, --final needs approval"),
    "qa": (3, "Check the latest render: spec, loudness, safe zone, captions over faces, caption sync"),
    "sheet": (3, "Rebuild qa/sheet.jpg for the latest render (reels qa also writes it)"),
    "refs analyze": (5, "Measure a reference reel: cuts, pacing, beats, palette, caption regions"),
    "refs sheet": (5, "Cut-triplet contact sheet for one reference reel"),
    "refs aggregate": (5, "Combine technique cards into library/patterns.md"),
    "refs promote": (5, "Draft preset from one reference's measurements and card (you approve it)"),
    "refs extract": (9, "Add a reference's measured and judged evidence to the technique library"),
    "refs atomize": (12, "Extract a reference's creative atoms (recipes) into library/recipes/<ref-id>.json"),
    "insert": (5, "Render one HyperFrames insert, card or device (template and data from the plan entry)"),
    "cutout": (7, "Windowed background matte (RVM on GPU, MediaPipe fallback)"),
}


def _not_built(name: str) -> int:
    phase, _ = PLANNED[name]
    print(f"`reels {name}` is built in Phase {phase}. See docs/phases.md.", file=sys.stderr)
    return EXIT_NOT_BUILT


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reels",
        description="Raw talking-head takes in, a finished 9:16 reel out. You approve every final render.",
    )
    parser.add_argument("--version", action="version", version=f"reels {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="<command>")

    doctor = sub.add_parser("doctor", help="Check this machine and write .platform.json")
    doctor.add_argument("--json", action="store_true", help="Print the report as JSON")
    doctor.add_argument("--no-write", action="store_true", help="Do not write .platform.json")

    def slug_cmd(name: str, phase_help: str) -> argparse.ArgumentParser:
        p = sub.add_parser(name, help=phase_help if name in BUILT else f"[Phase {PLANNED[name][0]}] {phase_help}")
        p.add_argument("slug", help="Project folder name under projects/")
        return p

    cap = sub.add_parser("captions", help="List every caption word with ID, confidence and flags (for fixes); "
                                          "--formats previews Telugu, Mix and Tenglish side by side for choosing")
    cap.add_argument("slug")
    cap.add_argument("--formats", action="store_true",
                     help="preview the reel's captions in every format of its speech, to choose the one the video uses "
                          "(analysis/caption_formats.md)")
    cap.add_argument("--set", dest="set_format", default=None,
                     help="save caption_mode in brief.yaml (tenglish | te-mixed | te-script | english; "
                          "aliases: mix, telugu, roman)")
    cr = sub.add_parser("creative", help="The creative library: fonts, transitions and caption motions (list, check, "
                                         "add-font)")
    cr.add_argument("action", choices=["list", "check", "add-font"])
    cr.add_argument("font_id", nargs="?", help="add-font: the Fontsource id, e.g. bebas-neue")
    cr.add_argument("--ffmpeg", action="store_true", help="check: also build every transition through FFmpeg")
    cr.add_argument("--subset", default="latin", help="add-font: latin or telugu")
    cr.add_argument("--weight", type=int, default=400)
    cr.add_argument("--style", default="normal", choices=["normal", "italic"])
    cr.add_argument("--roles", default="key", help="add-font: comma list of body, key, punch, hook, note")
    cr.add_argument("--mood", default="", help="add-font: comma list, e.g. bold,energetic")
    cr.add_argument("--dry-run", action="store_true")
    cl = sub.add_parser("clean", help="Delete old drafts, work folders and QA test files")
    cl.add_argument("slug")
    cl.add_argument("--keep", type=int, default=2, help="Newest drafts to keep (default 2)")
    cl.add_argument("--dry-run", action="store_true")
    cl.add_argument("--cache", action="store_true", help="Also empty the insert render cache (inserts/.cache)")
    ref = sub.add_parser("reference", help="Corrected transcript for real accuracy numbers")
    ref.add_argument("action", choices=["init", "score"])
    ref.add_argument("slug")
    new = sub.add_parser("new", help="Create projects/<slug>/ from the template")
    new.add_argument("slug")
    ingest = slug_cmd("ingest", PLANNED["ingest"][1])
    ingest.add_argument("--force", action="store_true", help="Redo even if the takes are unchanged")
    ingest.add_argument("--language", default=None,
                        help="Explicit speech_language saved to brief.yaml (te-en | te | tenglish | en | hi-en; "
                             "telugu, english, hindi and hinglish work too; anything else is refused)")
    ingest.add_argument("--caption-mode", default=None,
                        help="Explicit caption_mode saved to brief.yaml (tenglish | te-mixed | te-script | english)")
    ingest.add_argument("--no-prompt", action="store_true",
                        help="Never prompt interactively when language detection is uncertain")
    slug_cmd("approve", PLANNED["approve"][1])
    render = slug_cmd("render", PLANNED["render"][1])
    mode = render.add_mutually_exclusive_group(required=True)
    mode.add_argument("--draft", action="store_true")
    mode.add_argument("--final", action="store_true")
    render.add_argument("--segment-cache", action="store_true",
                        help="Draft only: reuse each unchanged segment's picture from renders/.segcache (a beat edit rebuilds only what changed)")
    render.add_argument("--audio", choices=("original", "separated"),
                        help="Draft only: hear this draft with the take's own audio or the separated voice + music "
                             "(`reels separate`), whatever the plan's audio.separation says")
    render.add_argument("--autoplace", action="store_true",
                        help="Move `source: auto` inserts to the free spot the face check finds (never touches hand-written inserts)")
    qa = slug_cmd("qa", PLANNED["qa"][1])
    qa.add_argument("--render", default=None, help="Render to check (default: final, else latest draft)")
    qa.add_argument("--fix", action="store_true", help="Patch mechanical problems and re-render the draft (max 2 loops)")
    qa.add_argument("--no-drift", action="store_true", help="Skip the re-transcription sync check (faster)")
    slug_cmd("sheet", PLANNED["sheet"][1])
    ins = slug_cmd("insert", PLANNED["insert"][1])
    ins.add_argument("id", help="Insert id (the plan's inserts[].id); output inserts/<id>.mov")
    ins.add_argument("--template", default=None, help="hyperframes/templates/<name> (default: the plan entry's template, else follow-cta)")
    ins.add_argument("--text", default=None, help="Text on the insert (default: the plan entry's text)")
    ins.add_argument("--data", default=None, help="device data as JSON, or @file.json (default: the plan entry's data)")
    ins.add_argument("--accent", default=None, help="Hex colour (default: the plan preset's accent)")
    ins.add_argument("--duration", type=float, default=None, help="Seconds (default: the plan's word window)")
    ins.add_argument("--compact", action="store_true", help="No icon, tighter padding: bigger words in a narrow gap")
    ins.add_argument("--number", default="", help="section-chip: the number shown (01, 02 ...)")
    ins.add_argument("--emph", default=None, help="hook-card: the one word set in the serif accent")
    ins.add_argument("--pip", action="store_true", help="cards: keep the speaker in a circle (also on when the plan sets pip)")
    ins.add_argument("--no-cache", action="store_true", help="Render again even if an identical insert is cached")
    cut = slug_cmd("cutout", PLANNED["cutout"][1])
    cut.add_argument("id", help="The plan's behind insert id")
    cut.add_argument("--engine", choices=["rvm", "mediapipe"], default=None, help="Override the plan's engine (compare)")
    cov = sub.add_parser("cover", help="Reels grid cover image: clearest face frame + the hook line")
    cov.add_argument("slug")
    cov.add_argument("--text", required=True, help="The hook line on the cover")
    cov.add_argument("--emph", default=None, help="One word in the serif accent")
    gold = sub.add_parser("golden", help="Fingerprint a reel's cuts, captions, graph, inserts and sound; check it is unchanged")
    gold.add_argument("action", choices=["snapshot", "check"])
    gold.add_argument("slug")
    sub.add_parser("lock", help="Write tools.lock.yaml: exact tools, packages, models and assets (doctor checks drift)")
    lk = sub.add_parser("look", help="Measure this footage's look: theme colours, halo, card paper, grade, vignette")
    lk.add_argument("slug")
    mom = sub.add_parser("moments", help="Report: moments (secret, reveal, question...) the words earn; plan build decides what is used")
    mom.add_argument("slug")
    prof = sub.add_parser("profile", help="Describe this video as signals (list? steps? close-up? flat light?)")
    prof.add_argument("slug")
    tq = sub.add_parser("techniques", help="Technique library: search, select a recipe for a video, check a plan")
    tq.add_argument("action", choices=["list", "search", "show", "validate", "index", "select", "check", "rate",
                                       "promote", "blueprint"])
    tq.add_argument("target", nargs="?", default="", help="search words, a technique id (show) or a slug (select, check)")
    tq.add_argument("--category", default=None)
    tq.add_argument("--status", default=None, choices=["proven", "built", "candidate"])
    tq.add_argument("--for", dest="for_slug", default=None, help="search: rank for this project's profile")
    tq.add_argument("--include-candidates", action="store_true", help="select: also consider unbuildable candidates")
    tq.add_argument("--good", default="", help="rate: technique ids that worked (comma-separated)")
    tq.add_argument("--bad", default="", help="rate: technique ids that did not")
    tq.add_argument("--recipe", choices=["good", "bad"], default=None,
                    help="rate: the combination as a whole looked coherent (good) or cluttered/clashing (bad)")
    tq.add_argument("--source", choices=["human", "review"], default="human",
                    help="rate: the creator's verdict or the frame review's checklist result")
    tq.add_argument("--note", default="", help="rate: why")
    rs = sub.add_parser("resources", help="Resources catalogue: tools, repos, licences and production rules (library/resources)")
    rs.add_argument("action", choices=["list", "search", "show", "rules", "validate"])
    rs.add_argument("target", nargs="?", default="", help="search words, a resource id (show) or a technique id (show)")
    rs.add_argument("--area", default=None, help="only resources for this area (colour, caption, qa...)")
    rs.add_argument("--use", default=None, choices=["reuse", "study", "external", "avoid"])
    rs.add_argument("--status", default=None,
                    choices=["adopted", "partial", "planned", "reference", "lead", "rejected", "enforced", "differs", "not_yet"])
    pbk = sub.add_parser("playbook", help="Suggest a format, three story spines, hooks and pacing for a video (library/playbook)")
    pbk.add_argument("target", help="a project slug, or 'validate', or 'show'")
    pbk.add_argument("what", nargs="?", default="",
                     help="show: formats, structures, hooks, pacing, cues or checklist")
    pbk.add_argument("--format", dest="fmt", default=None,
                     help="<slug>: fix this video's format (a formats.yaml id, or 'none' for no steering, or 'auto')")
    rc = sub.add_parser("recipes", help="Creative atoms from references: list, search, show, validate")
    rc.add_argument("action", choices=["list", "search", "show", "validate"])
    rc.add_argument("target", nargs="?", default="", help="search words or a recipe id (show)")
    rc.add_argument("--category", default=None)
    rc.add_argument("--reference", default=None, help="only recipes from this reference")
    rc.add_argument("--signal", default=None, help="only recipes that apply when this profile signal is present")
    rl = sub.add_parser("relations", help="Relation graph: build, validate, show one element, or compare two")
    rl.add_argument("action", choices=["build", "validate", "show", "between"])
    rl.add_argument("ids", nargs="*", help="show: one technique/recipe id; between: two technique ids")
    dev = sub.add_parser("devices", help="Report: editorial devices (chapters, props, UI demo, recap...) the words earn; plan build decides what is used")
    dev.add_argument("slug")
    af = sub.add_parser("asr-fix", help="Misheard English loanwords: apply the sure ones as word_overrides, ask the rest")
    af.add_argument("slug")
    af.add_argument("--apply", action="store_true", help="write the high-confidence fixes into edit_plan.json (marked auto)")
    bt = sub.add_parser("beats", help="Report: the Visual Plan read idea by idea (analysis/beats.md); plan build decides the pictures")
    bt.add_argument("slug")
    vs = sub.add_parser("visuals", help="Visual Plan: what the viewer sees for every idea of the story, with a pre-compose check")
    vs.add_argument("slug")
    vs.add_argument("--check", action="store_true", help="Exit 1 when the pre-compose check finds errors")
    vs.add_argument("--apply", action="store_true",
                    help="Write the pictures, persistent titles and caption emphasis into edit_plan.json as source:auto entries "
                         "(manual entries are never touched; nothing is rendered)")
    pc = sub.add_parser("pacing", help="Transition and zoom pacing from the clip's own energy: glide length, where the framing changes, cut rhythm")
    pc.add_argument("slug")
    pc.add_argument("--apply", action="store_true", help="Write zoom, transition and ramp_ms into edit_plan.json (segments marked pacing: manual are kept; the plan needs re-approval)")
    sy = sub.add_parser("style", help="The look of this reel from its content: preset, caption type, words and motion, rhythm, zoom cap and sound level, each with its reason (analysis/style.md)")
    sy.add_argument("slug")
    sy.add_argument("--apply", action="store_true", help="Write the style block (and the preset) into edit_plan.json; a plan marked style_source: manual is kept; the plan needs re-approval")
    sp = sub.add_parser("separate", help="Optional: split each take into voice and music (Demucs, isolated environment, "
                        "model fetched on first use); the render uses them only when the plan's audio.separation.use is true")
    sp.add_argument("slug")
    sp.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto",
                    help="auto: the GPU when it has room, otherwise the CPU")
    sp.add_argument("--force", action="store_true", help="Separate again even when the stems are up to date")
    sp.add_argument("--compare", action="store_true",
                    help="Also write analysis/stems/<take>/compare.wav: the same seconds original, then separated")
    sn = sub.add_parser("sound", help="What the render will do with the sound: take leveling, room tone, music dip, and every sound cue with its reason")
    sn.add_argument("slug")
    en = sub.add_parser("enhance", help="Measure scenes, colour, camera shake and sound per take; decide the colour correction "
                                        "and grade, the voice chain and mix, and stabilisation (analysis/enhance.md)")
    en.add_argument("slug")
    en.add_argument("--apply", action="store_true", help="Write the decisions into edit_plan.json's `enhance` block "
                                                         "(a block marked source: manual is kept; the plan needs re-approval)")
    en.add_argument("--force", action="store_true", help="Measure every take again even if its file has not changed")
    en.add_argument("--stills", action="store_true", help="Also write analysis/enhance_preview.jpg: before and after "
                                                          "stills of every scene the reel uses (no video is rendered)")
    en.add_argument("--update-approved", action="store_true", help="With --apply: also write into a plan that is "
                                                                   "approved (the approval then needs renewing)")
    rf = sub.add_parser("reframe", help="Plan the subject-keeping window of every segment for another aspect ratio "
                                        "(16:9, 1:1, 4:5, 9:16) with a still contact sheet; renders nothing")
    rf.add_argument("slug")
    rf.add_argument("--aspect", default="1:1", help="9:16, 4:5, 1:1 or 16:9 (any W:H)")
    lp = sub.add_parser("layouts", help="Planner-chosen layouts: where a large graphic makes the speaker step into a window, and the graphic fitted to the stage")
    lp.add_argument("slug")
    lp.add_argument("--apply", action="store_true", help="Write the layouts (source: auto) and fitted graphic slots into edit_plan.json (a creator's layout is kept; the plan needs re-approval)")
    asx = sub.add_parser("assets", help="List the B-roll, screen recordings and product shots a video can use")
    asx.add_argument("slug")
    asx.add_argument("--check", action="store_true", help="Exit 1 when an asset has problems")
    asx.add_argument("--fetch", action="store_true",
                     help="Download licence-safe stock (Pexels, Pixabay) for the Visual Plan's open B-roll requests; needs "
                          "visuals.allow_web_media: true in brief.yaml and PEXELS_API_KEY or PIXABAY_API_KEY in .env")
    asx.add_argument("--dry-run", action="store_true", help="With --fetch: show what would be searched, no network")
    asx.add_argument("--limit", type=int, default=None, help="With --fetch: at most this many requests")
    hd = sub.add_parser("hands", help="Find the speaker's hands (and which are gesturing) over the moments the reel keeps, so captions and graphics avoid them; CPU, cached in analysis/hands.json")
    hd.add_argument("slug")
    hd.add_argument("--force", action="store_true", help="Measure again even if the cache covers the plan")
    ey = sub.add_parser("eyes", help="Re-run face detection only (no speech-to-text) to add eye points to faces.json")
    ey.add_argument("slug")
    pr = sub.add_parser("prosody", help="How each word was said: loudness, pace, pauses, stress (analysis/prosody.json)")
    pr.add_argument("slug")
    st = sub.add_parser("story", help="Story Graph: what each stretch of speech is for (analysis/story.json)")
    st.add_argument("slug")
    st.add_argument("--check", action="store_true", help="Validate the story.json Claude edited; write nothing")
    st.add_argument("--redraft", action="store_true", help="Overwrite story.json with a fresh draft (loses edits)")
    ph = sub.add_parser("phrases", help="Phrase Map: speech as breath groups, each with the hero word it turns on, its form and feeling (analysis/phrases.json)")
    ph.add_argument("slug")
    ph.add_argument("--check", action="store_true", help="Validate the phrases.json Claude reviewed; write nothing")
    ph.add_argument("--redraft", action="store_true", help="Overwrite a reviewed phrases.json with a fresh draft")
    sp = sub.add_parser("speech", help="Speech Design: each phrase's type, size and place (lockups off the face), or the caption band, with reasons")
    sp.add_argument("slug")
    sp.add_argument("--apply", action="store_true", help="Write the speech_design block and its lockup inserts (source: speech) into edit_plan.json")
    se = sub.add_parser("semantics", help="What each idea means (UI steps, codes, things, stock query): analysis/semantics.json, read before keywords")
    se.add_argument("slug")
    se.add_argument("--check", action="store_true", help="Validate the semantics.json Claude reviewed; write nothing")
    se.add_argument("--redraft", action="store_true", help="Overwrite semantics.json with a fresh draft (loses edits)")
    se.add_argument("--model", nargs="?", const="auto", default=None, choices=("auto", "claude", "gemini"),
                    help="Draft with a model from the transcript: claude (anthropic package + ANTHROPIC_API_KEY) or "
                         "gemini (google-genai package + GEMINI_API_KEY). Bare --model uses REELS_MEANING_PROVIDER "
                         "from .env, else whichever key is set. `uv sync --all-extras` installs both packages")
    learn = sub.add_parser("learn", help="Record what you corrected: plan changes, caption fixes, QA patches")
    learn.add_argument("slug")
    learn.add_argument("--dry-run", action="store_true", help="Show the corrections without updating the glossary")
    setup = sub.add_parser("setup", help="Fetch optional models into models/ (gitignored)")
    setup.add_argument("--hands", action="store_true", help="MediaPipe hand landmarker from the pinned Hugging Face revision (Apache-2.0, 7.8 MB, sha256 checked)")
    setup.add_argument("--cutout", action="store_true", help="RVM (GPL-3.0, models/ only) + MediaPipe segmenter")
    setup.add_argument("--sfx-kit", metavar="PATH", default=None,
                       help="Install wyzowl/sfx-kit (CC0) from a local clone into sfx/wyzowl/ (WAVs gitignored; sha256 checked)")
    setup.add_argument("--sfx-commit", default=None, help="Commit of that clone, recorded in sfx/wyzowl/kit.lock.json")

    # The autonomy layer (docs/autonomy-architecture-2026-12-18.md): observe, act on safe steps, remember, learn.
    sts = sub.add_parser("status", help="What needs attention in every project: why, who owns it (auto, Claude, you) and the exact next command")
    sts.add_argument("slug", nargs="?")
    sts.add_argument("--json", action="store_true", help="Every item as JSON (for a session or a script)")
    sts.add_argument("--limit", type=int, default=None)
    nx = sub.add_parser("next", help="Run the safe next steps for a project (ingest, plan build, qa) until a gate; never renders or approves")
    nx.add_argument("slug")
    nx.add_argument("--dry-run", action="store_true", help="Say what would run, run nothing")
    nx.add_argument("--max-steps", type=int, default=5)
    wt = sub.add_parser("watch", help="Every project: run the safe next steps, then list what waits for Claude or you; --every keeps watching")
    wt.add_argument("--every", type=int, default=None, metavar="SECONDS", help="Repeat every SECONDS (at least 60) instead of once")
    wt.add_argument("--max-steps", type=int, default=10)
    jr = sub.add_parser("journal", help="What ran: one line per command with result, seconds and error (logs/journal.jsonl)")
    jr.add_argument("slug", nargs="?")
    jr.add_argument("--last", type=int, default=20)
    jr.add_argument("--failed", action="store_true", help="Only runs that failed")
    sub.add_parser("insights", help="Across every video: recurring capability gaps and QA findings, failing or slow steps, learning debt (logs/insights.md)")
    plan = sub.add_parser("plan", help="Edit plan tools")
    plan_sub = plan.add_subparsers(dest="plan_command", metavar="<plan command>", required=True)
    pv = plan_sub.add_parser("validate", help=PLANNED["plan validate"][1])
    pv.add_argument("slug")
    pb = plan_sub.add_parser("build", help="Run the planners in a fixed order until the plan stops changing (renders nothing)")
    pb.add_argument("slug")

    asr = sub.add_parser("asr", help="Speech-to-text: transcribe and benchmark engines (Phase 0)")
    asr_sub = asr.add_subparsers(dest="asr_command", metavar="<asr command>", required=True)
    for name, text in (("bench", "Time an engine and record peak GPU memory"),
                       ("transcribe", "Write an engine-neutral words.json")):
        ap = asr_sub.add_parser(name, help=text)
        ap.add_argument("audio", help="Audio or video file")
        ap.add_argument("--engine", default="faster-whisper")
        ap.add_argument("--model", default=None, help="Engine model name (default: engine's own)")
        ap.add_argument("--device", default=None, choices=["cuda", "cpu"])
        ap.add_argument("--compute-type", default=None, help="faster-whisper: int8_float16, float16, int8")
        ap.add_argument("--language", default=None, help="te, en, or omit to auto-detect")
        ap.add_argument("--batched", action="store_true", help="faster-whisper: VAD chunks decoded separately")
        ap.add_argument("--chunk-length", type=int, default=None, help="faster-whisper batched: max chunk seconds")
        ap.add_argument("--windowed", action="store_true", help="faster-whisper: overlapping fixed windows, stitched")
        ap.add_argument("--snap", action="store_true", help="Snap word edges to the audio at pauses (as ingest does)")
        if name == "transcribe":
            ap.add_argument("--out", required=True, help="Path of the words.json to write")

    refs = sub.add_parser("refs", help="Reference Intelligence tools")
    refs_sub = refs.add_subparsers(dest="refs_command", metavar="<refs command>", required=True)
    for name in ("analyze", "sheet"):
        rp = refs_sub.add_parser(name, help=PLANNED["refs " + name][1])
        rp.add_argument("ref_id", help="Folder name under refs/")
    refs_sub.add_parser("aggregate", help=PLANNED["refs aggregate"][1])
    ex = refs_sub.add_parser("extract", help=PLANNED["refs extract"][1])
    ex.add_argument("ref_id")
    at = refs_sub.add_parser("atomize", help=PLANNED["refs atomize"][1])
    at.add_argument("ref_id")
    pr = refs_sub.add_parser("promote", help=PLANNED["refs promote"][1])
    pr.add_argument("ref_id")
    pr.add_argument("--name", required=True, help="New preset name (never overwrites)")

    return parser


def _asr(args: argparse.Namespace) -> int:
    import json
    from pathlib import Path

    audio = Path(args.audio)
    if not audio.is_file():
        print(f"No such file: {audio}", file=sys.stderr)
        return 1
    kwargs = {"model": args.model, "device": args.device, "compute_type": args.compute_type,
              "batched": args.batched or None, "chunk_length": args.chunk_length,
              "windowed": args.windowed or None}
    if args.asr_command == "bench":
        from reels.asr.bench import run_bench

        print(json.dumps(run_bench(audio, args.engine, args.language, **kwargs), indent=2, ensure_ascii=False))
        return 0

    from reels.asr import registry

    engine = registry.create(args.engine, **kwargs)
    transcript = engine.transcribe(audio, args.language)
    engine.unload()
    if args.snap:
        from reels.asr.refine import silent_spans, snap_words

        transcript.words, moved = snap_words(transcript.words, silent_spans(audio))
        transcript.word_timestamps = "native+snapped"
        print(f"Snapped {moved} word edges to the audio")
    path = transcript.write(Path(args.out))
    print(f"Wrote {len(transcript.words)} words to {path}")
    return 0


def _phase1(args: argparse.Namespace) -> int:
    from reels.ff import FFmpegError
    from reels.plan.approval import ApprovalError
    from reels.plan.qa_patch import PatchError
    from reels.project import ProjectError

    try:
        if args.command == "new":
            return _new(args.slug)
        if args.command == "ingest":
            from reels.ingest.run import run_ingest

            run_ingest(args.slug, force=args.force, language=args.language,
                       caption_mode=args.caption_mode, interactive=not args.no_prompt)
            return 0
        if args.command == "plan":
            return _plan_build(args.slug) if args.plan_command == "build" else _plan_validate(args.slug)
        if args.command == "approve":
            return _approve(args.slug)
        if args.command == "render":
            from reels.render.run import run_render

            from reels.render.run import InsertsOnFaces

            try:
                run_render(args.slug, final=args.final, segment_cache=True if args.segment_cache else None,
                           audio=args.audio)
            except InsertsOnFaces as exc:
                if not args.autoplace:
                    raise
                from reels.plan.visuals_apply import autoplace

                done, left = autoplace(__import__("reels.project", fromlist=["Project"]).Project.open(args.slug), exc.fixes)
                for line in done:
                    print(f"autoplace: {line}")
                if left:
                    raise ProjectError(f"hand-written inserts still on a face (not moved): {', '.join(left)}\n{exc}")
                run_render(args.slug, final=args.final, segment_cache=True if args.segment_cache else None,
                           audio=args.audio)
            return 0
    except (ProjectError, ApprovalError, FFmpegError, PatchError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 1


def _sheet(slug: str) -> int:
    from reels.ff import FFmpegError
    from reels.project import ProjectError
    from reels.qa.run import rebuild_sheet

    try:
        print(f"Wrote {rebuild_sheet(slug)}")
    except (ProjectError, FileNotFoundError, FFmpegError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


def _qa(args: argparse.Namespace) -> int:
    from pathlib import Path

    from reels.plan.qa_patch import PatchError
    from reels.project import ProjectError
    from reels.qa.run import run_checks, run_fix_loop

    try:
        if args.fix:
            report = run_fix_loop(args.slug, drift=not args.no_drift)
        else:
            report = run_checks(args.slug, Path(args.render) if args.render else None, drift=not args.no_drift)
    except (ProjectError, FileNotFoundError, PatchError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    marks = {"pass": "ok  ", "warn": "WARN", "fail": "FAIL"}
    for f in report["findings"]:
        if f["level"] != "pass" or f["check"] in ("loudness", "caption sync", "safe zone", "face overlap", "insert on face", "sfx timing", "retention", "behind text"):
            print(f"  {marks[f['level']]}  {f['check']:<13} {f['message']}")
    if report.get("qa_patch"):
        print(f"  patch in effect: { {k: v for k, v in report['qa_patch'].items() if k not in ('reasons', 'plan_sha256')} }")
    rel = report.get("release") or {}
    if rel.get("status") and rel["status"] != "unknown":
        sev = {}
        for x in rel.get("blockers") or []:
            sev[x["severity"]] = sev.get(x["severity"], 0) + 1
        print(f"  release: {rel['status'].replace('_', ' ')}"
              + (f" ({', '.join(f'{n} {k}' for k, n in sev.items())} failing)" if sev else "")
              + (f"; still for human eyes: {', '.join(h['id'] for h in rel.get('human') or [] if h['severity'] == 'blocker')}"
                 if any(h["severity"] == "blocker" for h in rel.get("human") or []) else ""))
    print(f"{'PASS' if report['pass'] else 'FAIL'}  report: {Path(report['render']).parent.parent.parent / 'qa' / 'qa_report.json'}"
          f"  sheet: {report.get('sheet')}")
    return 0 if report["pass"] else 1


def _creative(args: argparse.Namespace) -> int:
    from reels import creative

    if args.action == "list":
        print(creative.listing())
        return 0
    if args.action == "check":
        errs = creative.check(ffmpeg=args.ffmpeg)
        for e in errs:
            print(f"error: {e}")
        print(f"creative library: {len(errs)} problem(s)" + (" (transitions built through FFmpeg)" if args.ffmpeg else ""))
        return 1 if errs else 0
    if not args.font_id:
        print("add-font needs a Fontsource id, e.g. `reels creative add-font bebas-neue --roles hook,punch`")
        return 2
    script = "telugu" if args.subset == "telugu" else "latin"
    try:
        done = creative.add_font(args.font_id, subset=args.subset, weight=args.weight, style=args.style, script=script,
                                 roles=[r.strip() for r in args.roles.split(",") if r.strip()],
                                 mood=[m.strip() for m in args.mood.split(",") if m.strip()], dry_run=args.dry_run)
    except Exception as exc:
        print(f"error: {exc}")
        return 1
    print("\n".join(done))
    return 0


def _maintain(args: argparse.Namespace) -> int:
    from reels.project import ProjectError

    try:
        if args.command == "captions" and getattr(args, "set_format", None):
            from reels.plan.schema import CAPTION_MODES
            from reels.project import Project
            from reels.render.caption_formats import canonical

            mode = canonical(args.set_format)
            if mode not in CAPTION_MODES:
                raise ProjectError(f"caption format {args.set_format!r} must be one of {', '.join(CAPTION_MODES)} "
                                   "(aliases: telugu, mix, roman)")
            proj = Project.open(args.slug)
            proj.set_brief_fields(caption_mode=mode)
            print(f"Saved caption_mode: {mode} in {proj.root / 'brief.yaml'}")
        elif args.command == "captions" and getattr(args, "formats", False):
            from reels.plan.captions_review import formats_report

            out = formats_report(args.slug)
            print(out.read_text(encoding="utf-8"))
            print(f"Written to {out}")
        elif args.command == "captions":
            from reels.plan.captions_review import review

            out = review(args.slug)
            print(out.read_text(encoding="utf-8"))
            print(f"Written to {out}")
        elif args.command == "clean":
            from reels.maintain import clean

            doomed, freed = clean(args.slug, keep=args.keep, dry_run=args.dry_run)
            verb = "Would delete" if args.dry_run else "Deleted"
            print(f"{verb} {len(doomed)} item(s), {freed / 1e6:.1f} MB")
            if args.cache:
                from reels.project import Project
                from reels.render.insert_cache import cache_dir, clear

                if args.dry_run:
                    n = sum(1 for _ in cache_dir(Project.open(args.slug).root).glob("*.mov")) if cache_dir(Project.open(args.slug).root).exists() else 0
                    print(f"Would empty the insert cache ({n} overlay file(s) plus cards)")
                else:
                    n, freed_c = clear(Project.open(args.slug).root)
                    print(f"Emptied the insert cache: {n} render(s), {freed_c / 1e6:.1f} MB")
                    from reels.render.segment_cache import clear as clear_segments

                    n, freed_c = clear_segments(Project.open(args.slug).root)
                    print(f"Emptied the draft segment cache: {n} clip(s), {freed_c / 1e6:.1f} MB")
        elif args.action == "init":
            from reels.maintain import reference_init

            print(f"Wrote {reference_init(args.slug)}. Correct it line by line, then run "
                  f"`uv run reels reference score {args.slug}`.")
        else:
            from reels.maintain import reference_score

            r = reference_score(args.slug)
            print(f"{r['engine']} {r['model']} ({r['mode']}): WER {r['wer']:.1%}, CER {r['cer']:.1%} "
                  f"({r['transcript_words']} words vs {r['reference_words']} in the reference)")
    except (ProjectError, FileNotFoundError, FileExistsError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


def _new(slug: str) -> int:
    import re
    import shutil

    from reels.paths import find_repo_root

    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,60}", slug):
        print("error: use a short lowercase slug like `morning-routine` (letters, digits, hyphens)", file=sys.stderr)
        return 1
    repo = find_repo_root()
    dest = repo / "projects" / slug
    if dest.exists():
        print(f"error: {dest} already exists", file=sys.stderr)
        return 1
    shutil.copytree(repo / "projects" / "_template", dest)
    (dest / "raw").mkdir(exist_ok=True)
    print(f"Created {dest}")
    print("  1. Put your takes in raw/")
    print("  2. Fill in brief.yaml")
    print(f"  3. uv run reels ingest {slug}")
    return 0


def _summary(result, plan: dict) -> dict:
    return {
        "segments": len(result.segments),
        "duration": round(result.duration, 2),
        "platform": plan.get("platform"),
        "lines": [f"{s.id:>10}  {s.source}  {s.start:7.2f}-{s.end:7.2f}  zoom {s.zoom:<4}  {s.text}"
                  for s in result.segments],
    }


def _plan_validate(slug: str) -> int:
    from reels.plan.load import load_and_validate
    from reels.project import Project

    from reels.learn.history import snapshot

    project = Project.open(slug)
    snapshot(project.root, "validate")
    plan, result, _, _ = load_and_validate(project)
    for line in _summary(result, plan)["lines"]:
        print(line)
    print(f"total {result.duration:.2f} s in {len(result.segments)} segments")
    for w in result.warnings:
        print(f"warning: {w}")
    for e in result.errors:
        print(f"error: {e}")
    print("plan is valid" if result.ok else f"plan has {len(result.errors)} error(s)")
    return 0 if result.ok else 1


def _plan_build(slug: str) -> int:
    from reels.plan.build import build
    from reels.project import Project

    project = Project.open(slug)
    try:
        out = build(project, main)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if not out["converged"]:
        print(f"error: the planners did not settle after {out['rounds']} round(s); the plan is left as the last round made it",
              file=sys.stderr)
        return 1
    print(f"Plan settled after {out['rounds']} round(s). Nothing was rendered; new graphics need `reels insert`, "
          "and the plan needs your approval.")
    return 0


def _approve(slug: str) -> int:
    import json

    from reels.plan.approval import approve
    from reels.plan.load import load_and_validate
    from reels.project import Project

    project = Project.open(slug)
    plan, result, _, _ = load_and_validate(project)
    if not result.ok:
        print("error: the plan has errors; run `uv run reels plan validate` first", file=sys.stderr)
        return 1
    if plan.get("preset") in (None, "", "auto"):
        print("error: the plan's look is not decided (preset auto); run `uv run reels style <slug> --apply` first",
              file=sys.stderr)
        return 1
    from reels.paths import find_repo_root

    preset_path =find_repo_root() / "presets" / f"{plan.get('preset')}.yaml"
    from reels.plan.fingerprints import render_inputs

    on_disk = json.loads(project.plan_path.read_text(encoding="utf-8"))
    approve(project.plan_path, project.approved_path, _summary(result, plan), preset_path=preset_path,
            inputs=render_inputs(project, on_disk))
    print(f"Approved. Final render: uv run reels render {slug} --final")
    return 0


def _moments(args: argparse.Namespace) -> int:
    from reels.plan.load import load_and_validate, load_words
    from reels.plan.moments import library, suggest
    from reels.project import Project, ProjectError

    try:
        project = Project.open(args.slug)
        _, result, _, _ = load_and_validate(project)
    except ProjectError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    lib = library()
    import json as _json

    from reels.plan.schema import overrides_map
    from reels.render.run import _glossary

    plan = _json.loads(project.plan_path.read_text(encoding="utf-8"))
    cands = suggest(load_words(project), result.segments, lib, overrides_map(plan), _glossary(project))
    from reels.plan.engine import Engine

    engine = Engine.for_project(project)
    dropped = [c for c in cands if not engine.allows("moment", c["type"])]
    cands = [c for c in cands if c not in dropped]
    for c in dropped:
        print(f"not suggested, {c['type']} at {c['from_word']}: {engine.judge('moment', c['type'])[2]}")
    lines = [f"# Moment suggestions: {args.slug}", "",
             "Candidates from cue words and questions. Choose the few that carry the reel (a moment a minute is plenty),",
             "then add them to edit_plan.json `moments` with a reason. Recipes: library/moments.yaml.", ""]
    for c in cands:
        lines.append(f"- {c['type']:<9} {c['from_word']}..{c['to_word']}  cue '{c['cue']}': {c['text']}"
                     f"   ({lib[c['type']].get('intent', '')})")
    if not cands:
        lines.append("- none found; the reel may still have moments only a listener can hear: judge from the transcript")
    out = project.analysis / "moments_suggested.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[4:]))
    print(f"Written to {out}")
    return 0


def _asr_fix(args: argparse.Namespace) -> int:
    import json as _json

    from reels.plan.asr_fix import propose
    from reels.plan.load import load_and_validate, load_words
    from reels.plan.schema import caption_mode
    from reels.project import Project, ProjectError
    from reels.render.run import _glossary

    try:
        project = Project.open(args.slug)
        _, result, _, _ = load_and_validate(project)
    except ProjectError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    plan = _json.loads(project.plan_path.read_text(encoding="utf-8"))
    brief = project.brief()
    mode = caption_mode(plan, project.speech_language(), brief.get("caption_mode"))
    kept = [wid for s in result.segments for wid in s.word_ids]
    fixes = propose(load_words(project), kept, plan.get("word_overrides") or {}, _glossary(project))
    # In te-script captions an English spelling would change the script; there every fix is a question.
    if mode == "te-script":
        for f in fixes:
            f["level"] = "ask"
    auto = [f for f in fixes if f["level"] == "auto"]
    ask = [f for f in fixes if f["level"] == "ask"]
    lines = [f"# ASR near misses: {args.slug}", "",
             f"Caption mode {mode}. Auto fixes are applied as word_overrides marked \"auto\" (veto any by deleting it);",
             "the rest need the creator's answer before the draft.", "", "## Applied automatically" if args.apply else "## Sure (apply with --apply)", ""]
    from reels.plan.inserts import output_times

    reel_t = output_times(result.segments, load_words(project))

    def clock(s: float) -> str:
        return f"{int(s // 60):02d}:{s % 60:05.2f}"

    def row(f: dict, question: bool) -> str:
        t = reel_t.get(f["id"], (f["source_s"], 0))[0]
        pick = f"**{f['text']}** or {f['runner_up']}?" if question else f"**{f['text']}** (next best {f['runner_up']})"
        return (f"| {clock(t)} | {f['source']} {clock(f['source_s'])} | {f['id']} | {f['was']} | {pick} | "
                f"{f['score']} | {f['context']} |")

    head = ["| reel time | source time | word | heard | fix | score | said around it |", "|---|---|---|---|---|---|---|"]
    lines += (head + [row(f, False) for f in auto]) if auto else ["- none"]
    lines += ["", "## Please confirm", ""]
    lines += (head + [row(f, True) for f in ask]) if ask else ["- none"]
    if args.apply and auto:
        wo = plan.setdefault("word_overrides", {})
        for f in auto:
            wo[f["id"]] = {"text": f["text"], "was": f["was"], "auto": True}
        project.plan_path.write_text(_json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        lines += ["", f"{len(auto)} fix(es) written to edit_plan.json word_overrides."]
    out = project.analysis / "asr_fixes.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"Written to {out}")
    return 0


def _beats(args: argparse.Namespace) -> int:
    """The Visual Plan as a beat script: one planner, so `beats` and `visuals` can no longer disagree."""
    args.view, args.apply, args.check = "beats", False, False
    return _visuals(args)


def _assets(args: argparse.Namespace) -> int:
    from reels.plan.assets import load
    from reels.project import Project, ProjectError

    if getattr(args, "fetch", False):
        from reels.plan import fetch as fx

        try:
            project = Project.open(args.slug)
        except ProjectError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        res = fx.fetch(project, dry_run=args.dry_run, limit=args.limit)
        if res["refused"]:
            print(f"error: {res['refused']}", file=sys.stderr)
            return 1
        for sk in res["skipped"]:
            print(f"skipped {sk['node']} ({sk['query']!r}): {sk['why']}")
        if not args.dry_run:
            print(f"fetched {len(res['fetched'])} clip(s) into projects/{args.slug}/assets/stock/; "
                  "run `reels plan build` (or `reels visuals --apply`) to place them")
        return 0
    try:
        found = load(Project.open(args.slug))
    except ProjectError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if not found:
        print("no assets yet: put files with a sidecar .json in assets/ (shared) or projects/<slug>/assets/ (see assets/README.md)")
        return 0
    bad = 0
    for a in found:
        dur = f"{a.duration_s:.1f} s" if a.duration_s else "still"
        print(f"{a.id:48} {a.kind:17} {dur:>8}  tags: {', '.join(a.tags) or '-'}")
        for p in a.problems:
            bad += 1
            print(f"    PROBLEM: {p}")
    return 1 if (bad and args.check) else 0


def _hands(args: argparse.Namespace) -> int:
    import json as _json

    from reels.ingest import hands as hd
    from reels.plan.load import load_and_validate
    from reels.project import Project, ProjectError

    try:
        project = Project.open(args.slug)
        _, result, _, _ = load_and_validate(project)
        probes = project.read_json(project.analysis / "probe.json")
        hd.ensure_model()
    except (ProjectError, OSError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    cache = hd.load(project.root)
    want: dict[str, list] = {}
    for s in result.segments:
        want.setdefault(s.source, []).append((s.start, s.end))
    for name, spans in want.items():
        ranges = hd.merge_ranges(spans)
        src = project.raw / name
        old = cache.get(name)
        if not args.force and hd.fresh(old, src, ranges):
            print(f"{name}: cached ({len(old['samples'])} sightings over {len(old['ranges'])} stretch(es)); nothing to do")
            continue
        p = probes[name]
        new = hd.detect_hands(src, p["width"], p["height"], ranges)
        if not new.get("available"):
            print(f"{name}: {new.get('reason')}", file=sys.stderr)
            return 1
        if old and old.get("model") == new["model"] and old.get("size") == src.stat().st_size and not args.force:
            keep = [s for s in old["samples"] if not any(a <= s["t"] <= b for a, b in ranges)]
            new["samples"] = sorted(keep + new["samples"], key=lambda s: s["t"])
            new["ranges"] = [list(r) for r in hd.merge_ranges([tuple(r) for r in old["ranges"] + new["ranges"]], pad=0.0)]
        new["size"] = src.stat().st_size
        cache[name] = new
        print(f"{name}: {len(new['samples'])} sighting(s) of hands over {sum(b - a for a, b in ranges):.1f} s kept; "
              f"{hd.activity(new['samples']):.0%} of them gesturing")
    hd.path_for(project.root).write_text(_json.dumps(cache, indent=1) + "\n", encoding="utf-8")
    print("Written analysis/hands.json. Captions and automatic graphics now avoid the hands (gesturing ones first).")
    return 0


def _separate(args: argparse.Namespace) -> int:
    """Optional voice / music separation (reels.audio.separate). Never part of plan build or the autopilot."""
    import json as _json

    from reels.audio import separate as sep
    from reels.plan.load import load_words
    from reels.project import Project, ProjectError

    try:
        project = Project.open(args.slug)
    except ProjectError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    try:
        words = load_words(project)
    except ProjectError:
        words = []         # not ingested yet: the stems still work; ducking then follows the voice stem
        print("note: no transcript yet, so the speech measurements are skipped and ducking follows the voice stem")
    probes = project.read_json(project.analysis / "probe.json") if (project.analysis / "probe.json").exists() else {}
    takes = sorted(probes) or sorted(p.name for p in project.sources())
    plan = project.read_json(project.plan_path) if project.plan_path.exists() else {}
    c = sep.controls(plan.get("audio") if isinstance(plan.get("audio"), dict) else {})
    failed = 0
    for take in takes:
        try:
            r = sep.separate_take(project, take, words, device=args.device, force=args.force)
        except (sep.SeparationError, OSError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            failed += 1
            continue
        if not r.get("cached"):
            q = r.get("quality") or {}
            sync = ", ".join(f"{w['lag_ms']} ms" for w in r.get("sync") or []) or "not measured"
            print(f"{take}: {r.get('device')} ({r.get('device_reason')}), {r.get('seconds')} s for {r.get('input_s')} s "
                  f"(x{r.get('realtime_factor')}), model load {r.get('model_load_s')} s, RAM peak {r.get('ram_peak_mib', '?')} MiB"
                  + (f", VRAM peak {r['vram_peak_mib']} MiB" if r.get("vram_peak_mib") else "")
                  + (f"; {r['fallback']}" if r.get("fallback") else ""))
            print(f"  split rebuilds the take to {q.get('reconstruction_snr_db')} dB; voice over music under speech "
                  f"{q.get('voice_over_music_db')} dB; voice left in pauses {q.get('voice_leak_in_pauses_db')} dB "
                  f"against the music; sync {sync}")
            print(f"  {r.get('verdict')}")
        if args.compare:
            print(f"  compare: {sep.compare(project, take, words, c)}")
    print(f"Stems in {sep.stems_root(project)}. The render keeps the original audio until edit_plan.json has "
          f"\"audio\": {{\"separation\": {{\"use\": true}}}} (re-approval), or for a draft: "
          f"`uv run reels render {args.slug} --draft --audio separated`.")
    return 1 if failed else 0


def _enhance(args: argparse.Namespace) -> int:
    from reels.enhance.run import run as run_enhance
    from reels.project import ProjectError

    try:
        out = run_enhance(args.slug, apply=args.apply, force=args.force, stills=args.stills,
                          update_approved=getattr(args, "update_approved", False))
    except (ProjectError, FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    for line in out["lines"]:
        print(line)
    print(f"Wrote projects/{args.slug}/analysis/enhance.md" + (f" and {out['preview']}" if out.get("preview") else ""))
    if args.apply:
        print("edit_plan.json enhance block " + ("updated (re-approval needed)" if out.get("changed") else
              "held: the plan is approved (--update-approved writes it)" if out.get("held") else "unchanged"))
    return 0


def _reframe(args: argparse.Namespace) -> int:
    from reels.enhance import reframe
    from reels.project import Project, ProjectError

    try:
        project = Project.open(args.slug)
        doc = reframe.plan(project, args.aspect)
    except (ProjectError, FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    for s in doc["segments"]:
        kept = f"{s['kept']:.0%} of the subject" if s.get("kept") is not None else "no subject"
        print(f"{s['id']:12} {s['w']}x{s['h']} at {s['x']},{s['y']}  {kept}  {s['how']}")
    shot = reframe.sheet(project, doc)
    name = args.aspect.replace(":", "x")
    print(f"Wrote projects/{args.slug}/analysis/reframe_{name}.json" + (f" and {shot}" if shot else ""))
    if doc.get("subject_kept_min") is not None and doc["subject_kept_min"] < 0.8:
        print(f"note: in the tightest segment only {doc['subject_kept_min']:.0%} of the head and shoulders fit {args.aspect}")
    if doc.get("pad_suggested"):
        print(f"suggest: fit: pad (the whole picture on a blurred fill) for {', '.join(doc['pad_suggested'])}: "
              f"a crop to {args.aspect} would cut the person")
    return 0


def _sound(args: argparse.Namespace) -> int:
    from reels.plan import sound
    from reels.plan.load import load_and_validate
    from reels.plan.prosody import by_id as pros_by_id
    from reels.plan.prosody import load as load_prosody
    from reels.project import Project, ProjectError

    try:
        project = Project.open(args.slug)
        plan, result, _, preset = load_and_validate(project)
    except ProjectError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    diag_path = project.analysis / "diagnostics.json"
    diag = project.read_json(diag_path) if diag_path.exists() else None
    audio = preset.get("audio") or {}
    plan_audio = plan.get("audio") if isinstance(plan.get("audio"), dict) else {}
    level_on = plan_audio.get("level_takes", audio.get("level_takes", False))
    lines = sound.report(result.segments, pros_by_id(load_prosody(project)) if level_on else {}, diag, audio, plan_audio, result.sfx)
    if not level_on:
        lines.insert(0, "leveling: off (set audio.level_takes in the preset or plan to turn it on)")
        lines.pop(1)
    for n in result.warnings:
        if n.startswith(("sound:", "sfx")):
            lines.append(f"note: {n}")
    for e in result.errors:
        if e.startswith("sfx"):
            lines.append(f"ERROR: {e}")
    print("\n".join(lines))
    sources = ((diag or {}).get("sources") or {}) if diag else {}
    if any(s.get("music_bed") for s in sources.values()):
        print("\nThis footage has music under the voice. Pauses cannot be tightened and every jump cut also cuts the music: "
              "for the next shoot, record the voice alone and add the music in the edit (plan `music`).")
        from reels.audio import separate as sep

        made = [t for t in sorted(sources) if sep.ready(project, t)]
        print("Optional: `uv run reels separate " + args.slug + "` splits each take into voice and music (Demucs), so the "
              "music can be lowered and ducked under speech" + (f"; stems already made for {', '.join(made)}" if made else "")
              + ". The render uses them only when the plan sets audio.separation.use.")
    return 0


def _pacing(args: argparse.Namespace) -> int:
    import json as _json

    from reels.plan import pacing as pc
    from reels.plan import story as st
    from reels.plan.load import load_and_validate, load_words
    from reels.plan.prosody import load as load_prosody
    from reels.project import Project, ProjectError

    try:
        project = Project.open(args.slug)
        _, result, _, preset = load_and_validate(project)
        words = load_words(project)
    except ProjectError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    story = st.load(project)
    pros = load_prosody(project)
    edges = sorted({e for i in result.inserts if getattr(i, "source", "") != "speech" for e in (i.start, i.end)})
    from reels.ingest import shots as shots_mod
    from reels.plan.engine import Engine

    shots = shots_mod.load(project)

    engine = Engine.for_project(project)
    prop = pc.plan(result.segments, words, story, pros, max_hold=float((preset.get("pacing") or {}).get("allow_hold_up_to_s", 8)),
                   graphic_edges=edges, punches=engine.chose(pc.PUNCH_TECHNIQUE),
                   punch_max=float(((preset.get("punch_in") or {}).get("zoom") or [1.0, 0])[-1]) or None,
                   dwell_scale=_qa_dwell(project),
                   source_edges=shots_mod.output_edges(result.segments, shots),
                   shot_cuts=shots_mod.plan_cut_changes(result.segments, shots))
    prop = pc.judged(prop, engine)
    from reels.plan import transitions as ptr
    from reels.refs.playbook import format_for
    from reels.refs.profile import load as load_profile

    prof = load_profile(project) or {}
    try:
        fmt_id = (format_for(prof, project) or {}).get("id")
    except (OSError, ValueError):
        fmt_id = None
    prop = ptr.assign(prop, result.segments, words, signals=prof.get("signals") or {}, fmt=fmt_id,
                      fits=engine.transition_fits, mood=(preset.get("art") or {}).get("mood"))
    print(f"Pacing for {args.slug}: energy {prop['energy']} (0 calm .. 1 energetic), glide {prop['glide_ms']} ms, "
          f"hold 1.00, punch {prop['punch']}, dwell {prop['dwell_s']} s; {prop['changes']} framing change(s) in {prop['cuts']} cut(s)")
    if prop.get("typed"):
        print("Typed transitions on the cuts that mean something: " + ", ".join(f"{k} x{v}" for k, v in prop["typed"].items()))
    if story is None:
        print("note: no analysis/story.json: topic shifts cannot be told, so only jump cuts change the framing (run `reels story`)")
    print("")
    print("| segment | cut | zoom | transition | glide | why |")
    print("|---|---|---|---|---|---|")
    cur = {s.id: s for s in result.segments}
    for p in prop["segments"]:
        now = cur[p["id"]]
        print(f"| {p['id']} | {p['kind']} | {now.zoom:g} -> {p['zoom']:g} | {now.transition} -> {p['transition']} | "
              f"{(now.ramp_ms or pc.DEFAULT_GLIDE_MS)} -> {p['ramp_ms']} ms | {p['reason']} |")
    print("")
    before = pc.check(result.segments, energy_all=prop["energy"])
    for line in before:
        print(f"now: {line}")
    if not before:
        print("now: the cut rhythm is fine")
    if args.apply:
        plan = _json.loads(project.plan_path.read_text(encoding="utf-8"))
        new_plan, rep = pc.apply(plan, prop)
        project.plan_path.write_text(_json.dumps(new_plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"\nApplied to edit_plan.json: {len(rep['set'])} segment(s) set (pacing: auto); manual kept: {rep['kept_manual'] or 'none'}. "
              "The plan changed, so it needs your approval again (`reels approve`).")
    return 0


def _style(args: argparse.Namespace) -> int:
    import json as _json

    from reels.plan import style as sy
    from reels.project import Project, ProjectError

    try:
        project = Project.open(args.slug)
    except ProjectError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if not (project.analysis / "profile.json").exists():
        print("note: no analysis/profile.json yet: run `reels profile` first for a decision from the content", file=sys.stderr)
    d = sy.for_project(project)
    md = sy.markdown(args.slug, d)
    project.analysis.mkdir(parents=True, exist_ok=True)
    (project.analysis / "style.md").write_text(md, encoding="utf-8")
    (project.analysis / "style.json").write_text(_json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(md)
    errors = sy.validate(d["style"])
    for e in errors:
        print(f"error: {e}", file=sys.stderr)
    if errors:
        return 1
    if args.apply:
        if not project.plan_path.exists():
            print("error: no edit_plan.json to apply the style to", file=sys.stderr)
            return 1
        plan = _json.loads(project.plan_path.read_text(encoding="utf-8"))
        new_plan, notes = sy.apply(plan, d)
        if new_plan != plan:
            project.plan_path.write_text(_json.dumps(new_plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print("Applied to edit_plan.json: " + "; ".join(notes) + ". The plan changed, so it needs the creator's "
                  "approval again.")
        else:
            print("edit_plan.json already carries this style: " + ("; ".join(notes) or "nothing changed"))
    return 0


def _layouts(args: argparse.Namespace) -> int:
    import json as _json

    from reels.plan import layouts as lo
    from reels.plan import story as st
    from reels.plan.load import load_and_validate, load_words
    from reels.project import Project, ProjectError

    try:
        project = Project.open(args.slug)
        _, result, _, _ = load_and_validate(project)
        words = load_words(project)
    except ProjectError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    has_matte = (root / "models" / "rvm").exists() and any((root / "models" / "rvm").iterdir())
    # The library's compositions, as far as the Compatibility Engine chose them for this video, placed by eye-line.
    from reels.plan import compose as cm
    from reels.plan.engine import Engine

    recipe = Engine.for_project(project).recipe
    faces_p, probe_p = project.analysis / "faces.json", project.analysis / "probe.json"
    eyes = cm.eyes_for(result.segments, project.read_json(probe_p), project.read_json(faces_p)) if faces_p.exists() else {}
    from reels.plan.speech_design import enabled as _sd_enabled
    from reels.plan.speech_design import others as _not_speech

    graphics = cm.sized(_not_speech(result.inserts), _not_speech(_json.loads(project.plan_path.read_text(encoding="utf-8")).get("inserts") or []))
    story = st.load(project)
    order = {w.id: i for i, w in enumerate(words)}
    roles = {s.id: lo._role_at(story, s, order) for s in result.segments}
    prop = cm.plan(result.segments, graphics, cm.load(), recipe, eyes, has_matte=has_matte, roles=roles)
    if not prop["offered"] or not eyes:        # nothing earned, or no eye data: the plain window for a crowded face
        prop = {**prop, **lo.plan(result.segments, graphics, story, words, has_matte=has_matte)}
    # The source's own shape first: a square or landscape clip a 9:16 crop would ruin plays whole, as a framed card.
    from reels.refs.profile import load as _load_profile

    framed = lo.shape(result.segments, project.read_json(probe_p) if probe_p.exists() else {},
                      ((_load_profile(project) or {}).get("signals") or {}).keys(),
                      type_stage=_sd_enabled(_json.loads(project.plan_path.read_text(encoding="utf-8")), project.brief()))
    if framed:
        ids = {f["id"] for f in framed}
        prop = {**prop, "segments": [p for p in prop["segments"] if p["id"] not in ids] + framed}
    print(f"Compositions the engine offers: {', '.join(prop['offered']) or 'none'}")
    for why in prop["left_out"]:
        print(f"  not offered, {why}")
    print(f"Layouts for {args.slug}: {len(prop['segments'])} segment(s) need the speaker to step aside "
          f"(matte model: {'yes' if has_matte else 'no, so no cutout'})")
    for p in prop["segments"]:
        print(f"- {p['id']}: {p['layout']['mode']}; {p['reason']}")
    for h in prop["held"]:
        print(f"held: {h}")
    if args.apply:
        plan = _json.loads(project.plan_path.read_text(encoding="utf-8"))
        new_plan, rep = lo.apply(plan, prop)
        if eyes:                                               # the move aims the eyes, so the grid follows them
            new_plan["framing"] = {"grid": "eyes", **(new_plan.get("framing") or {})}
        project.plan_path.write_text(_json.dumps(new_plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"\nApplied: layouts on {rep['set']}, graphics fitted to the stage {rep['slots']}; creator layouts kept: "
              f"{rep['kept_creator'] or 'none'}. The plan changed, so it needs your approval again (`reels approve`).")
    return 0


def _qa_constraints(project) -> list[dict]:
    """The last draft's QA findings the planners act on (plan/qa_feedback.py); printed so the build log says why."""
    from reels.plan import qa_feedback as qf

    rows = qf.load(project)
    if rows:
        print(f"qa feedback: {len(rows)} finding(s) from the last draft ({qf.summary(rows)})")
    return rows


def _qa_dwell(project) -> float:
    from reels.plan import qa_feedback as qf

    return qf.dwell_scale(qf.load(project))


def _visuals(args: argparse.Namespace) -> int:
    import json as _json

    from reels.plan.speech_design import active as speech_on
    from reels.plan.speech_design import others as _not_speech

    from reels.plan import story as st
    from reels.plan import visuals as vz
    from reels.plan.engine import Engine
    from reels.plan.assets import load as load_assets
    from reels.plan.inserts import output_times
    from reels.plan.load import load_and_validate, load_words
    from reels.plan.prosody import load as load_prosody
    from reels.plan.schema import overrides_map
    from reels.project import Project, ProjectError
    from reels.render.run import _glossary

    try:
        project = Project.open(args.slug)
        _, result, _, _ = load_and_validate(project)
        words = load_words(project)
    except ProjectError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    plan = _json.loads(project.plan_path.read_text(encoding="utf-8"))
    story = st.load(project)
    if story is None:
        print("note: no analysis/story.json; using a fresh draft (run `reels story` and review it first)")
        from reels.ingest import shots as shots_mod

        story = st.draft(words, result.segments, overrides_map(plan), _glossary(project), load_prosody(project),
                         shots=shots_mod.load(project))
    story = {**story, "slug": args.slug}
    from reels.plan import semantics as sem

    meaning = sem.load(project)
    if meaning is None and (sem.path(project)).exists():
        print("warning: analysis/semantics.json does not validate (run `reels semantics --check`); planning from keywords")
    story = sem.merge(story, meaning)
    assets = load_assets(project)
    times = output_times(result.segments, words)
    emphasis = (plan.get("captions") or {}).get("emphasis") or []
    picks_path = project.root / "visual_overrides.json"
    picks = _json.loads(picks_path.read_text(encoding="utf-8")) if picks_path.exists() else {}
    doc = vz.plan(words, result.segments, overrides_map(plan), _glossary(project), story, assets,
                  prosody=load_prosody(project), emphasis=emphasis, plan_inserts=_not_speech(plan.get("inserts") or []),
                  handle=(project.brief().get("handle") or None), picks=picks,
                  opts=project.brief().get("visuals") or {}, engine=Engine.for_project(project),
                  qa=_qa_constraints(project))
    if speech_on(plan, project.brief()):
        doc["wordplay"] = []              # Speech Design sets every phrase's hero: a second word-swap would compete
                                          # (when it stood aside for this reel, word play comes back: refinement C)
    res = vz.check(doc, assets, _not_speech(plan.get("inserts") or []), times, result.segments, emphasis)
    from reels.plan import caption_impact as ci

    cap_plan = ci.plan(words, result.segments, overrides_map(plan), _glossary(project), story, load_prosody(project))
    if cap_plan.get("captions", {}).get("emphasis"):
        kept, gave_way = vz.yield_emphasis(doc, cap_plan["captions"]["emphasis"], times)
        cap_plan["captions"]["emphasis"] = kept
        cap_plan["picks"] = [p for p in cap_plan["picks"] if p["id"] not in gave_way]
    warn = ci.check(plan.get("captions") or {}, sum(len(s.word_ids) for s in result.segments))
    doc["captions"] = {**cap_plan, "warnings": warn}
    md = vz.markdown(args.slug, doc, res)
    md += ("\n## Captions: pick out the key things\n"
           "Put this in edit_plan.json `captions` (edit the words if Claude judges differently):\n\n"
           f"```json\n{_json.dumps(cap_plan['captions'], ensure_ascii=False)}\n```\n\n"
           + "".join(f"- {p['id']} `{p['text']}` at {p['at']} s ({p['why']})\n" for p in cap_plan["picks"])
           + "".join(f"- warning: {w}\n" for w in warn))
    if getattr(args, "view", "") == "beats":
        md = vz.beat_view(args.slug, doc)
        (project.analysis / "beats.md").write_text(md + "\n", encoding="utf-8")
        print(md)
        print(f"Written to {project.analysis / 'beats.md'}")
        return 0
    (project.analysis / "visuals.md").write_text(md, encoding="utf-8")
    (project.analysis / "visuals.json").write_text(_json.dumps({**doc, "check": res}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if doc.get("gaps"):
        gl = ["# Capability gaps: " + args.slug, "",
              "A need the content shows that no drawn picture could serve (or the reel was already busy there). Each gap lists where a picture could come from:",
              "the library, a web source (listed for your approval; nothing is downloaded), a Phase 9 device, or a new template to author.", ""]
        for g in doc["gaps"]:
            gl += [f"## {g['node']}: {g['need']} ({g['strength']})", f"- evidence: {g['evidence']}",
                   f"- capabilities tried: {', '.join(g['tried']) or 'none'}", f"- sources ladder: `{_json.dumps(g['ladder'], ensure_ascii=False)}`", ""]
        (project.analysis / "capability_gaps.md").write_text("\n".join(gl) + "\n", encoding="utf-8")
    print(md)
    print(f"Written to {project.analysis / 'visuals.md'}")
    if args.apply:
        from reels.plan.visuals_apply import apply as apply_visuals

        new_plan, rep = apply_visuals(plan, doc)
        # An automatic graphic is never planned over a misheard word nobody has answered: it waits for the answer.
        from reels.plan.asr_fix import unconfirmed_on_screen

        waits = {}
        for h in unconfirmed_on_screen(project, new_plan, result.segments, words):
            auto_ids = {i["id"] for i in new_plan.get("inserts") or [] if i.get("source") == "auto"}
            if h["insert"] in auto_ids:
                waits.setdefault(h["insert"], []).append(f"the answer for \"{h['was']}\" ({h['word']})")
        if waits:
            new_plan = {**new_plan, "inserts": [i for i in new_plan["inserts"] if i.get("id") not in waits]}
            rep["added"] = [a for a in rep["added"] if a not in waits]
            rep["held"] = [*rep.get("held", []), *waits.items()]
        project.plan_path.write_text(_json.dumps(new_plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        # Room before rendering: an automatic graphic with no free spot on the planned frame is dropped now, not
        # after its insert has been rendered and the render's face guard refuses it.
        from reels.plan.visuals_apply import drop_without_room

        try:
            no_room = drop_without_room(project)
        except ProjectError as exc:                          # an unrelated plan error: the render's guard still applies
            no_room = []
            print(f"note: free space not checked before rendering ({exc})")
        if no_room:
            rep["added"] = [a for a in rep["added"] if not any(line.startswith(a + " ") for line in no_room)]
        print(f"\nApplied to edit_plan.json: {len(rep['added'])} auto inserts ({', '.join(rep['added']) or 'none'}); "
              f"manual kept: {len(rep['kept_manual'])}; skipped where a manual insert overlaps: {rep['skipped'] or 'none'}; captions: {rep['captions']}.")
        for line in no_room:
            print(f"  {line}")
        if rep.get("stage"):
            import shutil
            from reels.plan import assets as _assets

            lib = {a.id: a for a in _assets.load(project)}
            for sid, aid in rep["stage"]:
                src, dst = lib[aid].path, project.root / "inserts" / f"{sid}.mp4"
                dst.parent.mkdir(exist_ok=True)
                if lib[aid].still:                    # a still becomes a short silent clip the stage can play
                    import subprocess
                    from reels.ff import tool
                    subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-loop", "1", "-framerate", "30", "-t", "12", "-i", str(src),
                                    "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p", "-an", str(dst)], check=True)
                else:
                    shutil.copyfile(src, dst)
                print(f"stage clip: {aid} copied to inserts/{dst.name} (the segment gets a lower_stage layout)")
        for hid, fields in rep.get("held", []):
            print(f"held back: {hid} still needs {', '.join(fields)} (answer it in visual_overrides.json or brief.yaml, then --apply again)")
        print("Next: `uv run reels insert <slug> <id>` for each new insert (renders; ask first), then `reels plan validate`. "
              "The plan still needs your approval (`reels approve`).")
    return 1 if (res["errors"] and args.check) else 0


def _prosody(args: argparse.Namespace) -> int:
    from reels.plan.prosody import run, summary
    from reels.project import Project, ProjectError

    try:
        out = run(Project.open(args.slug))
    except (ProjectError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    import json as _json

    print(f"{args.slug}: {summary(_json.loads(out.read_text(encoding='utf-8')))}\nWrote {out}")
    return 0


def _story(args: argparse.Namespace) -> int:
    import json as _json

    from reels.plan import story as st
    from reels.plan.load import load_and_validate, load_words
    from reels.plan.prosody import load as load_prosody
    from reels.plan.schema import overrides_map
    from reels.project import Project, ProjectError
    from reels.render.run import _glossary

    try:
        project = Project.open(args.slug)
        _, result, _, _ = load_and_validate(project)
        words = load_words(project)
    except ProjectError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    current = st.load(project)
    if args.check:
        if not current:
            print(f"error: no analysis/story.json; run `reels story {args.slug}` first", file=sys.stderr)
            return 1
        errs = st.validate(current, words, result.segments)
        print("\n".join(errs) if errs else f"story ok: {len(current['nodes'])} nodes, status {current.get('status', 'draft')}")
        for note in st.review_notes(current):              # judgments left open; they never fail the check
            print(f"  to judge: {note}")
        return 1 if errs else 0
    if current and not args.redraft:
        print(f"story.json exists (status {current.get('status', 'draft')}); kept. --redraft overwrites, --check validates.")
        print(st.markdown(args.slug, current))
        return 0
    plan = _json.loads(project.plan_path.read_text(encoding="utf-8"))
    pros = load_prosody(project)
    if pros is None:
        print("note: no analysis/prosody.json; stressed words are not marked (run `reels prosody` first)")
    from reels.ingest import shots as shots_mod

    draft = st.apply_brief(st.draft(words, result.segments, overrides_map(plan), _glossary(project), pros,
                                    shots=shots_mod.load(project, make=True)),
                           project.brief())
    out = st.write(project, draft)
    print(st.markdown(args.slug, draft))
    print(f"Written to {out} (draft: review it, fix roles and claims, set status reviewed)")
    return 0


def _phrases(args: argparse.Namespace) -> int:
    from reels.plan import phrases as PH
    from reels.plan.load import load_words
    from reels.project import Project, ProjectError

    try:
        project = Project.open(args.slug)
        if args.check:
            path = PH.path(project)
            if not path.exists():
                print(f"error: no analysis/phrases.json; run `reels phrases {args.slug}` first", file=sys.stderr)
                return 1
            import json as _json

            errs = PH.validate(_json.loads(path.read_text(encoding="utf-8")), load_words(project))
            print("\n".join(errs) if errs else "phrases ok")
            return 1 if errs else 0
        doc, wrote = PH.run(project, redraft=args.redraft)
    except (ProjectError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(PH.markdown(args.slug, doc))
    print(f"{PH.summary(doc)}. " + (f"Written to {PH.path(project)} (draft: review heroes, forms and feeling, then set status reviewed)"
                                    if wrote else f"Kept {PH.path(project)} (status {doc.get('status')})."))
    return 0


def _speech(args: argparse.Namespace) -> int:
    import json as _json

    from reels.plan import phrases as PH
    from reels.plan import speech_cuts as SC
    from reels.plan import speech_design as SD
    from reels.plan.load import load_and_validate, load_words
    from reels.project import Project, ProjectError

    try:
        project = Project.open(args.slug)
        plan, result, platform, preset = load_and_validate(project)
        words = load_words(project)
        if not SD.enabled(plan, project.brief()):
            print("speech design is off for this reel (speech_design: false); the caption band carries every phrase")
            if args.apply and (any(SD.is_speech(i) for i in plan.get("inserts") or [])
                               or any(SC.KEY in sg for sg in plan.get("segments") or [])):
                plan = {**SC.restore(plan), "inserts": SD.others(plan.get("inserts") or [])}
                project.plan_path.write_text(_json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                print("Removed the speech lockups from edit_plan.json.")
            return 0
        PH.run(project)                              # the Phrase Map follows the current cut (a reviewed one is kept)
        res = SD.plan_for(project, plan, result, platform, preset, words)
    except (ProjectError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    md = SD.markdown(args.slug, res)
    (project.analysis / "speech_design.md").write_text(md, encoding="utf-8")
    print(md)
    print(SD.summary(res))
    cuts = None
    if not (res.get("sequence") or {}).get("stood_aside"):
        # Stage 5: the picture listens too (punch on the peak, hold the landing, the reaction beat)
        from reels.plan.inserts import output_times
        from reels.plan.load import tighten_setting

        cuts = SC.propose(SC.restore(plan), PH.load(project) or {}, res["phrases"], words,
                          output_times(result.segments, words), PH.grammar(), (res.get("sequence") or {}).get("energy", "mid"),
                          bool(tighten_setting(project, plan, preset)[0]))
        for sid, c in cuts["segments"].items():
            print(f"picture {sid}: " + "; ".join(c["why"]))
        for n in cuts["notes"]:
            print(f"picture: {n}")
    if args.apply:
        new_plan, rep = SD.apply(plan, res)
        if not rep.get("kept_manual"):
            new_plan = SC.restore(new_plan)
            if cuts:
                new_plan, done = SC.apply(new_plan, cuts)
        if rep.get("kept_manual"):
            print("speech_design.source is manual: the creator's decisions are kept; nothing written.")
        elif new_plan != plan:
            project.plan_path.write_text(_json.dumps(new_plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"Applied to edit_plan.json: {len(rep['added'])} lockups ({', '.join(rep['added']) or 'none'}); "
                  f"{rep['band']} phrases in the caption band. Build each with `reels insert {args.slug} <id>`.")
        else:
            print("edit_plan.json already holds this speech design.")
    return 0


def _semantics(args: argparse.Namespace) -> int:
    import json as _json

    from reels.plan import semantics as sem
    from reels.plan import story as st
    from reels.project import Project, ProjectError
    from reels.render.run import _glossary

    try:
        project = Project.open(args.slug)
    except ProjectError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    p = sem.path(project)
    if args.check:
        if not p.exists():
            print(f"error: no analysis/semantics.json; run `reels semantics {args.slug}` first", file=sys.stderr)
            return 1
        errs = sem.validate(_json.loads(p.read_text(encoding="utf-8")))
        print("\n".join(errs) if errs else "semantics ok")
        return 1 if errs else 0
    if p.exists() and not args.redraft:
        doc = _json.loads(p.read_text(encoding="utf-8"))
        print(f"semantics.json exists (status {doc.get('status')}); kept. --redraft overwrites, --check validates.")
        print(sem.markdown(args.slug, doc))
        return 0
    story = st.load(project)
    if story is None:
        print(f"error: no analysis/story.json; run `reels story {args.slug}` and review it first", file=sys.stderr)
        return 1
    if args.model:
        from reels.plan.load import load_and_validate, load_words
        from reels.plan.schema import overrides_map

        try:
            _, result, _, _ = load_and_validate(project)
            words = load_words(project)
            plan = _json.loads(project.plan_path.read_text(encoding="utf-8"))
            ov = overrides_map(plan)
            spoken = {n["id"]: " ".join(ov.get(w.id) or w.text for w in words if n["from_word"] <= w.id <= n["to_word"])
                      for n in story.get("nodes") or []}
            doc = sem.model_draft(story, spoken, _glossary(project), provider=args.model)
        except (ProjectError, RuntimeError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
    else:
        doc = sem.draft(story, _glossary(project))
    p.write_text(_json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (project.analysis / "semantics.md").write_text(sem.markdown(args.slug, doc), encoding="utf-8")
    print(sem.markdown(args.slug, doc))
    print(f"Written to {p} (draft: review the labels and queries, then set status reviewed)")
    return 0


def _devices(args: argparse.Namespace) -> int:
    import json as _json

    from reels.plan.devices import library, suggest
    from reels.plan.load import load_and_validate, load_words
    from reels.plan.schema import overrides_map
    from reels.project import Project, ProjectError
    from reels.render.run import _glossary

    try:
        project = Project.open(args.slug)
        _, result, _, _ = load_and_validate(project)
    except ProjectError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    lib = library()
    plan = _json.loads(project.plan_path.read_text(encoding="utf-8"))
    cands = suggest(load_words(project), result.segments, lib, overrides_map(plan), _glossary(project),
                    {**project.brief(), "speech_language": project.speech_language()}, plan)
    from reels.plan.engine import Engine

    engine = Engine.for_project(project)
    templates = {name: d.get("template") for name, d in lib.items() if isinstance(d, dict)}
    for c in [c for c in cands if templates.get(c["device"]) and not engine.allows("insert_template", templates[c["device"]])]:
        print(f"not suggested, {c['device']}: {engine.judge('insert_template', templates[c['device']])[2]}")
        cands.remove(c)
    lines = [f"# Device suggestions: {args.slug}", "",
             "What the words earn. Choose few (one device on screen at a time, one per idea), fill `data` with word IDs,",
             "and add them to edit_plan.json `inserts` as {id, template, data, from_word, to_word, reason}.",
             "Library and rules: library/devices.yaml. Colours come from `reels look`; placement from the face rule.", ""]
    for c in cands:
        span = f"{c['from_word']}..{c['to_word']}" if c["from_word"] else "-"
        cue = f" cue {', '.join(c['cues'])}" if c["cues"] else ""
        lines.append(f"- {c['device']:<16} {span:<15} [{c['template']}, {c['zone']}]{cue}: {c['text']}")
        if c.get("note"):
            lines.append(f"    {c['note']}")
    if not cands:
        lines.append("- none found: a talking-head reel can carry itself; add a device only where a word earns it")
    out = project.analysis / "devices_suggested.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (project.analysis / "devices_suggested.json").write_text(_json.dumps(cands, indent=2, ensure_ascii=False) + "\n",
                                                             encoding="utf-8")
    print("\n".join(lines[5:]))
    print(f"Written to {out}")
    return 0


def _profile(args: argparse.Namespace) -> int:
    from reels.project import Project, ProjectError
    from reels.refs.profile import SIGNALS, load, write

    try:
        project = Project.open(args.slug)
        out = write(project)
    except ProjectError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    prof = load(project)
    print(f"{args.slug}: {prof['duration_s']} s, {len(prof['signals'])} signals")
    for k, v in prof["signals"].items():
        print(f"  {k:<16} {v}   ({SIGNALS[k]})")
    print(f"Wrote {out}")
    return 0


def _playbook(args: argparse.Namespace) -> int:
    import json as _json

    from reels.refs import playbook as pb_mod
    from reels.refs import techniques as tq

    pb = pb_mod.load()
    if args.target == "validate":
        errors = pb_mod.validate(pb, tq.load())
        for e in errors:
            print(f"error: {e}", file=sys.stderr)
        print(f"{len(pb['formats'])} formats, {len(pb['structures'])} spines, {len(pb['hooks'])} hooks, "
              f"{len(pb['modes'])} pacing modes, {len(pb['cues'])} sound cues, {len(pb['checklist'])} QA items, "
              f"{len(errors)} error(s)")
        return 1 if errors else 0
    if args.target == "show":
        key = {"formats": "formats", "structures": "structures", "spines": "structures", "hooks": "hooks",
               "pacing": "modes", "cuts": "cuts", "cues": "cues", "checklist": "checklist", "qa": "checklist"}
        k = key.get(args.what)
        if not k:
            print(f"error: show what? one of {', '.join(sorted(key))}", file=sys.stderr)
            return 1
        for x in pb[k]:
            extra = (x.get("reels") or {}) if isinstance(x.get("reels"), dict) else x.get("reels", "")
            st = extra.get("status") if isinstance(extra, dict) else extra
            text = x.get("name") or x.get("check") or x.get("event") or x.get("intent") or ""
            print(f"  {x['id']:<34} {str(st or ''):<10} {text}")
        print(f"{len(pb[k])} {args.what}. Full entries in library/playbook/.")
        return 0
    from reels.project import Project, ProjectError
    from reels.refs.profile import load as load_profile
    from reels.refs.profile import write as write_profile

    try:
        project = Project.open(args.target)
    except ProjectError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    try:
        write_profile(project)                     # fresh signals, as `reels techniques select` does
    except ProjectError as exc:
        if not load_profile(project):
            print(f"error: {exc}", file=sys.stderr)
            return 1
        print(f"note: profile not refreshed ({exc}); using the saved one", file=sys.stderr)
    prof = load_profile(project)
    prof = dict(prof or {})
    prof.setdefault("slug", args.target)
    fpath = project.analysis / "format.json"
    if args.fmt:
        if args.fmt == "auto":
            if fpath.exists():
                fpath.unlink()
        elif args.fmt != "none" and not pb_mod.format_by_id(pb, args.fmt):
            print(f"error: no format {args.fmt!r}; see `reels playbook show formats`", file=sys.stderr)
            return 1
        else:
            fpath.write_text(_json.dumps({"format": args.fmt}) + "\n", encoding="utf-8")
    s = pb_mod.suggest(pb, prof)
    steering = pb_mod.format_for(prof, project)
    s["steering"] = steering
    if steering and steering["id"] != s["format"].get("id"):     # the planner's choice leads the page too
        chosen = pb_mod.format_by_id(pb, steering["id"]) or {}
        s["format"] = {k: chosen.get(k) for k in s["format"]}
    md = project.analysis / "playbook.md"
    md.write_text(pb_mod.markdown(s), encoding="utf-8")
    (project.analysis / "playbook.json").write_text(_json.dumps(s, indent=2, ensure_ascii=False) + "\n",
                                                    encoding="utf-8")
    print(pb_mod.markdown(s))
    print(f"Written to {md}")
    return 0


def _resources(args: argparse.Namespace) -> int:
    import json as _json

    from reels.refs import resources as rs
    from reels.refs import techniques as tq

    tools, rules = rs.load(), rs.load_rules()
    if args.action == "validate":
        errors = rs.validate(tools, rules, tq.load())
        for e in errors:
            print(f"error: {e}", file=sys.stderr)
        print(f"{len(tools)} resources, {len(rules)} rules, {len(errors)} error(s)")
        return 1 if errors else 0
    if args.action == "show":
        r = next((r for r in tools if r["id"] == args.target), None)
        if r:
            print(_json.dumps(r, indent=2, ensure_ascii=False))
            return 0
        found = rs.for_technique(tools, args.target)
        if not found:
            print(f"error: no resource or technique source {args.target!r}", file=sys.stderr)
            return 1
        print(f"Sources for technique {args.target}:")
        for r in found:
            print(f"  {r['id']:<30} {r['use']:<8} {r['licence']:<14} {r['url']}")
        return 0
    if args.action == "rules":
        q = rs._tokens(args.target)
        for x in rules:
            text = " ".join([x["id"], x.get("area", ""), x.get("rule", "")]).lower()
            if args.area and x.get("area") != args.area:
                continue
            if args.status and (x.get("reels") or {}).get("status") != args.status:
                continue
            if q and not all(w in text for w in q):
                continue
            st = x.get("reels") or {}
            print(f"{x['id']}  [{x['area']}, reels: {st.get('status')}]\n  {x['rule']}")
            if st.get("where"):
                print(f"  where: {st['where']}")
        return 0
    hits = rs.search(tools, args.target, area=args.area, use=args.use, status=args.status,
                     limit=200 if args.action == "list" else 25)
    for score, r in hits:
        print(f"  {r['id']:<30} {r['use']:<8} {r['status']:<9} {r['licence']:<14} {r['what'][:70]}")
    print(f"{len(hits)} resource(s). `reels resources show <id>` for parts, techniques and notes.")
    return 0


def _techniques(args: argparse.Namespace) -> int:
    import json as _json

    from reels.project import Project, ProjectError
    from reels.refs import techniques as tq

    items = tq.load()
    if args.action == "validate":
        errors, warnings = tq.validate(items)
        for w in warnings:
            print(f"warn: {w}")
        for e in errors:
            print(f"error: {e}", file=sys.stderr)
        print(f"{len(items)} techniques, {len(errors)} error(s), {len(warnings)} warning(s)")
        return 1 if errors else 0
    if args.action == "index":
        out = tq.lib_dir() / "INDEX.md"
        out.write_text(tq.index_markdown(items), encoding="utf-8")
        print(f"Wrote {out}")
        return 0
    if args.action == "show":
        t = next((t for t in items if t["id"] == args.target), None)
        if not t:
            print(f"error: no technique {args.target!r}", file=sys.stderr)
            return 1
        print(_json.dumps({k: v for k, v in t.items() if not k.startswith("_")}, indent=2, ensure_ascii=False))
        if t.get("_stats"):
            print(f"outcomes: {t['_stats']}")
        from reels.refs import resources as rs

        for r in rs.for_technique(rs.load(), t["id"]):
            print(f"source: {r['id']} ({r['use']}, {r['licence']}) {r['url']}")
        return 0
    if args.action == "promote":
        advice = tq.promotions(items)
        for a in advice:
            print(f"  {a['id']:<38} {a['advice']}: {a['why']}")
        print(f"{len(advice)} suggestion(s). Advice only: change a status in library/techniques/*.yaml after you agree."
              if advice else "No technique has enough explicit evaluations to change status yet.")
        return 0
    if args.action in ("list", "search"):
        signals = None
        if args.for_slug:
            from reels.refs.profile import load as load_profile
            from reels.refs.profile import write as write_profile

            project = Project.open(args.for_slug)
            prof = load_profile(project) or (write_profile(project) and load_profile(project))
            signals = prof["signals"]
        hits = tq.search(items, args.target if args.action == "search" else "", args.category, args.status, signals,
                         limit=200)
        for score, t in hits:
            print(f"{score:6.2f}  {t['id']:<38} {t['category']:<11} {t['status']:<9} {t['name']}")
        print(f"{len(hits)} technique(s)")
        return 0
    try:
        project = Project.open(args.target)
    except ProjectError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    from reels.refs.profile import load as load_profile
    from reels.refs.profile import write as write_profile

    try:
        write_profile(project)
    except ProjectError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    prof = load_profile(project)
    recipe_p = project.analysis / "techniques.json"
    if args.action == "rate":
        from reels.look import load as _ll  # noqa: F401
        from reels.paths import find_repo_root
        from reels.project import load_yaml

        plan = _json.loads(project.plan_path.read_text(encoding="utf-8"))
        from reels.plan.style import load_effective

        preset = load_effective(plan, find_repo_root(), "clean-punch")
        used = [t["id"] for t in items if tq.realised(t, plan, preset)]
        good = [x for x in args.good.split(",") if x]
        bad = [x for x in args.bad.split(",") if x]
        if not (good or bad or args.recipe):
            print("error: give --good, --bad and/or --recipe", file=sys.stderr)
            return 1
        try:
            entry = tq.rate(args.target, good, bad, args.recipe, args.note, used, {t["id"] for t in items}, args.source)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        bp_p = project.analysis / "blueprint.json"
        if bp_p.exists():
            # The recipes the blueprint chose for the techniques this plan uses become adapted / validated.
            from reels.refs.recipes import record_use

            bp = _json.loads(bp_p.read_text(encoding="utf-8"))
            ids = [s["recipe"]["id"] for s in bp.get("steps") or [] if s.get("recipe") and s["technique"] in used]
            n = record_use(ids, good, bad)
            if n:
                print(f"{n} recipe(s) from the blueprint marked adapted/validated")
        print(f"rated ({entry['source']}): good {good or '-'}, bad {bad or '-'}"
              + (f", recipe {args.recipe} ({entry['pairs_rated']} pairs)" if args.recipe else "")
              + ". Logged in learnings/ratings.jsonl; stats in learnings/technique_stats.json.")
        return 0
    if args.action == "blueprint":
        from reels.refs import blueprint as bpm
        from reels.refs.recipes import load_all

        from reels.refs.playbook import format_for

        recipe = tq.select(items, prof, include_candidates=args.include_candidates, fmt=format_for(prof, project))
        recipe_p.write_text(_json.dumps(recipe, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        bp = bpm.build(project, items, recipe, load_all())
        (project.analysis / "blueprint.json").write_text(_json.dumps(bp, indent=2, ensure_ascii=False) + "\n",
                                                         encoding="utf-8")
        md = bpm.markdown(bp)
        (project.analysis / "blueprint.md").write_text(md, encoding="utf-8")
        print(md)
        print(f"Wrote {project.analysis / 'blueprint.md'} and blueprint.json")
        return 0
    if args.action == "select":
        from reels.refs.playbook import format_for

        recipe = tq.select(items, prof, include_candidates=args.include_candidates, fmt=format_for(prof, project))
        recipe_p.write_text(_json.dumps(recipe, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        dec = tq.write_decisions(recipe)
        d, ck = recipe["direction"], recipe["checks"]
        lines = [f"# Technique recipe: {args.target}", "",
                 f"{len(recipe['chosen'])} techniques for {recipe['duration_s']} s, density {recipe['spent']} of "
                 f"{recipe['budget']} units. Only what this video's signals earn; apply each, then verify it.", "",
                 f"Compatibility: target energy {d['energy']} (1 calm - 3 high), registers {', '.join(d['registers'])}; "
                 f"primary attention {ck['primary_attention']}; motion energies {ck['motion_energy'] or '-'}; "
                 f"chosen energies {ck['energy']}.", ""]
        if recipe.get("format"):
            f = recipe["format"]
            lines += [f"Format: **{f['name']}** ({f['why']}). Its picks are marked (format); it stays away from "
                      f"{', '.join(f['avoid']) or 'nothing'}. Nearest preset `{f.get('preset')}`. Change it with "
                      f"`reels playbook {args.target} --format <id>` (or `none`).", ""]
        cat = None
        for c in recipe["chosen"]:
            if c["category"] != cat:
                cat = c["category"]
                lines += ["", f"## {cat}"]
            why = "; ".join(f"{k} ({v})" for k, v in c["because"].items()) or "baseline craft"
            how = ", ".join(f"{k}: {v}" for k, v in c["apply"].items())
            tag = (" (core)" if c["core"] else "") + (" (format)" if c.get("format_pick") else "")
            lines.append(f"- **{c['id']}**{tag}: {c['name']}. Because {why}. Apply {how}.")
        lines += ["", "## Rejected by the compatibility engine", ""] + [
            f"- {x['id']} ({x.get('stage', '?')}): {x['why']}" for x in recipe["left_out"] if x.get("stage") != "retrieve"]
        out = project.analysis / "techniques.md"
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("\n".join(lines[2:]))
        print(f"Wrote {out}; decision log {dec}")
        return 0
    # check
    from reels.look import load as load_look
    from reels.paths import find_repo_root
    from reels.project import load_yaml

    plan = _json.loads(project.plan_path.read_text(encoding="utf-8"))
    from reels.plan.style import load_effective

    preset = load_effective(plan, find_repo_root(), "clean-punch")
    recipe = _json.loads(recipe_p.read_text(encoding="utf-8")) if recipe_p.exists() else None
    rep = tq.check(items, plan, preset, prof, recipe, load_look(project.root), prof.get("duration_s"))
    for lvl, msg in rep["lines"]:
        print(f"  {lvl:<6}{msg}")
    print(f"{rep['verdict']}: plan uses {len(rep['used'])} technique(s): {', '.join(rep['used'])}")
    qa = project.root / "qa"
    qa.mkdir(exist_ok=True)
    # Motion checks (creator, 2026-12-10): stills confirm layout; these only show in the moving draft.
    if plan.get("inserts"):
        rep["checklist"] += [
            "Motion: on each graphic's entry frame the caption has already stepped aside, and it returns on the next "
            "spoken phrase with a soft fade, no flash or gap",
            "Motion: two graphics in a row at most before the face checks in (~1-2 s); a run never reads as a slide deck",
            "Motion: glass panels stay readable while bright hands move behind them (blur and scrim hold)",
            "Motion: nothing covers the face at any frame; a full-frame card shows the speaker in their own window",
        ]
    out = qa / "visual_checklist.md"
    out.write_text("# Visual checklist (frame review)\n\nFrom the techniques this plan uses. Each line must be "
                   "true in the frames; note any that are not.\n\n" + "\n".join(f"- [ ] {c}" for c in rep["checklist"])
                   + "\n", encoding="utf-8")
    print(f"Wrote {out} ({len(rep['checklist'])} checks for the frame review)")
    return 1 if rep["verdict"] == "FAIL" else 0


def _recipes(args: argparse.Namespace) -> int:
    import json as _json

    from reels.refs import recipes as rc
    from reels.refs.techniques import load

    items = load()
    all_r = rc.load_all()
    if args.action == "validate":
        errors = rc.validate(all_r, items)
        for e in errors:
            print(f"error: {e}", file=sys.stderr)
        print(f"{len(all_r)} recipes, {len(errors)} error(s)")
        return 1 if errors else 0
    if args.action == "show":
        r = next((r for r in all_r if r["id"] == args.target), None)
        if not r:
            print(f"error: no recipe {args.target!r}", file=sys.stderr)
            return 1
        print(_json.dumps(r, indent=2, ensure_ascii=False))
        return 0
    hits = rc.search(all_r, args.target if args.action == "search" else "", args.category, args.reference, args.signal)
    for r in hits:
        print(f"{r['id']:<58} {r['category']:<11} {r['source_reference_id']:<15} conf {r['confidence']:.2f}  {r['status']}")
    print(f"{len(hits)} recipe(s)")
    return 0


def _relations(args: argparse.Namespace) -> int:
    from reels.refs import relations as rel
    from reels.refs.recipes import load_all
    from reels.refs.techniques import load

    items, recipes = load(), load_all()
    if args.action == "build":
        edges = rel.build(items, recipes)
        out = rel.write(edges)
        counts: dict[str, int] = {}
        for e in edges:
            counts[f"{e['type']}/{e['basis']}"] = counts.get(f"{e['type']}/{e['basis']}", 0) + 1
        print(f"{len(edges)} relations -> {out}")
        for k in sorted(counts):
            print(f"  {k:<26} {counts[k]}")
        return 0
    edges = rel.load() or rel.build(items, recipes)
    if args.action == "validate":
        errors = rel.validate(edges, items, recipes)
        for e in errors:
            print(f"error: {e}", file=sys.stderr)
        print(f"{len(edges)} relations, {len(errors)} error(s)")
        return 1 if errors else 0
    if args.action == "show":
        if len(args.ids) != 1:
            print("error: give one id", file=sys.stderr)
            return 1
        mine = [e for e in edges if args.ids[0] in (e["from"], e["to"])]
        for e in sorted(mine, key=lambda e: (-rel.BASIS_RANK[e["basis"]], -e["confidence"])):
            other = e["to"] if e["from"] == args.ids[0] else e["from"]
            print(f"  {e['type']:<12} {other:<40} {e['score']:+.2f}  conf {e['confidence']:.2f}  {e['basis']}")
        print(f"{len(mine)} relation(s)")
        return 0
    if len(args.ids) != 2:
        print("error: give two technique ids", file=sys.stderr)
        return 1
    info = rel.between(args.ids[0], args.ids[1], edges, items)
    print(f"compatibility {info['compatibility']:+.2f} (strongest basis: {info['basis']})"
          + (f"; BLOCKED: {info['blocked_by']['type']} ({info['blocked_by']['basis']})" if info["blocked_by"] else ""))
    for e in info["edges"]:
        print(f"  {e['type']:<12} {e['score']:+.2f}  conf {e['confidence']:.2f}  {e['basis']:<9} {e['evidence'][0]}")
    if info["predicted"]:
        p = info["predicted"]
        dims = ", ".join(f"{k} {v:+.2f}" for k, v in p["dimensions"].items() if v is not None)
        print(f"  predicted    {p['score']:+.2f}  conf {p['confidence']:.2f}  {dims or 'no shared dimension'}")
    return 0


def _learn(args: argparse.Namespace) -> int:
    import json

    from reels.learn import corrections as corr
    from reels.learn import glossary
    from reels.learn.history import snapshot
    from reels.paths import find_repo_root
    from reels.project import Project, ProjectError

    try:
        project = Project.open(args.slug)
    except ProjectError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if not args.dry_run:
        snapshot(project.root, "learn")
    c = corr.extract(project.root)
    out = find_repo_root() / "learnings" / "corrections" / f"{args.slug}.json"
    if not args.dry_run:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(c, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        new, updated = glossary.merge(c["word_fixes"], args.slug)
    print(f"{args.slug}: {c['versions']} plan version(s), {len(c['changes'])} change(s), "
          f"{len(c['word_fixes'])} caption fix(es), {len(c['qa_patches'])} QA patch(es), "
          f"{len(c.get('story_corrections') or [])} story correction(s)")
    for line in corr.candidate_lessons(c):
        print(f"  - {line}")
    try:
        # Technique outcomes: which creative choices the creator kept, removed or added between first and last plan.
        from reels.learn.history import load as load_snap
        from reels.learn.history import snapshots
        from reels.project import load_yaml
        from reels.refs import techniques as tq

        from reels.learn.history import first_seen

        snaps = snapshots(project.root)
        start = first_seen(project.root)
        snaps = snaps[start:] if start is not None else []
        if start is None and not args.dry_run:
            print("techniques: no draft was rendered, so there is nothing the creator saw to compare (not recorded)")
        if len(snaps) >= 2 and not args.dry_run:
            def with_preset(path):
                plan = load_snap(path)
                plan = plan.get("plan", plan) if isinstance(plan, dict) else {}
                from reels.plan.style import load_effective

                return plan, load_effective(plan, find_repo_root(), "clean-punch")

            change = tq.record_outcomes(tq.load(), with_preset(snaps[0]), with_preset(snaps[-1]), slug=args.slug)
            print(f"techniques: kept {len(change['kept'])}, removed {change['removed'] or 'none'}, "
                  f"added {change['added'] or 'none'} (manual corrections count; 'kept' alone is not success). "
                  f"Rate what worked: uv run reels techniques rate {args.slug} --good ... --bad ... --recipe good|bad")
    except Exception as exc:                                  # outcomes are a bonus; never block learning
        print(f"techniques: not recorded ({exc})", file=sys.stderr)
    if not args.dry_run:
        print(f"glossary: {new} new, {updated} confirmed again ({glossary.path()})")
        print(f"corrections: {out}")
        print("Next: /reels-learn turns these into short rules in learnings/LESSONS.md (you confirm each).")
    return 0


def _setup(args: argparse.Namespace) -> int:
    if args.sfx_kit:
        from pathlib import Path

        from reels.paths import find_repo_root
        from reels.plan.sfx_wyzowl import install

        try:
            install(Path(args.sfx_kit), find_repo_root(), commit=args.sfx_commit)
        except (OSError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        print("Use it with `sfx: {kit: wyzowl, ...}` in a preset, or `uv run reels lock` to pin its catalogue hash.")
        if not args.cutout and not args.hands:
            return 0
    if args.hands:
        from reels.ingest.hands import MODEL, ensure_model

        try:
            path = ensure_model()
        except (OSError, RuntimeError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        print(f"ok  hand landmarker: {path} ({MODEL['bytes']} bytes, sha256 {MODEL['sha256'][:12]}..., {MODEL['licence']}); run `uv run reels lock` to pin it")
        if not args.cutout:
            return 0
    if not args.cutout:
        print("Nothing to set up. Use --hands, --cutout for the background-matting models or --sfx-kit PATH.", file=sys.stderr)
        return 1
    from reels.cutout.setup import WORKER_DEPS, setup_cutout

    try:
        setup_cutout()
    except (OSError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print("The GPU worker builds its own isolated environment on first use (" + ", ".join(WORKER_DEPS) + ").")
    return 0


def _cutout(args: argparse.Namespace) -> int:
    from reels.cutout.run import CutoutError
    from reels.ff import FFmpegError
    from reels.project import ProjectError
    from reels.render.run import matte_insert

    try:
        r = matte_insert(args.slug, args.id, args.engine)
    except (ProjectError, CutoutError, FFmpegError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"{r['id']}: {r.get('provider')}, {r.get('fps')} fps, {r.get('seconds')} s, frames {r.get('parity')}, "
          f"text {r['visible']:.0%} visible{' (cached matte)' if r.get('cached') else ''}\n  matte: {r['matte']}")
    return 0


def _insert(args: argparse.Namespace) -> int:
    from reels.project import Project, ProjectError
    from reels.render.insert import build_insert

    try:
        accent = args.accent
        if accent is None:
            import json

            from reels.paths import find_repo_root
            from reels.project import load_yaml

            project = Project.open(args.slug)
            plan = json.loads(project.plan_path.read_text(encoding="utf-8")) if project.plan_path.exists() else {}
            from reels.plan.style import load_effective

            preset_data = load_effective(plan, find_repo_root(), "clean-punch")
            accent = (preset_data.get("captions") or {}).get("accent") or "#FFD400"
            if accent == "auto":                         # the measured look (reels look), like the render
                from reels.render.run import resolve_look

                accent = resolve_look(project, preset_data)["captions"]["accent"]
        plan_pip = False
        try:
            import json as _json

            _plan = _json.loads(Project.open(args.slug).plan_path.read_text(encoding="utf-8"))
            plan_pip = bool(next((i for i in _plan.get("inserts") or [] if i.get("id") == args.id), {}).get("pip"))
        except (OSError, ValueError, ProjectError):
            pass
        data = None
        if args.data:
            import json as _j
            from pathlib import Path as _P

            raw = _P(args.data[1:]).read_text(encoding="utf-8") if args.data.startswith("@") else args.data
            try:
                data = _j.loads(raw)
            except ValueError as exc:
                raise ProjectError(f"--data is not valid JSON: {exc}") from None
        build_insert(args.slug, args.id, args.template, args.text, accent, args.duration, args.compact,
                     number=args.number, emph=args.emph, pip=args.pip or plan_pip, data=data,
                     use_cache=not args.no_cache)
    except ProjectError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


def _refs(args: argparse.Namespace) -> int:
    from reels.ff import FFmpegError
    from reels.refs.measure import RefError

    try:
        if args.refs_command == "analyze":
            import json

            from reels.refs.measure import analyze

            out = analyze(args.ref_id)
            m = json.loads(out.read_text(encoding="utf-8"))
            p, t = m["pacing"], m["tempo"]
            print(f"{args.ref_id}: {m['duration_s']} s, {p['cuts']} cuts, median shot {p['shot_median_s']} s, "
                  f"{p['cuts_first_3s']} cut(s) in the first 3 s, {m['loudness_lufs']} LUFS, "
                  + (f"{t['bpm']} BPM (confidence {t['confidence']})" if (t['confidence'] or 0) >= 3 else "no clear beat")
                  + f"; captions band {m['captions']['band']}")
            print(f"Wrote {out}. Next: uv run reels refs sheet {args.ref_id}")
        elif args.refs_command == "sheet":
            from reels.refs.cut_sheet import build_sheet

            print(f"Wrote {build_sheet(args.ref_id)}. Hand it and measured.json to the ref-analyst subagent.")
        elif args.refs_command == "aggregate":
            from reels.refs.aggregate import write_patterns

            out, skipped = write_patterns()
            for s in skipped:
                print(f"skipped {s}", file=sys.stderr)
            print(f"Wrote {out}")
        elif args.refs_command == "atomize":
            from reels.refs.recipes import atomize
            from reels.refs.techniques import load

            a = atomize(args.ref_id, load())
            print(f"{args.ref_id}: {a['recipes']} recipe(s) -> {a['path']}; library/references.json updated")
            for w in a["warnings"]:
                print(f"  warn: {w}")
        elif args.refs_command == "extract":
            from reels.refs.recipes import atomize
            from reels.refs.techniques import extract, load

            r = extract(args.ref_id, load())
            a = atomize(args.ref_id, load())
            print(f"  {a['recipes']} recipe(s) (creative atoms) -> {a['path']}")
            print(f"{args.ref_id}: {r['evidence_added']} new evidence row(s) for {len(r['matched'])} technique(s)"
                  + (f": {', '.join(r['matched'])}" if r["matched"] else ""))
            print(f"  {r['relations']} new relation(s) between techniques (library/techniques/combinations.json)")
            for line in r["inbox"]:
                print(f"  inbox: {line}")
            for w in r["warnings"]:
                print(f"  warn: {w}")
            print("Evidence: library/techniques/evidence.json. Inbox lines become techniques once you write them up.")
        else:
            from reels.refs.aggregate import promote

            print(f"Wrote {promote(args.ref_id, args.name)} (status: draft). Render a draft with it before approving.")
    except (RefError, FFmpegError, FileNotFoundError, FileExistsError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    from reels.env import load_env
    from reels.paths import find_repo_root

    load_env(find_repo_root() / ".env")
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0
    # Every terminal run, and every command it starts, leaves one line in logs/journal.jsonl (reels/journal.py).
    from reels import journal

    with journal.record(find_repo_root(), list(sys.argv[1:] if argv is None else argv),
                        getattr(args, "slug", None) if isinstance(getattr(args, "slug", None), str) else None,
                        argv_given=argv is not None) as run:
        code = _dispatch(args)
        run["exit"] = code
    return code


def _dispatch(args: argparse.Namespace) -> int:
    if args.command in ("status", "next", "watch", "journal", "insights"):
        return _autonomy(args)
    if args.command == "doctor":
        from reels.doctor import run_doctor

        return run_doctor(as_json=args.json, write=not args.no_write)
    if args.command == "asr":
        return _asr(args)
    if args.command == "qa":
        return _qa(args)
    if args.command == "sheet":
        return _sheet(args.slug)
    if args.command == "insert":
        return _insert(args)
    if args.command == "setup":
        return _setup(args)
    if args.command == "learn":
        return _learn(args)
    if args.command == "moments":
        return _moments(args)
    if args.command == "asr-fix":
        return _asr_fix(args)
    if args.command == "beats":
        return _beats(args)
    if args.command == "eyes":
        from reels.ingest.run import refresh_faces
        from reels.project import ProjectError

        try:
            print(f"Wrote {refresh_faces(args.slug)}")
        except (ProjectError, FileNotFoundError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        return 0
    if args.command == "visuals":
        return _visuals(args)
    if args.command == "pacing":
        return _pacing(args)
    if args.command == "sound":
        return _sound(args)
    if args.command == "enhance":
        return _enhance(args)
    if args.command == "reframe":
        return _reframe(args)
    if args.command == "separate":
        return _separate(args)
    if args.command == "hands":
        return _hands(args)
    if args.command == "layouts":
        return _layouts(args)
    if args.command == "style":
        return _style(args)
    if args.command == "assets":
        return _assets(args)
    if args.command == "prosody":
        return _prosody(args)
    if args.command == "story":
        return _story(args)
    if args.command == "semantics":
        return _semantics(args)
    if args.command == "phrases":
        return _phrases(args)
    if args.command == "speech":
        return _speech(args)
    if args.command == "devices":
        return _devices(args)
    if args.command == "profile":
        return _profile(args)
    if args.command == "techniques":
        return _techniques(args)
    if args.command == "resources":
        return _resources(args)
    if args.command == "playbook":
        return _playbook(args)
    if args.command == "recipes":
        return _recipes(args)
    if args.command == "relations":
        return _relations(args)
    if args.command == "look":
        import json as _json

        from reels.look import measure

        out = measure(args.slug)
        lk = _json.loads(out.read_text(encoding="utf-8"))
        print(f"{args.slug}: accent {lk['accent']} ({lk['accent_contrast']}:1 on the caption band), white text "
              f"{lk['text_contrast']}:1 -> halo {'on' if lk['halo'] else 'off'}, paper {lk['tone']}, grade {lk['grade'] or 'none'}")
        print(f"band colours: {', '.join(b['rgb'] + f' {b[chr(115) + chr(104) + chr(97) + chr(114) + chr(101)]:.0%}' for b in lk['band'])}")
        print(f"Wrote {out}")
        return 0
    if args.command == "cover":
        from reels.ff import FFmpegError
        from reels.project import ProjectError
        from reels.render.cover import make_cover

        try:
            print(f"Wrote {make_cover(args.slug, args.text, args.emph)}")
        except (ProjectError, FFmpegError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        return 0
    if args.command == "golden":
        from reels import golden
        from reels.project import ProjectError

        try:
            if args.action == "snapshot":
                print(f"Wrote {golden.snapshot(args.slug)}")
                return 0
            changed = golden.check(args.slug)
        except (ProjectError, FileNotFoundError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        print(f"{args.slug}: identical" if not changed else f"{args.slug}: " + "; ".join(changed))
        return 0 if not changed else 1
    if args.command == "lock":
        from reels.lockfile import write

        print(f"Wrote {write()}")
        return 0
    if args.command == "cutout":
        return _cutout(args)
    if args.command == "creative":
        return _creative(args)
    if args.command in ("captions", "clean", "reference"):
        return _maintain(args)
    if args.command in ("new", "ingest", "plan", "approve", "render"):
        return _phase1(args)
    if args.command == "refs":
        return _refs(args)
    return _not_built(args.command)


def _autonomy(args: argparse.Namespace) -> int:
    """status, next, watch, journal, insights: the layer that notices, acts on safe steps, remembers and learns."""
    import json

    from reels import autopilot, insights, journal, status
    from reels.paths import find_repo_root

    repo = find_repo_root()
    if args.command == "status":
        if args.slug and not (repo / "projects" / args.slug).is_dir():
            print(f"error: no project {args.slug!r} in {repo / 'projects'}", file=sys.stderr)
            return 1
        items = status.collect(repo, args.slug)
        if args.json:
            print(json.dumps(status.as_json(items), indent=2, ensure_ascii=False))
        else:
            print(status.format_items(items, args.limit))
        return 0
    if args.command == "journal":
        rows = journal.read(repo, args.slug)
        if args.failed:
            rows = [r for r in rows if not r.get("ok")]
        print(journal.format_rows(rows[-args.last:]) if rows else ("No failed runs." if args.failed else "No runs recorded yet."))
        return 0
    if args.command == "insights":
        out, found = insights.write(repo)
        items = insights.attention(repo, found)
        print(status.format_items(items) if items else "No pattern across videos needs attention.")
        print(f"Wrote {out}")
        return 0
    try:
        if args.command == "next":
            if not (repo / "projects" / args.slug).is_dir():
                print(f"error: no project {args.slug!r}", file=sys.stderr)
                return 1
            res = autopilot.run_until_gate(repo, args.slug, main, max_steps=args.max_steps, dry_run=args.dry_run)
            print(f"next: ran {len(res['ran'])} step(s); {res['stopped']}")
            if res["waiting"]:
                print(status.format_items(res["waiting"]))
            return 0 if all((d.get("exit") or 0) == 0 for d in res["ran"]) else 1
        every = max(60, args.every) if args.every else None
        return autopilot.watch(repo, main, every_s=every, max_steps=args.max_steps)
    except autopilot.Busy as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
