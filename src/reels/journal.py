"""The run journal: one line per `reels` command, so the pipeline remembers what it did.

Why (docs/autonomy-architecture-2026-12-18.md): runs were remembered only in hand-made log files (`r.ps1`,
`logs/build-0215b.log`), so a failure pattern, a slow step or a change of machine was invisible, and a new session
started from nothing. Every command run from the terminal now appends one JSON line to `logs/journal.jsonl`:
what ran, for which project, exit code, duration, the error it printed, whether that error looks like the machine
(disk, memory, GPU, a locked file, the network) rather than the pipeline, the environment it ran in, and the run
that started it (`plan build` and `reels next` start others).

Rules:
- Written by the CLI itself, never by hand. Standard library only. Never fails a command: a journal that cannot be
  written is skipped silently.
- Only real terminal runs and the commands they start are recorded. Tests that call `main([...])` directly are not
  (no parent run, argv given), and `REELS_JOURNAL=0` turns it off.
- Values from `.env` are never recorded: only the command line, which never carries a secret.
- `logs/` is machine-specific and gitignored, like `.platform.json`.
"""

from __future__ import annotations

import io
import json
import os
import platform
import re
import sys
import time
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

MAX_BYTES = 5 * 1024 * 1024                 # rotate to journal.1.jsonl past this size
TAIL_CHARS = 1200                           # how much of stderr is kept per run
_stack: list[str] = []                       # ids of the runs in progress in this process
_env_cache: dict | None = None

# An error that comes from the machine rather than the pipeline's logic (Infrastructure noise, Anthropic 2026):
# retried later or fixed on the machine, never counted against a technique or a planner.
INFRA = re.compile(
    r"out of memory|CUDA|cuDNN|No space left|not enough space|disk (?:is )?full|free space|MemoryError|"
    r"timed? ?out|Timeout|WinError (?:5|32|112)|being used by another process|Permission denied|"
    r"ConnectionError|Connection (?:reset|refused|aborted)|Temporary failure|HTTP (?:429|5\d\d)|"
    r"ffmpeg(?:\.exe)? (?:not found|is not recognized)|No such file or directory: '?ffmpeg|NVENC|nvenc",
    re.I)


def path(repo: Path) -> Path:
    return repo / "logs" / "journal.jsonl"


def active() -> str | None:
    """The id of the run in progress (the parent of any command started now), or None."""
    return _stack[-1] if _stack else None


def enabled(argv_given: bool) -> bool:
    if os.environ.get("REELS_JOURNAL", "1").strip() in ("0", "false", "off", "no"):
        return False
    return (not argv_given) or bool(_stack)


def classify(text: str) -> str:
    """'infrastructure' when the error reads like the machine, else 'pipeline'."""
    return "infrastructure" if INFRA.search(text or "") else "pipeline"


def environment(repo: Path) -> dict:
    """What the run ran on: enough to tell a machine change from a pipeline change. Cached per process."""
    global _env_cache
    if _env_cache is not None:
        return _env_cache
    env = {"platform": platform.platform(terse=True), "python": platform.python_version()}
    try:
        from reels import __version__

        env["reels"] = __version__
    except Exception:
        pass
    env["git"] = _git_head(repo)
    try:                                                  # written by `reels doctor`; names tool versions only
        plat = json.loads((repo / ".platform.json").read_text(encoding="utf-8"))
        for key in ("ffmpeg", "ffmpeg_version", "gpu", "encoder", "hyperframes"):
            val = plat.get(key)
            if isinstance(val, dict):
                val = val.get("version") or val.get("name")
            if isinstance(val, (str, int, float)):
                val = str(val)
                if val.startswith("ffmpeg version "):           # "ffmpeg version 9.1-full_build-... Copyright ..."
                    val = val.split()[2]
                env[key] = val[:80]
    except Exception:
        pass
    _env_cache = {k: v for k, v in env.items() if v}
    return _env_cache


def _git_head(repo: Path) -> str | None:
    """The commit the code ran at, read from .git without starting a process."""
    try:
        git = repo / ".git"
        head = (git / "HEAD").read_text(encoding="utf-8").strip()
        if head.startswith("ref: "):
            ref = head[5:]
            loose = git / ref
            if loose.exists():
                return loose.read_text(encoding="utf-8").strip()[:10]
            packed = git / "packed-refs"
            if packed.exists():
                for line in packed.read_text(encoding="utf-8").splitlines():
                    if line.endswith(" " + ref):
                        return line.split()[0][:10]
            return None
        return head[:10]
    except Exception:
        return None


