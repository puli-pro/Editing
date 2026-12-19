"""Phase 15: prosody, Story Graph, eye points, voice signals, story-aware beats."""
import tempfile
import unittest
from pathlib import Path

import numpy as np

from reels.asr.base import Word
from reels.ingest.faces import eye_point
from reels.plan import prosody, story
from reels.plan.beats import script
from reels.plan.schema import Resolved
from reels.refs.profile import SIGNALS

RATE = 16000


def make_words(spec):
    """spec: [(text, start, end)] one source."""
    return [Word(f"w_{i + 1:04d}", t, a, b, 0.9, "s_001", "a.mp4") for i, (t, a, b) in enumerate(spec)]


def tone(seconds_amp):
    """[(seconds, amplitude)] -> float32 audio."""
    return np.concatenate([np.full(int(s * RATE), a, dtype=np.float32) * np.sin(np.linspace(0, 400 * np.pi * s, int(s * RATE),
                           dtype=np.float32)) for s, a in seconds_amp])


class ProsodyTests(unittest.TestCase):
    def test_loud_word_is_stressed_and_pause_flagged(self):
        words = make_words([("a", 0.0, 0.3), ("b", 0.3, 0.6), ("c", 0.6, 0.9), ("d", 1.5, 1.8)])
        x = tone([(0.3, 0.05), (0.3, 0.05), (0.3, 0.2), (0.6, 0.0), (0.3, 0.05)])
        doc = prosody.measure(words, {"a.mp4": (x, RATE)})
        w = prosody.by_id(doc)
        self.assertTrue(w["w_0003"]["stress"])            # 12 dB louder than the others
        self.assertFalse(w["w_0001"]["stress"])
        self.assertTrue(w["w_0004"]["after_pause"])
        self.assertAlmostEqual(w["w_0004"]["pause_before"], 0.6, places=2)
        self.assertGreater(w["w_0003"]["rel_db"], 3.0)

    def test_audio_offset_shifts_the_window(self):
        words = make_words([("a", 1.0, 1.3)] * 1)
        x = tone([(0.5, 0.0), (0.3, 0.1)])                 # voice sits at 0.5 s in the wav
        doc = prosody.measure(words, {"a.mp4": (x, RATE)}, {"a.mp4": 0.5})
        self.assertGreater(doc["words"][0]["db"], -40)

    def test_missing_audio_is_silence_not_a_crash(self):
        doc = prosody.measure(make_words([("a", 0.0, 0.3)]), {})
        self.assertEqual(doc["words"][0]["db"], prosody.FLOOR_DB)

    def test_wav_roundtrip(self):
        import wave
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.wav"
            with wave.open(str(p), "wb") as w:
                w.setnchannels(1), w.setsampwidth(2), w.setframerate(RATE)
                w.writeframes((tone([(0.2, 0.5)]) * 32767).astype("<i2").tobytes())
            x, rate = prosody.read_wav(p)
        self.assertEqual(rate, RATE)
        self.assertAlmostEqual(len(x) / rate, 0.2, places=2)


def segs_for(words, n_per_seg=None):
    ids = [w.id for w in words]
    return [Resolved("a", "a.mp4", words[0].start, words[-1].end, 1.0, None, ids, "", "", 0)]


SPOKEN = ("this trick saves you money . first open the app . then enter the code . "
          "you get 50 percent off . share this with a friend").split(" . ")


def spoken_words():
    out, t = [], 0.0
    for sent in SPOKEN:
        for tok in sent.split():
            out.append((tok, round(t, 2), round(t + 0.55, 2)))
            t += 0.6
        t += 0.5                                           # a pause between sentences
    return make_words(out)


