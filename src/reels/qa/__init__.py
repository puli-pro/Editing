"""Phase 3. Deterministic checks first, then one contact sheet.

checks.py  spec, loudness, safe zone, faces, inserts on faces, contrast, SFX timing, behind-text, retention
framecheck.py  one-frame flicker, seek determinism / frame count (Phase 14.5)
readcheck.py   reading hold, blank opening frame, overlay edge clipping (Phase 14.5)
drift.py   re-transcribe the render, compare caption timing
sheet.py   contact sheet for the frame-qa subagent
run.py     `reels qa [--fix]`: report, qa_patch.json, re-draft
"""
