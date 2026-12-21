"""Enhancement settings: preset < brief < plan, each feature on its own switch.

    enhance:
      color:     {mode: auto, correct: auto, look: auto, strength: auto, match_scenes: true, white_balance: true}
      audio:     {mode: auto, denoise: auto, declip: auto, eq: auto, compress: auto, deess: auto, duck: auto, fades: auto}
      stabilize: {mode: auto}

`mode` (and every sub-switch): `auto` applies only what the measurement says this footage needs (a well-lit, steady,
clean take gets nothing), `on` applies the measured treatment even when it is small, `off` never touches it.
`color.mode` switches both colour layers; `color.correct` the technical correction alone (balance, exposure, white
balance per stretch); `look: natural` (or `strength: 0`) leaves the creative grade off.
`look` is a grade id from library/creative/grades.yaml or `auto` (chosen from the content); `strength` 0-1 or `auto`.
A preset sets the house default, the brief the creator's wish for this video, and the plan what `reels enhance
--apply` decided (a block marked `source: manual` is the creator's and is never overwritten).

Precedence, exactly (second pass, 2026-12-20):
- the plan's block written by `reels enhance --apply` (`source: auto`) carries only what was *decided* from the
  footage and the content (DECIDED: the look and its strength). It fills what the preset and brief left at `auto`,
  and nothing else: switching a feature off in the brief takes effect at once, never overridden by a stale plan copy
- a plan feature block marked `source: manual` is the creator's: every key in it wins over preset and brief
- a plan block with no `source` (written by hand) is treated as manual
- an edit made by hand inside the stage's own block (a different look or strength than the stage wrote, or any key
  the stage never writes) is the creator's: it wins like a manual block, and the next `--apply` keeps it and marks it
  `source: manual` rather than overwriting it
- an approved plan is never changed by `--apply` unless asked (`--update-approved`): the approval stands
"""

from __future__ import annotations

import copy

DEFAULTS: dict = {
    "color": {"mode": "auto", "correct": "auto", "look": "auto", "strength": "auto", "match_scenes": True,
              "white_balance": True},
    "audio": {"mode": "auto", "denoise": "auto", "declip": "auto", "eq": "auto", "compress": "auto", "deess": "auto",
              "duck": "auto", "fades": "auto"},
    "stabilize": {"mode": "auto"},
}
MODES = ("auto", "on", "off")
DECIDED = {"color": ("look", "strength")}          # what an auto plan block may carry
DECIDED_ALL = {k for v in DECIDED.values() for k in v}
FEATURES = tuple(DEFAULTS)


def norm(v) -> str:
    """true/false/"on"/"off"/"auto" -> "on" | "off" | "auto"."""
    if v is True:
        return "on"
    if v is False or v is None:
        return "off"
    s = str(v).strip().lower()
    return {"true": "on", "yes": "on", "false": "off", "no": "off"}.get(s, s)


def _merge(base: dict, over) -> dict:
    if isinstance(over, (bool, str)):            # `color: off` is shorthand for {mode: off}
        return {**base, "mode": norm(over)}
    if not isinstance(over, dict):
        return base
    out = dict(base)
    for k, v in over.items():
        out[k] = v
    return out


# Footage someone already finished (a film or TV scene, an edited clip: profile signal `edited_source`): its light and
# camera are authored. A dark night scene is meant to be dark and a handheld push is the director's, so the stage does
# not correct exposure or steady it unless the preset or brief asks (2026-12-21: the first movie clip had its crushed
# night lifted by gamma 1.25 and its camera move "steadied"). The look, the sound chain and the mix still apply.
AUTHORED_SIGNALS = {"edited_source", "finished_footage"}
AUTHORED = {"color": {"correct": "off"}, "stabilize": {"mode": "off"}}


def authored(signals) -> bool:
    return bool(set(signals or ()) & AUTHORED_SIGNALS)


def settings(preset: dict | None = None, brief: dict | None = None, plan: dict | None = None, signals=None) -> dict:
    out = copy.deepcopy(DEFAULTS)
    if authored(signals):                             # a default for finished footage; preset and brief still win
        for f, part in AUTHORED.items():
            out[f] = _merge(out[f], part)
    plan_layer = (plan or {}).get("enhance")
    for layer in ((preset or {}).get("enhance"), (brief or {}).get("enhance"), plan_layer):
        if layer is None:
            continue
        if layer is plan_layer and isinstance(layer, dict) and layer.get("source") == "auto":
            _fill_decided(out, layer)
            continue
        if not isinstance(layer, dict):               # `enhance: off` (or on / auto) switches every feature at once
            for f in FEATURES:
                out[f]["mode"] = norm(layer)
            continue
        for f in FEATURES:
            if f in layer:
                out[f] = _merge(out[f], layer[f])
    for f in FEATURES:
        out[f]["mode"] = norm(out[f].get("mode", "auto"))
    return out


