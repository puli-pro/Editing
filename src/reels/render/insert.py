"""`reels insert <slug> <id>`: render one animated insert with HyperFrames as a transparent ProRes 4444 .mov.

Templates live in hyperframes/templates/<name>/index.html with {{PLACEHOLDERS}}. The command copies
the template into projects/<slug>/inserts/<id>/, fills it, renders inserts/<id>.mov (cards: .mp4) and
checks overlays have alpha. The plan entry for this id supplies the template, text and data, and its
word window sets the length, so the animation ends with the words. Device templates (template.json
"builder") are filled by reels.render.devices_html, with every move timed by a word ID in `data`.
Colours come from the theme measured on the footage (reels look), never from fixed brand tokens.

HyperFrames (Apache-2.0) is pinned in hyperframes/package.json and needs Node 22.19+ and its own
headless Chrome (`npx hyperframes browser ensure`). Templates use CSS animation only, so rendering
needs no network.
"""

from __future__ import annotations

import hashlib
import json
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from reels.paths import find_repo_root
from reels.project import Project, ProjectError

FONTS = ("Montserrat-ExtraBold.ttf", "NotoSansTelugu-Bold.ttf", "Inter-SemiBold.ttf", "NotoSansTelugu-SemiBold.ttf",
         "InstrumentSerif-Italic.ttf")
# Brand tokens from the creative reference (docs/creative-direction.md), filled into every template.
BRAND = {"PAPER": "#E6E6E3", "INK": "#0B0B0C", "PURPLE": "#491AB1", "PURPLE_LIGHT": "#7B5CFF", "OFFWHITE": "#F4F4F5"}
SIZE = (1200, 300)            # rendered size; the plan's `scale` sets its size in the reel
FPS = 30                      # HyperFrames render rate; part of the cache key
MIN_FREE_GB = 2.0             # an insert render needs room for Chrome frames and a ProRes file
TAIL_S = 0.25                 # the leave animation finishes just after the last word


# HyperFrames 0.10.x phones home unless told not to: usage telemetry (PostHog), a registry update check that can
# schedule a background install of a newer version (breaking our pin), and a skills update check. Every call sets
# all of its documented opt-outs, and secrets in our environment (reels loads .env into it) never reach the child.
OPT_OUTS = {"HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1", "HYPERFRAMES_NO_UPDATE_CHECK": "1",
            "HYPERFRAMES_NO_AUTO_INSTALL": "1", "HYPERFRAMES_SKIP_SKILLS": "1"}
_SECRET_NAME = re.compile(r"(^|_)(KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIALS?)(_|$)|APIKEY", re.IGNORECASE)


def hyperframes_env(base: dict | None = None) -> dict:
    """Environment for a HyperFrames child process: ours minus anything that looks like a secret, plus the opt-outs."""
    env = {k: v for k, v in (os.environ if base is None else base).items() if not _SECRET_NAME.search(k)}
    return {**env, **OPT_OUTS}


def hyperframes_bin(repo: Path) -> Path:
    name = "hyperframes.cmd" if sys.platform == "win32" else "hyperframes"
    path = repo / "hyperframes" / "node_modules" / ".bin" / name
    if not path.exists():
        raise ProjectError("HyperFrames is not installed. In hyperframes/: `npm ci`, then "
                           "`npx hyperframes browser ensure` (needs Node 22.19+).")
    return path


def window_seconds(project: Project, insert_id: str) -> float | None:
    """Length of the plan's word window for this insert, if the plan has it and it validates."""
    from reels.plan.load import load_and_validate

    try:
        _, result, _, _ = load_and_validate(project)
    except Exception:
        return None
    found = next((i for i in result.inserts if i.id == insert_id), None)
    return round(found.end - found.start, 3) if found else None


def fill(template: str, values: dict[str, str]) -> str:
    out = template
    for k, v in values.items():
        out = out.replace("{{" + k + "}}", v)
    left = sorted(set(re.findall(r"\{\{([A-Z_]+)\}\}", out)))
    if left:
        raise ProjectError(f"template placeholders not filled: {', '.join(left)}")
    return out


