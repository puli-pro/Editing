# Creative Intelligence Schema (v2, 2026-12-02)

Five entity types, each in its own place, linked by ids. Claude retrieves and composes them; code validates them.

```mermaid
erDiagram
    REFERENCE ||--o{ RECIPE : "atomized into"
    TECHNIQUE ||--o{ RECIPE : "is the class of"
    TECHNIQUE ||--o{ RELATION : "from / to"
    RECIPE |o--o{ RELATION : "from / to"
    EVALUATION }o--|| TECHNIQUE : "rates"
    EVALUATION }o--o| RELATION : "validates a combination"
    DECISION }o--o{ TECHNIQUE : "chose or rejected"
    DECISION }o--o{ RECIPE : "blueprint uses"

    REFERENCE {
        string id PK
        json measured "refs/id/measured.json"
        string card "library/refs/id.md"
        list recipe_ids
    }
    RECIPE {
        string id PK
        string technique_id FK
        string source_reference_id FK
        json parameters "layout to adapt; paint is reference-only"
        list timestamps
        string reason
        string status
    }
    TECHNIQUE {
        string id PK
        string category
        list signals
        json apply
        list verify
        string status "candidate, built, proven"
    }
    RELATION {
        string from FK
        string to FK
        string type "complements, conflicts, requires, alternative, co_occurs"
        float score
        string basis "validated, observed, curated, predicted"
    }
    EVALUATION {
        string source "human, review, qa, correction"
        list good
        list bad
        string recipe_verdict
    }
    DECISION {
        string slug
        list chosen
        list left_out "with stage and why"
    }
```

How the entities flow at selection time is drawn in [architecture.md](architecture.md) §2.

| Entity | Where | Written by | What it is |
|---|---|---|---|
| **Reference** | `refs/<id>/measured.json` + `library/refs/<id>.md` (source of truth), indexed in `library/references.json` | `reels refs analyze`, the ref-analyst card, `reels refs atomize` (index) | One whole reel: metadata, measurements, judged analysis, and the ids of the recipes extracted from it. Never altered by extraction |
| **Recipe** (creative atom) | `library/recipes/<ref-id>.json` | `reels refs atomize` | One concrete, reusable creative element seen in one reference: a hook, typography, transition, pacing, zoom, sound or colour treatment, with parameters, timestamps, characteristics, applicability, reason and provenance. `source_reference_id` links it back |
| **Technique** | `library/techniques/*.yaml` | curated (Claude + creator), evidence merged from references | The abstract, reusable decision a recipe is an instance of: signals, apply, verify, character, status |
| **Relation** | `library/relations.json` (generated) + `library/techniques/combinations.json` (raw observations and ratings) | `reels relations build` | A typed edge between two techniques or two recipes: `complements`, `conflicts`, `requires`, `alternative`, `co_occurs`; scored per dimension with confidence, evidence and a `basis` |
| **Evaluation** | `learnings/ratings.jsonl`, `learnings/technique_stats.json`, `learnings/corrections/` | `reels techniques rate`, `reels learn`, QA | Explicit verdicts (human or review), manual corrections, QA results |
| **Decision** | `learnings/decisions/<slug>.json`, `projects/<slug>/analysis/blueprint.json` | `reels techniques select`, `reels techniques blueprint` | What was chosen and rejected for a reel and why; the editing blueprint built from recipes |

JSON Schemas: `library/schema/recipe.schema.json`, `relation.schema.json`, `reference-index.schema.json`
(documentation and validation contract; `reels recipes validate` and `reels relations validate` enforce the same
rules without extra dependencies).

## Recipe (creative atom)

