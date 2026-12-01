"""Phase 8: plan history, corrections, the learned glossary, and lessons from 3 reels reaching the next one."""

import json
import tempfile
import unittest
from pathlib import Path

from reels.learn import corrections as corr
from reels.learn import glossary
from reels.learn.history import snapshot, snapshots
from reels.render.captions_ass import TimedWord, key_word

BASE = {"schema_version": 1, "platform": "reels", "preset": "editorial",
        "segments": [{"id": "hook", "from_word": "w_0001", "to_word": "w_0005", "zoom": 1.0, "reason": "hook"},
                     {"id": "ask", "from_word": "w_0006", "to_word": "w_0009", "zoom": 1.12, "reason": "follow ask"},
                     {"id": "tip", "from_word": "w_0010", "to_word": "w_0020", "zoom": 1.12, "reason": "the tip"}],
        "captions": {"mode": "te-mixed"}, "word_overrides": {}}


def project(root: Path, name: str, overrides: dict) -> Path:
    p = root / "projects" / name
    (p / "analysis").mkdir(parents=True)
    words = [{"id": wid, "text": v["was"]} for wid, v in overrides.items()]
    (p / "analysis" / "words.json").write_text(json.dumps({"words": words}, ensure_ascii=False), encoding="utf-8")
    return p


class HistoryTests(unittest.TestCase):
    def test_snapshot_only_when_the_plan_changes(self):
        p = project(Path(tempfile.mkdtemp()), "a", {})
        (p / "edit_plan.json").write_text(json.dumps(BASE), encoding="utf-8")
        self.assertIsNotNone(snapshot(p))
        self.assertIsNone(snapshot(p))                                   # unchanged: no new file
        changed = {**BASE, "preset": "calm-story"}
        (p / "edit_plan.json").write_text(json.dumps(changed), encoding="utf-8")
        self.assertIsNotNone(snapshot(p))
        self.assertEqual(len(snapshots(p)), 2)


class CorrectionTests(unittest.TestCase):
    def test_diff_finds_cuts_zoom_and_look(self):
        new = json.loads(json.dumps(BASE))
        new["segments"] = [s for s in new["segments"] if s["id"] != "ask"]
        new["segments"][1]["zoom"] = 1.06
        new["preset"] = "calm-story"
        kinds = {c["kind"] for c in corr.diff(BASE, new)}
        self.assertTrue({"segment_cut", "zoom_changed", "preset_changed"} <= kinds)

    def test_extract_reads_history_fixes_and_patches(self):
        p = project(Path(tempfile.mkdtemp()), "a", {"w_0003": {"was": "బ్రూత్", "text": "Bluetooth"}})
        (p / "edit_plan.json").write_text(json.dumps(BASE), encoding="utf-8")
        snapshot(p)
        final = {**BASE, "segments": BASE["segments"][::2],
                 "word_overrides": {"w_0003": {"text": "Bluetooth", "was": "బ్రూత్"}, "w_0004": {"text": "", "was": "x"}}}
        (p / "edit_plan.json").write_text(json.dumps(final, ensure_ascii=False), encoding="utf-8")
        (p / "qa_patch.json").write_text(json.dumps({"caption_backing": True, "plan_sha256": "x"}), encoding="utf-8")
        c = corr.extract(p)
        self.assertEqual(c["versions"], 2)
        self.assertEqual(c["word_fixes"], [{"word": "w_0003", "was": "బ్రూత్", "text": "Bluetooth"}])   # hidden words skipped
        lessons = corr.candidate_lessons(c)
        self.assertTrue(any("Cut on review" in l for l in lessons))
        self.assertTrue(any("caption backing" in l for l in lessons))


class GlossaryTests(unittest.TestCase):
    def test_three_reels_teach_the_fourth(self):
        """The Phase 8 exit test: corrections from 3 reels show up when the next one is planned."""
        repo = Path(tempfile.mkdtemp())
        fixes = [{"was": "బ్రూత్", "text": "Bluetooth"}, {"was": "షాక్టర్స్", "text": "shortcuts"}]
        for name in ("reel-1", "reel-2", "reel-3"):
            glossary.merge(fixes[:1] if name != "reel-3" else fixes, name, repo)
        glossary.merge(fixes[:1], "reel-1", repo)                       # re-learning a reel changes nothing
        known = glossary.known_fixes(repo)
        self.assertEqual(known["బ్రూత్"]["count"], 3)
        self.assertEqual(known["బ్రూత్"]["projects"], ["reel-1", "reel-2", "reel-3"])
        self.assertEqual(glossary.english_terms(repo), ("Bluetooth", "shortcuts"))
        # On reel 4 the learned term is the key word of its caption card.
        card = [TimedWord("మీ", 0, 1, False, "", "మీ"), TimedWord("Bluetooth", 0, 1, False, "", "బ్లూటూత్"),
                TimedWord("ఆఫ్", 0, 1, False, "", "ఆఫ్")]
        self.assertEqual(key_word(card, glossary.english_terms(repo)).text, "Bluetooth")

    def test_telugu_or_multiword_fixes_are_not_loanword_terms(self):
        repo = Path(tempfile.mkdtemp())
        glossary.merge([{"was": "a", "text": "అనుకుంటూ ఉంటారు"}, {"was": "b", "text": "click చేసి"}], "r", repo)
        self.assertEqual(glossary.english_terms(repo), ())


if __name__ == "__main__":
    unittest.main()
