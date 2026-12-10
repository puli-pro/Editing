"""Speech to text. Every engine emits the same words.json schema:

    {"id": "w_042", "text": "Claude", "start": 12.48, "end": 12.91,
     "conf": 0.87 | null, "engine": "indicwhisper", "segment": "s_07"}

base.py            adapter interface
faster_whisper.py  faster-whisper adapter (IndicWhisper medium for Telugu, Whisper for English), windowed
refine.py          snaps word edges to the audio envelope
registry.py        engine names -> adapters
bench.py           `reels asr bench`: time and score an engine
"""
