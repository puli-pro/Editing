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

# command name -> (phase that builds it, one-line help)
PLANNED: dict[str, tuple[int, str]] = {
    "ingest": (1, "Proxy, words.json, silence map, face boxes, takes_packed.md"),
    "plan validate": (1, "Check edit_plan.json against the schema"),
    "approve": (1, "Hash edit_plan.json into approved.json (you run this, never Claude)"),
    "render": (1, "One-pass FFmpeg render: --draft is always allowed, --final needs approval"),
    "qa": (3, "Deterministic checks: spec, loudness, safe zone, face/caption overlap, drift"),
    "sheet": (3, "Build the single contact sheet Claude reviews"),
    "refs analyze": (5, "Measure a reference reel: cuts, pacing, beats, palette, caption regions"),
    "refs sheet": (5, "Cut-triplet contact sheet for one reference reel"),
    "refs aggregate": (5, "Combine technique cards into library/patterns.md"),
    "insert": (5, "Render one HyperFrames insert as an alpha overlay"),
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
        p = sub.add_parser(name, help=f"[Phase {PLANNED[name][0]}] {phase_help}")
        p.add_argument("slug", help="Project folder name under projects/")
        return p

    slug_cmd("ingest", PLANNED["ingest"][1])
    slug_cmd("approve", PLANNED["approve"][1])
    render = slug_cmd("render", PLANNED["render"][1])
    mode = render.add_mutually_exclusive_group(required=True)
    mode.add_argument("--draft", action="store_true")
    mode.add_argument("--final", action="store_true")
    slug_cmd("qa", PLANNED["qa"][1])
    slug_cmd("sheet", PLANNED["sheet"][1])
    slug_cmd("insert", PLANNED["insert"][1])
    slug_cmd("cutout", PLANNED["cutout"][1])

    plan = sub.add_parser("plan", help="Edit plan tools")
    plan_sub = plan.add_subparsers(dest="plan_command", metavar="<plan command>", required=True)
    pv = plan_sub.add_parser("validate", help=f"[Phase 1] {PLANNED['plan validate'][1]}")
    pv.add_argument("slug")

    refs = sub.add_parser("refs", help="Reference Intelligence tools")
    refs_sub = refs.add_subparsers(dest="refs_command", metavar="<refs command>", required=True)
    for name in ("analyze", "sheet"):
        rp = refs_sub.add_parser(name, help=f"[Phase 5] {PLANNED['refs ' + name][1]}")
        rp.add_argument("ref_id", help="Folder name under refs/")
    refs_sub.add_parser("aggregate", help=f"[Phase 5] {PLANNED['refs aggregate'][1]}")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0
    if args.command == "doctor":
        from reels.doctor import run_doctor

        return run_doctor(as_json=args.json, write=not args.no_write)
    if args.command == "plan":
        return _not_built(f"plan {args.plan_command}")
    if args.command == "refs":
        return _not_built(f"refs {args.refs_command}")
    return _not_built(args.command)


if __name__ == "__main__":
    raise SystemExit(main())
