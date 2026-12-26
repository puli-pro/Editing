"""Speech as a creative asset, steps 1 and 2 (2026-12-20): hearing (pitch, lengthening, pause after), the Phrase Map,
Speech Design (voice, size, place per phrase) and the lockup page. No video is rendered."""
import unittest

import numpy as np

from reels.asr.base import Word
from reels.plan import phrases as PH
from reels.plan import prosody
from reels.plan import speech_design as SD
from reels.plan.inserts import Insert, face_zone, resolve
from reels.plan.schema import Resolved

RATE = 16000


def words_of(spec, conf=0.95):
    """spec: [(text, start, end)] in one source."""
    return [Word(f"w_{i + 1:04d}", t, a, b, conf, "s_001", "a.mp4") for i, (t, a, b) in enumerate(spec)]


def one_segment(words):
    return [Resolved("s1", "a.mp4", words[0].start, words[-1].end + 0.2, 1.0, None, [w.id for w in words], "", "")]


def pros_doc(words, **marks):
    """A prosody document with chosen marks per word id: {w_0003: {"stress": True}}."""
    rows = []
    for k, w in enumerate(words):
        nxt = words[k + 1] if k + 1 < len(words) else None
        row = {"id": w.id, "db": -20, "rel_db": 0.0, "pause_before": 0.0, "wps": 3, "dur": w.end - w.start, "rel_wps": 1,
               "stress": False, "after_pause": False, "pause_after": round(nxt.start - w.end, 2) if nxt else None,
               "f0": None, "pitch_st": None, "slope_st": None, "pitch_peak": False, "lengthened": False}
        row.update(marks.get(w.id, {}))
        rows.append(row)
    return {"version": prosody.VERSION, "words": rows}


class HearingTests(unittest.TestCase):
    def test_pitch_of_a_voiced_word_and_none_for_noise(self):
        t = np.arange(int(0.3 * RATE)) / RATE
        f0, slope = prosody.word_pitch((0.3 * np.sin(2 * np.pi * 180 * t)).astype(np.float32), RATE)
        self.assertAlmostEqual(f0, 180, delta=8)
        self.assertAlmostEqual(slope, 0.0, delta=0.5)
        rise = 180 * (1 + t / 0.3 * 0.25)
        _, slope = prosody.word_pitch((0.3 * np.sin(2 * np.pi * np.cumsum(rise) / RATE)).astype(np.float32), RATE)
        self.assertGreater(slope, 1.0)                    # a rising word: a question or a lift
        noise = np.random.RandomState(0).randn(4800).astype(np.float32) * 0.1
        self.assertEqual(prosody.word_pitch(noise, RATE), (None, None))

    def test_pause_after_lengthening_and_version(self):
        ws = words_of([("so", 0.0, 0.2), ("go", 0.2, 0.4), ("now", 0.4, 0.6), ("soooo", 1.2, 2.4), ("ok", 2.4, 2.6)])
        t = np.arange(int(2.8 * RATE)) / RATE
        x = (0.2 * np.sin(2 * np.pi * 160 * t)).astype(np.float32)
        doc = prosody.measure(ws, {"a.mp4": (x, RATE)})
        by = prosody.by_id(doc)
        self.assertAlmostEqual(by["w_0003"]["pause_after"], 0.6, places=2)
        self.assertTrue(by["w_0004"]["lengthened"])       # 1.2 s on a word whose letters need far less
        self.assertFalse(by["w_0001"]["lengthened"])
        self.assertIsNone(by["w_0005"]["pause_after"])
        self.assertTrue(prosody.current(doc))
        self.assertFalse(prosody.current({"words": []}))   # an older document is measured again


class PhraseMapTests(unittest.TestCase):
    def draft(self, spec, story=None, marks=None, glossary=(), conf=0.95, emphasis=None):
        ws = words_of(spec, conf)
        return ws, PH.draft(ws, one_segment(ws), {}, glossary, story, pros_doc(ws, **(marks or {})), None, emphasis)

    def test_breaks_at_a_pause_and_a_sentence_end(self):
        _, d = self.draft([("I", 0.0, 0.1), ("bought", 0.1, 0.4), ("this", 0.4, 0.6), ("store.", 0.6, 1.0),
                           ("For", 1.1, 1.3), ("my", 1.3, 1.4), ("daughter", 1.4, 1.9), ("Ashley", 2.6, 3.2), ("today", 3.2, 3.6)])
        texts = [p["text"] for p in d["phrases"]]
        self.assertEqual(texts[0], "I bought this store")
        self.assertEqual(texts[1], "For my daughter")
        self.assertEqual(len(d["phrases"]), 3)

    def test_parallel_limbs_split_and_marked(self):
        _, d = self.draft([("gang", 0.0, 0.4), ("lo", 0.4, 0.5), ("okadu", 0.5, 0.9), ("gang", 0.9, 1.3), ("tho", 1.3, 1.4),
                           ("okadu", 1.4, 1.8)])
        self.assertEqual([p["text"] for p in d["phrases"]], ["gang lo okadu", "gang tho okadu"])
        self.assertTrue(all("parallel" in p["form"] for p in d["phrases"]))

    def test_hero_tiers_and_the_number(self):
        _, d = self.draft([("you", 0.0, 0.2), ("save", 0.2, 0.5), ("50%", 0.5, 1.0), ("on", 1.0, 1.1), ("fees", 1.1, 1.5)])
        p = d["phrases"][0]
        tiers = {r["text"]: r["tier"] for r in p["words"]}
        self.assertEqual(tiers["50%"], "hero")
        self.assertEqual(tiers["you"], "whisper")
        self.assertEqual(tiers["fees"], "support")
        self.assertIn("number", p["form"])

    def test_unsure_word_and_slip_never_get_a_hero(self):
        _, d = self.draft([("only", 0.0, 0.3), ("99", 0.3, 0.8), ("rupees", 0.8, 1.2)], conf=0.3)
        self.assertIsNone(d["phrases"][0]["hero"])
        self.assertTrue(d["phrases"][0]["uncertain"])
        story = {"nodes": [{"id": "n1", "role": "claim", "from_word": "w_0001", "to_word": "w_0003"},
                           {"id": "n2", "role": "claim", "from_word": "w_0004", "to_word": "w_0006",
                            "links": [{"type": "corrects", "to": "n1"}]}]}
        _, d = self.draft([("only", 0.0, 0.3), ("99", 0.3, 0.8), ("rupees", 0.8, 1.2), ("sorry", 1.6, 1.9), ("49", 1.9, 2.4),
                           ("rupees", 2.4, 2.8)], story=story)
        self.assertIsNone(d["phrases"][0]["hero"])
        self.assertTrue(d["phrases"][0]["slip"])
        self.assertEqual(d["phrases"][1]["hero"], "w_0005")

    def test_a_name_of_two_words_is_one_hero(self):
        _, d = self.draft([("the", 0.0, 0.2), ("Gang", 0.2, 0.6), ("Leader", 0.6, 1.1), ("arrives", 1.1, 1.6)],
                          glossary=("Gang Leader",))
        p = d["phrases"][0]
        self.assertEqual(p["hero_words"], ["w_0002", "w_0003"])
        self.assertEqual(PH.validate(d), [])

    def test_meaning_tags_and_feeling(self):
        _, d = self.draft([("write", 0.0, 0.4), ("it", 0.4, 0.5), ("on", 0.5, 0.6), ("paper", 0.6, 1.1)])
        self.assertIn("writing", d["phrases"][0]["tags"])
        story = {"nodes": [{"id": "n1", "role": "hook", "from_word": "w_0001", "to_word": "w_0003", "viewer_effect": "urgency"}]}
        _, d = self.draft([("never", 0.0, 0.4), ("do", 0.4, 0.6), ("this", 0.6, 1.0)], story=story)
        self.assertEqual(d["phrases"][0]["feeling"], "warning")

    def test_validate_catches_two_heroes(self):
        _, d = self.draft([("save", 0.0, 0.4), ("50%", 0.4, 0.9), ("today", 0.9, 1.3)])
        d["phrases"][0]["words"][0]["tier"] = "hero"
        self.assertTrue(any("more than one large word" in e for e in PH.validate(d)))


