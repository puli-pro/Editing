"""`reels doctor`: check this machine against what the pipeline needs.

Each check returns OK, WARN, FAIL or TODO:
  FAIL  the pipeline cannot run until this is fixed (exit code 1)
  WARN  works, but slower or with a feature off
  TODO  belongs to a later setup step (for example the [asr] extra)

Results are written to .platform.json at the repo root (gitignored), so later commands
and Claude Code read the machine's facts instead of re-probing.
"""

from __future__ import annotations

import json
import locale
import platform
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from reels import __version__
from reels.paths import find_repo_root

OK, WARN, FAIL, TODO = "OK", "WARN", "FAIL", "TODO"
MIN_PYTHON = (3, 10)
MIN_NODE_MAJOR = 22
MIN_FREE_GB = 10

Runner = Callable[[list[str]], tuple[int, str]]
Which = Callable[[str], "str | None"]


@dataclass
class Check:
    name: str
    status: str
    detail: str
    fix: str | None = None


@dataclass
class Report:
    checks: list[Check] = field(default_factory=list)
    facts: dict = field(default_factory=dict)

    @property
    def failed(self) -> bool:
        return any(c.status == FAIL for c in self.checks)


def default_runner(argv: list[str]) -> tuple[int, str]:
    """Run a program with an argument list; never a shell string."""
    try:
        done = subprocess.run(
            argv, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60
        )
    except FileNotFoundError:
        return 127, ""
    except subprocess.TimeoutExpired:
        return 124, "timed out"
    return done.returncode, (done.stdout or "") + (done.stderr or "")


def parse_version(text: str) -> tuple[int, ...] | None:
    """First dotted version in `text`: 'v22.14.0' -> (22, 14, 0)."""
    m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", text)
    if not m:
        return None
    return tuple(int(g) for g in m.groups() if g is not None)


def explain_nvenc_failure(log: str, code: int) -> tuple[str, str]:
    """Turn FFmpeg's NVENC error log into one reason and one fix.

    The useful line is usually the first one, e.g.
    'Driver does not support the required nvenc API version. Required: 13.1 Found: 13.0'
    followed by 'The minimum required Nvidia driver for nvenc is 610.00 or newer'.
    """
    m = re.search(r"minimum required Nvidia driver for nvenc is ([\d.]+)", log, re.IGNORECASE)
    if m:
        api = re.search(r"Required: ([\d.]+) Found: ([\d.]+)", log)
        api_note = f" (NVENC API {api.group(2)} found, {api.group(1)} needed)" if api else ""
        return (f"NVIDIA driver too old for this FFmpeg{api_note}",
                f"Update the NVIDIA driver to {m.group(1)} or newer (NVIDIA app or nvidia.com/drivers), "
                "or install an older FFmpeg build that matches the driver.")
    for line in log.splitlines():
        if re.search(r"nvcuda|cannot load|no capable devices|driver", line, re.IGNORECASE):
            return line.split("]", 1)[-1].strip(), "Update the NVIDIA driver."
    lines = [ln for ln in log.strip().splitlines() if ln.strip()]
    return (lines[0].split("]", 1)[-1].strip() if lines else f"exit {code}",
            "Update the NVIDIA driver, and use the gyan.dev full build.")


# --- individual checks -------------------------------------------------------------


def check_python() -> Check:
    v = sys.version_info
    detail = f"{v.major}.{v.minor}.{v.micro} at {sys.executable}"
    if (v.major, v.minor) >= MIN_PYTHON:
        return Check("python", OK, detail)
    return Check("python", FAIL, detail, "Install Python 3.10 or newer (3.11 recommended).")


def check_encoding() -> Check:
    enc = locale.getpreferredencoding(False)
    if sys.flags.utf8_mode or enc.lower().replace("-", "") == "utf8":
        return Check("text encoding", OK, "UTF-8")
    return Check(
        "text encoding",
        WARN,
        f"default is {enc}; Telugu text and some file reads can break",
        'Run: [Environment]::SetEnvironmentVariable("PYTHONUTF8", "1", "User")  then open a new terminal.',
    )


