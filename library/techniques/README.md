# Technique library: the creative vocabulary that grows with every reference

Each technique is one reusable editing decision, stored as data so it can be searched, matched to a video,
combined, applied and checked. Markdown descriptions alone do not improve editing; these entries are structured
so the pipeline can act on them.

Files: YAML lists by theme (`hook.yaml`, `caption.yaml`, `cinematic.yaml`, ...). Machine-written, merged at load:
`evidence.json` (rows from references: time, frames, reason, conditions) and `combinations.json` (how techniques
were used together: relation, source, time, reason; and how combinations were rated). Learning lives in
`learnings/technique_stats.json` (observed + rated), `learnings/ratings.jsonl` (every explicit evaluation) and
`learnings/decisions/<slug>.json` (every selection: chosen, rejected, at which stage and why).

## Fields

| Field | Meaning |
|---|---|
| `id` | kebab-case, unique, never reused |
| `category` | hook, structure, pacing, caption, typography, transition, motion, colour, sound, graphics, composition |
| `character` | `{energy: 0 neutral / 1 calm / 2 medium / 3 high, attention: invisible / ambient / secondary / primary, register: [informational, editorial, cinematic, playful]}`: what the technique does to the viewer, used by the compatibility engine |
| `name`, `summary` | what it is, in one line each |
| `signals.any` / `signals.all` | profile signals (src/reels/refs/profile.py SIGNALS) that make it relevant; `any` empty = relevant to every video |
| `avoid` | signals that rule it out |
| `latin_only` | `true` for effects that split/space characters (blocked unless captions are `english` or `tenglish`) |
| `core` | baseline craft: chosen for every video it fits, costs nothing from the budget |
| `slot` | exclusive slot (e.g. `caption.emphasis`): one technique per slot per reel |
| `on_demand` | `true` for a kind of picture or moment the planners place where the content needs it (`reels visuals`, `reels moments`): the engine decides whether this reel may use it at all; chosen but unused is not a warning |
| `cost` | visual density units; a reel's budget is about one unit per 6 s, so restraint is enforced |
| `apply` | how the pipeline realises it (see below); `reels techniques check` looks for it in the plan |
| `verify` | what the frame review must see for it to count as done well |
| `pairs_with` / `conflicts` | ids that strengthen it / that cannot share a reel with it |
| `evidence` | where it comes from: `{source, kind, confidence, at, note}`; no evidence, no technique |
| `measure` / `card_match` | how `reels refs extract` recognises it in a new reference (measured.json field rule / card text) |
| `status` | `proven` (kept in a reviewed render), `built` (the pipeline can do it), `candidate` (an idea not yet buildable) |

## How a recipe is chosen (the Creative Compatibility Engine, `reels techniques select`)

1. **Retrieve** techniques whose signals the video has (`all` present, at least one `any`, no `avoid`).
2. **Filter** against the footage: energy two steps from the video's target is rejected unless the video demands the
   technique; a register the video does not speak is ranked down; candidates only with `--include-candidates`.
3. **Complement**: `pairs_with` and combinations seen together in references or rated coherent raise a technique;
   a combination rated as clashing blocks it.
4. **Evaluate**: one technique per slot; primaries (attention-takers) capped by length (one per 12 s); non-core
   camera moves within one energy step of each other; one colour theme.
5. **Declutter**: conflicts, requirements, density budget (one unit per 6 s, at least one).
6. **Necessary only**: tiers before scores: core craft, then techniques the video demands, then generic ones.
   Evidence and learning only order techniques inside a tier.
7. **Record**: the decision log (chosen, rejected with stage and reason).

## Learning only from explicit evaluation

- `reels learn` records what happened between the first and final plan. Removals and additions by the creator are
  manual corrections and count; a technique that merely survived ("kept") does not count as a success.
- `reels techniques rate <slug> --good ids --bad ids --recipe good|bad --source human|review --note "..."` records
  explicit verdicts: the creator's, or the frame review's checklist result. `--recipe` rates the combination as a
  whole (every pair the plan used together).
- The learning term is shrunk until a technique has a few outcomes (n / (n + 3)) and capped at +-25% of its
  evidence-and-signal score, so early reels cannot lock the style.
- `reels techniques promote` advises status changes (built -> proven after 2+ good ratings on 2+ reels and none
  bad; review when ratings and removals go against it). The creator decides; the YAML is edited by hand.

## `apply` keys

- `insert_template: <name>`: a plan insert uses hyperframes/templates/<name> (`template` field or file name)
- `insert_effect: <name>`: distinguishes a parameterised template effect (`data.effect`, e.g. `kinetic-text`) in `realised()` and `blueprint` word windows
- `insert_pip: true`: a card insert keeps the speaker in a circle
- `moment: <type>`: a `moments` entry of that type (library/moments.yaml)
- `transition: <kind>`: a segment with that transition
- `preset: {dotted.key: value}`: the plan's preset sets it (`value: any` = set at all)
- `plan: [dotted.key]`: the plan sets the key
- `auto: "<what>"`: the pipeline always does it; nothing to plan

## Sources

`site:santosh` (the creative reference site), `ref:<id>` (a measured reference in refs/), `creator-edit:<slug>`
(the creator's own hand edit), `user:<date>` (the creator's direct note), `review:<phase>` (an art review or frame
check of our render), `research:<doc>` (a cited finding), `research:resources/<id>` (a tool or repo in library/resources/tools.yaml,
checked by `reels resources validate`), `measure:<what>` (our own measurement).