FACE = (380, 820, 700, 1120)           # a medium shot: room above the head and on the chest
TIGHT = (380, 700, 700, 1060)          # a closer shot: only the chest is free
PLATFORM = {"safe_zone": {"x": [65, 1015], "y": [270, 1250]}, "caption_band": {"y": [1340, 1470]}}


def phrase(pid, a, b, rows, hero, job="claim", form=None, start=0.0):
    return {"id": pid, "from_word": a, "to_word": b, "text": " ".join(r[1] for r in rows), "node": "n1", "job": job,
            "hero": hero, "hero_words": [hero] if hero else [], "words": [{"id": i, "text": t, "tier": tier, "why": ""} for i, t, tier in rows],
            "form": form or ["statement"], "tags": [], "feeling": "neutral", "slip": False, "uncertain": False,
            "start": start, "end": start + 1.4, "pause_after": 0.4}


class SpeechDesignTests(unittest.TestCase):
    def setUp(self):
        self.ws = words_of([(f"w{k}", k * 0.5, k * 0.5 + 0.45) for k in range(12)])
        self.times = {w.id: (w.start, w.end) for w in self.ws}
        rows = lambda a: [(f"w_{a:04d}", "maybe", "support"), (f"w_{a + 1:04d}", "you", "whisper"),
                          (f"w_{a + 2:04d}", "LOST", "hero")]
        self.doc = {"phrases": [phrase("p001", "w_0001", "w_0003", rows(1), "w_0003"),
                                phrase("p002", "w_0004", "w_0006", rows(4), "w_0006", start=1.5),
                                phrase("p003", "w_0007", "w_0009", rows(7), "w_0009", start=3.0),
                                phrase("p004", "w_0010", "w_0012", [("w_0010", "and", "whisper"), ("w_0011", "then", "whisper"),
                                                                    ("w_0012", "so", "whisper")], None, start=4.5)]}
        self.faces = [(t / 10, FACE) for t in range(0, 70)]

    def design(self, others=(), spans=(), hands=()):
        # placement on its own: the sequence pass (budget, rest, contrast) is tested in SequenceTests
        return SD.design(self.doc, {}, self.faces, list(hands), PLATFORM, list(others), list(spans), self.times,
                         {"sequence": False})

    def test_lockups_stay_off_the_face_and_move(self):
        res = self.design()
        placed = [d for d in res["phrases"] if d["place"] != "band"]
        self.assertEqual(len(placed), 3)
        zone = face_zone(FACE)
        for d in placed:
            r = d["rect"]
            self.assertFalse(r[0] < zone[2] and r[2] > zone[0] and r[1] < zone[3] and r[3] > zone[1], d)
            self.assertGreaterEqual(r[0], 65)
            self.assertLessEqual(r[2], 1015)
        places = [d["place"] for d in placed]
        self.assertFalse(places[0] == places[1] == places[2])      # never three running in one place
        self.assertGreater(len(set(places)), 1)
        self.assertEqual(res["phrases"][3]["place"], "band")         # no hero: the caption band carries it
        self.assertIn("no word", res["phrases"][3]["why"])

    def test_only_one_free_place_never_runs_three(self):
        self.faces = [(t / 10, TIGHT) for t in range(0, 70)]
        res = self.design()
        places = [d["place"] for d in res["phrases"][:3]]
        self.assertEqual(places[:2], ["chest", "chest"])
        self.assertEqual(places[2], "band")
        self.assertIn("keeps moving", res["phrases"][2]["why"])

    def test_inserts_are_word_timed_speech_overlays(self):
        res = self.design()
        e = res["inserts"][0]
        self.assertEqual(e["source"], "speech")
        self.assertEqual(e["template"], "speech-lockup")
        self.assertTrue(all(isinstance(wd["at"], str) and wd["at"].startswith("w_") for ln in e["data"]["lines"] for wd in ln["words"]))
        w, h = e["data"]["size"]
        self.assertAlmostEqual(e["scale"], w / 1080, places=3)
        self.assertEqual(SD.check({"inserts": res["inserts"], "speech_design": {"source": "auto"}}), [])

    def test_full_frame_picture_layout_and_gesture_keep_the_band(self):
        res = self.design(others=[(0.0, 1.4, None)], spans=[(1.4, 2.9)])
        self.assertEqual(res["phrases"][0]["place"], "band")
        self.assertIn("picture", res["phrases"][0]["why"])
        self.assertEqual(res["phrases"][1]["place"], "band")
        self.assertIn("layout", res["phrases"][1]["why"])
        no_face = SD.design({"phrases": self.doc["phrases"][:1]}, {}, [(9.0, FACE)], [], PLATFORM, [], [], self.times)
        self.assertEqual(no_face["phrases"][0]["place"], "band")      # a person in the reel, none measured here

    def test_voice_follows_meaning_and_job(self):
        g = PH.grammar()
        self.assertEqual(SD.voice_for({"tags": ["writing"], "job": "claim"}, g)["hero"], "note")
        payoff = SD.voice_for({"tags": [], "job": "payoff", "feeling": "neutral", "form": []}, g)
        self.assertEqual(payoff["hero"], "punch")
        self.assertTrue(payoff["accent"])

    def test_apply_keeps_other_inserts_and_a_manual_block(self):
        res = self.design()
        mine = {"id": "chip", "source": "auto", "from_word": "w_0001", "to_word": "w_0002"}
        old = {"id": "say-old", "source": "speech", "from_word": "w_0001", "to_word": "w_0002"}
        new, rep = SD.apply({"inserts": [mine, old]}, res)
        ids = [i["id"] for i in new["inserts"]]
        self.assertIn("chip", ids)
        self.assertNotIn("say-old", ids)
        self.assertEqual(len(rep["added"]), 3)
        kept, rep = SD.apply({"inserts": [mine], "speech_design": {"source": "manual"}}, res)
        self.assertEqual(kept["inserts"], [mine])
        self.assertFalse(SD.enabled({"speech_design": {"enabled": False}}))
        self.assertFalse(SD.enabled({}, {"speech_design": False}))
        self.assertTrue(SD.enabled({}))

    def test_text_width_uses_the_real_font(self):
        narrow = SD.text_width("BebasNeue-Regular.ttf", "STORE", 100)
        wide = SD.text_width("Montserrat-ExtraBold.ttf", "STORE", 100)
        self.assertLess(narrow, wide)                     # a condensed display face really is narrower
        self.assertAlmostEqual(SD.text_width("Anton-Regular.ttf", "AA", 200), 2 * SD.text_width("Anton-Regular.ttf", "A", 200), delta=1)

    def test_qa_rows(self):
        res = self.design()
        new, _ = SD.apply({"inserts": []}, res)
        rows = SD.qa(new)
        self.assertEqual(rows[-1][0], "pass")
        self.assertEqual(SD.qa({}), [])


