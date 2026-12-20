"""Caption formats (Telugu, Mix, Tenglish), the type system, animated captions and typed transitions. No media."""

from __future__ import annotations

import unittest

from reels.asr.base import Word
from reels.plan.schema import Resolved, caption_mode, overrides_for, validate
from reels.render.captions_ass import build_ass, key_words, timeline_words

PLATFORM = {"length_seconds": {"target": [1, 60], "max": 180},
            "safe_zone": {"x": [65, 1015], "y": [270, 1250]}}


def w(n, text, start, end, src="a.mp4"):
    return Word(f"w_{n:04d}", text, start, end, 0.9, "s_001", source=src)


def plan(*segments, **extra):
    return {"schema_version": 1, "platform": "reels", "preset": "clean-punch", "segments": list(segments), **extra}


def seg(sid, a, b, **kw):
    return {"id": sid, "from_word": a, "to_word": b, "reason": "test", **kw}


class TenglishTests(unittest.TestCase):
    def test_the_creators_examples(self):
        from reels.render.translit import to_tenglish

        self.assertEqual(to_tenglish("నేను వస్తున్నాను"), "nenu vasthunnanu")
        self.assertEqual(to_tenglish("వెళ్తున్నా"), "velthunna")

    def test_typed_conventions(self):
        from reels.render.translit import to_tenglish

        cases = {"మీకు": "meeku", "తెలుసా": "thelusa", "కొత్త": "kottha", "వచ్చింది": "vacchindi", "నా": "naa",
                 "అంతే": "anthe", "పంపు": "pampu", "నమస్కారం": "namaskaram", "ఇది": "idi", "అమ్మ": "amma",
                 "క్షమించండి": "kshaminchandi"}
        for te, want in cases.items():
            self.assertEqual(to_tenglish(te), want, te)

    def test_latin_passes_through_and_joiners_are_silent(self):
        from reels.render.translit import to_tenglish

        self.assertEqual(to_tenglish("meeting కి"), "meeting ki")
        self.assertEqual(to_tenglish("Claude"), "Claude")
        self.assertNotIn("\u200c", to_tenglish("మీటింగ్\u200cకి"))


class CaptionFormatTests(unittest.TestCase):
    WORDS = [w(1, "నేను", 0.2, 0.5), w(2, "మీటింగ్\u200cకి", 0.55, 1.0), w(3, "వెళ్తున్నా", 1.05, 1.6)]

    def resolved(self, p=None):
        v = validate(p or plan(seg("a", "w_0001", "w_0003")), self.WORDS, {"a.mp4": 3.0}, PLATFORM, 2.0,
                     {"clean-punch"}, "te")
        self.assertTrue(v.ok, v.errors)
        return v.segments

    def test_three_formats_on_the_same_frames(self):
        from reels.render import caption_formats as cf

        modes = cf.formats_for("te", self.WORDS)
        self.assertEqual(modes, ("te-script", "te-mixed", "tenglish"))
        tr = cf.tracks(self.resolved(), self.WORDS, {}, modes)
        self.assertEqual(tr["te-script"][0][2], "నేను మీటింగ్\u200cకి వెళ్తున్నా")
        self.assertEqual(tr["te-mixed"][0][2], "నేను meeting కి వెళ్తున్నా")
        self.assertEqual(tr["tenglish"][0][2], "nenu meeting ki velthunna")
        self.assertEqual(cf.consistency(tr), [])
        self.assertIn("-->", cf.srt(tr["tenglish"]))

    def test_english_speech_has_one_format(self):
        from reels.render import caption_formats as cf

        self.assertEqual(cf.formats_for("en"), ("english",))
        self.assertEqual(cf.formats_for("", [w(1, "Hello", 0, 1)]), ("english",))
        self.assertEqual(cf.formats_for("", self.WORDS), cf.TELUGU_FORMATS)

    def test_creator_names_for_the_formats(self):
        self.assertEqual(caption_mode({}, "te", "mix"), "te-mixed")
        self.assertEqual(caption_mode({}, "te", "Telugu"), "te-script")
        self.assertEqual(caption_mode({"captions": {"mode": "tenglish"}}, "te"), "tenglish")

    def test_telugu_format_keeps_the_original_script_of_an_auto_fix(self):
        p = {"word_overrides": {"w_0002": {"text": "meeting", "was": "మీటింగ్", "auto": True},
                                "w_0003": {"text": "Leader", "te-script": "లీడర్"}}}
        self.assertEqual(overrides_for(p, "te-script"), {"w_0002": "మీటింగ్", "w_0003": "లీడర్"})
        self.assertEqual(overrides_for(p, "te-mixed"), {"w_0002": "meeting", "w_0003": "Leader"})

    def test_latin_left_in_the_telugu_format_is_reported(self):
        from reels.render import caption_formats as cf

        tr = {"te-script": [(0.0, 1.0, "Gang Leader")], "tenglish": [(0.0, 1.0, "gang leader")]}
        self.assertTrue(any("Latin" in p for p in cf.consistency(tr)))

    def test_glossary_phrase_teaches_each_word(self):
        from reels.render.loanwords import to_english

        self.assertEqual(to_english("లీడర్", ("Gang Leader",)), "Leader")