def check_ffmpeg(run: Runner, which: Which) -> tuple[list[Check], dict]:
    facts: dict = {}
    ffmpeg = which("ffmpeg")
    if not ffmpeg:
        fix = "Run: winget install --id Gyan.FFmpeg -e  then open a new terminal."
        return [
            Check("ffmpeg", FAIL, "not found on PATH", fix),
            Check("ffprobe", FAIL, "not found on PATH", fix),
            Check("nvenc encoder", TODO, "needs ffmpeg"),
            Check("libass captions", TODO, "needs ffmpeg"),
        ], facts

    checks: list[Check] = []
    _, out = run([ffmpeg, "-hide_banner", "-version"])
    first = out.splitlines()[0] if out else "unknown version"
    facts["ffmpeg"] = {"path": ffmpeg, "version": first}
    checks.append(Check("ffmpeg", OK, first))

    ffprobe = which("ffprobe")
    checks.append(
        Check("ffprobe", OK, ffprobe)
        if ffprobe
        else Check("ffprobe", FAIL, "not found next to ffmpeg", "Reinstall the full FFmpeg build.")
    )
    facts["ffprobe"] = ffprobe

    # Listing h264_nvenc is not enough: the driver must accept a real encode.
    code, out = run(
        [ffmpeg, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
         "color=c=black:s=256x256:d=0.2", "-c:v", "h264_nvenc", "-f", "null", "-"]
    )
    facts["nvenc"] = code == 0
    if code == 0:
        checks.append(Check("nvenc encoder", OK, "h264_nvenc test encode passed"))
    else:
        reason, fix = explain_nvenc_failure(out, code)
        facts["nvenc_error"] = reason
        checks.append(
            Check("nvenc encoder", WARN, f"{reason}; renders fall back to CPU libx264", fix)
        )

    _, out = run([ffmpeg, "-hide_banner", "-filters"])
    has_ass = re.search(r"^\s*\S*\s+ass\s", out, re.MULTILINE) is not None
    facts["libass"] = has_ass
    checks.append(
        Check("libass captions", OK, "ass filter available")
        if has_ass
        else Check("libass captions", FAIL, "ass filter missing; burned-in captions cannot render",
                   "Install the full build: winget install --id Gyan.FFmpeg -e")
    )
    return checks, facts


def check_node(run: Runner, which: Which) -> tuple[Check, dict]:
    node = which("node")
    if not node:
        return Check("node", WARN, "not found; needed for HyperFrames inserts (Phase 5)",
                     "Install Node 22 LTS or newer."), {}
    _, out = run([node, "--version"])
    v = parse_version(out)
    facts = {"node": {"path": node, "version": out.strip()}}
    if v and v[0] >= MIN_NODE_MAJOR:
        return Check("node", OK, out.strip()), facts
    return Check("node", WARN, f"{out.strip()} is older than {MIN_NODE_MAJOR}",
                 f"Install Node {MIN_NODE_MAJOR} or newer for HyperFrames."), facts


def check_git(run: Runner, which: Which) -> Check:
    git = which("git")
    if not git:
        return Check("git", FAIL, "not found", "Install Git for Windows.")
    _, out = run([git, "--version"])
    return Check("git", OK, out.strip())


def check_gpu(run: Runner, which: Which) -> tuple[Check, dict]:
    smi = which("nvidia-smi")
    if not smi:
        return Check("nvidia gpu", WARN, "nvidia-smi not found; GPU steps run on CPU (slower)"), {}
    code, out = run([smi, "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader,nounits"])
    if code != 0 or not out.strip():
        return Check("nvidia gpu", WARN, "nvidia-smi did not answer; GPU steps run on CPU"), {}
    name, vram_mib, driver = [p.strip() for p in out.strip().splitlines()[0].split(",")[:3]]
    gpu = {"name": name, "vram_mib": int(float(vram_mib)), "driver": driver}
    return Check("nvidia gpu", OK, f"{name}, {gpu['vram_mib']} MiB, driver {driver}"), {"gpu": gpu}


