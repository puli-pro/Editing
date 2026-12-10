# refs

Reference reels you like. One folder each: `refs/<ref-id>/` with the video file and a `note.md`
saying in one line why you picked it. Media is gitignored; only `library/` keeps what was learned.

Use your own screen recording or saved copy. References are studied for ideas
(pacing, typography, transitions), never rendered into an output, never downloaded automatically.

    uv run reels refs analyze <ref-id>      # measured.json (no tokens)
    uv run reels refs sheet <ref-id>        # sheet.jpg for the ref-analyst subagent
    uv run reels refs extract <ref-id>      # card links + measurements -> evidence, relations, recipe atoms
    uv run reels refs atomize <ref-id>      # recipe atoms only (library/recipes/<ref-id>.json)
    uv run reels refs aggregate             # library/patterns.md
    uv run reels refs promote <ref-id> --name <preset>   # draft preset, after you pick it
