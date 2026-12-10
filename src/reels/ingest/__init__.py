"""Phase 1. Turn raw takes into measurements, with no tokens spent.

run.py         `reels ingest`: probe, then each step below, cached by content hash
audio.py       16 kHz mono speech audio, voice band
transcribe.py  calls the chosen asr adapter, writes analysis/words.json (immutable)
diagnose.py    silences, music bed, untranscribed speech -> diagnostics.json
faces.py       MediaPipe face boxes on CPU, sampled and smoothed
pack.py        takes_packed.md: every take as compact text for Claude
"""
