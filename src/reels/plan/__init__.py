"""The edit plan contract and the proposals that feed it.

schema.py           edit_plan.json: segments by word ID, zoom, captions, word_overrides; validate + warnings
load.py             word IDs -> frame-exact segments and resolved inserts
approval.py         reels approve: hash of plan + preset -> approved.json
qa_patch.py         whitelisted QA fixes that never change the approved hash
captions_review.py  `reels captions`: every caption word with flags
inserts.py          insert placement off every face and above the caption band
moments.py devices.py sfx.py music.py  beats, devices, sound and music proposals
beats.py            Visual Beat Script (Phase 14)
asr_fix.py          misheard English loanword fixes (Phase 14)
"""