def template_meta(path: Path) -> dict:
    """hyperframes/templates/<name>/template.json: size, mode (overlay | card). Defaults: the follow chip."""
    import json

    meta = {"size": list(SIZE), "mode": "overlay"}
    if path.exists():
        meta.update(json.loads(path.read_text(encoding="utf-8")))
    return meta


def word_spans(text: str, emph: str | None, stagger: float = 0.12) -> str:
    """Each word its own span with a staggered entrance; the emphasised word in the serif accent."""
    out = []
    for k, word in enumerate(text.split()):
        cls = "w emph" if emph and word.strip(".,!?").lower() == emph.lower() else "w"
        out.append(f'<span class="{cls}" style="animation-delay:{0.08 + k * stagger:.2f}s">{html.escape(word)}</span>')
    return " ".join(out)


def step_spans(text: str, gap: float = 0.28) -> str:
    """Breadcrumb steps split on '>' or '›', each revealed in turn with a chevron between."""
    import re as _re

    steps = [s.strip() for s in _re.split(r"\s*[>›]\s*", text) if s.strip()]
    out = []
    for k, step in enumerate(steps):
        if k:
            out.append(f'<span class="chev" style="animation-delay:{0.12 + k * gap - 0.08:.2f}s">›</span>')
        out.append(f'<span class="step" style="animation-delay:{0.12 + k * gap:.2f}s">{html.escape(step)}</span>')
    return "".join(out)


PIP_R = 240                 # the circle's radius: big enough to be a second subject, not a thumbnail (review)
PIP_CENTER = (540, 1000)    # centred under the words as one composition; bottom edge 1240, inside the safe zone
FACE_R = 330                # the circle shows this much around the face (head and shoulders read at 330 px)


def pip_parts(face: tuple[float, float], total: float) -> tuple[str, str]:
    """HTML + CSS for the speaker circle: the full frame shrinks into a ringed circle in 0.45 s, holds while the card
    reads, and grows back to full frame in the last 0.4 s, so the card hands back to the main video seamlessly."""
    fx, fy = face
    s = PIP_R / FACE_R
    tx, ty = PIP_CENTER[0] - fx, PIP_CENTER[1] - fy
    back = max(total - 0.4, 0.5)
    css = f"""
  .pip-wrap {{ position: absolute; inset: 0; z-index: 3; transform-origin: {fx}px {fy}px;
              clip-path: circle(1400px at {fx}px {fy}px);
              animation: pipin .45s cubic-bezier(.22, 1, .36, 1) .05s forwards,
                         pipout .4s cubic-bezier(.64, 0, .78, 0) {back:.2f}s forwards; }}
  .pip-wrap video {{ width: 1080px; height: 1920px; object-fit: cover; display: block; }}
  .pip-ring {{ position: absolute; z-index: 4; left: {PIP_CENTER[0] - PIP_R - 6}px; top: {PIP_CENTER[1] - PIP_R - 6}px;
              width: {2 * PIP_R}px; height: {2 * PIP_R}px; border-radius: 50%; border: 6px solid {{{{OFFWHITE}}}};
              box-shadow: 0 14px 40px rgba(11, 11, 12, .35); opacity: 0;
              animation: ringin .2s ease-out .42s forwards, ringout .12s ease-in {back:.2f}s forwards; }}
  @keyframes pipin {{ to {{ clip-path: circle({FACE_R}px at {fx}px {fy}px);
                         transform: translate({tx:.1f}px, {ty:.1f}px) scale({s:.4f}); }} }}
  @keyframes pipout {{ from {{ clip-path: circle({FACE_R}px at {fx}px {fy}px);
                              transform: translate({tx:.1f}px, {ty:.1f}px) scale({s:.4f}); }}
                       to {{ clip-path: circle(1400px at {fx}px {fy}px); transform: none; }} }}
  @keyframes ringin {{ to {{ opacity: 1; }} }}
  @keyframes ringout {{ to {{ opacity: 0; }} }}"""
    html_part = ('<div class="pip-wrap"><video src="pip.mp4" muted playsinline class="clip" data-start="0" '
                 f'data-duration="{total:g}" data-track-index="1"></video></div><div class="pip-ring"></div>')
    return html_part, css


