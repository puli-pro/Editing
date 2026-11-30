"""qa_patch.json: small mechanical fixes that never touch the approved plan.

`reels qa --fix` writes it; both draft and final renders apply it. Because edit_plan.json is
unchanged, its approval hash stays valid. Only these fields are accepted, within these limits;
anything bigger is a creative change and needs a new plan and a new approval.

    {
      "caption_y_px": -24,            # move captions up (-) or down (+), at most 40 px
      "gain_db": 1.5,                 # after loudness normalisation, at most +/- 3 dB
      "words_per_card": 2,            # 1-4
      "segment_pad_ms": {"hook": [40, 160]},   # each value 0-300 and within 150 ms of the plan's
      "caption_backing": true,        # translucent dark box behind captions (low-contrast backgrounds)
      "reasons": ["loudness -15.6 LUFS -> +1.5 dB"]
    }
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

from reels.plan.schema import PAD_MS_DEFAULT, PAD_MS_MAX

LIMITS = {"caption_y_px": 40, "gain_db": 3.0, "pad_change_ms": 150}
FIELDS = {"caption_y_px", "gain_db", "words_per_card", "segment_pad_ms", "caption_backing", "reasons"}


class PatchError(ValueError):
    pass


def validate_patch(patch: dict, plan: dict) -> list[str]:
    errors = []
    unknown = set(patch) - FIELDS
    if unknown:
        errors.append(f"qa_patch: fields not allowed: {', '.join(sorted(unknown))} (only {', '.join(sorted(FIELDS))})")
    y = patch.get("caption_y_px", 0)
    if not isinstance(y, int) or abs(y) > LIMITS["caption_y_px"]:
        errors.append(f"qa_patch: caption_y_px must be an integer within +/-{LIMITS['caption_y_px']}")
    g = patch.get("gain_db", 0.0)
    if not isinstance(g, (int, float)) or abs(g) > LIMITS["gain_db"]:
        errors.append(f"qa_patch: gain_db must be within +/-{LIMITS['gain_db']}")
    if not isinstance(patch.get("caption_backing", False), bool):
        errors.append("qa_patch: caption_backing must be true or false")
    w = patch.get("words_per_card")
    if w is not None and not (isinstance(w, int) and 1 <= w <= 4):
        errors.append("qa_patch: words_per_card must be 1-4")
    plan_pads = {s.get("id"): s.get("pad_ms", list(PAD_MS_DEFAULT)) for s in plan.get("segments", [])}
    for sid, pad in (patch.get("segment_pad_ms") or {}).items():
        if sid not in plan_pads:
            errors.append(f"qa_patch: segment {sid!r} is not in the plan")
            continue
        if not (isinstance(pad, list) and len(pad) == 2 and all(isinstance(p, int) and 0 <= p <= PAD_MS_MAX for p in pad)):
            errors.append(f"qa_patch: segment_pad_ms[{sid}] must be [before, after], 0-{PAD_MS_MAX} each")
            continue
        if any(abs(a - b) > LIMITS["pad_change_ms"] for a, b in zip(pad, plan_pads[sid])):
            errors.append(f"qa_patch: segment_pad_ms[{sid}] moves a cut more than {LIMITS['pad_change_ms']} ms")
    return errors


def load_patch(project_root: Path, plan: dict) -> dict:
    path = project_root / "qa_patch.json"
    if not path.exists():
        return {}
    patch = json.loads(path.read_text(encoding="utf-8"))
    errors = validate_patch(patch, plan)
    if errors:
        raise PatchError("; ".join(errors))
    return patch


def apply_to_plan(plan: dict, patch: dict) -> dict:
    """The plan as rendered: approved content plus whitelisted mechanical changes."""
    if not patch:
        return plan
    out = copy.deepcopy(plan)
    for seg in out.get("segments", []):
        if seg.get("id") in (patch.get("segment_pad_ms") or {}):
            seg["pad_ms"] = list(patch["segment_pad_ms"][seg["id"]])
    if patch.get("words_per_card"):
        out.setdefault("captions", {})["words_per_card"] = patch["words_per_card"]
    return out


def save_patch(project_root: Path, patch: dict, plan: dict) -> Path:
    errors = validate_patch(patch, plan)
    if errors:
        raise PatchError("; ".join(errors))
    path = project_root / "qa_patch.json"
    path.write_text(json.dumps(patch, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path