def check_disk(root: Path) -> Check:
    free_gb = shutil.disk_usage(root).free / 1024**3
    detail = f"{free_gb:.0f} GB free on {root.anchor or root}"
    if free_gb >= MIN_FREE_GB:
        return Check("disk space", OK, detail)
    return Check("disk space", WARN, detail, f"Free at least {MIN_FREE_GB} GB for models, caches and renders.")


def check_asr_stack() -> tuple[list[Check], dict]:
    """faster-whisper on CUDA. Not installed yet is a TODO, not a failure."""
    from reels.winenv import add_nvidia_dll_dirs

    dll_dirs = add_nvidia_dll_dirs()
    facts: dict = {"nvidia_dll_dirs": [str(d) for d in dll_dirs]}
    try:
        import ctranslate2  # type: ignore[import-not-found]
    except ImportError:
        return [Check("speech-to-text (GPU)", TODO, "faster-whisper not installed",
                      'Phase 0 step: python -m pip install -e ".[asr]"')], facts

    try:
        cuda_devices = ctranslate2.get_cuda_device_count()
    except Exception as exc:  # DLL load errors surface here
        cuda_devices = 0
        facts["ctranslate2_error"] = str(exc)
    facts["ctranslate2"] = {"version": ctranslate2.__version__, "cuda_devices": cuda_devices}

    if cuda_devices > 0:
        return [Check("speech-to-text (GPU)", OK,
                      f"ctranslate2 {ctranslate2.__version__} sees {cuda_devices} CUDA device(s)")], facts
    hint = "cuBLAS/cuDNN DLLs not found" if not dll_dirs else "CUDA device not usable"
    return [Check("speech-to-text (GPU)", WARN, f"{hint}; transcription would run on CPU",
                  'Reinstall: python -m pip install -e ".[asr]"  (needs CUDA 12 + cuDNN 9 libraries).')], facts


def check_claude_config(root: Path) -> Check:
    """The approval hook, permission rules, skills and subagents only load when Claude Code is
    started in the repo folder. Found on the first real clip: a session started one folder up
    ran without the hook and without frame-qa, and nothing said so. This verifies the files and
    runs the hook on a fake `reels approve` to prove it denies."""
    settings = root / ".claude" / "settings.json"
    hook = root / ".claude" / "hooks" / "require_approval.py"
    where = (f"Start Claude Code in {root} (sessions started in another folder skip all of this). This check "
             "only sees the files; a correctly started session prints 'reels: project hooks loaded' at start.")
    try:
        data = json.loads(settings.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return Check("claude guard", FAIL, f".claude/settings.json unreadable ({exc})", where)
    if "PreToolUse" not in (data.get("hooks") or {}) or not hook.is_file():
        return Check("claude guard", FAIL, "approval hook not configured", where)
    event = json.dumps({"tool_name": "Bash", "cwd": str(root), "tool_input": {"command": "uv run reels approve x"}})
    done = subprocess.run([sys.executable, str(hook)], input=event, capture_output=True, text=True, timeout=20)
    if '"deny"' not in done.stdout:
        return Check("claude guard", FAIL, "approval hook did not deny a test `reels approve`", where)
    missing = [p for p in ("skills/reels-plan/SKILL.md", "agents/frame-qa.md") if not (root / ".claude" / p).is_file()]
    if missing:
        return Check("claude guard", WARN, f"missing {', '.join(missing)}", where)
    return Check("claude guard", OK, "hook denies a test approval; skills and frame-qa present. " + where)


# --- report ------------------------------------------------------------------------


def build_report(run: Runner = default_runner, which: Which = shutil.which,
                 root: Path | None = None, include_asr: bool = True, include_claude: bool = True) -> Report:
    root = root or find_repo_root()
    report = Report()
    report.checks += [check_python(), check_encoding()]

    ff_checks, ff_facts = check_ffmpeg(run, which)
    report.checks += ff_checks
    report.facts.update(ff_facts)

    for fn in (check_node, check_gpu):
        chk, facts = fn(run, which)
        report.checks.append(chk)
        report.facts.update(facts)

    report.checks += [check_git(run, which), check_disk(root)]
    if include_claude:
        report.checks.append(check_claude_config(root))

    if include_claude:
        report.checks += [check_lock(root), check_skills(root)]

    if include_asr:
        asr_checks, asr_facts = check_asr_stack()
        report.checks += asr_checks
        report.facts.update(asr_facts)
    return report


def platform_record(report: Report) -> dict:
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "reels_version": __version__,
        "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "machine": platform.machine(),
        "python": {"path": sys.executable, "version": platform.python_version()},
        "ok": not report.failed,
        "checks": [asdict(c) for c in report.checks],
        **report.facts,
    }


