"""Phase 1. One FFmpeg filtergraph from the 4K CFR source into one NVENC encode.

graph.py         trim/atrim -> crop+scale (punch-in) -> afade 30 ms -> concat -> overlay -> ass
captions_ass.py  words.json + word_overrides -> .ass (karaoke fill, pop, Telugu shaping=complex)
audio.py         -14 LUFS, true peak <= -1 dBTP
encode.py        h264_nvenc, 1080x1920, CFR 30, AAC 48 kHz
"""
