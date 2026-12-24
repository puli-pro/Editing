"""`reels creative list|check|add-font`: the creative library in one place.

Three registries hold everything creative the pipeline can reach for, and each is data, never a fixed list in code:

    fonts/catalog.yaml                      caption faces: script, roles (body, key, punch, hook, note), mood
    library/creative/transitions.yaml       transitions: meaning, energy, sound, and a recipe of primitive moves
    library/creative/caption_motions.yaml   how spoken words arrive (per-word ASS templates), how cards leave (exits)
                                          and which reel gets which
    library/creative/text_treatments.yaml   stroke, shadow and background treatments for caption type

A new find (a font, a transition, a caption reveal) is one entry in its file plus, for a transition, a technique in
library/techniques/ that says which videos earn it. `check` proves every entry is usable: the font file, its licence
row and text, its family name; every transition builds through FFmpeg; every motion has a valid template.
`add-font` brings a Fontsource face in with its licence (a download: the creator OKs it first).
"""
from __future__ import annotations

import csv
import re
import subprocess
import urllib.request
from pathlib import Path

from reels.paths import find_repo_root

FONTSOURCE = "https://cdn.jsdelivr.net/fontsource/fonts/{id}@latest/{subset}-{weight}-{style}.ttf"
LICENCE_SOURCES = (("SIL OFL 1.1", "https://raw.githubusercontent.com/google/fonts/main/ofl/{gid}/OFL.txt", "OFL"),
                   ("Apache 2.0", "https://raw.githubusercontent.com/google/fonts/main/apache/{gid}/LICENSE.txt", "LICENSE"),
                   ("Ubuntu Font Licence 1.0", "https://raw.githubusercontent.com/google/fonts/main/ufl/{gid}/UFL.txt", "UFL"))
WEIGHT_NAMES = {100: "Thin", 200: "ExtraLight", 300: "Light", 400: "Regular", 500: "Medium", 600: "SemiBold",
                700: "Bold", 800: "ExtraBold", 900: "Black"}


def _licence_rows(repo: Path) -> dict[str, dict]:
    p = repo / "fonts" / "LICENSES.csv"
    if not p.is_file():
        return {}
    with p.open(encoding="utf-8", newline="") as fh:
        return {r["file"]: r for r in csv.DictReader(fh)}


def _licence_text(repo: Path, row: dict) -> Path | None:
    m = re.search(r"alongside:\s*([^\s)]+)", row.get("attribution_required", ""))
    if m:
        return repo / "fonts" / m.group(1)
    stem = row["file"].split("-")[0]
    hits = sorted((repo / "fonts").glob(f"{stem}-*.txt"))
    return hits[0] if hits else None


def font_rows(repo: Path | None = None) -> list[dict]:
    """Every catalogue face with its state: present, licence row, licence text, family, optical scale."""
    from reels.project import load_yaml
    from reels.render.fonts import available

    repo = repo or find_repo_root()
    present = {f["file"]: f for f in available(repo)}
    rows = _licence_rows(repo)
    out = []
    for f in (load_yaml(repo / "fonts" / "catalog.yaml") or {}).get("fonts") or []:
        file = str(f.get("file", ""))
        row = rows.get(file)
        text = _licence_text(repo, row) if row else None
        out.append({"file": file, "script": f.get("script"), "roles": f.get("roles") or [], "mood": f.get("mood") or [],
                    "present": file in present, "family": (present.get(file) or f).get("family"),
                    "scale": (present.get(file) or {}).get("scale"), "licence": (row or {}).get("licence"),
                    "licence_text": bool(text and text.is_file())})
    return out