def write_platform_file(report: Report, root: Path) -> Path:
    path = root / ".platform.json"
    path.write_text(json.dumps(platform_record(report), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def format_text(report: Report) -> str:
    width = max(len(c.name) for c in report.checks)
    lines = [f"  {c.status:<4}  {c.name:<{width}}  {c.detail}" for c in report.checks]
    fixes = [(c.name, c.fix) for c in report.checks if c.fix and c.status != OK]
    if fixes:
        lines += ["", "To fix:"]
        lines += [f"  - {name}: {fix}" for name, fix in fixes]
    counts = {s: sum(c.status == s for c in report.checks) for s in (OK, WARN, FAIL, TODO)}
    summary = ", ".join(f"{n} {s}" for s, n in counts.items() if n)
    lines += ["", f"Result: {'not ready' if report.failed else 'ready'} ({summary})"]
    return "\n".join(lines)


def check_lock(root: Path) -> Check:
    """Tools, packages and assets match tools.lock.yaml (Phase 8): a changed model, font or build never alters output silently."""
    from reels.lockfile import drift

    try:
        d = drift(root)
    except Exception as exc:                      # a broken lock must not break doctor
        return Check("tool lock", WARN, f"could not compare: {exc}")
    if d is None:
        return Check("tool lock", TODO, "no tools.lock.yaml", fix="uv run reels lock")
    if d:
        return Check("tool lock", WARN, f"{len(d)} difference(s): " + "; ".join(d[:3]),
                     fix="if intended, `uv run reels lock`; otherwise restore the locked version")
    return Check("tool lock", OK, "tools, packages and assets match tools.lock.yaml")


def check_skills(root: Path) -> Check:
    """Each project skill: valid front matter, short description, under 500 lines, hard rules first, references exist."""
    import re as _re

    problems = []
    skills = sorted((root / ".claude" / "skills").glob("*/SKILL.md"))
    for path in skills:
        text = path.read_text(encoding="utf-8")
        m = _re.match(r"---\n(.*?)\n---\n(.*)", text, _re.S)
        if not m:
            problems.append(f"{path.parent.name}: no front matter")
            continue
        head, body = m.groups()
        meta = dict(_re.match(r"([\w-]+): (.*)", l).groups() for l in head.splitlines() if ":" in l)
        if meta.get("name") != path.parent.name:
            problems.append(f"{path.parent.name}: name mismatch")
        if len(meta.get("description", "")) >= 1024:
            problems.append(f"{path.parent.name}: description too long")
        if len(body.splitlines()) >= 500:
            problems.append(f"{path.parent.name}: over 500 lines")
        if "## Hard rules" not in body.split("## Steps")[0]:
            problems.append(f"{path.parent.name}: hard rules not first")
        for ref in _re.findall(r"\]\((references/[^)]+)\)", body):
            if not (path.parent / ref).exists():
                problems.append(f"{path.parent.name}: missing {ref}")
    if problems:
        return Check("skills", WARN, "; ".join(problems[:4]))
    return Check("skills", OK, f"{len(skills)} skills: front matter, size, hard rules first, references present")


def run_doctor(as_json: bool = False, write: bool = True) -> int:
    root = find_repo_root()
    report = build_report(root=root)
    if as_json:
        print(json.dumps(platform_record(report), indent=2, ensure_ascii=False))
    else:
        print("reels doctor\n")
        print(format_text(report))
    if write:
        path = write_platform_file(report, root)
        if not as_json:
            print(f"\nWrote {path}")
    return 1 if report.failed else 0
