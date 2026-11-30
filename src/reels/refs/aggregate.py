"""Technique cards -> patterns -> draft presets.

card      library/refs/<id>.md, written by the ref-analyst subagent: YAML front matter with judged fields,
          each {value, confidence 0-1, evidence: [frame labels from the sheet]}, then free notes.
aggregate `reels refs aggregate`: measured.json + cards of every reference -> library/patterns.md.
          A pattern is "shared" when 3 or more references agree; fewer is listed as a one-off.
promote   `reels refs promote <ref-id> --name <preset>`: a draft preset from one reference's measurements
          and card. It never overwrites a preset, is always `status: draft`, and is used only after the
          user approves it on a real draft.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

import yaml

from reels.paths import find_repo_root

JUDGED = ("hook", "structure", "pacing_feel", "transitions", "typography", "colour_grade", "sfx_music", "replicability")
TYPO_KEYS = ("class", "case", "words_per_card", "position", "animation")
SHARED_MIN = 3
UNSEEN_MAX = 0.2          # a judged field this unsure may have no evidence; it never feeds patterns or presets


def read_card(path: Path) -> tuple[dict, list[str]]:
    """(front matter, problems). Problems make the card skip aggregation, with a reason."""
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}, ["no YAML front matter"]
    try:
        meta = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError as exc:
        return {}, [f"front matter is not valid YAML: {exc}"]
    problems = []
    judged = meta.get("judged") or {}
    for key in JUDGED:
        item = judged.get(key)
        if not isinstance(item, dict) or "value" not in item:
            problems.append(f"judged.{key} missing")
            continue
        c = item.get("confidence")
        if not isinstance(c, (int, float)) or not 0 <= c <= 1:
            problems.append(f"judged.{key}.confidence must be 0-1")
        # "Can't tell from the sheet" is an honest answer: allowed without evidence at confidence <= 0.2
        # (the first real card left typography and sound empty that way and was wrongly skipped).
        if not item.get("evidence") and not (isinstance(c, (int, float)) and c <= UNSEEN_MAX):
            problems.append(f"judged.{key}.evidence must name frames from the sheet (or set confidence <= {UNSEEN_MAX})")
    return meta, problems


def load_all(repo: Path | None = None) -> tuple[list[dict], list[str]]:
    repo = repo or find_repo_root()
    refs, skipped = [], []
    for card in sorted((repo / "library" / "refs").glob("*.md")):
        meta, problems = read_card(card)
        if problems:
            skipped.append(f"{card.name}: {'; '.join(problems)}")
            continue
        rid = meta.get("ref_id") or card.stem
        mpath = repo / "refs" / rid / "measured.json"
        measured = json.loads(mpath.read_text(encoding="utf-8")) if mpath.exists() else None
        if measured is None:
            skipped.append(f"{card.name}: refs/{rid}/measured.json missing (run `reels refs analyze {rid}`)")
            continue
        refs.append({"id": rid, "card": meta, "measured": measured})
    return refs, skipped


def _typo(r: dict, key: str):
    t = (r["card"]["judged"].get("typography") or {})
    v = t.get("value") if isinstance(t.get("value"), dict) else {}
    return v.get(key) if (t.get("confidence") or 0) >= 0.5 else None


def patterns(refs: list[dict]) -> dict:
    """Numbers across references (median and spread) and categorical votes (shared when >= 3 agree)."""
    def nums(f):
        return sorted(v for v in (f(r) for r in refs) if isinstance(v, (int, float)))

    out: dict = {"references": [r["id"] for r in refs], "numeric": {}, "votes": {}}
    for name, f in {
        "shot_median_s": lambda r: r["measured"]["pacing"].get("shot_median_s"),
        "cuts_first_3s": lambda r: r["measured"]["pacing"].get("cuts_first_3s"),
        "cuts_per_10s": lambda r: r["measured"]["pacing"].get("cuts_per_10s"),
        "loudness_lufs": lambda r: r["measured"].get("loudness_lufs"),
        "caption_top": lambda r: ((r["measured"].get("captions") or {}).get("band") or [None])[0],
    }.items():
        v = nums(f)
        if v:
            med = v[len(v) // 2]
            close = [x for x in v if abs(x - med) <= max(0.3 * abs(med), 0.05)]
            out["numeric"][name] = {"median": med, "min": v[0], "max": v[-1], "n": len(v),
                                    "shared": len(close) >= SHARED_MIN}
    for key in TYPO_KEYS:
        votes = Counter(str(v) for v in (_typo(r, key) for r in refs) if v is not None)
        if votes:
            value, count = votes.most_common(1)[0]
            out["votes"][f"typography.{key}"] = {"value": value, "count": count, "of": len(refs),
                                                 "shared": count >= SHARED_MIN}
    return out


def write_patterns(repo: Path | None = None) -> tuple[Path, list[str]]:
    repo = repo or find_repo_root()
    refs, skipped = load_all(repo)
    p = patterns(refs)
    lines = ["# Patterns", "",
             f"Built by `reels refs aggregate` from {len(refs)} reference(s): {', '.join(p['references']) or 'none'}.",
             f"Shared = {SHARED_MIN} or more references agree. A pattern becomes a preset only after you approve it.", ""]
    shared = [(k, v) for k, v in {**p["numeric"], **p["votes"]}.items() if v.get("shared")]
    lines += ["## Shared", ""]
    lines += [f"- **{k}**: {_fmt(v)}" for k, v in shared] or ["- none yet (needs at least 3 references that agree)"]
    lines += ["", "## Seen, not shared yet", ""]
    lines += [f"- {k}: {_fmt(v)}" for k, v in {**p["numeric"], **p["votes"]}.items() if not v.get("shared")] or ["- none"]
    if skipped:
        lines += ["", "## Cards skipped", ""] + [f"- {s}" for s in skipped]
    out = repo / "library" / "patterns.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out, skipped


def _fmt(v: dict) -> str:
    if "median" in v:
        return f"median {v['median']} (range {v['min']}-{v['max']}, {v['n']} refs)"
    return f"{v['value']} ({v['count']} of {v['of']} refs)"


BASE_PRESET = "editorial"   # the creative default (docs/creative-direction.md); Clean Punch carried a dated look into drafts


def promote(ref_id: str, name: str, repo: Path | None = None, base_preset: str = BASE_PRESET) -> Path:
    """Draft preset from one reference. Measured pacing sets the rhythm; the card's typography sets the
    captions where its confidence is at least 0.5; everything else keeps the base preset's values."""
    repo = repo or find_repo_root()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,40}", name):
        raise ValueError("preset name: short lowercase words with hyphens")
    out = repo / "presets" / f"{name}.yaml"
    if out.exists():
        raise FileExistsError(f"presets/{name}.yaml exists; pick another name (presets are never overwritten)")
    refs, skipped = load_all(repo)
    r = next((x for x in refs if x["id"] == ref_id), None)
    if r is None:
        why = next((s for s in skipped if s.startswith(f"{ref_id}.md")), "no technique card in library/refs/")
        raise FileNotFoundError(f"{ref_id}: {why}")
    base_file = repo / "presets" / f"{base_preset}.yaml"
    if not base_file.exists():
        base_file = repo / "presets" / "clean-punch.yaml"
    base = yaml.safe_load(base_file.read_text(encoding="utf-8"))
    pace = r["measured"]["pacing"]
    shots = [b - a for a, b in zip([0.0, *r["measured"]["cut_times"]],
                                    [*r["measured"]["cut_times"], r["measured"]["duration_s"]]) if b > a]
    if shots:
        s = sorted(shots)
        lo, hi = s[len(s) // 4], s[(3 * len(s)) // 4]
        base["pacing"]["visual_change_every_s"] = [round(max(lo, 1.0), 1), round(max(hi, lo + 0.5), 1)]
        base["pacing"]["allow_hold_up_to_s"] = round(min(max(hi * 2, 4), 12), 1)
    case = _typo(r, "case")
    wpc = _typo(r, "words_per_card")
    anim = _typo(r, "animation")
    caps = base["captions"]
    if case in ("upper", "as-spoken"):
        caps["case"] = case
    if isinstance(wpc, int) and 1 <= wpc <= 4:
        caps["words_per_card"] = [1, wpc] if wpc > 1 else [1, 1]
    if anim in ("pop", "none"):
        caps["animation"] = anim
    base.update({"name": name, "status": "draft",
                 "source": f"refs/{ref_id} (measured: {pace.get('cuts')} cuts, median shot {pace.get('shot_median_s')} s)",
                 "intent": f"Draft from reference {ref_id}; tune on a real draft before approving."})
    header = (f"# Draft preset promoted from reference `{ref_id}` by `reels refs promote`.\n"
              "# Pacing comes from measured cuts; captions from the technique card where confidence >= 0.5;\n"
              f"# everything else is `{base_file.stem}`. Not approved until the user watches a draft with it.\n")
    out.write_text(header + yaml.safe_dump(base, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return out