class LockupPageTests(unittest.TestCase):
    def test_builder_times_every_word_and_refuses_odd_fonts(self):
        from reels.render.devices_html import BUILDERS, make_resolver

        data = {"size": [600, 300], "accent": True, "slam": True,
                "lines": [{"file": "InstrumentSerif-Italic.ttf", "fallback": "NTR-Regular.ttf", "px": 60, "y": 18, "x": 18, "w": 400,
                           "align": "left", "words": [{"text": "I bought", "at": "w_0001"}, {"text": "this", "at": "w_0002", "whisper": True}]},
                          {"file": "Anton-Regular.ttf", "px": 200, "y": 90, "x": 18, "w": 560, "hero": True, "align": "center",
                           "words": [{"text": "STORE", "at": "w_0003"}]}]}
        out = BUILDERS["speech-lockup"](data, make_resolver({"w_0001": 0.0, "w_0002": 0.4, "w_0003": 0.7}, 2.0), 2.0,
                                        {"THEME_ACCENT": "#E8C547"})
        self.assertEqual(out["BODY_HTML"].count('class="wd'), 3)
        self.assertIn("slam-in", out["DEVICE_CSS"])
        self.assertIn("0.70s", out["DEVICE_CSS"])          # the hero lands when it is said
        self.assertIn("#E8C547", out["DEVICE_CSS"])
        self.assertEqual(out["DEVICE_CSS"].count("@font-face"), 3)
        bad = {**data, "lines": [{**data["lines"][0], "file": "../secret.ttf"}]}
        with self.assertRaises(ValueError):
            BUILDERS["speech-lockup"](bad, make_resolver({"w_0001": 0.0, "w_0002": 0.4}, 2.0), 2.0, {})


class WiringTests(unittest.TestCase):
    def test_resolve_keeps_the_source_and_captions_step_aside(self):
        ws = words_of([("a", 0.0, 0.4), ("b", 0.4, 0.8)])
        plan = {"inserts": [{"id": "say-p001", "source": "speech", "file": "inserts/say-p001.mov", "from_word": "w_0001",
                             "to_word": "w_0002", "x": 0.5, "y": 0.3, "scale": 0.5, "reason": "speech design"}]}
        ins, errs, _ = resolve(plan, one_segment(ws), ws, 1.0)
        self.assertEqual(errs, [])
        self.assertEqual(ins[0].source, "speech")
        from reels.render.run import _quiet_windows

        self.assertEqual(len(_quiet_windows({"display": "full"}, {}, ins)), 1)     # even in full display
        self.assertEqual(SD.others(ins), [])

    def test_visuals_apply_never_counts_a_lockup_as_the_creators(self):
        from reels.plan.visuals_apply import apply

        plan = {"segments": [], "inserts": [{"id": "say-p001", "source": "speech", "from_word": "w_0001", "to_word": "w_0002"}]}
        new, rep = apply(plan, {"items": [], "persistent": [], "wordplay": []})
        self.assertEqual(rep["kept_manual"], [])
        self.assertEqual([i["id"] for i in new["inserts"]], ["say-p001"])

    def test_build_round_ends_with_speech(self):
        from reels.plan.build import ROUND

        self.assertEqual(ROUND[-1], ("speech", "--apply"))


if __name__ == "__main__":
    unittest.main()