class _Tail(io.TextIOBase):
    """Writes through to the real stream and keeps the last characters, so the journal holds the error printed."""

    def __init__(self, stream):
        self.stream, self.buf = stream, ""

    def write(self, s):
        self.buf = (self.buf + s)[-TAIL_CHARS:]
        return self.stream.write(s)

    def flush(self):
        return self.stream.flush()

    @property
    def encoding(self):
        return getattr(self.stream, "encoding", "utf-8")

    def isatty(self):
        return getattr(self.stream, "isatty", lambda: False)()

    def fileno(self):
        return self.stream.fileno()


def command_name(argv: list[str]) -> str:
    """'plan build', 'techniques select', 'render': the command without its project or flags."""
    words = [a for a in argv if not a.startswith("-")]
    if not words:
        return ""
    two = {"plan", "techniques", "refs", "asr", "recipes", "relations", "resources", "golden", "reference", "setup"}
    if words[0] in two and len(words) > 1:
        return f"{words[0]} {words[1]}"
    return words[0]


@contextmanager
def record(repo: Path, argv: list[str], slug: str | None, argv_given: bool):
    """Wrap one command. Yields a dict the caller sets `exit` on; exceptions are recorded and re-raised."""
    if not enabled(argv_given):
        yield {}
        return
    run = {"id": uuid.uuid4().hex[:12], "parent": active(), "at": datetime.now().astimezone().isoformat(timespec="seconds"),
           "command": command_name(argv), "argv": list(argv), "slug": slug}
    _stack.append(run["id"])
    tail, real = _Tail(sys.stderr), sys.stderr
    sys.stderr = tail
    t0 = time.perf_counter()
    try:
        yield run
    except SystemExit as exc:
        run["exit"] = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
        raise
    except BaseException as exc:
        run["exit"] = None
        run["error"] = f"{type(exc).__name__}: {exc}"[:400]
        raise
    finally:
        sys.stderr = real
        _stack.pop()
        run["seconds"] = round(time.perf_counter() - t0, 2)
        err = run.get("error") or ""
        if run.get("exit") not in (0, None) or err:
            lines = [ln for ln in tail.buf.splitlines() if ln.strip()]
            if not err and lines:
                picked = [ln for ln in lines if "error" in ln.lower()] or lines
                run["error"] = picked[-1].strip()[:400]
            run["error_kind"] = classify((run.get("error") or "") + "\n" + tail.buf)
        run["ok"] = run.get("exit") == 0
        run["env"] = environment(repo)
        _append(repo, run)


def _append(repo: Path, run: dict) -> None:
    try:
        p = path(repo)
        p.parent.mkdir(parents=True, exist_ok=True)
        if p.exists() and p.stat().st_size > MAX_BYTES:
            p.replace(p.with_name("journal.1.jsonl"))
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(run, ensure_ascii=False) + "\n")
    except Exception:
        pass


def read(repo: Path, slug: str | None = None, limit: int | None = None) -> list[dict]:
    """Journal entries, oldest first (the rotated file too), optionally for one project."""
    out: list[dict] = []
    for p in (path(repo).with_name("journal.1.jsonl"), path(repo)):
        if not p.exists():
            continue
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if slug is None or row.get("slug") == slug:
                out.append(row)
    return out[-limit:] if limit else out


def format_rows(rows: list[dict]) -> str:
    """One short line per run: time, result, seconds, command, error."""
    lines = []
    for r in rows:
        mark = "ok  " if r.get("ok") else ("INFRA" if r.get("error_kind") == "infrastructure" else "FAIL")
        indent = "  " if r.get("parent") else ""
        cmd = " ".join(r.get("argv") or []) or r.get("command", "")
        line = f"{r.get('at', '')[:19].replace('T', ' ')}  {mark:<5} {r.get('seconds', 0):>7.1f}s  {indent}reels {cmd}"
        if not r.get("ok") and r.get("error"):
            line += f"\n{'':>38}{r['error'][:160]}"
        lines.append(line)
    return "\n".join(lines)
