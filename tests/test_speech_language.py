"""The speech language: which names are accepted, when ingest asks, and when it transcribes again."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

from reels.ingest import run as ING
from reels.ingest.diagnose import assess_language_probe, detect_hallucination
from reels.ingest.transcribe import asr_settings
from reels.languages import canonical_language, is_supported
from reels.project import Project, ProjectError


def votes(*langs, prob=0.8):
    return [{"top": x, "prob": prob} for x in langs]


class NameTests(unittest.TestCase):
    def test_plain_names_mean_their_code(self):
        for name, code in {"telugu": "te-en", "Telugu English": "te-en", "te_en": "te-en", "English": "en", "hindi": "hi-en",
                           "Hinglish": "hi-en", "tenglish": "tenglish", "te": "te", "": "", None: ""}.items():
            self.assertEqual(canonical_language(name), code, name)
        self.assertFalse(is_supported("tamil"))

    def test_a_plain_name_is_transcribed_in_its_own_language(self):
        for name, heard in {"telugu": "te", "hindi": "hi", "english": "en"}.items():
            self.assertEqual(asr_settings({"speech_language": name})["language"], heard)


class WhenToAskTests(unittest.TestCase):
    def test_english_stretches_inside_telugu_english_are_expected(self):
        for v in (votes("te", "te", "te", "te", "te", "en"), votes("te", "en", "te", "en", "ta", "en")):
            got = assess_language_probe("te", 0.92, [("te", 0.92), ("en", 0.06)], v)
            self.assertFalse(got["needs_confirmation"], got["reasons"])
        self.assertFalse(assess_language_probe("hi", 0.9, [("hi", 0.9)], votes("hi", "en", "hi", "en"))["needs_confirmation"])

    def test_real_doubt_still_asks(self):
        self.assertTrue(assess_language_probe("te", 0.92, [("te", 0.92)], votes("en", "en", "en", "en", "en", "te"))["needs_confirmation"])
        self.assertTrue(assess_language_probe("te", 0.40, [("te", 0.40), ("en", 0.3)], votes("te", "en", "te"))["needs_confirmation"])
        self.assertTrue(assess_language_probe("en", 0.9, [("en", 0.9)], votes("en", "en", "te", "en"))["needs_confirmation"])
        self.assertTrue(assess_language_probe("ta", 0.9, [("ta", 0.9)], votes("ta", "ta", "ta"))["needs_confirmation"])

    def test_one_weak_region_is_noise(self):
        v = votes("en", "en", "en") + votes("hi", prob=0.3)
        self.assertFalse(assess_language_probe("en", 0.92, [("en", 0.92)], v)["needs_confirmation"])


class RepeatTests(unittest.TestCase):
    def words(self, toks):
        return [NS(text=t) for t in toks]

    def test_a_habit_spread_over_a_long_video_is_not_a_loop(self):
        toks = [t for i in range(4) for t in [f"w{i}x{j}" for j in range(200)] + ["you", "know", "what"]]
        self.assertFalse(detect_hallucination([], self.words(toks))["suspected"])

    def test_a_loop_inside_a_long_video_is_caught(self):
        toks = [f"a{j}" for j in range(400)] + ["thanks", "for", "watching"] * 6 + [f"b{j}" for j in range(400)]
        hit = detect_hallucination([], self.words(toks))
        self.assertTrue(hit["suspected"])
        self.assertEqual(hit["count"], 6)

    def test_one_outburst_is_not_a_loop(self):
        self.assertFalse(detect_hallucination([], self.words(["no"] * 8 + [f"w{j}" for j in range(40)]))["suspected"])


class IngestTests(unittest.TestCase):
    """run_ingest with every measuring step stubbed: only what decides to ask or to transcribe is real."""

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        (self.root / "analysis").mkdir()
        (self.root / "raw").mkdir()
        (self.root / "raw" / "take.mp4").write_bytes(b"take")
        self.brief('speech_language: ""  # note\ncaption_mode: ""\n')
        self.project = Project("clip", self.root)
        self.asked, self.heard = [], []
        self.probe = assess_language_probe("te", 0.9, [("te", 0.9)], votes("te", "te", "te"))

        def transcribe(_wavs, settings):
            self.heard.append(settings["language"])
            return NS(words=[], segments=[], write=lambda p: p.write_text("{}", encoding="utf-8"))

        def probe(_wav):
            self.asked.append(1)
            return dict(self.probe)

        media = {"width": 1080, "height": 1920, "fps": 30, "vfr": False, "duration": 3.0, "audio_offset": 0.0, "video_offset": 0.0}
        for target, value in {
            "reels.ingest.run.Project.open": lambda slug: self.project, "reels.ingest.run.probe_media": lambda p: dict(media),
            "reels.ingest.run.extract_speech_wav": lambda s, w: w, "reels.ingest.run.probe_language": probe,
            "reels.ingest.run.transcribe_sources": transcribe, "reels.ingest.run.detect_silences": lambda w, o: [],
            "reels.ingest.run.audio_profile": lambda w, d: {"music_bed": False}, "reels.ingest.run.untranscribed_speech": lambda *a: [],
            "reels.ingest.run.detect_faces": lambda *a: {"available": False}, "reels.ingest.run.pack": lambda *a: "packed",
            "reels.ingest.shots.measure": lambda *a: {"sources": {}}, "reels.learn.glossary.english_terms": lambda *a: [],
        }.items():
            p = mock.patch(target, value)
            p.start()
            self.addCleanup(p.stop)

    def brief(self, text):
        (self.root / "brief.yaml").write_text(text, encoding="utf-8")

    def ingest(self, **kw):
        lines = []
        ING.run_ingest("clip", interactive=kw.pop("interactive", False), log=lines.append, **kw)
        return "\n".join(lines)

    def test_confirming_what_ingest_heard_does_not_transcribe_again(self):
        self.ingest()
        self.assertIn("cache hit", self.ingest())                                 # still blank: nothing changed
        self.assertIn("cache hit", self.ingest(language="telugu", caption_mode="mix"))
        self.assertEqual(self.project.brief(), {"speech_language": "te-en", "caption_mode": "te-mixed"})
        self.assertIn("cache hit", self.ingest())
        self.assertEqual((len(self.asked), self.heard), (1, ["te"]))

    def test_answering_the_question_does_not_transcribe_again(self):
        self.probe = assess_language_probe("ta", 0.57, [("ta", 0.57)])
        with mock.patch("reels.ingest.run.is_interactive_console", lambda: True), \
                mock.patch("builtins.input", side_effect=["tamil", "1", ""]), mock.patch("builtins.print"):
            self.ingest(interactive=True)
        self.assertIn("cache hit", self.ingest())
        self.assertEqual(self.heard, ["te"])

    def test_a_different_language_or_glossary_transcribes_again(self):
        self.ingest()
        self.ingest(language="english")
        self.assertEqual(self.heard, ["te", "en"])
        self.brief('speech_language: "en"\nglossary: [Paytm]\n')
        self.ingest()
        self.assertEqual(self.heard, ["te", "en", "en"])

    def test_an_unknown_choice_is_refused_and_the_brief_is_untouched(self):
        before = (self.root / "brief.yaml").read_text(encoding="utf-8")
        for bad in ({"language": "tamil"}, {"language": "te-en", "caption_mode": "subtitles"}):
            with self.assertRaises(ProjectError):
                self.ingest(**bad)
        self.assertEqual((self.root / "brief.yaml").read_text(encoding="utf-8"), before)
        self.assertEqual(self.heard, [])

    def test_an_unknown_language_in_the_brief_needs_an_explicit_asr_code(self):
        self.brief("speech_language: tamil\n")
        with self.assertRaises(ProjectError):
            self.ingest()
        self.brief("speech_language: tamil\nasr: {language: ta}\n")
        self.ingest()
        self.assertEqual(self.heard, ["ta"])


if __name__ == "__main__":
    unittest.main()
