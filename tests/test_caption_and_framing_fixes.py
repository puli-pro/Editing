"""Tests for Telugu caption format selection/transliteration and adaptive video framing."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from reels.asr.base import Word
from reels.plan.schema import caption_mode, validate
from reels.project import Project
from reels.render import caption_formats as cf
from reels.render.layout import FRAMED_BOTTOM, FRAMED_TOP, adapt_frame, resolve
from reels.render.translit import is_telugu, to_tenglish


PLATFORM = {"length_seconds": {"target": [1, 60], "max": 180},
            "safe_zone": {"x": [65, 1015], "y": [270, 1250]},
            "caption_band": {"y": [1340, 1470]}}


class TeluguCaptionFormatFixTests(unittest.TestCase):
    def test_project_speech_language_uses_detected_language_when_brief_blank(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "analysis").mkdir()
            (root / "brief.yaml").write_text('speech_language: ""\ncaption_mode: ""\n', encoding="utf-8")
            (root / "analysis" / "diagnostics.json").write_text(
                json.dumps({"language_probe": {"chosen": "te-en", "top": "te", "te_prob": 0.8}}), encoding="utf-8")
            proj = Project("demo", root)
            self.assertEqual(proj.speech_language(), "te-en")
            self.assertEqual(caption_mode({}, proj.speech_language(), ""), "tenglish")

    def test_project_speech_language_falls_back_to_words_language(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "analysis").mkdir()
            (root / "brief.yaml").write_text('speech_language: "auto"\n', encoding="utf-8")
            (root / "analysis" / "words.json").write_text(json.dumps({"language": "te", "words": []}), encoding="utf-8")
            proj = Project("demo", root)
            self.assertEqual(proj.speech_language(), "te")

    def test_project_speech_language_brief_overrides_probe(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "analysis").mkdir()
            (root / "brief.yaml").write_text('speech_language: "en"\n', encoding="utf-8")
            (root / "analysis" / "diagnostics.json").write_text(
                json.dumps({"language_probe": {"chosen": "te-en"}}), encoding="utf-8")
            proj = Project("demo", root)
            self.assertEqual(proj.speech_language(), "en")

    def test_case_insensitive_language_and_aliases(self):
        for lang in ("TE", "Te-En", "TENGLISH", "te-IN"):
            self.assertEqual(caption_mode({}, lang), "tenglish", lang)
        self.assertEqual(caption_mode({}, "TE", "Telugu + English"), "te-mixed")
        self.assertEqual(caption_mode({}, "TE", "te_mixed"), "te-mixed")
        self.assertEqual(caption_mode({}, "TE", "te_script"), "te-script")
        self.assertEqual(caption_mode({}, "TE", "romanized"), "tenglish")
        from reels.ingest.transcribe import asr_settings

        self.assertEqual(asr_settings({"speech_language": "TE-EN"})["language"], "te")

    def test_user_tenglish_examples_keep_pronunciation_and_no_telugu_script(self):
        cases = [
            ("నువ్వు ఎక్కడికి వెళ్తున్నావు?", "nuvvu ekkadiki velthunnav?"),
            ("నేను ఇంటికి వెళ్తున్నాను.", "nenu intiki velthunnanu."),
            ("ఏమి చేస్తున్నావు?", "em chesthunnav?"),
            ("నాకు తెలియదు.", "naku theliyadu."),
            ("భోజనం చేశావా?", "bhojanam chesava?"),
            ("చాలా బాగుంది.", "chala bagundi."),
            ("నువ్వు నిజంగా చెప్తున్నావా?", "nuvvu nijanga chepthunnava?"),
        ]
        for te, want in cases:
            got = to_tenglish(te)
            self.assertEqual(got, want, te)
            self.assertFalse(is_telugu(got), f"Telugu script leaked into tenglish: {got!r}")

    def test_all_three_telugu_formats_stay_consistent_across_segments(self):
        words = [
            Word("w_0001", "నువ్వు", 0.1, 0.4, 0.9, "s_001", "a.mp4"),
            Word("w_0002", "సెట్టింగ్స్", 0.45, 0.9, 0.9, "s_001", "a.mp4"),
            Word("w_0003", "చూడు.", 0.95, 1.3, 0.9, "s_001", "a.mp4"),
            Word("w_0004", "ఏమి", 1.5, 1.8, 0.9, "s_002", "a.mp4"),
            Word("w_0005", "చేస్తున్నావు?", 1.85, 2.3, 0.9, "s_002", "a.mp4"),
        ]
        plan = {
            "schema_version": 1, "platform": "reels", "preset": "clean-punch",
            "segments": [
                {"id": "s1", "from_word": "w_0001", "to_word": "w_0003", "reason": "first"},
                {"id": "s2", "from_word": "w_0004", "to_word": "w_0005", "reason": "second"},
            ],
        }
        v = validate(plan, words, {"a.mp4": 3.0}, PLATFORM, 2.0, {"clean-punch"}, "te-en")
        self.assertTrue(v.ok, v.errors)
        modes = cf.formats_for("te-en", words)
        self.assertEqual(modes, ("te-script", "te-mixed", "tenglish"))
        tracks = cf.tracks(v.segments, words, plan, modes)
        self.assertEqual(cf.consistency(tracks), [])
        self.assertIn("settings", tracks["te-mixed"][0][2].lower())
        self.assertTrue(is_telugu(tracks["te-mixed"][0][2]))
        self.assertEqual(tracks["tenglish"][1][2], "Em Chesthunnav?")
        self.assertFalse(is_telugu(tracks["tenglish"][0][2]))

    def test_title_case_capitalizes_every_word_and_preserves_brand_caps(self):
        from reels.render.captions_ass import display_text

        self.assertEqual(display_text("velthunnav?", "title"), "Velthunnav?")
        self.assertEqual(display_text("YouTube,", "title"), "YouTube")
        self.assertEqual(display_text("gang leader", "title"), "Gang Leader")
        self.assertEqual(display_text("నేను", "title"), "నేను")

    def test_maharshi_loanwords_restore_english_in_mixed_and_tenglish(self):
        from reels.render.loanwords import to_english

        expected = {
            "గూగుల్": "google",
            "యూట్యూబ్": "YouTube",
            "వాట్సాప్": "WhatsApp",
            "ఫేస్\u200cబుక్": "facebook",
            "ట్విట్టర్": "twitter",
            "సాఫ్ట్వేర్": "software",
            "సార్": "Sir",
            "సర్": "Sir",
        }
        for te, want in expected.items():
            self.assertEqual(to_english(te), want, te)

    def test_maharshi_dialogue_preserves_actual_telugu_in_tenglish(self):
        from reels.render.caption_formats import _title_words
        from reels.render.captions_ass import caption_text

        lines = [
            ("అసలు ఏం చేద్దాం అనుకుంటున్నావ్?", "Asalu Em Cheddam Anukuntunnav?"),
            ("ఏలేద్దాం అనుకుంటున్నాను సార్.", "Eleddam Anukuntunnanu Sir."),
            ("ఏంటి?", "Enti?"),
            ("ప్రపంచాన్ని ఏలేద్దాం అనుకుంటున్నాను సార్.", "Prapanchanni Eleddam Anukuntunnanu Sir."),
        ]
        for te, want in lines:
            got = _title_words(" ".join(caption_text(w, "tenglish") for w in te.split()))
            self.assertEqual(got, want, te)
            self.assertFalse(is_telugu(got), got)

    def test_speech_design_sets_tenglish_lockups_title_case_and_keeps_confident_none_out_of_ass(self):
        from reels.plan import speech_design as SD

        phrases_doc = {
            "status": "reviewed",
            "phrases": [
                {
                    "id": "p001", "from_word": "w_0001", "to_word": "w_0003",
                    "text": "nuvvu ekkadiki velthunnav?", "hero": "w_0002", "emphasis": "hero",
                    "job": "hook", "form": ["question"], "feeling": "intrigue",
                    "words": [
                        {"id": "w_0001", "text": "nuvvu", "tier": "whisper"},
                        {"id": "w_0002", "text": "ekkadiki", "tier": "hero"},
                        {"id": "w_0003", "text": "velthunnav?", "tier": "support"},
                    ],
                },
                {
                    "id": "p002", "from_word": "w_0004", "to_word": "w_0006",
                    "text": "nenu intiki velthunnanu.", "hero": "w_0005", "emphasis": "hero",
                    "job": "payoff", "form": ["statement"],
                    "words": [
                        {"id": "w_0004", "text": "nenu", "tier": "whisper"},
                        {"id": "w_0005", "text": "intiki", "tier": "hero"},
                        {"id": "w_0006", "text": "velthunnanu.", "tier": "support"},
                    ],
                },
                {
                    "id": "p003", "from_word": "w_0007", "to_word": "w_0008",
                    "text": "em chesthunnav?", "hero": None, "emphasis": "none",
                    "job": "statement", "form": ["question"],
                    "words": [
                        {"id": "w_0007", "text": "em", "tier": "whisper"},
                        {"id": "w_0008", "text": "chesthunnav?", "tier": "support"},
                    ],
                },
                {
                    "id": "p004", "from_word": "w_0009", "to_word": "w_0009",
                    "text": "unclear", "hero": None, "emphasis": "none", "uncertain": True,
                    "job": "statement", "form": [],
                    "words": [{"id": "w_0009", "text": "unclear", "tier": "support"}],
                },
            ],
        }
        times = {
            "w_0001": (0.1, 0.45), "w_0002": (0.5, 0.95), "w_0003": (1.0, 1.5),
            "w_0004": (2.6, 2.9), "w_0005": (2.95, 3.35), "w_0006": (3.4, 3.9),
            "w_0007": (4.5, 4.8), "w_0008": (4.85, 5.4), "w_0009": (6.0, 6.4),
        }
        card = (0.0, 390.0, 1080.0, 1200.0)
        res = SD.design(phrases_doc, {}, [], [], PLATFORM, [], [], times, None,
                        cards=[(0.0, 8.0, card)], caption_mode="tenglish")
        by_id = {d["phrase"]: d for d in res["phrases"]}
        ins_by_id = {i["id"]: i for i in res["inserts"]}
        # Small words in Tenglish lockups start uppercase
        p1_words = [w["text"] for ln in ins_by_id["say-p001"]["data"]["lines"] for w in ln["words"]]
        self.assertTrue(all(w[:1].isupper() for w in p1_words), p1_words)
        # Confident emphasis=none phrase becomes a calm quiet lockup instead of dropping to ASS
        self.assertTrue(by_id["p003"].get("quiet"), by_id["p003"])
        self.assertIn("say-p003", ins_by_id)
        p3_words = [w["text"] for ln in ins_by_id["say-p003"]["data"]["lines"] for w in ln["words"]]
        self.assertEqual(p3_words, ["Em", "Chesthunnav?"])
        # Uncertain phrase STILL stays in the worst-case ASS fallback
        self.assertNotIn("say-p004", ins_by_id)
        self.assertNotIn("quiet", by_id["p004"])

    def test_english_mode_on_uppercase_telugu_still_rejected_honestly(self):
        words = [Word("w_0001", "నువ్వు", 0.1, 0.4, 0.9, "s_001", "a.mp4")]
        plan = {
            "schema_version": 1, "platform": "reels", "preset": "clean-punch",
            "captions": {"mode": "english"},
            "segments": [{"id": "s1", "from_word": "w_0001", "to_word": "w_0001", "reason": "r"}],
        }
        v = validate(plan, words, {"a.mp4": 2.0}, PLATFORM, 2.0, {"clean-punch"}, "TE-EN")
        self.assertTrue(any("translation is not supported" in e for e in v.errors))


class AdaptiveFramingTests(unittest.TestCase):
    def test_portrait_and_high_res_non_film_fill_canvas(self):
        for w, h in ((1080, 1920), (1920, 1080), (1080, 1080)):
            f = adapt_frame(w, h, film=False)
            self.assertEqual(f["strategy"], "full_bleed", (w, h))
            self.assertEqual(f["dst"], (0, 0, 1080, 1920))
            self.assertEqual(f["coverage"], 1.0)

    def test_film_and_non_standard_ratios_preserve_aspect_and_clear_captions(self):
        cases = [
            (1920, 1080, 1080, 608),   # 16:9 landscape film
            (1080, 1080, 1050, 1050),  # 1:1 square film
            (960, 720, 1080, 810),     # 4:3 (Maharshi)
            (1920, 804, 1080, 452),    # 2.39:1 ultrawide
        ]
        for sw, sh, exp_w, exp_h in cases:
            f = adapt_frame(sw, sh, film=True)
            x, y, ww, wh = f["dst"]
            self.assertEqual(f["strategy"], "framed", (sw, sh))
            self.assertEqual((ww, wh), (exp_w, exp_h), (sw, sh))
            self.assertAlmostEqual(wh / ww, sh / sw, places=2, msg=(sw, sh))
            self.assertGreaterEqual(y, FRAMED_TOP, (sw, sh))
            self.assertLessEqual(y + wh, FRAMED_BOTTOM, (sw, sh))
            lay = resolve({"mode": "framed", "aspect": sh / sw})
            self.assertEqual(lay.dst, f["dst"], (sw, sh))
            if ww >= 1080:
                self.assertEqual(lay.radius, 0, (sw, sh))

    def test_framed_background_is_darkened_for_caption_contrast(self):
        from reels.render.layout import _bg

        lay = resolve({"mode": "framed", "aspect": 720 / 960})
        bg = " ".join(_bg(0, lay, 3.0))
        self.assertIn("brightness=-0.18", bg)


class UnseenVideoLanguageGuardTests(unittest.TestCase):
    def test_confident_english_and_telugu_do_not_prompt(self):
        from reels.ingest.diagnose import assess_language_probe

        en = assess_language_probe("en", 0.92, [("en", 0.92), ("hi", 0.03)],
                                   [{"top": "en", "prob": 0.91}, {"top": "en", "prob": 0.88}, {"top": "en", "prob": 0.95}])
        self.assertEqual(en["chosen"], "en")
        self.assertFalse(en["needs_confirmation"])

        te = assess_language_probe("te", 0.86, [("te", 0.86), ("en", 0.06)],
                                   [{"top": "te", "prob": 0.84}, {"top": "te", "prob": 0.79}, {"top": "te", "prob": 0.90}])
        self.assertEqual(te["chosen"], "te-en")
        self.assertFalse(te["needs_confirmation"])

    def test_dravidian_confused_audio_picks_telugu_and_requests_confirmation(self):
        from reels.ingest.diagnose import assess_language_probe

        got = assess_language_probe("ta", 0.57, [("ta", 0.57), ("th", 0.085), ("hi", 0.078), ("en", 0.076)],
                                    [{"top": "ta", "prob": 0.68}, {"top": "en", "prob": 0.93}, {"top": "hi", "prob": 0.35}])
        self.assertEqual(got["chosen"], "te-en")
        self.assertTrue(got["ambiguous"])
        self.assertTrue(got["needs_confirmation"])
        self.assertTrue(got["reasons"])

    def test_mixed_or_unsupported_regions_request_confirmation(self):
        from reels.ingest.diagnose import assess_language_probe

        mixed = assess_language_probe("en", 0.75, [("en", 0.75), ("hi", 0.12)],
                                      [{"top": "en", "prob": 0.82}, {"top": "hi", "prob": 0.61}, {"top": "en", "prob": 0.77}])
        self.assertTrue(mixed["needs_confirmation"])

        odd = assess_language_probe("es", 0.45, [("es", 0.45), ("en", 0.10)])
        self.assertTrue(odd["ambiguous"])
        self.assertTrue(odd["needs_confirmation"])

    def test_detect_hallucination_flags_repeated_whisper_loops(self):
        from types import SimpleNamespace

        from reels.ingest.diagnose import detect_hallucination

        segs = [SimpleNamespace(text="I'm doing something, sir.") for _ in range(6)] + [
            SimpleNamespace(text="What are you doing?"),
            SimpleNamespace(text="Google, YouTube, WhatsApp."),
        ]
        ws = [SimpleNamespace(text=tok) for s in segs for tok in s.text.split()]
        hit = detect_hallucination(segs, ws)
        self.assertTrue(hit["suspected"])
        self.assertGreaterEqual(hit["count"], 4)

        clean_segs = [
            SimpleNamespace(text="Today we compare two camera lenses."),
            SimpleNamespace(text="First check the sharpness in low light."),
            SimpleNamespace(text="Next look at skin tones outdoors."),
            SimpleNamespace(text="Finally pick the one that fits your budget."),
        ]
        clean_ws = [SimpleNamespace(text=tok) for s in clean_segs for tok in s.text.split()]
        self.assertFalse(detect_hallucination(clean_segs, clean_ws)["suspected"])

    def test_project_confirmation_guard_clears_after_setting_brief_language(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "analysis").mkdir()
            (root / "brief.yaml").write_text('speech_language: ""\ncaption_mode: ""\n', encoding="utf-8")
            (root / "analysis" / "diagnostics.json").write_text(
                json.dumps({"language_probe": {"chosen": "te-en", "needs_confirmation": True,
                                               "reasons": ["detected ta (57%)"]}}),
                encoding="utf-8",
            )
            proj = Project("unseen", root)
            need = proj.language_confirmation_needed()
            self.assertIsNotNone(need)
            self.assertEqual(need["chosen"], "te-en")
            proj.set_brief_fields(speech_language="te-en", caption_mode="tenglish")
            self.assertIsNone(proj.language_confirmation_needed())
            self.assertEqual(proj.brief()["caption_mode"], "tenglish")

    def test_saving_a_choice_keeps_the_rest_of_the_brief(self):
        template = Path(__file__).resolve().parents[1] / "projects" / "_template" / "brief.yaml"
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            before = template.read_text(encoding="utf-8")
            (root / "brief.yaml").write_text(before, encoding="utf-8")
            proj = Project("unseen", root)
            proj.set_brief_fields(speech_language="te-en", caption_mode="te-mixed")
            after = (root / "brief.yaml").read_text(encoding="utf-8")
            changed = [b for a, b in zip(before.splitlines(), after.splitlines()) if a != b]
            self.assertEqual(len(before.splitlines()), len(after.splitlines()))
            self.assertEqual([c.split(":")[0] for c in changed], ["speech_language", "caption_mode"])
            self.assertTrue(all("#" in c for c in changed), changed)
            self.assertEqual(proj.brief()["speech_language"], "te-en")
            proj.set_brief_fields(new_key="x")
            self.assertEqual(proj.brief()["new_key"], "x")

    def test_autopilot_never_waits_for_an_answer(self):
        from unittest import mock

        from reels import autopilot

        item = mock.Mock(command="ingest demo", project="demo", auto=True, owner="code", title="1 take waiting")
        calls = []
        with mock.patch.object(autopilot.st, "collect", return_value=[item]):
            autopilot.step_once(Path("."), None, lambda argv: calls.append(argv) or 0, log=lambda *a: None)
        self.assertEqual(calls, [["ingest", "demo", "--no-prompt"]])

    def test_confirmation_hint_lists_exact_format_commands(self):
        from reels.ingest.run import confirmation_hint

        msg = confirmation_hint("unseen-clip", "te-en", ["low confidence"])
        for snippet in ("--language te-en --caption-mode tenglish", "--caption-mode te-mixed",
                        "--caption-mode te-script", "--language en", "--language hi-en"):
            self.assertIn(snippet, msg)


if __name__ == "__main__":
    unittest.main()
