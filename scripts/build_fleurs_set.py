"""Join FLEURS Telugu test clips into one ~5-minute file plus its reference text.

Preliminary bake-off only: FLEURS is read Wikipedia sentences, cleaner and more formal
than talking-head speech. The decision is made on your own recordings.
Usage: uv run python scripts/build_fleurs_set.py [n_clips]
"""
from __future__ import annotations

import csv
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / ".cache" / "samples" / "fleurs_te"


def main() -> int:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    rows = list(csv.reader((BASE / "data/te_in/test.tsv").open(encoding="utf-8"), delimiter="\t"))
    audio_dir = next(p.parent for p in (BASE / "audio").rglob("*.wav"))
    chosen, seen = [], set()
    for row in rows:  # columns: id, file, raw text, normalised text, ...
        if row[0] in seen or not (audio_dir / row[1]).exists():
            continue  # FLEURS repeats sentences with different speakers
        seen.add(row[0])
        chosen.append(row)
        if len(chosen) == n:
            break

    out_wav = ROOT / ".cache" / "samples" / f"fleurs_te_{n}.wav"
    listing = out_wav.with_suffix(".list.txt")
    silence = out_wav.with_name("silence_1s.wav")
    ffmpeg = shutil.which("ffmpeg")
    subprocess.run([ffmpeg, "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono",
                    "-t", "1", str(silence)], check=True)
    with listing.open("w", encoding="utf-8") as f:
        for row in chosen:
            f.write(f"file '{(audio_dir / row[1]).as_posix()}'\nfile '{silence.as_posix()}'\n")
    subprocess.run([ffmpeg, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
                    "-ar", "16000", "-ac", "1", str(out_wav)], check=True)
    out_wav.with_suffix(".txt").write_text("\n".join(r[2] for r in chosen) + "\n", encoding="utf-8")
    print(f"Wrote {out_wav} and {out_wav.with_suffix('.txt')} ({len(chosen)} sentences)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
