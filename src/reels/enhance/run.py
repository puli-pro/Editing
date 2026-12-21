"""`reels enhance <slug> [--apply] [--force]`: measure, decide and explain the picture and sound treatment of a reel.

Measure (enhance/measure.py, cached per take) -> decide from the footage, the content and the settings
(preset < brief < plan, enhance/config.py) -> report every decision with its reason (analysis/enhance.md) -> with
`--apply`, write the plan's `enhance` block (look, strength, switches), which the render reads and the approval
covers. A plan without an `enhance` block renders exactly as it did before this stage existed.
"""

from __future__ import annotations

from reels.enhance import audio as au
from reels.enhance import color as co
from reels.enhance import config as cf
from reels.enhance import stability as stab
from reels.enhance.measure import load as load_measure
from reels.enhance.measure import measure as run_measure


def _signals(project) -> set[str]:
    prof = project.analysis / "profile.json"
    return set((project.read_json(prof).get("signals") or {}).keys()) if prof.exists() else set()


def _format(project) -> str | None:
    p = project.analysis / "format.json"
    return (project.read_json(p) or {}).get("format") if p.exists() else None


def _tone(project) -> str | None:
    from reels.look import load

    return (load(project.root) or {}).get("tone")


def decide(project, plan: dict, preset: dict, segments: list | None, doc: dict) -> dict:
    """Everything the stage decides, with reasons: {"block": the plan's enhance block, "lines": report lines}."""
    signals, fmt, tone = _signals(project), _format(project), _tone(project)
    cfg = cf.settings(preset, project.brief(), {k: v for k, v in plan.items() if k != "enhance"}, signals)
    prior = plan.get("enhance") if isinstance(plan.get("enhance"), dict) else {}
    lines: list[str] = []
    if cf.authored(signals):
        lines.append("finished footage: its light and camera are authored, so no exposure correction "
                     "and no steadying unless the preset or brief asks; the look and the sound still apply")
    if prior and "source" not in prior:                 # written by hand: the creator's, kept whole
        return {"block": prior, "lines": ["enhance: kept the plan's hand-written block (no `source`: treated as manual)"]}
    block: dict = {"source": "auto", "stage": cf.STAGE}

    # colour
    c = cfg["color"]
    mine = {f: cf.creator_part(prior.get(f)) for f in cf.FEATURES
            if isinstance(prior.get(f), dict) and prior[f].get("source") != "manual" and prior.get("source") == "auto"
            and prior.get("stage") == cf.STAGE}
    for f, edit in mine.items():
        if edit:                                     # changed by hand inside the stage's block: the creator's now
            prior[f] = {**{k: v for k, v in prior[f].items() if k not in cf.AUTO_META}, "source": "manual"}
            lines.append(f"{f}: kept your edit ({', '.join(f'{k} {v!r}' for k, v in edit.items())}), now marked "
                         f"source: manual")
    if isinstance(prior.get("color"), dict) and prior["color"].get("source") == "manual":
        block["color"] = prior["color"]
        lines.append("colour: kept the creator's choice (source: manual)")
    elif c["mode"] == "off":
        lines.append("colour: off")
    else:
        if c.get("look", "auto") == "auto":
            look, why = co.choose_look(signals, fmt, tone)
        else:
            look, why = str(c["look"]), "set in the brief or preset"
        footage = {}
        takes = doc.get("takes") or {}
        sats = [((t.get("video") or {}).get("colour") or {}).get("sat") for t in takes.values()]
        sats = [s for s in sats if s is not None]
        if sats:
            footage["sat"] = sorted(sats)[len(sats) // 2]
        if c.get("strength", "auto") == "auto":
            strength, swhy = co.choose_strength(look, footage, signals)
        else:
            strength, swhy = float(c["strength"]), "set in the brief or preset"
        # Only what was decided goes into the plan: the switches stay in the preset and brief (enhance/config.py).
        block["color"] = {"look": look, "strength": strength,
                          "reason": f"look {look}: {why}; strength {strength:g}: {swhy}",
                          "auto": {"look": look, "strength": strength}}      # what the stage wrote: a hand edit shows
        lines.append(f"colour: look {look} at {strength:g} ({why}; {swhy})")
        if segments:
            _, notes = co.segment_layers(doc, segments, {**c, "look": look, "strength": strength})
            lines += [f"  {n}" for n in notes]

    # sound
    a = cfg["audio"]
    if a["mode"] == "off":
        lines.append("sound: off (the preset's voice polish, if any, applies as before)")
    elif segments:
        chain, notes = au.reel_chain(doc, segments, a)
        lines.append(f"sound: {chain}")
        lines += [f"  {n}" for n in notes]
        _, bal = au.take_balance(doc, segments)
        lines += [f"  balance {n}" for n in bal]
        if cf.switch(cfg, "audio", "eq") != "off":
            _, match = au.take_match(doc, segments)
            lines += [f"  tone {n}" for n in match]
        if cf.switch(cfg, "audio", "duck") != "off":
            _, why = au.duck_params(doc, segments, None, a)
            lines.append(f"  {why}")
    bad = sorted(n for n, t in (doc.get("takes") or {}).items() if t.get("error"))
    for n in bad:
        lines.append(f"not measured {n}: {doc['takes'][n]['error']} (left untreated)")

    # stabilisation
    s = cfg["stabilize"]
    dec = stab.decide(doc, s)
    used = {sg.source for sg in segments} if segments else set(dec)
    for name in sorted(used):
        if name in dec:
            lines.append(f"steadiness {name}: {dec[name]['why']}"
                         + (f" (extra zoom {dec[name]['margin']:.3f})" if dec[name]["apply"] else ""))
    for f in ("audio", "stabilize"):                       # a creator's block is theirs (colour handled above)
        if isinstance(prior.get(f), dict) and prior[f].get("source") == "manual":
            block[f] = prior[f]
            lines.append(f"{f}: kept the creator's choice (source: manual)")
    return {"block": block, "lines": lines}


def preview(project, segments, doc: dict, decided: dict, tile_h: int = 480) -> str | None:
    """Before/after stills of every scene the reel uses (analysis/enhance_preview.jpg): the source frame on the left,
    the same frame corrected and graded on the right. Stills, never a render (creator rule: no video during
    development); this is how a grade is judged before a draft."""
    import subprocess

    from reels.ff import tool

    grades, _ = co.segment_grades(doc, segments, decided)
    seen, rows = set(), []
    work = project.analysis / "enhance_preview"
    work.mkdir(exist_ok=True)
    for s, g in zip(segments, grades):
        sc = co.scene_at((doc.get("takes") or {}).get(s.source), (s.start + s.end) / 2)
        key = (s.source, sc["start"] if sc else 0)
        if key in seen:
            continue
        seen.add(key)
        out = work / f"row{len(rows)}.png"
        chain = g.lstrip(",") or "null"
        r = subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-ss", f"{(s.start + s.end) / 2:.3f}",
                            "-i", str(project.raw / s.source), "-frames:v", "1", "-filter_complex",
                            f"[0:v]scale=-2:{tile_h},format=rgb24,split[a][b];[b]{chain},format=rgb24[g];[a][g]hstack",
                            str(out)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode == 0 and out.exists():
            rows.append(out)
    if not rows:
        return None
    dest = project.analysis / "enhance_preview.jpg"
    args = [tool("ffmpeg"), "-v", "error", "-y"]
    for r in rows:
        args += ["-i", str(r)]
    stack = "".join(f"[{i}:v]" for i in range(len(rows)))
    args += ["-filter_complex", f"{stack}vstack=inputs={len(rows)}" if len(rows) > 1 else "[0:v]null",
             "-frames:v", "1", str(dest)]
    subprocess.run(args, capture_output=True, check=True)
    for r in rows:
        r.unlink(missing_ok=True)
    work.rmdir()
    return str(dest)


def run(slug: str, apply: bool = False, force: bool = False, log=print, stills: bool = False,
        update_approved: bool = False) -> dict:
    import json

    from reels.plan.load import load_and_validate
    from reels.project import Project

    project = Project.open(slug)
    run_measure(project, force=force, log=log)
    doc = load_measure(project) or {}
    plan, result, _, preset = load_and_validate(project)
    segments = result.segments or None              # insert errors leave the segments resolvable
    out = decide(project, plan, preset, segments, doc)
    report = ["# Enhancement (reels enhance)", "",
              "Measured on every take (analysis/enhance.json); nothing is applied the footage does not need.", ""]
    report += [f"- {line}" if not line.startswith("  ") else f"    - {line.strip()}" for line in out["lines"]]
    if stills and segments and isinstance(out["block"].get("color"), dict) and out["block"]["color"].get("mode") != "off":
        out["preview"] = preview(project, segments, doc, out["block"]["color"])
        if out["preview"]:
            report += ["", f"Before and after, one row per scene: {out['preview']}"]
    (project.analysis / "enhance.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    if apply:
        raw = json.loads(project.plan_path.read_text(encoding="utf-8"))
        errs = cf.validate(out["block"])
        if errs:                                     # never write a block the render would refuse
            raise ValueError("enhance: the decided block is invalid: " + "; ".join(errs))
        if raw.get("enhance") != out["block"]:
            if approved_now(project) and not update_approved:
                out["held"] = True
                log("enhance: the plan is approved; the decision changed but was not written (it would void the "
                    "approval). `reels enhance <slug> --apply --update-approved` writes it; then approve again.")
            else:
                raw["enhance"] = out["block"]
                project.plan_path.write_text(json.dumps(raw, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                out["changed"] = True
    return out


def approved_now(project) -> bool:
    """The plan is exactly what the creator approved (approved.json read, never written)."""
    import json

    from reels.plan.approval import plan_hash

    ap = project.root / "approved.json"
    if not ap.exists():
        return False
    try:
        return json.loads(ap.read_text(encoding="utf-8")).get("plan_sha256") == plan_hash(project.plan_path)
    except (OSError, ValueError):
        return False
