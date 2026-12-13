# Resources: the tools, repos, assets and production rules behind the library

`library/techniques/` holds editing decisions (what goes on screen and why). This folder holds what those decisions
are built from and the craft rules around them:

| File | What it holds |
|---|---|
| `tools.yaml` | One entry per tool, repo or asset pack: licence, how we may use it, where it stands in reels, the parts worth porting, and the techniques it is a source for |
| `rules.yaml` | Production rules and numbers (cutting, safe zones, reading time, loudness, QA, Windows, licences), each with where reels stands on it |

Consolidated on 2026-12-13 from `E:\Editing\research_notes\Claude video editing repo plan\Library.md` (checked
2026-12-12) and `end_to_end_repos.md` (checked 2026-11-29 to 2026-12-10). Those notes stay where they are as the long
form; this folder is the part the pipeline and Claude can search and validate.

## Finding things

```
uv run reels resources search lut                 # rank by words
uv run reels resources list --area caption        # everything for one area
uv run reels resources list --use reuse --status planned   # code we may port and plan to
uv run reels resources show ghost-editor          # parts, techniques, notes
uv run reels resources show transition-whip-slide # which resources a technique comes from
uv run reels resources rules --status not_yet     # rules reels does not follow yet
uv run reels techniques show <id>                 # now also lists the technique's sources
uv run reels resources validate
```

## `tools.yaml` fields

| Field | Meaning |
|---|---|
| `id` | kebab-case, unique; techniques cite it as `research:resources/<id>` |
| `name`, `url` | the repo or page (https) |
| `licence` | the code licence found in the research: MIT, Apache-2.0, BSD-2-Clause, BSD-3-Clause, ISC, CC0-1.0, Unlicense, GPL-3.0, AGPL-3.0, PolyForm-Noncommercial-1.0.0, PolyForm-Shield-1.0.0, CC-BY-NC-4.0, CC-BY-NC-SA-4.0, Remotion, custom, none, unverified |
| `licence_note` | the exceptions (docs under another licence, excluded folders, weights) |
| `use` | `reuse` copy or port the code (permissive licences only, notice in THIRD_PARTY_LICENSES.md); `study` ideas only, clean-room; `external` run as a separate tool or process; `avoid` |
| `status` | `adopted` in use, `partial`, `planned` on the roadmap, `reference`, `lead` found but not verified, `rejected` |
| `areas` | technique categories plus qa, asr, ingest, render, workflow, assets, cutout |
| `what` | one line |
| `parts` | files worth porting: `{path, what, into}` (`into` is where in reels it would go) |
| `techniques` | technique ids this resource is the source for |
| `notes`, `sources` | caveats; the section of the research notes it came from |

`reels resources validate` (and `tests/test_resources.py`) refuse `use: reuse` under a non-permissive licence,
wiring AGPL, PolyForm or unlicensed code into the pipeline, unknown technique ids, and a technique that cites a
resource this file does not have.

## `rules.yaml` fields

`id`, `area`, `rule`, optional `value` (when sources disagree on numbers, all of them, ours first), `sources`
(resource ids) and `reels: {status, where}`: `enforced`, `partial`, `differs` (we chose other numbers on purpose) or
`not_yet`.

## Adding to it

1. A new tool: add an entry to `tools.yaml` with its licence read from the LICENSE file at the commit you looked at.
2. A new idea from it: add a technique to `library/techniques/<theme>.yaml` (status `candidate` until reels can
   build it) with evidence `{source: "research:resources/<id>", kind: research, confidence: 0.3-0.5}`, and list the
   technique under the tool's `techniques`.
3. A craft rule or number: add it to `rules.yaml` with where reels stands.
4. Run `uv run reels resources validate`, `uv run reels techniques validate` and `uv run reels techniques index`.

## Why files, not a database

The catalogue is small (tens to hundreds of entries), edited by hand and by Claude, reviewed in git diffs, validated
by tests, and read by the pipeline offline. YAML in the repo keeps all of that; a database would add a network
dependency and hide changes from review. Revisit if it grows into thousands of entries or needs sharing across
machines and people.
