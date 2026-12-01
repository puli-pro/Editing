# Technique library: the creative vocabulary that grows with every reference

Each technique is one reusable editing decision, stored as data so it can be searched, matched to a video,
combined, applied and checked. Markdown descriptions alone do not improve editing; these entries are structured
so the pipeline can act on them.

Files: one YAML list per category (`hook.yaml`, `caption.yaml`, ...). Evidence written by `reels refs extract`
lives in `evidence.json` (machine-written, merged at load). Usage outcomes live in `learnings/technique_stats.json`.

## Fields

| Field | Meaning |
|---|---|
| `id` | kebab-case, unique, never reused |
| `category` | hook, structure, pacing, caption, typography, transition, motion, colour, sound, graphics, composition |
| `name`, `summary` | what it is, in one line each |
| `signals.any` / `signals.all` | profile signals (src/reels/refs/profile.py SIGNALS) that make it relevant; `any` empty = relevant to every video |
| `avoid` | signals that rule it out |
| `core` | baseline craft: chosen for every video it fits, costs nothing from the budget |
| `slot` | exclusive slot (e.g. `caption.emphasis`): one technique per slot per reel |
| `cost` | visual density units; a reel's budget is about one unit per 6 s, so restraint is enforced |
| `apply` | how the pipeline realises it (see below); `reels techniques check` looks for it in the plan |
| `verify` | what the frame review must see for it to count as done well |
| `pairs_with` / `conflicts` | ids that strengthen it / that cannot share a reel with it |
| `evidence` | where it comes from: `{source, kind, confidence, at, note}`; no evidence, no technique |
| `measure` / `card_match` | how `reels refs extract` recognises it in a new reference (measured.json field rule / card text) |
| `status` | `proven` (kept in a reviewed render), `built` (the pipeline can do it), `candidate` (an idea not yet buildable) |

## `apply` keys

- `insert_template: <name>`: a plan insert uses hyperframes/templates/<name> (`template` field or file name)
- `insert_pip: true`: a card insert keeps the speaker in a circle
- `moment: <type>`: a `moments` entry of that type (library/moments.yaml)
- `transition: <kind>`: a segment with that transition
- `preset: {dotted.key: value}`: the plan's preset sets it (`value: any` = set at all)
- `plan: [dotted.key]`: the plan sets the key
- `auto: "<what>"`: the pipeline always does it; nothing to plan

## Sources

`site:santosh` (the creative reference site), `ref:<id>` (a measured reference in refs/), `creator-edit:<slug>`
(the creator's own hand edit), `user:<date>` (the creator's direct note), `review:<phase>` (an art review or frame
check of our render), `research:<doc>` (a cited finding), `measure:<what>` (our own measurement).