```json
{
  "id": "rcp-creator-edit-hook-number-promise-header",
  "technique_id": "hook-number-promise-header",
  "category": "hook",
  "source_reference_id": "creator-edit",
  "name": "Number promise held as a header",
  "timestamps": [{"start": 2.5, "end": 10.0}, {"start": 55.0, "end": 64.0}],
  "frames": ["3.0s", "7.3s", "56.0s"],
  "parameters": {"numeral_role": "theme deep gradient", "word_case": "upper", "position": "above head", "hold_s": 7.5},
  "characteristics": {"energy": 2, "attention": "primary", "register": ["informational", "playful"],
                      "emotion": ["clear", "energetic"]},
  "applies_when": ["number_in_hook", "list_content"],
  "with": ["rcp-creator-edit-structure-bookend"],
  "reason": "the number is the promise; holding it keeps the viewer counting",
  "confidence": 0.9,
  "provenance": {"extracted_from": ["card", "measured"], "analyst": "ref-analyst", "created": "2026-12-02"},
  "status": "observed"
}
```

- `parameters` are what an editor would copy and adapt: measured values (shot length, change rate, palette, loudness)
  and the analyst's card parameters (`params:` on a technique link). Timestamps are relative to the reference; a
  blueprint maps them onto the new reel's word windows, never copies seconds into a plan.
- `status`: `observed` (seen in a reference), `adapted` (used in one of our reels), `validated` (rated good in use).
- Recipes from different references are independent: retrieve by technique, category, signals, register or text,
  and combine across references; the relation graph says whether two recipes go together.

## Relation

```json
{
  "id": "rel-0042",
  "from": "graphics-ui-demo", "to": "caption-dock-on-demo", "level": "technique",
  "type": "complements",
  "dimensions": {"pacing": 1.0, "typography": null, "transition": null, "sound": null, "visual": 0.6, "emotion": 0.5},
  "score": 0.7, "confidence": 0.8,
  "basis": "observed",
  "evidence": [{"source": "ref:creator-edit", "relation": "used together", "at": "16-28s", "reason": "..."}]
}
```

- `type`: `complements` (better together), `conflicts` (never in one reel), `requires` (only with the other),
  `alternative` (same role: choose one), `co_occurs` (seen together, no verdict yet).
- `dimensions`: -1..1 per axis the pair touches (pacing, typography, transition, sound, visual style, emotional
  direction); `null` where the pair does not interact on that axis.
- `basis` separates where a score comes from, strongest first:
  `validated` (explicit ratings of the combination in use) > `observed` (seen composed together in references) >
  `curated` (an editor's rule in the technique library) > `predicted` (computed from character: energy, attention,
  register, emotion; an AI estimate, never treated as proof).
- `confidence` grows with evidence: predicted 0.3, curated 0.6-0.8, observed 0.5 + 0.1 per reference, validated
  n / (n + 3) of ratings.

## How the pipeline uses it

1. `reels techniques select <slug>`: profile → retrieve → filter → combine (relation graph) → evaluate → select;
   decision log.
2. `reels techniques blueprint <slug>`: for each chosen technique the best recipe atom for THIS video (fit to its
   energy and register, confidence, validation), the word windows where it can land (from `reels devices` and
   `reels moments`), the parameters to adapt, and the relations that justify the combination with their basis.
3. `reels plan build` writes the automatic parts of `edit_plan.json` (style, pictures, pacing, layouts, designed phrases, enhancement), every planner
   asking the same engine (`plan/engine.py`); Claude reviews against the blueprint and edits; `reels techniques
   check` and QA verify; ratings feed back into techniques, recipes and relations (validated basis).

## Mapping to the Creative Intelligence & Decision Engine

| Stage | Where it lives |
|---|---|
| Retrieve | technique relevance gates; recipe retrieval by technique, signals, register (`reels recipes search`) |
| Filter | footage character (energy, register), candidates excluded, avoid signals |
| Combine | relation graph: complements, requires, alternatives, conflicts, per-dimension compatibility |
| Evaluate | attention hierarchy, motion consistency, colour theme, density budget, `reels techniques check`, QA |
| Select | tiers (core > demanded > generic), slots, decision log, blueprint |
| Verify | content-aware decisions (profile, devices, moments), sound design (moments, SFX, voice-first mix), visual checklist |
| Evaluation & feedback | quality checks (QA, checklist), human feedback (`rate --source human`), review (`rate --source review`), promotion advice |