def check(ffmpeg: bool = False, repo: Path | None = None) -> list[str]:
    """Problems in the three registries; empty = all usable. `ffmpeg` also runs every transition through FFmpeg."""
    from reels.render import transitions as tr
    from reels.render.captions_ass import motion_library

    repo = repo or find_repo_root()
    errs = []
    for f in font_rows(repo):
        if not f["present"]:
            continue                                   # a planned face: skipped by the type system until its file lands
        if not f["licence"]:
            errs.append(f"font {f['file']}: no row in fonts/LICENSES.csv")
        elif not f["licence_text"]:
            errs.append(f"font {f['file']}: licence text missing beside it in fonts/")
        if f["script"] not in ("latin", "telugu"):
            errs.append(f"font {f['file']}: script must be latin or telugu")
        if not set(f["roles"]) <= {"body", "key", "punch", "hook", "note"}:
            errs.append(f"font {f['file']}: roles must be body, key, punch, hook or note")
    errs += tr.validate_library()
    from reels.refs import techniques as tq

    applied = set()
    for t in tq.load(repo):
        v = (t.get("apply") or {}).get("transition")
        applied.update(v if isinstance(v, list) else [v] if v else [])
    errs += [f"transition {tid!r}: no technique applies it (library/techniques/), so the engine cannot choose it"
             for tid in tr.TYPED if tid not in applied]
    lib = motion_library()
    for mid, spec in lib.items():
        if mid is None:
            continue
        if spec.get("kind") == "per_word":
            word = str(spec.get("word", ""))
            if not (word.startswith("{") and word.endswith("}") and "$off" in word):
                errs.append(f"caption motion {mid!r}: `word` must be one ASS override block using $off")
        elif not spec.get("builtin"):
            errs.append(f"caption motion {mid!r}: needs kind: per_word (or is a builtin)")
    errs += [f"caption motion rule: unknown motion {r.get('motion')!r}" for r in lib.get(None) or [] if r.get("motion") not in lib]
    for mid, spec in lib.items():
        if mid is not None and spec.get("ease") is not None:
            from reels.render import keyframes as kf

            if spec["ease"] not in kf.library():
                errs.append(f"caption motion {mid!r}: unknown ease {spec['ease']!r} (library/creative/easings.yaml)")
    from reels.render.captions_ass import caption_exits, text_treatments

    exits = caption_exits()
    for mid, spec in lib.items():
        if mid is not None and spec.get("exit", "none") not in exits:
            errs.append(f"caption motion {mid!r}: unknown exit {spec.get('exit')!r} (caption_motions.yaml exits)")
    for eid, spec in exits.items():
        if eid is not None and not (isinstance(spec.get("ms"), int) and 0 <= spec["ms"] <= 600):
            errs.append(f"caption exit {eid!r}: ms must be 0-600")
    treats = text_treatments()
    for tid, spec in treats.items():
        if spec.get("border") not in (1, 3, 4):
            errs.append(f"text treatment {tid!r}: border must be 1 (stroke and shadow), 3 or 4 (a box)")
        if spec.get("low_contrast") not in treats:
            errs.append(f"text treatment {tid!r}: low_contrast must name a treatment")
        for f in ("back", "outline"):
            v = spec.get(f)
            if v is not None and v != "accent" and not (isinstance(v, str) and v.startswith("&H") and len(v) == 10):
                errs.append(f"text treatment {tid!r}: {f} must be &HAABBGGRR or accent")
    from reels.paths import find_repo_root as _root
    from reels.project import load_yaml as _ly

    for n, rule in enumerate((_ly(_root() / "library" / "creative" / "text_treatments.yaml") or {}).get("choose") or []):
        if rule.get("treatment") not in treats:
            errs.append(f"text treatment choose rule {n + 1}: unknown treatment {rule.get('treatment')!r}")
    from reels.plan.art_direction import validate as _art

    errs += _art()
    from reels.enhance.color import validate_looks
    from reels.render.keyframes import validate_moves

    errs += validate_looks()
    errs += validate_moves()
    if ffmpeg:
        errs += ffmpeg_check()
    return errs


def ffmpeg_check() -> list[str]:
    """Build every typed transition's head and tail on a one-second test clip through FFmpeg (to the null muxer:
    nothing is written)."""
    from reels.render import transitions as tr

    errs = []
    for tid in tr.TYPED:
        for side, chain in (("head", tr.head_chain(tid, "#FFD400")), ("tail", tr.tail_chain(tid, 30, "#FFD400"))):
            if not chain:
                continue
            cmd = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=270x480:r=30:d=1",
                   "-vf", "null" + chain, "-f", "null", "-"]
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
            if r.returncode != 0:
                errs.append(f"transition {tid} ({side}): FFmpeg refused it: {r.stderr.strip()[-300:]}")
    errs += enhance_ffmpeg_check()
    return errs