class TypeSystemTests(unittest.TestCase):
    FACES = [
        {"file": "Body.ttf", "family": "Body", "script": "latin", "roles": ["body"], "mood": ["clean", "calm"]},
        {"file": "Loud.ttf", "family": "Loud", "script": "latin", "roles": ["punch", "hook"], "mood": ["energetic", "bold"]},
        {"file": "Serif.ttf", "family": "Serif", "script": "latin", "roles": ["key", "note"], "mood": ["premium"],
         "italic": True},
        {"file": "TeBody.ttf", "family": "TeBody", "script": "telugu", "roles": ["body"], "mood": ["clean"]},
        {"file": "TeLoud.ttf", "family": "TeLoud", "script": "telugu", "roles": ["punch", "key", "hook"], "mood": ["bold"]},
    ]

    def test_roles_contrast_with_the_body_face(self):
        from reels.render.fonts import type_system

        ts = type_system("editorial", self.FACES)
        self.assertEqual(ts["latin"]["body"]["family"], "Body")
        self.assertEqual(ts["latin"]["punch"]["family"], "Loud")
        self.assertEqual(ts["latin"]["key"]["family"], "Serif")
        self.assertEqual(ts["telugu"]["key"]["family"], "TeLoud")
        self.assertEqual(ts, type_system("editorial", self.FACES))           # deterministic

    def test_bundled_catalogue_reads_families_from_the_files(self):
        from reels.render.fonts import available

        fams = {f["file"]: f["family"] for f in available()}
        self.assertEqual(fams.get("Inter-SemiBold.ttf"), "Inter SemiBold")
        self.assertEqual(fams.get("NotoSansTelugu-Bold.ttf"), "Noto Sans Telugu")

    def test_telugu_key_word_changes_face(self):
        words = [w(1, "అసలు", 0.2, 0.6), w(2, "రహస్యం", 0.65, 1.2)]
        v = validate(plan(seg("a", "w_0001", "w_0002")), words, {"a.mp4": 3.0}, PLATFORM, 2.0, {"clean-punch"}, "te")
        fonts = {"telugu": {"body": {"file": "x", "family": "Noto Sans Telugu"}, "key": {"file": "y", "family": "TeLoud"}}}
        preset = {"captions": {"words_per_card": 3, "highlight": "keywords", "fonts": fonts}}
        ass = build_ass(v.segments, words, {}, preset, PLATFORM, mode="te-script", emphasis={"w_0002"})
        self.assertIn("\\fnTeLoud", ass)

    def test_telugu_faces_are_scaled_to_stand_as_tall_as_noto(self):
        from reels.render.fonts import available

        scale = {f["file"]: f.get("scale") for f in available() if f.get("script") == "telugu"}
        self.assertIsNone(scale.get("NotoSansTelugu-Bold.ttf"))            # the reference
        for f, s in scale.items():
            if s is not None:
                self.assertTrue(0.8 <= s <= 1.8, (f, s))
        if "Ramabhadra-Regular.ttf" in scale:                                 # tall line span: draws small unscaled
            self.assertGreater(scale["Ramabhadra-Regular.ttf"], 1.3)

    def test_a_scaled_key_face_sets_its_own_size_and_hands_back(self):
        words = [w(1, "అసలు", 0.2, 0.6), w(2, "రహస్యం", 0.65, 1.2), w(3, "చూడండి", 1.25, 1.6)]
        v = validate(plan(seg("a", "w_0001", "w_0003")), words, {"a.mp4": 3.0}, PLATFORM, 2.0, {"clean-punch"}, "te")
        fonts = {"telugu": {"body": {"file": "x", "family": "Noto Sans Telugu"},
                            "key": {"file": "y", "family": "TeLoud", "scale": 1.5}}}
        preset = {"captions": {"words_per_card": 3, "highlight": "keywords", "fonts": fonts}}
        ass = build_ass(v.segments, words, {}, preset, PLATFORM, mode="te-script", emphasis={"w_0002"})
        self.assertIn("\\fnTeLoud\\b0\\fs134", ass)                          # round(82 x 1.08) x 1.5 optical
        self.assertIn("\\fnNoto Sans Telugu\\b1\\i0\\fs82\\c&HFFFFFF&} చూడండి", ass)  # next word back at body size

    def test_latin_word_in_a_scaled_punch_card_keeps_its_size(self):
        words = [w(1, "Gang", 0.2, 0.6), w(2, "లీడర్", 0.65, 1.2)]
        v = validate(plan(seg("a", "w_0001", "w_0002")), words, {"a.mp4": 3.0}, PLATFORM, 2.0, {"clean-punch"}, "te")
        fonts = {"telugu": {"body": {"file": "x", "family": "Noto Sans Telugu"},
                            "hook": {"file": "y", "family": "TeLoud", "scale": 1.5}}}
        preset = {"captions": {"words_per_card": 3, "fonts": fonts, "motion": "karaoke"}}
        ass = build_ass(v.segments, words, {}, preset, PLATFORM, mode="te-script")
        self.assertIn("\\fnTeLoud\\b0\\fs123", ass)                          # hook card: 82 x 1.5
        self.assertIn("\\fs82}GANG{\\fnTeLoud\\fs123}", ass)                  # Latin word unscaled, then back


