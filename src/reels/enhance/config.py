"""Enhancement settings: preset < brief < plan, each feature on its own switch.

    enhance:
      color:     {mode: auto, look: auto, strength: auto, match_scenes: true, white_balance: true}
      audio:     {mode: auto, denoise: auto, declip: auto, eq: auto, compress: auto, deess: auto, duck: auto, fades: auto}
      stabilize: {mode: auto}

`mode` (and every sub-switch): `auto` applies only what the measurement says this footage needs (a well-lit, steady,
clean take gets nothing), `on` applies the measured treatment even when it is small, `off` never touches it.
`look` is a grade id from library/creative/grades.yaml or `auto` (chosen from the content); `strength` 0-1 or `auto`.
A preset sets the house default, the brief the creator's wish for this video, and the plan what `reels enhance
--apply` decided (a block marked `source: manual` is the creator's and is never overwritten).

Precedence, exactly (second pass, 2026-12-20):
- the plan's block written by `reels enhance --apply` (`source: auto`) carries only what was *decided* from the
  footage and the content (DECIDED: the look and its strength). It fills what the preset and brief left at `auto`,
  and nothing else: switching a feature off in the brief takes effect at once, never overridden by a stale plan copy
- a plan feature block marked `source: manual` is the creator's: every key in it wins over preset and brief
- a plan block with no `source` (written by hand) is treated as manual
"""

from __future__ import annotations

import copy

DEFAULTS: dict = {
    "color": {"mode": "auto", "look": "auto", "strength": "auto", "match_scenes": True, "white_balance": True},
    "audio": {"mode": "auto", "denoise": "auto", "declip": "auto", "eq": "auto", "compress": "auto", "deess": "auto",
              "duck": "auto", "fades": "auto"},
    "stabilize": {"mode": "auto"},
}
MODES = ("auto", "on", "off")
DECIDED = {"color": ("look", "strength")}          # what an auto plan block may carry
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


def settings(preset: dict | None = None, brief: dict | None = None, plan: dict | None = None) -> dict:
    out = copy.deepcopy(DEFAULTS)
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


def _fill_decided(out: dict, layer: dict) -> None:
    """Apply an auto plan block: a feature block the creator marked manual wins whole; otherwise only the decided keys
    fill what is still `auto` (a preset or brief value is never overridden by a decision made from it earlier)."""
    for f in FEATURES:
        blk = layer.get(f)
        if not isinstance(blk, dict):
            continue
        if blk.get("source") == "manual":
            out[f] = _merge(out[f], blk)
            continue
        for k in DECIDED.get(f, ()):
            if k in blk and norm(out[f].get(k, "auto")) == "auto":
                out[f][k] = blk[k]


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
        for k in keys:
            want = base[f].get(k, "auto")
            if k in fb and norm(want) != "auto" and want != fb[k]:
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
        if k in ("source", "reason", "measured"):
            continue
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
            if sk in ("mode", "denoise", "declip", "eq", "compress", "deess", "duck", "fades") and norm(sv) not in MODES:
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