class DepthAndKineticTests(unittest.TestCase):
    """Stage 3 (behind the head, a word split around it) and stage 4 (kinetic forms, a sound on the hero)."""

    def setUp(self):
        self.ws = words_of([(f"w{k}", k * 0.5, k * 0.5 + 0.45) for k in range(40)])
        self.times = {w.id: (w.start, w.end) for w in self.ws}
        self.shots = [(0.0, 30.0, 1.0)]

    def run_design(self, phrases, face=TIGHT, engine="mediapipe", shots=None, block=None, others=()):
        faces = [(t / 10, face) for t in range(0, 300)]
        return SD.design({"phrases": phrases}, {}, faces, [], PLATFORM, list(others), [], self.times,
                         {"sequence": False, **(block or {})}, shots=self.shots if shots is None else shots, engine=engine)

    def strong(self, pid="p001", a=1, job="payoff", form=None, hero_text="FREEDOM"):
        rows = [(f"w_{a:04d}", "this", "whisper"), (f"w_{a + 1:04d}", "is", "whisper"), (f"w_{a + 2:04d}", hero_text, "hero")]
        return phrase(pid, f"w_{a:04d}", f"w_{a + 2:04d}", rows, f"w_{a + 2:04d}", job=job, form=form, start=(a - 1) * 0.5)

    def test_a_payoff_goes_behind_the_head_and_reads(self):
        res = self.run_design([self.strong()])
        d = res["phrases"][0]
        self.assertEqual(d["place"], "behind", d)
        e = res["inserts"][0]
        self.assertEqual((e["mode"], e["engine"], e["data"]["size"]), ("behind", "mediapipe", [1080, 1920]))
        self.assertTrue(e["data"]["depth"])
        hero = next(ln for ln in e["data"]["lines"] if ln["hero"])
        hv, _ = SD.visible([{**hero, "width": hero["w"] - 2}], 0, 0, SD.person(TIGHT))
        self.assertGreaterEqual(hv, 0.78)                  # the head cuts in, but the word still reads
        self.assertLess(hv, 1.0)                           # and it does cut in: depth, not a sticker
        self.assertEqual(SD.check({"inserts": res["inserts"], "speech_design": {"source": "auto"}}), [])

    def test_behind_needs_a_model_one_shot_a_wide_frame_and_a_budget(self):
        self.assertNotEqual(self.run_design([self.strong()], engine=None)["phrases"][0]["place"], "behind")
        self.assertNotEqual(self.run_design([self.strong()], block={"depth": False})["phrases"][0]["place"], "behind")
        self.assertNotEqual(self.run_design([self.strong()], shots=[(0.0, 30.0, 1.2)])["phrases"][0]["place"], "behind")
        self.assertNotEqual(self.run_design([self.strong()], shots=[(0.0, 0.9, 1.0), (0.9, 30, 1.0)])["phrases"][0]["place"], "behind")
        idea = lambda ph, n: {**ph, "node": n}                               # two ideas, each with its own peak
        two = self.run_design([self.strong(), idea(self.strong("p002", a=5), "n2")])   # 2 s apart: depth that repeats is wallpaper
        self.assertEqual([d["place"] == "behind" for d in two["phrases"]], [True, False])
        far = self.run_design([self.strong(), idea(self.strong("p002", a=21), "n2")])   # 10 s apart: both may go deep
        self.assertEqual([d["place"] for d in far["phrases"]], ["behind", "behind"])

    def test_a_drawn_out_word_parts_around_the_head(self):
        rows = [("w_0001", "and", "whisper"), ("w_0002", "Sooooo", "hero")]
        p = phrase("p001", "w_0001", "w_0002", rows, "w_0002", job="claim", form=["drawn_out"])
        wide = (430, 880, 650, 1100)                       # a wider shot: room either side of the head
        res = self.run_design([p], face=wide, engine=None)
        d = res["phrases"][0]
        self.assertEqual((d["place"], d["lockup"], d["kinetic"]), ("around_head", "split", "spread"))
        left, right = res["inserts"]
        self.assertEqual((left["data"]["split"], right["data"]["split"]), ("left", "right"))
        zone = face_zone(wide)
        for e in (left, right):
            w, h = e["data"]["size"]
            cx, cy = e["x"] * 1080, e["y"] * 1920
            self.assertFalse(cx - w / 2 < zone[2] and cx + w / 2 > zone[0] and cy - h / 2 < zone[3] and cy + h / 2 > zone[1])
        joined = "".join(ln["words"][0]["text"] for e in (left, right) for ln in e["data"]["lines"])
        self.assertEqual(joined.lower(), "sooooo")
        self.assertEqual(SD._graphemes("ప్రేమ"), ["ప్రే", "మ"])          # a Telugu conjunct never splits

    def test_kinetic_forms_follow_what_the_phrase_is(self):
        g = PH.grammar()
        num = {"words": [{"id": "w1", "text": "₹4,900", "tier": "hero"}], "hero": "w1", "form": ["number"], "tags": []}
        self.assertEqual(SD.kinetic_for(num, g)[0], "count")
        odd = {**num, "words": [{"id": "w1", "text": "1.5x", "tier": "hero"}]}
        self.assertIsNone(SD.kinetic_for(odd, g)[0])         # not a whole number: it simply arrives
        self.assertEqual(SD.kinetic_for({"words": [], "hero": None, "form": ["list"], "tags": []}, g)[0], "chip")
        self.assertEqual(SD.kinetic_for({"words": [], "hero": None, "form": [], "tags": ["writing"]}, g)[0], "write")
        self.assertEqual(SD.kinetic_for({"words": [], "hero": None, "form": ["sound_word"], "tags": []}, g)[0], "shake")
        self.assertEqual(SD.sound_for({"form": [], "job": "payoff"}, None, "chest", g), "land")
        self.assertEqual(SD.sound_for({"form": [], "job": "claim"}, "count", "chest", g), "tick")
        self.assertIsNone(SD.sound_for({"form": [], "job": "claim"}, None, "chest", g))

    def test_sounds_sit_on_the_hero_and_keep_apart(self):
        ps = [self.strong("p001", a=1, job="payoff"), self.strong("p002", a=5, job="payoff"), self.strong("p003", a=17, job="payoff")]
        res = self.run_design(ps, face=FACE, engine=None)
        sounds = [(e["id"], e["data"].get("sound")) for e in res["inserts"]]
        self.assertEqual(sounds[0][1], {"at": "w_0003", "kind": "land"})
        self.assertIsNone(sounds[1][1])                      # 2 s after the last: a string of sounds reads as a glitch
        self.assertEqual(sounds[2][1]["at"], "w_0019")
        from reels.plan.inserts import actions_of
        acts = actions_of(res["inserts"][0], self.times, 0.0, 2.0)
        self.assertEqual(acts, ((1.0, "land"),))
        from reels.plan import sound as S
        self.assertEqual(S.family("speech-lockup"), "speech")
        cues, _ = S.beat_cues([Insert("say-p001", "x", 0.0, 2.0, 0.5, 0.5, 0.5, "", actions=acts, template="speech-lockup")],
                              {"land.light", "pop"}, -20.0, {}, [])
        self.assertEqual([c.role for c in cues], ["land.light"])   # the hero lands; the lockup itself makes no pop

    def test_the_page_draws_each_kinetic_form(self):
        from reels.render.devices_html import BUILDERS, make_resolver

        base = {"size": [600, 300], "lines": [{"file": "Anton-Regular.ttf", "px": 160, "y": 10, "x": 10, "w": 560, "hero": True,
                                               "align": "center", "words": [{"text": "₹4,900", "at": "w_0001"}]}]}
        at = make_resolver({"w_0001": 0.5}, 2.0)
        count = BUILDERS["speech-lockup"]({**base, "kinetic": "count"}, at, 2.0, {})
        self.assertIn("--n0: 4900", count["DEVICE_CSS"])
        self.assertIn("counter(n0)", count["DEVICE_CSS"])
        self.assertIn('class="rs"', count["BODY_HTML"])    # no bundled face has the rupee sign: it is drawn, beside the count
        self.assertIn('class="ghost"', count["BODY_HTML"])
        for form, mark in (("chip", "chip"), ("write", "write-on"), ("echo", "echo"), ("shake", "shake")):
            out = BUILDERS["speech-lockup"]({**base, "kinetic": form}, at, 2.0, {})
            self.assertIn(mark, out["BODY_HTML"] + out["DEVICE_CSS"], form)
        deep = BUILDERS["speech-lockup"]({**base, "depth": True, "origin": [300, 150], "drift": 1.04}, at, 2.0, {})
        self.assertIn("scale(1.040)", deep["DEVICE_CSS"])
        split = BUILDERS["speech-lockup"]({**base, "split": "left"}, at, 2.0, {})
        self.assertIn("split-l", split["DEVICE_CSS"])