class MotionTests(unittest.TestCase):
    WORDS = [w(1, "Save", 0.2, 0.5), w(2, "5000", 0.55, 1.0), w(3, "rupees.", 1.05, 1.5),
             w(4, "Then", 2.5, 2.8), w(5, "it", 2.85, 3.0), w(6, "grows", 3.05, 3.5)]

    def ass(self, motion, emphasis=None):
        v = validate(plan(seg("a", "w_0001", "w_0006")), self.WORDS, {"a.mp4": 5.0}, PLATFORM, 2.0, {"clean-punch"})
        preset = {"captions": {"words_per_card": 3, "highlight": "keywords", "motion": motion, "accent": "#FFD400"}}
        return build_ass(v.segments, self.WORDS, {}, preset, PLATFORM, emphasis=emphasis)

    def events(self, ass):
        return [line for line in ass.splitlines() if line.startswith("Dialogue:")]

    def test_build_reveals_each_word_when_spoken(self):
        ev = self.events(self.ass("build"))
        self.assertIn("\\alpha&HFF&", ev[0])
        self.assertIn("\\t(", ev[0])

    def test_karaoke_dims_words_until_spoken(self):
        ev = self.events(self.ass("karaoke"))
        self.assertIn("\\alpha&H8C&", ev[0])

    def test_stack_puts_the_key_word_on_its_own_large_line(self):
        ev = self.events(self.ass("stack"))
        key = [e for e in ev if "5000" in e]
        self.assertEqual(len(key), 1)
        self.assertTrue(key[0].startswith("Dialogue: 1,"))               # its own layer
        self.assertGreater(len(ev), 2)                                    # small lines are separate events
        self.assertNotIn("SAVE 5000", " ".join(ev))

    def test_static_is_unchanged(self):
        self.assertEqual(self.ass("static"), self.ass("unknown-motion"))

    def test_key_phrase_from_glossary(self):
        from reels.render.captions_ass import TimedWord

        card = [TimedWord("Gang", 0, 0.3, False, "w_1"), TimedWord("Leader", 0.3, 0.6, True, "w_2")]
        self.assertEqual([k.text for k in key_words(card, ("Gang Leader",), {"w_1"})], ["Gang", "Leader"])


