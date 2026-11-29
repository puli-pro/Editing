"""Phase 3. Deterministic checks first, then one contact sheet.

spec.py         resolution, fps, codec, bitrate vs platforms/*.yaml
loudness.py     integrated LUFS and true peak
safezone.py     caption and face boxes inside the platform safe zone
overlap.py      face box vs caption box (IoU)
drift.py        re-transcribe the final cut, compare caption timing
sheet.py        3x4 contact sheet for the frame-qa subagent
"""