class RefinementTests(unittest.TestCase):
    """The creator's refinements (2026-12-20): A emphasis shape, B intent then treatment, C confidence and fallback,
    D the sequence as one composition."""

    def setUp(self):
        self.g = PH.grammar()
        self.ws = words_of([(f"w{k}", k * 0.5, k * 0.5 + 0.45) for k in range(80)])
        self.times = {w.id: (w.start, w.end) for w in self.ws}
        self.faces = [(t / 10, FACE) for t in range(0, 420)]

    def rows(self, spec):
        return [{"id": i, "text": t, "tier": tier, "why": ""} for i, t, tier in spec]

    def test_a_shapes(self):
        rows = self.rows([("a", "work", "support"), ("b", "hard", "support"), ("c", "play", "support"), ("d", "hard", "support")])
        shape, words = PH._shape(rows, (3.0, 0), [(3.0, 0), (2.8, 2), (1.0, 1)], ["a"], ["statement"], "neutral", self.g, True)
        self.assertEqual((shape, words), ("pair", ["a", "c"]))                  # two words of near-equal weight
        shape, words = PH._shape(rows, (3.0, 0), [(3.0, 0), (1.5, 2)], ["a"], ["statement"], "neutral", self.g, True)
        self.assertEqual(shape, "hero")                                         # one clearly outranks: the default
        fired = self.rows([("a", "you're", "support"), ("b", "fired", "support")])
        self.assertEqual(PH._shape(fired, (3.0, 1), [(3.0, 1)], ["b"], ["payoff"], "neutral", self.g, True)[0], "line")
        self.assertEqual(PH._shape(fired, (3.0, 1), [(3.0, 1)], ["b"], ["payoff"], "neutral", self.g, False)[0], "hero")
        num = self.rows([("a", "5", "support"), ("b", "lakhs", "support"), ("c", "only", "support")])
        self.assertEqual(PH._shape(num, (3.0, 0), [(3.0, 0)], ["a"], ["number"], "neutral", self.g, True), ("unit", ["a", "b"]))
        doc = {"status": "draft", "phrases": [{"id": "p001", "from_word": "a", "to_word": "b", "hero": "b", "hero_words": ["a", "b"],
                                                "emphasis": "pair", "words": [{"id": "a", "tier": "hero"}, {"id": "b", "tier": "hero"}],
                                                "form": ["statement"], "feeling": "neutral"}]}
        self.assertEqual(PH.validate(doc), [])
        doc["phrases"][0]["emphasis"] = "hero"
        self.assertTrue(any("more than one large word" in e for e in PH.validate(doc)))

    def shape_of(self, text, scores, forms=("statement",), feeling="neutral", ends=False, delivery="even", job=""):
        ws = text.split()
        rows = self.rows([(f"w{k}", t, "support" if k in scores else "whisper") for k, t in enumerate(ws)])
        cands = [(s, k) for k, s in scores.items()]
        best = max(cands, key=lambda c: (c[0], -c[1]))
        for s, k in cands:
            rows[k]["weight"] = s
        shape, ids = PH._shape(rows, best, cands, [f"w{best[1]}"], list(forms), feeling, self.g, ends, delivery, job)
        return shape, [ws[int(i[1:])] for i in ids], rows

    def test_a_any_number_of_words_may_be_large(self):
        """creator, 2026-12-26: one, several or all of them, by what matters in the scene; never a fixed number."""
        s = {1: 2.0, 3: 2.0, 5: 1.9}
        self.assertEqual(self.shape_of("the battery the screen the camera", s)[:2], ("several", ["battery", "screen", "camera"]))
        far = self.shape_of("battery that we have got to charge", {0: 2.0, 6: 2.0})
        self.assertEqual(far[:2], ("pair", ["battery", "charge"]))                 # distance no longer forbids a second one
        self.assertEqual(self.shape_of("fast cheap honest", {0: 2.0, 1: 2.0, 2: 2.0})[0], "line")
        self.assertEqual(self.shape_of("we fix phones", {1: 1.0, 2: 3.0})[:2], ("hero", ["phones"]))

    def test_a_the_scene_moves_the_bar(self):
        s = {1: 2.0, 3: 1.5}
        self.assertEqual(self.shape_of("a phone a case for you", s)[0], "hero")
        self.assertEqual(self.shape_of("a phone a case for you", s, forms=("list",))[0], "pair")
        self.assertEqual(self.shape_of("a phone a case for you", s, delivery="loud", feeling="conviction")[0], "pair")
        self.assertEqual(self.shape_of("Absolutely not", {0: 2.0}, ends=True)[0], "line")    # a whole sentence, one blow
        self.assertEqual(self.shape_of("This isn't fair", {2: 2.0}, ends=True)[0], "hero")
        self.assertEqual(self.shape_of("This isn't fair", {2: 2.0}, ends=True, delivery="loud")[0], "line")
        long = {1: 2.0, 6: 1.0}
        self.assertNotEqual(self.shape_of("your money is not safe in there", long, forms=("payoff",), ends=True)[0], "line")
        self.assertEqual(self.shape_of("your money is not safe in there", long, forms=("payoff",), ends=True, delivery="loud")[0], "line")

    def several(self, scores=(2.0, 1.9, 1.8)):
        rows = [("w_0001", "battery", "hero"), ("w_0002", "and", "whisper"), ("w_0003", "screen", "hero"),
                ("w_0004", "and", "whisper"), ("w_0005", "camera", "hero")]
        p = phrase("p001", "w_0001", "w_0005", rows, "w_0001", form=["list"])
        p.update({"emphasis": "several", "hero_words": ["w_0001", "w_0003", "w_0005"]})
        for i, s in zip((0, 2, 4), scores):
            p["words"][i]["weight"] = s
        return p

    def test_a_words_between_large_ones_stay_small_in_spoken_order(self):
        p = self.several()
        for how in ("stack", "inline"):
            t = SD.typeset(p, SD.voice_for(p, self.g), {}, 100 if how == "stack" else 60, 940, self.g, how)
            self.assertIsNotNone(t, how)
            self.assertEqual([w["id"] for ln in t["lines"] for w in ln["words"]], [f"w_000{k}" for k in range(1, 6)])
            self.assertEqual([ln["hero"] for ln in t["lines"]], [True, False, True, False, True])
            self.assertTrue(all(ln["px"] < t["hero_px"] for ln in t["lines"] if not ln["hero"]))
        boxes = SD.typeset(p, SD.voice_for(p, self.g), {}, 60, 940, self.g, "inline")["lines"]
        self.assertTrue(all(a["x"] + a["w"] <= b["x"] for a, b in zip(boxes, boxes[1:])))

    def test_a_every_large_word_of_a_line_appears(self):
        """The words without the accent used to lose their entrance with it and stayed invisible (still page, 2026-12-26)."""
        from reels.render.lockup_html import speech_lockup
        words = [{"text": "Absolutely", "at": "w_0001", "quiet": True}, {"text": "not", "at": "w_0002"}]
        data = {"size": [800, 200], "colours": {"text": "#FFFFFF", "accent": "#33CC88"}, "enter": "blur-rise",
                "lines": [{"file": "Inter-SemiBold.ttf", "px": 90, "y": 10, "hero": True, "words": words}]}
        css = speech_lockup(data, lambda ref, d: {"w_0001": 0.2, "w_0002": 0.6}.get(ref, d), 2.0, {})["DEVICE_CSS"]
        self.assertIn(".wd.hero.quiet .fill { animation-name: none; }", css)
        self.assertNotIn("-webkit-text-stroke: 0; animation-name: none", css)

    def test_a_the_weakest_steps_down_first_and_names_stay_whole(self):
        p = self.several()
        self.assertEqual(PH.validate({"status": "draft", "phrases": [p]}), [])
        q = PH.step_down(p)
        self.assertEqual((q["emphasis"], q["hero_words"]), ("pair", ["w_0001", "w_0003"]))
        q = PH.step_down(q)
        self.assertEqual((q["emphasis"], q["hero_words"]), ("hero", ["w_0001"]))
        self.assertEqual(PH.validate({"status": "draft", "phrases": [q]}), [])
        self.assertIsNone(PH.step_down(q))
        tied = self.several((2.0, 2.0, 2.0))
        self.assertEqual(len(PH.step_down(tied)["hero_words"]), 2)                  # equal words still give way one by one
        named = self.several()
        for i in (2, 4):
            named["words"][i]["unit"] = "w_0003"
        self.assertEqual(PH.step_down(named)["hero_words"], ["w_0001"])

    def test_a_a_line_is_one_size_with_the_accent_on_its_last_word(self):
        p = phrase("p001", "w_0001", "w_0002", [("w_0001", "you're", "support"), ("w_0002", "fired", "hero")], "w_0002",
                   job="payoff", form=["payoff"])
        p.update({"emphasis": "line", "hero_words": ["w_0001", "w_0002"]})
        t = SD.typeset(p, SD.voice_for(p, self.g), {}, 180, 900, self.g, "stack")
        self.assertEqual(len(t["lines"]), 1)
        words = t["lines"][0]["words"]
        self.assertEqual([w.get("quiet", False) for w in words], [True, False])

    def test_b_the_same_intent_takes_a_different_treatment_in_context(self):
        p = {"job": "payoff", "feeling": "conviction", "form": [], "tags": []}
        loud = SD.treatment_for(p, self.g, {"energy": "high", "delivery": "loud", "shot": "medium", "arc": "peak"})
        calm = SD.treatment_for(p, self.g, {"energy": "low", "delivery": "even", "shot": "medium", "arc": "peak"})
        # creator, 2026-12-21: a peak SAID LOUD lands in condensed caps even in a calm reel
        calm_loud = SD.treatment_for(p, self.g, {"energy": "low", "delivery": "loud", "shot": "medium", "arc": "peak"})
        self.assertEqual((calm_loud["hero"], calm_loud["case"]), ("punch", "upper"))
        soft = SD.treatment_for(p, self.g, {"energy": "high", "delivery": "soft", "shot": "medium", "arc": "peak"})
        self.assertEqual((loud["hero"], loud["slam"]), ("punch", True))
        self.assertEqual((calm["hero"], calm["slam"]), ("key", False))
        self.assertEqual(soft["hero"], "key")
        c = {"job": "claim", "feeling": "conviction", "form": [], "tags": []}
        self.assertTrue(SD.treatment_for(c, self.g, {"energy": "high", "delivery": "loud", "shot": "medium", "arc": "flat"})["accent"])
        self.assertFalse(SD.treatment_for(c, self.g, {"energy": "mid", "delivery": "even", "shot": "medium", "arc": "flat"})["accent"])

    def seq_phrases(self, n, gap_words=4, job="claim", node=None):
        out = []
        for k in range(n):
            a = 1 + k * gap_words
            rows = [(f"w_{a:04d}", "maybe", "support"), (f"w_{a + 1:04d}", "you", "whisper"), (f"w_{a + 2:04d}", "LOST", "hero")]
            p = phrase(f"p{k + 1:03d}", f"w_{a:04d}", f"w_{a + 2:04d}", rows, f"w_{a + 2:04d}", job=job, start=(a - 1) * 0.5)
            p["node"] = node or f"n{k}"
            out.append(p)
        return out

    def compose_reel(self, phrases, energy="mid", status="draft", faces=None):
        return SD.design({"status": status, "phrases": phrases}, {}, self.faces if faces is None else faces, [], PLATFORM,
                         [], [], self.times, None, energy=energy)

    def test_c_unsure_words_and_thin_face_data_fall_back(self):
        ps = self.seq_phrases(6, gap_words=8)
        ps[0]["conf"] = 0.4
        res = self.compose_reel(ps)
        d = res["phrases"][0]
        self.assertEqual(d["place"], "band")
        self.assertIn("not sure enough", d["why"])
        self.assertIn("the words", d["why"])
        sparse = [(t, f) for t, f in self.faces if t < 3.7 or 4.0 <= t <= 4.05 or t >= 5.8]   # p002 is seen once in 1.5 s
        res = self.compose_reel(ps, faces=sparse)
        self.assertIn("the face", res["phrases"][1]["why"])

    def test_c_too_few_confident_designs_and_the_reel_steps_aside(self):
        ps = self.seq_phrases(10)                          # a reel this long needs two; only one is sure
        for p in ps[1:]:
            p["uncertain"] = True
        res = self.compose_reel(ps)
        self.assertEqual(res["inserts"], [])
        self.assertIn("steps aside", res["sequence"]["stood_aside"])
        new, rep = SD.apply({"inserts": []}, res)
        self.assertTrue(new["speech_design"]["stood_aside"])
        self.assertFalse(SD.active(new))                  # word play and the existing captions come back
        self.assertTrue(SD.enabled(new))

    def test_c_counts_confident_designs_not_the_ones_the_pace_keeps(self):
        # 2026-12-21, Nani: a calm reel's pace keeps one design in 10 s; counting after the pace made speech design
        # step aside on every short calm reel
        res = self.compose_reel(self.seq_phrases(2, gap_words=4), energy="low")
        self.assertIsNone(res["sequence"]["stood_aside"])
        self.assertEqual(res["sequence"]["designed"], 1)

    def test_every_resting_phrase_is_set_not_subtitled(self):
        # creator, 2026-12-21: speech design is the caption system; the plain band is only for what must not be set
        ps = self.seq_phrases(10, gap_words=4)
        ps[5]["uncertain"] = True
        res = self.compose_reel(ps, energy="low")
        by = {d["phrase"]: d for d in res["phrases"]}
        quiet = [d for d in res["phrases"] if d.get("quiet")]
        self.assertTrue(quiet)
        self.assertNotIn("quiet", by["p006"])                      # an unsure word stays in the plain band
        ids = {i["id"] for i in res["inserts"]}
        for d in res["phrases"]:
            if d["phrase"] != "p006":
                self.assertIn(d.get("insert"), ids, d)
        q = next(i for i in res["inserts"] if i["data"].get("quiet"))
        self.assertFalse(q["data"]["accent"] or q["data"]["slam"])
        self.assertGreaterEqual(q["y"] * 1920, 1140)                # it sits in the caption band

    def test_quiet_lines_clear_faces_and_hands_or_stay_in_band(self):
        ps = self.seq_phrases(10, gap_words=4)
        # Face enters the caption band for p001..p004 (room remains above the head), then fills the whole frame for p007..p009
        band_face = (360, 1280, 720, 1520)
        full_face = (120, 460, 960, 1460)
        faces = [(t / 10, band_face if t < 100 else full_face if 120 <= t <= 220 else FACE) for t in range(0, 420)]
        hands = [(0.5, (300, 1320, 780, 1470), True)]             # gesturing hand in the band on p001
        res = SD.design({"status": "draft", "phrases": ps}, {}, faces, hands, PLATFORM, [], [], self.times, None, energy="low")
        by_id = {i["id"]: i for i in res["inserts"]}
        for ins in res["inserts"]:
            if not ins["data"].get("quiet"):
                continue
            w = ins["data"]["size"][0]
            h = ins["data"]["size"][1]
            x0, y0 = round(ins["x"] * 1080 - w / 2), round(ins["y"] * 1920 - h / 2)
            rect = (x0, y0, x0 + w, y0 + h)
            t0, t1 = self.times[ins["from_word"]][0], self.times[ins["to_word"]][1]
            for t, f in faces:
                if t0 <= t <= t1:
                    fz = face_zone(f)
                    self.assertFalse(rect[0] < fz[2] and rect[2] > fz[0] and rect[1] < fz[3] and rect[3] > fz[1], ins)
            for t, hb, moving in hands:
                if moving and t0 - 0.2 <= t <= t1 + 0.2:
                    self.assertFalse(rect[0] < hb[2] and rect[2] > hb[0] and rect[1] < hb[3] and rect[3] > hb[1], ins)
        by = {d["phrase"]: d for d in res["phrases"]}
        # Full-frame close-up blocks every strip on p008: falls back to ASS rather than colliding with face
        self.assertNotIn("quiet", by["p008"])
        self.assertNotIn("say-p008", by_id)

    def test_speech_lockup_words_never_leak_into_ass_captions(self):
        from reels.render.captions_ass import build_ass
        from reels.render.run import _speech_word_ids

        ws = words_of([
            ("gang", 0.0, 1.0), ("lo", 1.0, 1.2), ("okadu", 1.2, 1.56),
            ("gang", 1.56, 2.56), ("tho", 2.56, 2.76), ("okadu", 2.76, 3.62),
            ("gang", 3.62, 4.32), ("venakala", 4.32, 4.90),
        ])
        segs = [Resolved("s1", "a.mp4", 0.0, 5.0, 1.0, None, [w.id for w in ws], "", "")]
        plan_doc = {"inserts": [
            {"id": "say-p002", "source": "speech", "from_word": "w_0004", "to_word": "w_0006"},
            {"id": "say-behind", "source": "speech", "mode": "behind", "from_word": "w_0007", "to_word": "w_0008"},
        ]}
        active = [
            Insert("say-p002", "inserts/say-p002.mov", 1.56, 3.62, 0.5, 0.66, 0.24, "", source="speech"),
            Insert("say-behind", "inserts/say-behind.mov", 3.62, 4.90, 0.5, 0.3, 0.8, "", mode="behind", source="speech"),
        ]
        skip = _speech_word_ids(plan_doc, segs, active)
        self.assertEqual(skip, {"w_0004", "w_0005", "w_0006"})     # behind-head words keep their caption band
        preset = {"captions": {"words_per_card": [2, 4], "motion": "static", "highlight": "keywords"}}
        ass = build_ass(segs, ws, {}, preset, PLATFORM, mode="english", quiet=[(1.56, 3.62)], skip_words=skip)
        dialogues = [ln.split(",,", 1)[-1] for ln in ass.splitlines() if ln.startswith("Dialogue:")]
        joined = " ".join(dialogues).lower()
        self.assertNotIn("tho", joined)
        self.assertEqual(len(dialogues), 2)
        self.assertIn("lo", dialogues[0].lower())
        self.assertIn("venakala", dialogues[1].lower())

    def test_word_play_gives_way_to_lockups(self):
        res = self.compose_reel(self.seq_phrases(6, gap_words=8))
        self.assertTrue(res["inserts"])
        wp = {"id": "n01-w0001-word", "source": "auto", "template": "word-swap"}
        kt = {"id": "n05-kinetic-text", "source": "auto", "template": "kinetic-text"}
        card = {"id": "n02-card", "source": "auto", "template": "kinetic-text"}
        new, _ = SD.apply({"inserts": [wp, kt, card]}, res)
        ids = [i["id"] for i in new["inserts"]]
        self.assertNotIn("n01-w0001-word", ids)
        self.assertNotIn("n05-kinetic-text", ids)
        self.assertIn("n02-card", ids)
        aside, _ = SD.apply({"inserts": [wp, kt]}, {**res, "inserts": []})
        aside_ids = [i["id"] for i in aside["inserts"]]
        self.assertIn("n01-w0001-word", aside_ids)    # no lockups: word play stays
        self.assertIn("n05-kinetic-text", aside_ids)

    def test_low_conf_whisper_word_does_not_block_confident_hero(self):
        ws = words_of([("I'm", 0.0, 0.3), ("doing", 0.3, 0.7), ("something", 0.7, 1.3), ("sir", 1.3, 1.7)])
        ws[0] = Word("w_0001", "I'm", 0.0, 0.3, 0.35, "s_001", "a.mp4")   # low-conf whisper word over music
        pros = pros_doc(ws, w_0003={"stress": True})
        doc = PH.draft(ws, one_segment(ws), {}, (), {"nodes": []}, pros)
        p = doc["phrases"][0]
        self.assertFalse(p["uncertain"])
        self.assertEqual(p["hero"], "w_0003")
        self.assertGreaterEqual(p["conf"], 0.9)

    def test_the_hero_is_sized_for_its_slam_and_spread(self):
        p = self.seq_phrases(1)[0]
        v = {**SD.voice_for(p, self.g), "slam": False}
        still = SD.typeset(p, v, {}, 150, 2000, self.g, "stack")
        p["form"] = ["drawn_out"]
        moving = SD.typeset(p, {**v, "slam": True}, {}, 150, 2000, self.g, "stack")
        hero = lambda t: next(ln for ln in t["lines"] if ln["hero"])["width"]
        self.assertGreater(hero(moving), hero(still) * SD.SLAM_SCALE)

    def test_a_framed_card_is_the_subject(self):
        ps = self.seq_phrases(6, gap_words=8)
        card = (108.0, 270.0, 972.0, 1134.0)
        res = SD.design({"status": "draft", "phrases": ps}, {}, self.faces, [], PLATFORM, [], [], self.times, None,
                        energy="mid", cards=[(0.0, 60.0, card)])
        placed = [d for d in res["phrases"] if d["place"] != "band"]
        self.assertTrue(placed)
        for d in placed:
            x0, y0, x1, y1 = d["rect"]
            self.assertFalse(x0 < card[2] and x1 > card[0] and y0 < card[3] and y1 > card[1], d)

    def test_d_budget_rest_and_contrast(self):
        res = self.compose_reel(self.seq_phrases(10, gap_words=4), energy="low")      # a phrase every 2 s, a calm reel
        placed = [d for d in res["phrases"] if d["place"] != "band"]
        starts = [self.times[d["from_word"]][0] for d in placed]
        for a in starts:
            self.assertLessEqual(sum(1 for s in starts if a <= s < a + 10), 2)  # low energy: two designs in any 10 s
        self.assertTrue(any("rests here" in d["why"] for d in res["phrases"]))
        for a, b in zip(placed, placed[1:]):
            self.assertFalse(a["place"] == b["place"] and a["lockup"] == b["lockup"])
        busy = self.compose_reel(self.seq_phrases(10, gap_words=4), energy="high")
        self.assertGreater(sum(d["place"] != "band" for d in busy["phrases"]), len(placed))

    def test_d_the_peak_is_kept_first_and_nothing_before_it_outsizes_it(self):
        ps = self.seq_phrases(5, gap_words=5, node="n1")
        for p in ps:
            p["job"] = "payoff"
        ps[3]["delivery"] = "loud"                         # the loudest phrase of the idea is its peak
        arcs = SD.arcs(ps, self.g)
        self.assertEqual(arcs["p004"][0], "peak")
        self.assertEqual([arcs[p][0] for p in ("p001", "p002", "p003")], ["build"] * 3)
        self.assertEqual(arcs["p005"][0], "after")
        self.assertLess(arcs["p001"][1], arcs["p003"][1])  # the build rises toward the peak
        res = self.compose_reel(ps, energy="mid")
        by = {d["phrase"]: d for d in res["phrases"]}
        self.assertNotEqual(by["p004"]["place"], "band")
        peak_px = by["p004"]["hero_px"]
        for pid in ("p001", "p002", "p003"):
            if by[pid]["place"] != "band":
                self.assertLessEqual(by[pid]["hero_px"], peak_px)

    def test_d_one_type_system(self):
        voices = {"a": {"hero": "punch"}, "b": {"hero": "punch"}, "c": {"hero": "key"}, "e": {"hero": "key"}, "d": {"hero": "hook"}}
        notes = SD.identity(voices, self.g)
        self.assertEqual(len({v["hero"] for v in voices.values()}), 2)
        self.assertEqual(voices["d"]["hero"], "punch")      # a heavy face stays heavy
        self.assertIn("one type system", notes["d"])