AUTO_META = ("reason", "auto", "source")
STAGE = 2                     # an auto block carries `stage: 2`; blocks from the first build (no `stage`) copied the
                              # switches in, so nothing in them is read as a creator edit (only look and strength)


def creator_part(blk) -> dict:
    """What the creator changed inside a feature block the stage wrote (`source: auto` around it): every key the stage
    does not write, and every decided key whose value differs from what the stage wrote (kept under `auto`). These
    are the creator's and win like a manual block; the stage never overwrites them silently."""
    if not isinstance(blk, dict):
        return {}
    return {k: v for k, v in blk.items() if k not in AUTO_META and (
        k not in DECIDED_ALL or ("auto" in blk and isinstance(blk["auto"], dict) and blk["auto"].get(k) != v))}


def _fill_decided(out: dict, layer: dict) -> None:
    """Apply an auto plan block: a feature block the creator marked manual wins whole, and so does anything the
    creator changed inside the stage's block (creator_part); the stage's own decided keys only fill what the preset and
    brief left at `auto` (a preset or brief value is never overridden by a decision made from it earlier)."""
    for f in FEATURES:
        blk = layer.get(f)
        if not isinstance(blk, dict):
            continue
        if blk.get("source") == "manual":
            out[f] = _merge(out[f], {k: v for k, v in blk.items() if k not in AUTO_META})
            continue
        mine = creator_part(blk) if layer.get("stage") == STAGE else {}
        for k in DECIDED.get(f, ()):
            if k in blk and k not in mine and norm(out[f].get(k, "auto")) == "auto":
                out[f][k] = blk[k]
        out[f] = _merge(out[f], mine)


def stale(preset: dict | None, brief: dict | None, plan: dict | None) -> list[str]:
    """Where an auto plan block disagrees with what the preset or brief now say (it was decided before they changed):
    the render follows the preset/brief; `reels enhance --apply` refreshes the plan."""
    blk = (plan or {}).get("enhance")
    if not isinstance(blk, dict) or blk.get("source") != "auto":
        return []
    base = settings(preset, brief, None)
    out = []
    for f, keys in DECIDED.items():
        fb = blk.get(f)
        if not isinstance(fb, dict) or fb.get("source") == "manual":
            continue
        mine = creator_part(fb) if blk.get("stage") == STAGE else {}
        for k in keys:
            want = base[f].get(k, "auto")
            if k in fb and k not in mine and norm(want) != "auto" and want != fb[k]:
                out.append(f"enhance.{f}.{k}: the plan says {fb[k]!r}, the brief or preset now {want!r} "
                           f"(the render follows {want!r}; `reels enhance --apply` updates the plan)")
        if norm(base[f].get("mode", "auto")) == "off" and any(k in fb for k in keys):
            out.append(f"enhance.{f}: off in the brief or preset; the plan's decision is not used")
    return out


def active(cfg: dict, feature: str) -> bool:
    return norm((cfg.get(feature) or {}).get("mode", "auto")) != "off"


def switch(cfg: dict, feature: str, key: str) -> str:
    """A sub-switch (denoise, eq ...), inheriting the feature's mode when it says auto: on/off/auto."""
    block = cfg.get(feature) or {}
    if norm(block.get("mode", "auto")) == "off":
        return "off"
    v = norm(block.get(key, "auto"))
    return v if v in MODES else "auto"


def validate(block) -> list[str]:
    """Problems in a plan or brief `enhance` block."""
    if block is None:
        return []
    if isinstance(block, (bool, str)):
        return [] if norm(block) in MODES else ["enhance must be auto, on, off or a block"]
    if not isinstance(block, dict):
        return ["enhance must be a block of color, audio and stabilize"]
    errs = []
    for k, v in block.items():
        if k in ("source", "reason", "measured", "stage"):
            continue
        if isinstance(v, dict):
            v = {sk: sv for sk, sv in v.items() if sk not in AUTO_META}
        if k not in FEATURES:
            errs.append(f"enhance.{k} is not a feature (have: {', '.join(FEATURES)})")
            continue
        if isinstance(v, (bool, str)):
            if norm(v) not in MODES:
                errs.append(f"enhance.{k} must be auto, on or off")
            continue
        if not isinstance(v, dict):
            errs.append(f"enhance.{k} must be auto, on, off or a block")
            continue
        for sk, sv in v.items():
            if sk in ("mode", "correct", "denoise", "declip", "eq", "compress", "deess", "duck", "fades") and norm(sv) not in MODES:
                errs.append(f"enhance.{k}.{sk} must be auto, on or off")
        if k == "color":
            st = v.get("strength", "auto")
            if st != "auto" and not (isinstance(st, (int, float)) and not isinstance(st, bool) and 0 <= st <= 1):
                errs.append("enhance.color.strength must be auto or 0-1")
            look = v.get("look", "auto")
            if look != "auto":
                from reels.enhance.color import looks

                if look not in looks():
                    errs.append(f"enhance.color.look {look!r} is not in library/creative/grades.yaml "
                                f"(have: {', '.join(looks())})")
    return errs
