"""Phase 1. The edit plan contract.

schema.py         edit_plan.json: segments by word ID, zoom, captions, word_overrides
resolve_words.py  word IDs -> frame-exact times, right before rendering
approval.py       reels approve: sha256(edit_plan.json) -> approved.json
qa_patch.py       Phase 3: whitelisted QA fixes that never change the approved hash
"""
