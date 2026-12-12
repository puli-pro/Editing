"""One FFmpeg filtergraph, one encode at 1080x1920.

run.py           `reels render`: approval check, graph, two-pass loudnorm, encode
graph.py         trim/atrim -> crop+scale -> grade -> zoompan -> concat -> overlay -> ass
captions_ass.py  words.json + word_overrides -> .ass (caption band, display modes, handoff)
loanwords.py translit.py  English loanwords and script conversion for captions
insert.py        HyperFrames inserts (transparent .mov), speaker clip, theme tokens
segment_cache.py  draft-only cache of each segment's picture + source audio (renders/.segcache); `render --draft --segment-cache`
insert_cache.py  content-hash cache for inserts (inserts/.cache); `reels insert --no-cache`, `reels clean --cache`
devices_html.py beats_html.py icons.py  insert builders, surfaces, beat primitives
cover.py         `reels cover`
"""
