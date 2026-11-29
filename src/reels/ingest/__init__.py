"""Phase 1. Turn raw takes into measurements, with no tokens spent.

probe.py      ffprobe facts: fps, VFR check, rotation, audio
proxy_cfr.py  constant-frame-rate 1080p proxy for analysis
transcribe.py calls the chosen asr adapter, writes analysis/words.json (immutable)
silence.py    word gaps cross-checked with ffmpeg silencedetect
scenes.py     angle changes between takes (PySceneDetect AdaptiveDetector)
faces.py      MediaPipe face boxes on CPU, every 2-3 frames, smoothed
pack.py       takes_packed.md: every take as compact text (about 12 KB) for Claude
"""