def plan_entry(project: Project, insert_id: str) -> dict:
    """The plan's inserts[] entry for this id (template, text, data, pip live there), or {}."""
    import json

    try:
        plan = json.loads(project.plan_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return next((i for i in plan.get("inserts") or [] if i.get("id") == insert_id), {})


def word_offsets(project: Project, insert_id: str, ids: list[str]) -> dict[str, float]:
    """Seconds from the insert's start to each referenced word's start, as the reel plays."""
    if not ids:
        return {}
    from reels.plan.inserts import output_times
    from reels.plan.load import load_and_validate, load_words

    _, result, _, _ = load_and_validate(project)
    found = next((i for i in result.inserts if i.id == insert_id), None)
    if found is None:
        raise ProjectError(f"insert {insert_id!r} is not in a valid plan; word-timed data needs its window")
    times = output_times(result.segments, load_words(project))
    missing = [w for w in ids if w not in times]
    if missing:
        raise ProjectError(f"insert {insert_id}: data refers to words not kept in the reel: {', '.join(missing)}")
    return {w: round(times[w][0] - found.start, 3) for w in ids}


def plan_accent(project_root: Path) -> str | None:
    """The accent this plan's art direction chose (style.captions.accent), or None when it follows `reels look`."""
    import json as _json

    try:
        plan = _json.loads((Path(project_root) / "edit_plan.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    a = (((plan.get("style") or {}).get("captions")) or {}).get("accent")
    return a if isinstance(a, str) and a.startswith("#") else None


def theme_tokens(project: Project, accent: str) -> dict[str, str]:
    """Template colours from the measured look: one hue through every device. The older purple tokens map onto
    the theme too, so every template follows the footage instead of a fixed brand colour."""
    from reels.look import load as load_look
    from reels.look import theme as look_theme

    look = load_look(project.root) or {}
    th = look_theme(look, accent, chosen=plan_accent(project.root))
    return {"THEME_ACCENT": th["accent"], "DEEP": th["deep"], "DEEP_2": th["deep_2"], "ON_DEEP": th["on_deep"],
            "PANEL": th["panel"], "INK": th["ink"], "PURPLE": th["deep"], "PURPLE_LIGHT": th["accent"],
            **({"PAPER": look["paper"]} if look.get("paper") else {}),
            **({"WALL_LUMA": str(look["wall_luma"])} if look.get("wall_luma") is not None else {})}


def build_insert(slug: str, insert_id: str, template: str | None = None, text: str | None = None,
                 accent: str = "#FFD400", duration: float | None = None, compact: bool = False, log=print,
                 number: str = "", emph: str | None = None, pip: bool = False, data: dict | None = None,
                 use_cache: bool = True) -> Path:
    from reels.ff import ffprobe_json
    from reels.plan.inserts import has_alpha
    from reels.render import insert_cache

    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,40}", insert_id):
        raise ProjectError("insert id: lowercase letters, digits and hyphens")
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", accent):
        raise ProjectError("accent must be a hex colour like #FFD400")
    repo = find_repo_root()
    project = Project.open(slug)
    entry = plan_entry(project, insert_id)
    template = template or entry.get("template") or "follow-cta"
    text_given = text is not None or bool(entry.get("text"))
    text = text if text is not None else str(entry.get("text") or "FOLLOW")
    data = {**(entry.get("data") or {}), **(data or {})}
    src = repo / "hyperframes" / "templates" / template / "index.html"
    if not src.exists():
        have = sorted(p.name for p in (repo / "hyperframes" / "templates").iterdir() if p.is_dir())
        raise ProjectError(f"no template {template!r} (have: {', '.join(have)})")
    bin_path = hyperframes_bin(repo)

    length = duration or window_seconds(project, insert_id)
    if not length:
        raise ProjectError(f"no insert {insert_id!r} in the plan to time it by; pass --duration")
    total = round(length + TAIL_S, 2)
    work = project.root / "inserts" / insert_id
    work.mkdir(parents=True, exist_ok=True)
    for font in FONTS:
        shutil.copy2(repo / "fonts" / font, work / font)
    meta = template_meta(src.parent / "template.json")
    size = meta["size"]
    if meta.get("size_from_data"):          # a speech lockup: the canvas is the typeset phrase (plan/speech_design.py)
        ds = data.get("size")
        if not (isinstance(ds, list) and len(ds) == 2 and all(isinstance(v, int) and 40 <= v <= 1920 for v in ds)):
            raise ProjectError(f"insert {insert_id} ({template}): data.size must be [w, h] in px")
        size = [ds[0] // 2 * 2, ds[1] // 2 * 2]
    data_fonts: list[str] = []
    if meta.get("fonts_from_data"):         # the faces the reel's type system chose for this phrase
        from reels.render.lockup_html import fonts_of

        data_fonts = fonts_of(data)
        for font in data_fonts:
            if not (repo / "fonts" / font).is_file():
                raise ProjectError(f"insert {insert_id}: font {font} is not in fonts/")
            shutil.copy2(repo / "fonts" / font, work / font)
    pip_html, pip_css, pip_class = "", "", ""
    clip_spec: dict | None = None      # the speaker clip an insert embeds (pip circle, kinetic card), cut only on a miss
    if pip:
        if meta["mode"] != "card":
            raise ProjectError("--pip is for full-frame cards (hook-card, section-card)")
        from reels.render.run import card_clip_spec

        clip_spec = card_clip_spec(slug, insert_id, total)       # cut later, and only on a cache miss
        pip_html, pip_css = pip_parts(clip_spec["face"], total)
        pip_class = "pip"
    device: dict = {}
    if meta.get("builder"):
        # A data-driven device: the builder writes the body and the word-timed motion (devices_html.py).
        from reels.render.devices_html import BUILDERS, make_resolver, word_refs

        brief = project.brief()
        data.setdefault("handle", brief.get("handle") or "")
        # Only text that was actually given: the follow chip's "FOLLOW" default once filled an empty kinetic text.
        if meta["builder"] in ("title-header", "kinetic-text") and text_given:
            data.setdefault("text", text)
        if emph and meta["builder"] == "kinetic-text":
            data.setdefault("emph", emph)
        offsets = word_offsets(project, insert_id, word_refs(data))
        try:
            device = BUILDERS[meta["builder"]](data, make_resolver(offsets, total), total,
                                               theme_tokens(project, accent))
        except (ValueError, KeyError) as exc:
            raise ProjectError(f"insert {insert_id} ({template}): {exc}") from None
        if device.pop("NEEDS_CLIP", False):
            from reels.render.run import card_clip_spec

            clip_spec = card_clip_spec(slug, insert_id, total)   # the speaker: blurred behind, sharp in a window
            device["FACE_X"], device["FACE_Y"] = f"{clip_spec['face'][0]:.0f}", f"{clip_spec['face'][1]:.0f}"
    # The press lands on the word that asks ("follow"), when the plan names it; else 45% in, as before.
    tap_at = min(0.9, total * 0.45)
    if not meta.get("builder") and isinstance(data.get("at"), str):
        from reels.render.devices_html import make_resolver

        try:
            offs = word_offsets(project, insert_id, [data["at"]])
            tap_at = max(0.35, min(total - 0.4, make_resolver(offs, total)(data["at"], tap_at)))
        except Exception:                       # no word timing: keep the default press time
            pass
    values = {**BRAND, **theme_tokens(project, accent), **device, "TEXT": html.escape(text), "ACCENT": accent, "WIDTH": str(size[0]), "HEIGHT": str(size[1]),
              "WORDS_HTML": word_spans(text, emph), "NUMBER": html.escape(number or "01"),
              "STEPS_HTML": step_spans(text),
              "PIP_HTML": pip_html, "PIP_CLASS": pip_class,
              # behind-word: one line fitted to ~1000 px (Inter SemiBold caps average ~0.66 em per letter, tight)
              # caps in Inter SemiBold run ~0.75 em a letter; 960 px leaves margin for the drift (330 px clipped "MONO")
              "FIT_PX": str(min(300, int(960 / (0.75 * max(len(text), 1))))),
              "DURATION": f"{total:g}", "TAP_AT": f"{tap_at:.2f}",
              "LEAVE_AT": f"{max(total - TAIL_S, 0.5):.2f}",
              "DOT": "none" if compact else "grid",
              "PADDING": "26px 46px" if compact else "34px 70px 34px 40px"}
    page = src.read_text(encoding="utf-8").replace("{{PIP_CSS}}", pip_css)    # CSS first: it carries placeholders
    page_html = fill(page, values)
    (work / "index.html").write_text(page_html, encoding="utf-8")

    card = meta["mode"] == "card"
    ext = "mp4" if card else "mov"
    out = project.root / "inserts" / f"{insert_id}.{ext}"   # cards are opaque: no alpha needed
    tokens = theme_tokens(project, accent)
    import reels.cutout.run as cutout_run

    inputs = {
        "hyperframes": insert_cache.hyperframes_version(repo),
        "source": insert_cache.source_fingerprint(repo, src.parent, FONTS + tuple(data_fonts)),
        "insert": {"template": template, "text": text, "data": data, "number": number, "emph": emph,
                   "accent": accent, "compact": compact, "pip": pip, "brand": BRAND},
        "look": tokens,                                   # theme tokens measured from the footage (reels look)
        "render": {"duration": total, "fps": FPS, "size": size, "mode": meta["mode"], "format": ext},
        "clip": None if clip_spec is None else {"win": clip_spec["win"], "face": clip_spec["face"],
                                                "source": insert_cache.file_stamp(clip_spec["source"]),
                                                "code": insert_cache.hash_file(Path(cutout_run.__file__))},
        "page": hashlib.sha256(page_html.encode("utf-8")).hexdigest(),
    }

    def render() -> None:
        if clip_spec is not None:
            from reels.cutout.run import build_clip

            build_clip(clip_spec["source"], clip_spec["win"], work / "pip.mp4")
        log(f"insert {insert_id}: {template}, {total:g} s, rendering with HyperFrames")
        env = hyperframes_env()        # opt-outs and no secrets: see OPT_OUTS above
        proc = subprocess.run([str(bin_path), "render", "--format", ext, "--fps", str(FPS), "--output", str(out)],
                              cwd=work, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if proc.returncode != 0 or not out.exists():
            tail = "\n".join((proc.stdout + proc.stderr).strip().splitlines()[-12:])
            raise ProjectError(f"HyperFrames render failed:\n{tail}")
        v = next(s for s in ffprobe_json(out)["streams"] if s.get("codec_type") == "video")
        if not card and not has_alpha(v.get("pix_fmt")):
            out.unlink(missing_ok=True)                    # never cache or leave behind an overlay without alpha
            raise ProjectError(f"{out.name} has no alpha (pix_fmt {v.get('pix_fmt')}); the page background must stay unpainted")

    from reels.diskguard import free_space_guard

    plan_file = project.root / "edit_plan.json"
    entries = (json.loads(plan_file.read_text(encoding="utf-8")).get("inserts") or []) if plan_file.exists() else []
    hit = insert_cache.render_cached(project.root, inputs, ext, out, render, use_cache=use_cache,
                                     before_render=lambda: free_space_guard([project.root, Path(tempfile.gettempdir())],
                                                                            need_gb=MIN_FREE_GB, what="insert render"))
    v = next(s for s in ffprobe_json(out)["streams"] if s.get("codec_type") == "video")
    log(f"insert {insert_id}: {out} ({v['width']}x{v['height']}, {v.get('pix_fmt')})"
        + (" [cached render, HyperFrames skipped]" if hit else ""))
    from reels.plan.fingerprints import contexts_for, stamp_insert

    entry = next((e for e in entries if e.get("id") == insert_id), None)
    if entry and entry.get("file") and (project.root / entry["file"]).resolve() == out.resolve():
        context = None
        try:
            from reels.plan.load import load_and_validate, load_words

            plan_now, result, _, _ = load_and_validate(project)
            context = contexts_for(project.root, plan_now, result.inserts, result.segments, load_words(project)).get(insert_id)
        except Exception as exc:                      # an invalid plan: stamp the entry alone, and say so
            log(f"insert {insert_id}: the plan does not validate ({exc}), so only its plan entry is stamped")
        stamp_insert(project.root, entry, context)
    return out
