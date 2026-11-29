"""Phase 0 bake-off, Phase 1-2 adapters. Every engine emits the same words.json schema:

    {"id": "w_042", "text": "Claude", "start": 12.48, "end": 12.91,
     "conf": 0.87 | null, "engine": "indicwhisper", "segment": "s_07"}

base.py            adapter interface
faster_whisper.py  English / Hinglish (GPU, int8_float16)
indicwhisper.py    Telugu, local (MIT)
sarvam.py          Telugu-English code-mixed, API (key in .env)
align.py           forced alignment when an engine gives no word times (check aligner licence)
"""
