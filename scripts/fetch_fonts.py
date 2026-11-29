"""Fetch the caption fonts (SIL OFL 1.1) into fonts/ with their licence texts.

Static weights from Fontsource (libass handles static fonts more predictably than variable ones).
Run once: uv run python scripts/fetch_fonts.py   Then commit fonts/ (OFL allows redistribution).
"""
from __future__ import annotations

import csv
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "fonts"
CDN = "https://cdn.jsdelivr.net/fontsource/fonts"
OFL = "https://raw.githubusercontent.com/google/fonts/main/ofl"

ITEMS = [
    # (file name, url, licence url)
    ("Montserrat-ExtraBold.ttf", f"{CDN}/montserrat@latest/latin-800-normal.ttf", f"{OFL}/montserrat/OFL.txt"),
    ("NotoSansTelugu-Bold.ttf", f"{CDN}/noto-sans-telugu@latest/telugu-700-normal.ttf", f"{OFL}/notosanstelugu/OFL.txt"),
]


def fetch(url: str, dest: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "reels-font-fetch"})
    with urllib.request.urlopen(req, timeout=60) as r:
        dest.write_bytes(r.read())


def main() -> int:
    FONTS.mkdir(exist_ok=True)
    ledger = FONTS / "LICENSES.csv"
    rows = list(csv.reader(ledger.open(encoding="utf-8"))) if ledger.exists() else []
    header, body = (rows[0], rows[1:]) if rows else (
        ["file", "source_url", "licence", "commercial_use", "attribution_required", "added"], [])
    known = {r[0] for r in body}
    for name, url, licence_url in ITEMS:
        fetch(url, FONTS / name)
        fetch(licence_url, FONTS / f"{Path(name).stem.split('-')[0]}-OFL.txt")
        if name not in known:
            body.append([name, url, "SIL OFL 1.1", "yes", "no (keep the OFL text alongside)", date.today().isoformat()])
        print("got", name)
    with ledger.open("w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([header, *body])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
