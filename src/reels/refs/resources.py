"""The resources catalogue (library/resources/): tools, repos and asset packs, and the production rules gathered with them.

`tools.yaml` says what each resource is, its licence, how reels may use it (reuse / study / external / avoid), where
it stands in reels (adopted ... rejected) and which techniques in library/techniques/ it is the source for.
`rules.yaml` holds production rules and numbers with where reels stands on each.

Validation keeps the catalogue honest: a resource can be marked `reuse` only under a permissive licence, every
technique it names exists, and every technique citing `research:resources/<id>` points at an entry here.
"""

from __future__ import annotations

import re
from pathlib import Path

from reels.paths import find_repo_root
from reels.project import load_yaml

USES = ("reuse", "study", "external", "avoid")
STATUSES = ("adopted", "partial", "planned", "reference", "lead", "rejected")
PERMISSIVE = ("MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "CC0-1.0", "Unlicense")
RESTRICTED = ("GPL-3.0", "AGPL-3.0", "PolyForm-Noncommercial-1.0.0", "PolyForm-Shield-1.0.0", "CC-BY-NC-4.0",
              "CC-BY-NC-SA-4.0", "Remotion", "custom", "none", "unverified")
LICENCES = PERMISSIVE + RESTRICTED
AREAS = ("hook", "structure", "pacing", "caption", "typography", "transition", "motion", "colour", "sound",
         "graphics", "composition", "qa", "asr", "ingest", "render", "workflow", "assets", "cutout")
RULE_STATUSES = ("enforced", "partial", "differs", "not_yet")
CITE = "research:resources/"


def res_dir(repo: Path | None = None) -> Path:
    return (repo or find_repo_root()) / "library" / "resources"


def load(repo: Path | None = None) -> list[dict]:
    return list(load_yaml(res_dir(repo) / "tools.yaml") or [])


def load_rules(repo: Path | None = None) -> list[dict]:
    return list(load_yaml(res_dir(repo) / "rules.yaml") or [])


def validate(tools: list[dict], rules: list[dict], techniques: list[dict]) -> list[str]:
    errors: list[str] = []
    tech_ids = {t.get("id") for t in techniques}
    ids = [r.get("id") for r in tools]
    for r in tools:
        rid = r.get("id") or "?"
        where = f"tools.yaml:{rid}"
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", str(rid)):
            errors.append(f"{where}: id must be kebab-case")
        if ids.count(rid) > 1:
            errors.append(f"{where}: duplicate id")
        for k in ("name", "url", "what", "sources"):
            if not r.get(k):
                errors.append(f"{where}: missing {k}")
        if r.get("url") and not str(r["url"]).startswith("https://"):
            errors.append(f"{where}: url must be https")
        lic, use = r.get("licence"), r.get("use")
        if lic not in LICENCES:
            errors.append(f"{where}: licence {lic!r} must be one of {', '.join(LICENCES)}")
        if use not in USES:
            errors.append(f"{where}: use must be one of {', '.join(USES)}")
        if r.get("status") not in STATUSES:
            errors.append(f"{where}: status must be one of {', '.join(STATUSES)}")
        # The licence decides what we may do with the code: copying it needs a permissive licence.
        if use == "reuse" and lic not in PERMISSIVE:
            errors.append(f"{where}: use reuse needs a permissive licence ({', '.join(PERMISSIVE)}), not {lic}")
        if lic in ("AGPL-3.0", "PolyForm-Noncommercial-1.0.0", "PolyForm-Shield-1.0.0", "none") and use == "external":
            errors.append(f"{where}: {lic} is study or avoid only, never wired into the pipeline")
        for a in r.get("areas") or []:
            if a not in AREAS:
                errors.append(f"{where}: area {a!r} must be one of {', '.join(AREAS)}")
        if not r.get("areas"):
            errors.append(f"{where}: needs at least one area")
        for tid in r.get("techniques") or []:
            if tid not in tech_ids:
                errors.append(f"{where}: names unknown technique {tid!r}")
    known = set(ids)
    for t in techniques:
        for e in t.get("evidence") or []:
            src = str(e.get("source") or "")
            if src.startswith(CITE) and src[len(CITE):] not in known:
                errors.append(f"{t.get('_file', '?')}:{t.get('id')}: cites {src}, which is not in library/resources/tools.yaml")
    rule_ids = [x.get("id") for x in rules]
    for x in rules:
        rid = x.get("id") or "?"
        where = f"rules.yaml:{rid}"
        if rule_ids.count(rid) > 1:
            errors.append(f"{where}: duplicate id")
        if x.get("area") not in AREAS:
            errors.append(f"{where}: area must be one of {', '.join(AREAS)}")
        if not x.get("rule"):
            errors.append(f"{where}: missing rule")
        if (x.get("reels") or {}).get("status") not in RULE_STATUSES:
            errors.append(f"{where}: reels.status must be one of {', '.join(RULE_STATUSES)}")
        for s in x.get("sources") or []:
            if s not in known:
                errors.append(f"{where}: source {s!r} is not in tools.yaml")
    return errors


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def search(tools: list[dict], query: str = "", area: str | None = None, use: str | None = None,
           status: str | None = None, limit: int = 25) -> list[tuple[float, dict]]:
    """Rank resources by the words in id, name, what, notes, parts and the techniques they feed."""
    q = _tokens(query)
    fields = {"id": 3.0, "name": 2.5, "areas": 2.0, "what": 1.5, "techniques": 1.2, "notes": 0.7, "parts": 0.7}
    out = []
    for r in tools:
        if area and area not in (r.get("areas") or []):
            continue
        if use and r.get("use") != use:
            continue
        if status and r.get("status") != status:
            continue
        score = 0.0
        for f, w in fields.items():
            v = r.get(f)
            if isinstance(v, list):
                v = " ".join(" ".join(str(x) for x in p.values()) if isinstance(p, dict) else str(p) for p in v)
            toks = _tokens(str(v or ""))
            score += w * sum(1 for x in q if any(tok.startswith(x) for tok in toks))
        if q and score == 0:
            continue
        score += {"adopted": 0.6, "partial": 0.5, "planned": 0.4}.get(r.get("status"), 0.0)
        out.append((round(score, 2), r))
    out.sort(key=lambda p: (-p[0], p[1].get("id", "")))
    return out[:limit]


def for_technique(tools: list[dict], technique_id: str) -> list[dict]:
    """Resources that are a source for one technique (to build it, or to read before building it)."""
    return [r for r in tools if technique_id in (r.get("techniques") or [])]