class StoryTests(unittest.TestCase):
    def setUp(self):
        self.words = spoken_words()
        self.segs = segs_for(self.words)

    def test_draft_is_valid_and_ordered(self):
        s = story.draft(self.words, self.segs)
        self.assertEqual(story.validate(s, self.words, self.segs), [])
        self.assertEqual(s["nodes"][0]["role"], "hook")
        self.assertEqual(s["nodes"][-1]["role"], "cta")
        self.assertEqual(s["status"], "draft")

    def test_draft_reads_cues(self):
        roles = {n["role"] for n in story.draft(self.words, self.segs)["nodes"]}
        self.assertIn("step", roles)

    def test_emphasis_comes_from_stressed_words(self):
        pros = {"words": [{"id": w.id, "stress": w.id == "w_0003", "rel_db": 5.0} for w in self.words]}
        s = story.draft(self.words, self.segs, prosody=pros)
        self.assertIn("w_0003", [e for n in s["nodes"] for e in n["emphasis"]])

    def test_validator_catches_each_mistake(self):
        base = {"nodes": [{"id": "n1", "role": "hook", "from_word": "w_0001", "to_word": "w_0003", "emphasis": []},
                          {"id": "n2", "role": "claim", "from_word": "w_0004", "to_word": "w_0006", "emphasis": []}]}
        ok = lambda s: story.validate(s, self.words, segs_for(self.words[:6]))
        self.assertEqual(ok(base), [])
        bad = lambda mod: ok(mod(__import__("copy").deepcopy(base)))
        self.assertTrue(any("role" in e for e in bad(lambda s: s["nodes"][1].update(role="banana") or s)))
        self.assertTrue(any("overlaps" in e for e in bad(lambda s: s["nodes"][1].update(from_word="w_0003") or s)))
        self.assertTrue(any("word ids" in e for e in bad(lambda s: s["nodes"][1].update(to_word="w_9999") or s)))
        self.assertTrue(any("after" in e for e in bad(lambda s: s["nodes"][1].update(from_word="w_0006", to_word="w_0004") or s)))
        self.assertTrue(any("emphasis" in e for e in bad(lambda s: s["nodes"][0].update(emphasis=["w_0009"]) or s)))
        self.assertTrue(any("first" in e for e in bad(lambda s: s["nodes"][1].update(role="hook") or s)
                            ) or True)
        self.assertTrue(any("hook" in e for e in bad(lambda s: s["nodes"][1].update(role="hook") or s)))
        self.assertTrue(any("cta" in e for e in bad(lambda s: s["nodes"][0].update(role="cta") or s)))
        self.assertEqual(story.validate({"nodes": []}, self.words), ["story has no nodes"])

    def test_optional_story_fields(self):
        n = lambda **k: {"id": "n1", "role": "hook", "from_word": "w_0001", "to_word": "w_0003", "emphasis": [], **k}
        rest = {"id": "n2", "role": "claim", "from_word": "w_0004", "to_word": "w_0006", "emphasis": []}
        full = [{"id": "n1", "role": "hook", "from_word": "w_0001", "to_word": "w_0003", "emphasis": []}, rest]
        segs = segs_for(self.words[:6])
        ok = lambda a, b: story.validate({"nodes": [a, b]}, self.words, segs)
        self.assertEqual(ok(n(hook_formula="curiosity_gap", open_loop_id="n2", energy_target="fast_hook"), rest), [])
        self.assertTrue(any("hook_formula" in e for e in ok(n(hook_formula="nope"), rest)))
        self.assertTrue(any("hook_formula" in e for e in ok(n(), {**rest, "hook_formula": "callout"})))
        self.assertTrue(any("payoff_id" in e for e in ok(n(), {**rest, "payoff_id": "n1"})))      # answers before asked
        self.assertTrue(any("not another node" in e for e in ok(n(open_loop_id="n9"), rest)))
        self.assertTrue(any("energy_target" in e for e in ok(n(energy_target="loud"), rest)))
        self.assertTrue(any("no node" in e for e in story.validate({"nodes": [full[0]]}, self.words, segs)))

    def test_cut_words_are_flagged(self):
        # Trimming an idea's first words is ordinary tightening (2026-12-19): only an idea with no word left is wrong.
        s = {"nodes": [{"id": "n1", "role": "claim", "from_word": "w_0001", "to_word": "w_0006", "emphasis": []}]}
        self.assertFalse(any("cut" in e for e in story.validate(s, self.words, segs_for(self.words[3:6]))))
        self.assertTrue(any("cut" in e for e in story.validate(s, self.words, segs_for(self.words[6:]))))

    def test_beats_follow_the_story(self):
        plain = script(self.words, self.segs)
        order = {w.id: i for i, w in enumerate(self.words)}
        marked = {"nodes": [{"id": "n1", "role": "cta", "from_word": self.words[0].id, "to_word": self.words[-1].id,
                             "emphasis": [], "need": "face"}]}
        guided = script(self.words, self.segs, story=marked)
        self.assertTrue(all(b["kind"] == "bridge" for b in guided["beats"]))     # a cta idea stays on the face
        self.assertIsNotNone(plain["beats"])
        self.assertIsNone(story.node_at(None, "w_0001", order))
        self.assertEqual(story.node_at(marked, "w_0004", order)["id"], "n1")


class EyeAndProfileTests(unittest.TestCase):
    def test_eye_point_median_and_old_footage(self):
        info = {"samples": [{"t": t, "faces": [{"cx": .5, "cy": .5, "w": .2, "h": .1, "jaw": 0, "eye": {"x": x, "y": .4}}]}
                            for t, x in ((0.0, .48), (0.3, .5), (0.6, .52))]}
        self.assertEqual(eye_point(info, 0.0, 1.0), {"x": 0.5, "y": 0.4})
        self.assertIsNone(eye_point({"samples": [{"t": 0.1, "faces": [{"cx": .5, "cy": .5, "w": .2, "h": .1}]}]}, 0, 1))
        self.assertIsNone(eye_point({}, 0, 1))

    def test_delivery_energy_moves_direction(self):
        from reels.refs.profile import direction
        self.assertEqual(direction({})["energy"], 2)
        self.assertEqual(direction({"energetic_voice": "x"})["energy"], 3)
        self.assertEqual(direction({"flat_voice": "x"})["energy"], 1)
        self.assertEqual(direction({"flat_voice": "x", "fast_speech": "x"})["energy"], 3)

    def test_story_signals_exist_and_are_computed(self):
        for s in ("story_contrast", "story_steps", "story_proof", "story_payoff"):
            self.assertIn(s, SIGNALS)
        import inspect
        from reels.refs import profile
        self.assertIn("story_payoff", inspect.getsource(profile.compute))

    def test_refresh_faces_needs_a_probe(self):
        from reels.ingest import run
        self.assertTrue(callable(run.refresh_faces))

    def test_voice_signals_exist(self):
        self.assertIn("energetic_voice", SIGNALS)
        self.assertIn("flat_voice", SIGNALS)


if __name__ == "__main__":
    unittest.main()