class TransitionTests(unittest.TestCase):
    def segs(self, tid, frames=60):
        a = Resolved("a", "s", 0.0, frames / 30, 1.0, None, [], "", "", frames)
        b = Resolved("b", "s", 5.0, 5 + frames / 30, 1.0, None, [], "", "", frames, transition=tid)
        return [a, b]

    def test_every_typed_transition_builds_both_sides(self):
        from reels.render.transitions import CATALOG, TYPED, chain

        self.assertGreaterEqual(len(CATALOG), 17)
        for tid in TYPED:
            segs = self.segs(tid)
            out, into = chain(segs, 0, "#E0750B"), chain(segs, 1, "#E0750B")
            t = CATALOG[tid]
            self.assertEqual(bool(out), t.tail > 0, tid)
            self.assertEqual(bool(into), t.head > 0, tid)
            self.assertNotIn("xfade", out + into)                          # never overlaps shots

    def test_windows_stay_inside_the_shot(self):
        from reels.render.transitions import tail_chain

        out = tail_chain("dip-black", 4)                                  # a 4-frame shot: at most 3 treated
        self.assertIn("st=0.0333", out)

    def test_schema_accepts_typed_transitions(self):
        words = [w(1, "a", 0.1, 0.4), w(2, "b", 1.0, 1.4)]
        p = plan(seg("x", "w_0001", "w_0001"), seg("y", "w_0002", "w_0002", transition="whip-left"))
        self.assertTrue(validate(p, words, {"a.mp4": 3.0}, PLATFORM, 2.0, {"clean-punch"}).ok)
        p = plan(seg("x", "w_0001", "w_0001"), seg("y", "w_0002", "w_0002", transition="spin-cube"))
        self.assertFalse(validate(p, words, {"a.mp4": 3.0}, PLATFORM, 2.0, {"clean-punch"}).ok)

    def test_qa_windows_cover_typed_transitions(self):
        from reels.qa.framecheck import flash_windows

        info = {"segments": [{"start": 0, "end": 2, "transition": "ease"}, {"start": 5, "end": 8, "transition": "glitch"}]}
        self.assertEqual(flash_windows(info), [(2.0, 2.0)])


class TransitionPlannerTests(unittest.TestCase):
    def setup(self, texts, props):
        words, segs, t = [], [], 0.0
        for k, text in enumerate(texts):
            ws = []
            for i, tok in enumerate(text.split()):
                n = len(words) + 1
                words.append(w(n, tok, t + i * 0.3, t + i * 0.3 + 0.25))
                ws.append(words[-1].id)
            segs.append(Resolved(f"s{k}", "a.mp4", t, t + 4.0, 1.0, None, ws, text, "", 120))
            t += 4.0
        prop = {"energy": 0.7, "dwell_s": 3.5,
                "segments": [{"id": f"s{k}", "transition": "ease", "reason": "r", "at": k * 4.0, "energy": 0.7, **p}
                             for k, p in enumerate(props)]}
        return prop, segs, words

    def test_meaning_picks_the_transition(self):
        from reels.plan.transitions import assign

        prop, segs, words = self.setup(
            ["hello there friends", "careful with this one", "the result is here", "next step is easy"],
            [{}, {"role": "claim", "effect": "clarity", "shift": "idea"}, {"role": "payoff", "shift": "idea"},
             {"role": "step", "shift": "idea"}])
        out = assign(prop, segs, words)
        tr = [s["transition"] for s in out["segments"]]
        self.assertEqual(tr[0], "ease")
        self.assertIn(tr[1], ("glitch", "shake", "rgb-split"))           # a warning
        self.assertIn(tr[2], ("crash-zoom", "whip-up", "exposure", "flash-white"))   # a payoff
        self.assertTrue(all(a != b for a, b in zip(tr[1:], tr[2:]) if a not in ("ease", "cut")))
        self.assertIn("warning", out["segments"][1]["reason"])

    def test_plain_cuts_stay_plain_and_veto_is_respected(self):
        from reels.plan.transitions import assign

        prop, segs, words = self.setup(["one two", "three four", "careful now"],
                                       [{}, {}, {"role": "claim", "shift": "idea"}])
        out = assign(prop, segs, words, fits=lambda t: (t not in ("glitch", "shake"), "veto"))
        self.assertEqual(out["segments"][1]["transition"], "ease")        # nothing to say: no transition
        self.assertEqual(out["segments"][2]["transition"], "rgb-split")   # the engine vetoed the louder ones

    def test_budget_and_dwell(self):
        from reels.plan.transitions import assign

        texts = [f"idea number {k}" for k in range(8)]
        props = [{}] + [{"role": "claim", "shift": "idea"}] * 7
        prop, segs, words = self.setup(texts, props)
        out = assign(prop, segs, words)
        typed = [s for s in out["segments"] if s["transition"] not in ("ease", "cut")]
        self.assertLessEqual(len(typed), int(32 // 7))
        ats = [s["at"] for s in typed]
        self.assertTrue(all(b - a >= 3.0 for a, b in zip(ats, ats[1:])))


if __name__ == "__main__":
    unittest.main()
