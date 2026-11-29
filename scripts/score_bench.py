"""Score .cache/bench runs against a reference text file: word error rate and word count.

Usage: python scripts/score_bench.py <reference.txt> [run-folder-glob]
Accuracy numbers are only meaningful with a reference of what was actually said.
"""
from __future__ import annotations

import glob
import json
import re
import sys
from pathlib import Path


def tokens(text: str) -> list[str]:
    # Keep letters of any script (Telugu included) and digits; drop punctuation.
    return re.findall(r"[\w']+", text.lower())


def wer(ref: list[str], hyp: list[str]) -> float:
    d = list(range(len(hyp) + 1))
    for i, a in enumerate(ref, 1):
        prev, d[0] = d[0], i
        for j, b in enumerate(hyp, 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (a != b))
    return d[-1] / max(len(ref), 1)


def main() -> int:
    ref = tokens(Path(sys.argv[1]).read_text(encoding="utf-8"))
    pattern = sys.argv[2] if len(sys.argv) > 2 else ".cache/bench/*"
    print(f"reference: {len(ref)} words")
    print(f"{'run':58} {'compute':13} {'RTF':>6} {'VRAM':>6} {'words':>5} {'WER':>6}")
    for run in sorted(glob.glob(pattern)):
        res = json.loads(Path(run, "result.json").read_text(encoding="utf-8"))
        hyp = tokens(Path(run, "transcript.txt").read_text(encoding="utf-8"))
        print(f"{Path(run).name[:58]:58} {res['settings'].get('compute_type', ''):13} "
              f"{res['real_time_factor']:>6} {str(res['peak_vram_mib_above_baseline']):>6} "
              f"{len(hyp):>5} {wer(ref, hyp):>6.1%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