def enhance_ffmpeg_check() -> list[str]:
    """Build every grade look and every camera move through FFmpeg on a one-second test clip (null muxer)."""
    from reels.enhance.color import look_filter, looks
    from reels.ff import tool
    from reels.render import keyframes as kf

    errs = []

    def runs(vf: str) -> str | None:
        cmd = [tool("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=270x480:r=30:d=1", "-vf", vf, "-f", "null", "-"]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        return None if r.returncode == 0 else r.stderr.strip()[-300:]

    for lid in looks():
        chain = look_filter(lid, 1.0).lstrip(",")
        if chain and (bad := runs(chain)):
            errs.append(f"grade {lid}: FFmpeg refused it: {bad}")
    from reels.plan.schema import Resolved
    from reels.render.graph import motion_chain
    from reels.render.run import keyframe_motion

    for mid, m in kf.moves().items():
        if m.get("for") != "segment":
            continue
        seg = Resolved("t", "t.mp4", 0.0, 1.0, 1.0, None, [], "", "", 30)
        seg.keyframes = kf.move_keys(mid)
        mo = keyframe_motion(seg, 30, {})
        chain = "scale=1080:1920" + motion_chain(mo.get("z") or "1", 0.4, mo)
        if bad := runs(chain):
            errs.append(f"move {mid}: FFmpeg refused it: {bad}")
    return errs


def listing() -> str:
    from reels.render import transitions as tr
    from reels.render.captions_ass import motion_library

    lines = ["Fonts (fonts/catalog.yaml)"]
    for f in font_rows():
        state = "ready" if f["present"] else "planned (file not in fonts/)"
        extra = f", scale {f['scale']}" if f.get("scale") else ""
        lines.append(f"  {f['file']:32} {f['script']:7} {'/'.join(f['roles']):24} {state}{extra}")
    lines.append(f"\nTransitions (library/creative/transitions.yaml): {len(tr.TYPED)} typed + cut and ease")
    for t in tr.CATALOG.values():
        how = "built-in" if t.builtin else "recipe"
        lines.append(f"  {t.id:13} {t.family:8} energy {t.energy}  {how:8} {t.intent}")
    from reels.enhance.color import looks
    from reels.render import keyframes as kf

    lines.append("\nGrading looks (library/creative/grades.yaml)")
    for lid, lk in looks().items():
        lines.append(f"  {lid:13} {lk.get('summary', '')}")
    lines.append("\nCamera and graphic moves (library/creative/motion_moves.yaml)")
    for mid, m in kf.moves().items():
        lines.append(f"  {mid:17} {m.get('for', ''):8} {m.get('summary', '')}")
    lines.append(f"\nEasing curves (library/creative/easings.yaml): {', '.join(kf.ids())}")
    lines.append("\nCaption motions (library/creative/caption_motions.yaml)")
    for mid, spec in motion_library().items():
        if mid is not None:
            lines.append(f"  {mid:9} {'built-in' if spec.get('builtin') else spec.get('kind', '')}  {spec.get('summary', '')}")
    from reels.render.captions_ass import caption_exits, text_treatments

    lines.append("\nCaption exits (caption_motions.yaml exits)")
    for eid, spec in caption_exits().items():
        if eid is not None:
            lines.append(f"  {eid:9} {spec.get('ms', 0):>3} ms  {spec.get('summary', '')}")
    lines.append("\nText treatments (library/creative/text_treatments.yaml)")
    for tid, spec in text_treatments().items():
        lines.append(f"  {tid:9} {spec.get('use', '')}")
    return "\n".join(lines)


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "reels-creative/1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def add_font(fs_id: str, *, subset: str, weight: int = 400, style: str = "normal", script: str, roles: list[str],
             mood: list[str], dry_run: bool = False, repo: Path | None = None) -> list[str]:
    """Download one Fontsource face and its licence into fonts/, add its LICENSES.csv row and its catalogue entry.
    A download: run it only with the creator's OK. Returns what was done."""
    import datetime

    repo = repo or find_repo_root()
    fonts = repo / "fonts"
    base = "".join(p.capitalize() for p in fs_id.split("-"))
    file = f"{base}-{WEIGHT_NAMES.get(weight, str(weight))}{'Italic' if style == 'italic' else ''}.ttf".replace(
        "RegularItalic", "Italic")
    url = FONTSOURCE.format(id=fs_id, subset=subset, weight=weight, style=style)
    if (fonts / file).exists():
        raise FileExistsError(f"fonts/{file} is already here")
    gid = fs_id.replace("-", "")
    if dry_run:
        return [f"would download {url} -> fonts/{file}", f"would fetch its licence from google/fonts ({gid})",
                "would add a LICENSES.csv row and a catalog.yaml entry"]
    data = _get(url)
    if data[:4] not in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
        raise ValueError(f"{url} did not return a font file")
    licence = text = None
    for name, lurl, tag in LICENCE_SOURCES:
        try:
            text, licence = _get(lurl.format(gid=gid)), (name, f"{base}-{tag}.txt")
            break
        except Exception:
            continue
    if not licence or text is None:
        raise ValueError(f"no OFL, Apache or UFL licence found for {fs_id} in google/fonts: add it by hand or skip it")
    (fonts / file).write_bytes(data)
    (fonts / licence[1]).write_bytes(text)
    from reels.render.fonts import _family_from_file

    family = _family_from_file(fonts / file) or fs_id
    with (fonts / "LICENSES.csv").open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(f"{file},{url},{licence[0]},yes,no (keep the licence text alongside: {licence[1]}),"
                 f"{datetime.date.today().isoformat()}\n")
    entry = (f"  - {{file: {file}, family: {family}, script: {script}, roles: [{', '.join(roles)}], "
             f"mood: [{', '.join(mood)}], bold: false{', italic: true' if style == 'italic' else ''}}}\n")
    with (fonts / "catalog.yaml").open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(entry)
    from reels.render import fonts as fmod

    fmod._catalog.cache_clear()
    return [f"fonts/{file} ({family}, {len(data) // 1024} KB) from {url}", f"fonts/{licence[1]} ({licence[0]})",
            "LICENSES.csv row and catalog.yaml entry added; run `uv run reels lock` to pin its hash"]
