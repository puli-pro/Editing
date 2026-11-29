"""Compare ASR word start times with ground truth (scripts/make_tts_truth.ps1).

Words are matched by normalised text in order (difflib), then |asr start - true start| is
reported over every matched word, plus the words that follow a pause (where captions appear).

Usage: uv run python scripts/timing_truth.py <truth.words.json> <words.json> [label]
"""
from __future__ import annotations

import difflib
import json
import statistics
import sys
import unicodedata
from pathlib import Path


def norm(t: str) -> str:
    t = unicodedata.normalize("NFC", t).lower()
    return "".join(ch for ch in t if not unicodedata.category(ch).startswith(("P", "S"))).strip()


def compare(truth_path: Path, words_path: Path) -> dict:
    truth = json.loads(truth_path.read_text(encoding="utf-8-sig"))
    data = json.loads(words_path.read_text(encoding="utf-8"))
    asr = data["words"] if isinstance(data, dict) else data
    a, b = [norm(w["text"]) for w in truth], [norm(w["text"]) for w in asr]
    errs, pause_errs = [], []
    for block in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_matching_blocks():
        for k in range(block.size):
            t, w = truth[block.a + k], asr[block.b + k]
            e = (w["start"] - t["start"]) * 1000
            errs.append(e)
            j = block.b + k
            if j == 0 or w["start"] - asr[j - 1]["end"] >= 0.25:
                pause_errs.append(e)

    def stats(xs):
        if not xs:
            return {}
        ab = sorted(abs(x) for x in xs)
        return {"n": len(xs), "median_abs_ms": round(statistics.median(ab)),
                "p90_abs_ms": round(ab[int(0.9 * (len(ab) - 1))]),
                "within_100ms": f"{sum(x <= 100 for x in ab) / len(ab):.0%}",
                "mean_signed_ms": round(statistics.mean(xs))}

    return {"matched": len(errs), "of": len(truth), "all_words": stats(errs), "after_pause": stats(pause_errs)}


if __name__ == "__main__":
    label = sys.argv[3] if len(sys.argv) > 3 else Path(sys.argv[2]).parent.name
    print(label, json.dumps(compare(Path(sys.argv[1]), Path(sys.argv[2]))))
