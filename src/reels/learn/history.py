"""Plan history: projects/<slug>/history/<time>-<sha8>.json, one file per distinct edit_plan.json.

Taken on `plan validate` and `render`, only when the plan's hash differs from the last snapshot, so the history is
the sequence of versions the creator actually saw. `reels learn` diffs it.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path


def snapshots(project_root: Path) -> list[Path]:
    return sorted((project_root / "history").glob("*.json"))


def snapshot(project_root: Path, reason: str = "") -> Path | None:
    plan = project_root / "edit_plan.json"
    if not plan.exists():
        return None
    data = plan.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    hist = snapshots(project_root)
    if hist and hist[-1].stem.endswith(sha[:8]):
        return None
    folder = project_root / "history"
    folder.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = folder / f"{stamp}-{sha[:8]}.json"
    if out.exists():                       # two versions in one second: keep both
        out = folder / f"{stamp}-{len(hist):03d}-{sha[:8]}.json"
    record = {"taken": datetime.now().astimezone().isoformat(timespec="seconds"), "reason": reason, "sha256": sha,
              "plan": json.loads(data.decode("utf-8"))}
    out.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))["plan"]
