# Recipes: creative atoms extracted from references

One file per reference (`<ref-id>.json`), written by `reels refs atomize <ref-id>` (also run by `reels refs extract`).
Each recipe is one concrete creative element seen in one reference: the technique it instantiates, its parameters
(measured values and the analyst's `params:`), timestamps and frames in the reference, characteristics (energy,
attention, register, emotion), when it applies, why the editor did it there, what it was composed with, provenance,
status (`observed` > `adapted` > `validated`) and use metrics. `source_reference_id` links back to the untouched
reference (`refs/<id>/measured.json`, `library/refs/<id>.md`, indexed in `library/references.json`).

Do not edit these files by hand: change the reference card (technique links with `at`, `evidence`, `reason`,
`with`, `applies_when`, `params`) and re-run `reels refs atomize`. Ids are stable (`rcp-<ref>-<technique>`), so
metrics and status survive re-extraction.

Schema: `library/schema/recipe.schema.json`. Retrieval: `reels recipes list|search|show|validate`. Use in a reel:
`reels techniques blueprint <slug>` picks the best recipe per chosen technique for that video.
Full model: `docs/creative-intelligence-schema.md`.