class PictureTests(unittest.TestCase):
    """Stage 5: punch on the peak, hold the landing, the reaction beat, through segment keyframes and padding."""

    def setUp(self):
        from reels.plan import speech_cuts as SC

        self.SC = SC
        self.g = PH.grammar()
        # a 0.7 s silence after w_0010 (the end of a cut): room for the speaker's reaction
        self.ws = words_of([(f"w{k}", k * 0.5 + (0.5 if k >= 10 else 0), k * 0.5 + 0.3 + (0.5 if k >= 10 else 0)) for k in range(40)])
        self.times = {w.id: (w.start, w.end) for w in self.ws}
        self.plan = {"style": {"punch_in": {"zoom": [1.0, 1.15]}},
                     "segments": [{"id": "a", "from_word": "w_0001", "to_word": "w_0010", "zoom": 1.0},
                                  {"id": "b", "from_word": "w_0015", "to_word": "w_0030", "zoom": 1.0}],
                     "inserts": [{"id": "say-p001", "source": "speech", "data": {"slam": True}}]}
        rows = [("w_0004", "you're", "support"), ("w_0005", "fired", "hero")]
        self.p = phrase("p001", "w_0004", "w_0005", rows, "w_0005", job="payoff", form=["payoff"])
        self.p["pause_after"] = 0.6
        self.p2 = phrase("p002", "w_0008", "w_0010", [("w_0008", "a", "whisper"), ("w_0009", "b", "support"),
                                                     ("w_0010", "END", "hero")], "w_0010", job="payoff")
        self.dec = [{"phrase": "p001", "from_word": "w_0004", "to_word": "w_0005", "arc": "peak", "place": "chest",
                     "insert": "say-p001"},
                    {"phrase": "p002", "from_word": "w_0008", "to_word": "w_0010", "arc": "peak", "place": "chest"}]

    def propose(self, plan=None, dec=None, tighten_on=True):
        return self.SC.propose(plan or self.plan, {"phrases": [self.p, self.p2]}, dec or self.dec, self.ws, self.times,
                               self.g, "mid", tighten_on)

    def test_punch_hold_and_reaction(self):
        prop = self.propose()
        a = prop["segments"]["a"]
        keys = a["set"]["keyframes"]["zoom"]
        self.assertEqual([k["at"] for k in keys[:2]], ["start", "w_0005"])       # flat until the hero is said
        self.assertAlmostEqual(keys[2]["value"], 1.08)
        self.assertLess(keys[3]["value"], keys[2]["value"])                     # then it settles
        self.assertIs(a["set"]["tighten"], False)
        self.assertEqual(prop["lockups"]["say-p001"], {"slam": False})          # one primary motion per beat
        self.assertTrue(any("p002" in n and "at most one every" in n for n in prop["notes"]))
        self.assertEqual(a["set"]["pad_ms"][1], 300)                            # p002 ends the cut: the reaction beat
        new, done = self.SC.apply(self.plan, prop)
        seg = new["segments"][0]
        self.assertEqual(seg["speech_cut"]["was"], {"keyframes": None, "tighten": None, "pad_ms": None})
        self.assertFalse(new["inserts"][0]["data"]["slam"])
        back = self.SC.restore(new)
        self.assertEqual(back["segments"][0], self.plan["segments"][0])          # a re-run starts from the creator's values
        from reels.plan.schema import segment_keyframes
        _, problems = segment_keyframes(seg, {f"w_{k:04d}" for k in range(1, 11)}, "a")
        self.assertEqual(problems, [])

    def test_never_on_a_creators_shot_a_close_shot_or_behind_text(self):
        manual = {**self.plan, "segments": [{**self.plan["segments"][0], "pacing": "manual"}, self.plan["segments"][1]]}
        self.assertNotIn("a", self.propose(manual)["segments"])
        close = {**self.plan, "segments": [{**self.plan["segments"][0], "zoom": 1.12}, self.plan["segments"][1]]}
        self.assertNotIn("keyframes", (self.propose(close)["segments"].get("a") or {"set": {}})["set"])
        deep = [{**self.dec[0], "place": "behind"}, self.dec[1]]
        self.assertNotIn("keyframes", (self.propose(dec=deep)["segments"].get("a") or {"set": {}})["set"])
        off = self.propose(tighten_on=False)
        self.assertNotIn("hold", off["segments"]["a"]["did"])
