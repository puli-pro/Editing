"""Score .cache/bench runs against a reference text: word and character error rate.

Usage: python scripts/score_bench.py <reference.txt> [run-folder-glob]
Accuracy numbers mean something only with a reference of what was actually said.

Telugu note: Python's \\w does not match vowel signs or the virama (Unicode Mn/Mc), so a
regex word split breaks Telugu words apart. We strip punctuation and split on whitespace.
"""
from __future__ import annotations

import glob
import json
import sys
import unicodedata
from pathlib import Path


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFC", text).lower()
    kept = [" " if unicodedata.category(ch).startswith(("P", "S")) else ch for ch in text]
    return " ".join("".join(kept).split())


def edit_distance(ref: list, hyp: list) -> int:
    d = list(range(len(hyp) + 1))
    for i, a in enumerate(ref, 1):
        prev, d[0] = d[0], i
        for j, b in enumerate(hyp, 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (a != b))
    return d[-1]


def scores(ref_text: str, hyp_text: str) -> tuple[float, float, int]:
    ref, hyp = normalise(ref_text), normalise(hyp_text)
    wer = edit_distance(ref.split(), hyp.split()) / max(len(ref.split()), 1)
    ref_c, hyp_c = ref.replace(" ", ""), hyp.replace(" ", "")
    cer = edit_distance(list(ref_c), list(hyp_c)) / max(len(ref_c), 1)
    return wer, cer, len(hyp.split())


def main() -> int:
    ref_text = Path(sys.argv[1]).read_text(encoding="utf-8")
    pattern = sys.argv[2] if len(sys.argv) > 2 else ".cache/bench/*"
    print(f"reference: {len(normalise(ref_text).split())} words")
    print(f"{'run':62} {'compute':13} {'RTF':>6} {'VRAM':>6} {'words':>5} {'WER':>6} {'CER':>6}")
    for run in sorted(glob.glob(pattern)):
        res = json.loads(Path(run, "result.json").read_text(encoding="utf-8"))
        wer, cer, n = scores(ref_text, Path(run, "transcript.txt").read_text(encoding="utf-8"))
        print(f"{Path(run).name[:62]:62} {res['settings'].get('compute_type', ''):13} "
              f"{res['real_time_factor']:>6} {str(res['peak_vram_mib_above_baseline']):>6} "
              f"{n:>5} {wer:>6.1%} {cer:>6.1%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
