"""Phase 7. Windowed background matte for text-behind-head moments only.

setup.py       `reels setup --cutout`: models into models/ (RVM is GPL-3.0: never committed)
run.py         one matte per behind-the-head window, cached by content hash
rvm_worker.py  RobustVideoMatting in an isolated process with a free-VRAM check
"""
