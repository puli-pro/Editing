"""Phase 3 exit test: plant known defects and confirm `reels qa` catches every one.

Uses an existing good draft of <slug> (real footage) and a portrait project for the face test.
Variants are written next to the good render with a copied .render.json, then checked.

Usage: uv run python scripts/qa_selftest.py real-nasa real-portrait
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

from reels.ff import tool
from reels.project import Project
from reels.qa.drift import latest_render
from reels.qa.run import run_checks, run_fix_loop
from reels.render.run import run_render


def variant(good: Path, name: str, args: list[str]) -> Path:
    out = good.with_name(f"{good.stem}-{name}.mp4")
    subprocess.run([tool("ffmpeg"), "-y", "-v", "error", *args, str(out)], check=True)
    shutil.copy(good.with_name(good.stem + ".render.json"), out.with_name(out.stem + ".render.json"))
    return out


def failed(report: dict, check: str) -> list[dict]:
    return [f for f in report["findings"] if f["check"] == check and f["level"] == "fail"]


def main(slug: str, portrait: str) -> int:
    quiet = lambda *a, **k: None  # noqa: E731
    run_render(slug, final=False, log=quiet)
    good = latest_render(Project.open(slug))
    results = []

    base = run_checks(slug, good)
    results.append(("good render passes", base["pass"]))

    loud = variant(good, "minus20", ["-i", str(good), "-af", "volume=-6dB", "-c:v", "copy"])
    r = run_checks(slug, loud, drift=False)
    lf = failed(r, "loudness")
    results.append((f"-20 LUFS caught ({lf[0]['message'] if lf else 'missed'})", bool(lf)))

    fps25 = variant(good, "25fps", ["-i", str(good), "-r", "25", "-c:v", "libx264", "-preset", "veryfast", "-c:a", "copy"])
    r = run_checks(slug, fps25, drift=False)
    sf = [f for f in failed(r, "spec") if "frame rate" in f["message"]]
    results.append((f"25 fps caught ({sf[0]['message'] if sf else 'missed'})", bool(sf)))

    # adelay shifts the samples themselves; -itsoffset only shifts a timestamp that audio
    # extraction drops, so the speech never actually moved.
    late = variant(good, "late300", ["-i", str(good), "-af", "adelay=300:all=1", "-c:v", "copy", "-c:a", "aac",
                                     "-t", "22"])
    r = run_checks(slug, late)
    df = failed(r, "caption sync")
    results.append((f"captions 300 ms off speech caught ({df[0]['message'] if df else 'missed'})", bool(df)))

    # Caption over a face: frame a 2x punch-in so the detected face sits on the caption line.
    import statistics

    from reels.render.graph import FACE_TARGET_Y, crop_for

    pp = Project.open(portrait)
    words = json.loads((pp.analysis / "words.json").read_text(encoding="utf-8"))["words"]
    probe = next(iter(pp.read_json(pp.analysis / "probe.json").values()))
    faces = next(iter(pp.read_json(pp.analysis / "faces.json").values()))["samples"]
    fcx = statistics.median(s["faces"][0]["cx"] for s in faces)
    fcy = statistics.median(s["faces"][0]["cy"] for s in faces)
    h = crop_for(probe["width"], probe["height"], 2.0, None).h
    crop_y = fcy * probe["height"] - (1205 / 1920) * h          # face centre lands at y=1205 of 1920
    center = {"x": round(fcx, 3), "y": round((crop_y + h * FACE_TARGET_Y) / probe["height"], 3)}
    plan = {"schema_version": 1, "platform": "reels", "preset": "clean-punch",
            "segments": [{"id": "low-face", "from_word": words[0]["id"], "to_word": words[min(25, len(words) - 1)]["id"],
                          "zoom": 2.0, "center": center, "reason": "seeded defect: face behind captions"}],
            "captions": {"enabled": True, "words_per_card": 3}}
    pp.plan_path.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    run_render(portrait, final=False, log=quiet)
    r = run_checks(portrait, drift=False)
    ff = failed(r, "face overlap")
    results.append((f"caption over face caught ({ff[0]['message'][:70] if ff else 'missed'})", bool(ff)))

    # Fix loop on a real mis-mix, and the approval hash must not move.
    project = Project.open(slug)
    before = hashlib.sha256(project.plan_path.read_bytes()).hexdigest()
    from reels.plan.qa_patch import save_patch   # bound to the current plan, like the real fix loop

    save_patch(project.root, {"gain_db": -3.0, "reasons": ["seeded: 3 dB too quiet"]},
               json.loads(project.plan_path.read_text(encoding="utf-8")))
    run_render(slug, final=False, log=quiet)
    r0 = run_checks(slug, drift=False)
    r1 = run_fix_loop(slug, drift=False, log=quiet)
    after = hashlib.sha256(project.plan_path.read_bytes()).hexdigest()
    patch = json.loads((project.root / "qa_patch.json").read_text(encoding="utf-8"))
    lufs0 = next(f["data"]["integrated_lufs"] for f in r0["findings"] if f["check"] == "loudness")
    lufs1 = next(f["data"]["integrated_lufs"] for f in r1["findings"] if f["check"] == "loudness")
    results.append((f"fix loop repaired loudness {lufs0:.1f} -> {lufs1:.1f} LUFS (patch gain {patch.get('gain_db')})", r1["pass"]))
    results.append(("edit_plan.json hash unchanged by QA fixes (approval stays valid)", before == after))
    (project.root / "qa_patch.json").unlink()

    width = max(len(t) for t, _ in results)
    for text, ok in results:
        print(f"  {'PASS' if ok else 'FAIL'}  {text:<{width}}")
    print("ALL PASS" if all(ok for _, ok in results) else "SOME FAILED")
    return 0 if all(ok for _, ok in results) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
