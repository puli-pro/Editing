"""Art direction (2026-12-24): the look of the type is chosen from what each video measures, never from a fixed template;
and a set phrase stays whole long enough to be read."""
import unittest

from reels.plan import art_direction as AD
from reels.plan import phrases as PH
from reels.plan import speech_design as SD
from reels.render import fonts as F
from reels.render.layout import TYPE_STAGE, adapt_frame
from reels.render.lockup_html import rupee, speech_lockup

LOOK = {"accent": "#FF9F40"}
VIDEOS = {"calm film": {"energy": -0.8, "drama": 0.9, "polish": 0.5}, "loud promo": {"energy": 0.9, "weight": 0.9},
          "tutorial": {"energy": 0.2, "drama": -0.8, "weight": 0.4}, "funny": {"play": 1.0, "energy": 0.5, "warmth": 0.4}}


def vec(d):
    return {a: d.get(a, 0.0) for a in AD.axes()}


def data(**over):
    base = {"size": [600, 300], "accent": True, "colours": {"text": "#FFF4E0", "accent": "#33CC88", "deep": "#117744", "on_accent": "#0B0B0C"},
            "lines": [{"file": "Anton-Regular.ttf", "px": 160, "y": 10, "x": 10, "w": 560, "hero": True, "align": "center",
                       "words": [{"text": "LOST", "at": "w_0001"}]},
                      {"file": "Inter-SemiBold.ttf", "px": 60, "y": 200, "x": 10, "w": 560, "words": [{"text": "again", "at": "w_0002"}]}]}
    return {**base, **over}


def at(ref, default):
    return {"w_0001": 0.4, "w_0002": 1.0}.get(ref, default)


class MoodTests(unittest.TestCase):
    def test_the_library_is_usable(self):
        self.assertEqual(AD.validate(), [])

    def test_different_videos_are_drawn_differently(self):
        arts = {k: AD.direct(vec(v), LOOK) for k, v in VIDEOS.items()}
        self.assertEqual(len({(a["word_enter"], tuple(a["hero_enters"]), a["exit"]) for a in arts.values()}), len(VIDEOS))
        faces = {k: str(F.type_system("editorial", mood=vec(v))["latin"]) for k, v in VIDEOS.items()}
        self.assertGreaterEqual(len(set(faces.values())), 3)

    def test_the_same_video_always_gets_the_same_direction(self):
        self.assertEqual(AD.direct(vec(VIDEOS["funny"]), LOOK), AD.direct(vec(VIDEOS["funny"]), LOOK))


class LockupPageTests(unittest.TestCase):
    def test_every_entrance_exit_and_ink_draws(self):
        lib = AD.library()
        for e in lib["enters"]:
            for x in lib["exits"]:
                css = speech_lockup(data(enter=e["id"], word_enter="wipe", exit=x["id"]), at, 2.0, {})["DEVICE_CSS"]
                self.assertIn("enter-hero", css)
                self.assertIn(x["to"], css)
        for i in lib["inks"]:
            css = speech_lockup(data(ink=i["id"], enter="wipe", word_enter="wipe"), at, 2.0, {})["DEVICE_CSS"]
            self.assertIn("#33CC88", css, i["id"])

    def test_an_entrance_that_names_no_blur_leaves_none(self):
        css = speech_lockup(data(enter="wipe", word_enter="wipe"), at, 2.0, {})["DEVICE_CSS"]
        self.assertIn(".wd { transform: none; filter: none; }", css)

    def test_later_words_come_early_but_never_before_the_first(self):
        css = speech_lockup(data(ahead_ms=250), at, 2.0, {})["DEVICE_CSS"]
        self.assertIn("0.75s", css)
        self.assertIn("0.40s", speech_lockup(data(ahead_ms=900), at, 2.0, {})["DEVICE_CSS"])

    def test_colours_from_a_plan_are_hex_only(self):
        css = speech_lockup(data(colours={"accent": "red;}body{display:none"}), at, 2.0, {})["DEVICE_CSS"]
        self.assertNotIn("display:none", css)

    def test_the_rupee_follows_its_face(self):
        self.assertNotEqual(rupee("Anton-Regular.ttf"), rupee("Inter-SemiBold.ttf"))


class OutlineTests(unittest.TestCase):
    def test_an_outlined_hero_fills_however_it_arrives(self):
        # 2026-12-26: letters carry their own inline animation, which hid the fill; the word stayed hollow
        for e in AD.enters("hero"):
            page = speech_lockup(data(ink="outline", enter=e["id"], word_enter="wipe"), at, 2.0, {})
            if e.get("by") == "letter":
                self.assertEqual(page["BODY_HTML"].count("ink-in .28s"), len("LOST"), e["id"])
            else:
                self.assertIn("animation-name: ink-in", page["DEVICE_CSS"], e["id"])
                self.assertNotIn('class="ch fill"', page["BODY_HTML"], e["id"])

    def test_letters_of_other_inks_and_quiet_words_take_no_fill(self):
        self.assertNotIn("ink-in", speech_lockup(data(ink="solid", enter="letter-rise"), at, 2.0, {})["BODY_HTML"])
        d = data(ink="outline", enter="letter-rise")
        d["lines"][0]["words"][0]["quiet"] = True
        self.assertNotIn("ink-in", speech_lockup(d, at, 2.0, {})["BODY_HTML"])


class ReadingTimeTests(unittest.TestCase):
    def entry(self, i, a, b, y):
        return {"id": f"say-p{i:03d}", "from_word": a, "to_word": b, "x": 0.5, "y": y, "video_out_ms": 0,
                "data": {"size": [600, 200], "lines": [{"words": [{"at": a}, {"at": b}]}]}}

    def test_a_phrase_holds_over_the_next_unless_that_one_needs_the_place(self):
        times = {"a": (0.0, 0.4), "b": (0.5, 0.7), "c": (0.75, 1.0), "d": (1.1, 1.5)}
        apart = [self.entry(1, "a", "b", 0.2), self.entry(2, "c", "d", 0.8)]
        SD.settle(apart, [], times, [], [], None, {})
        self.assertGreaterEqual(apart[0]["video_out_ms"], 300)
        same = [self.entry(1, "a", "b", 0.5), self.entry(2, "c", "d", 0.5)]
        SD.settle(same, [], times, [], [], None, {})
        self.assertLessEqual(same[0]["video_out_ms"], 50)
        self.assertGreater(same[0]["data"]["ahead_ms"], 0)

    def test_a_reading_from_the_next_shot_is_not_a_reading_of_this_one(self):
        face = (0, 0, 9, 9)
        self.assertIsNone(SD.faces_seen([(7.1, face), (7.4, face)], 5.6, 6.8, [7.0]))        # the next shot's face
        self.assertEqual(SD.faces_seen([(7.1, face)], 5.6, 6.8, []), [face])                 # the same shot, a blink away
        other = (50, 50, 90, 90)
        self.assertEqual(SD.faces_seen([(6.0, face), (6.9, other)], 5.6, 6.8, [6.85]), [face])   # not in the way yet


class HeroTests(unittest.TestCase):
    def hero(self, line, mode="english", **pros):
        from test_speech_design import one_segment, pros_doc, words_of

        ws = words_of([(w, k * 0.3, k * 0.3 + 0.28) for k, w in enumerate(line.split())])
        doc = PH.draft(ws, one_segment(ws), {}, (), {"nodes": []}, pros_doc(ws, **pros), mode=mode)
        return [r["text"] for p in doc["phrases"] for r in p["words"] if r["id"] in p["hero_words"]]

    def test_what_is_denied_is_the_point(self):
        self.assertIn("plus-size", self.hero("We're not a plus-size store"))
        got = self.hero("This isn't fair", w_0002={"stress": True})
        self.assertIn("fair", got)                         # a stressed "isn't" may stand beside it, never instead of it
        self.assertNotIn("This", got)

    def test_a_light_word_said_loudly_gives_way_to_a_full_one(self):
        self.assertEqual(self.hero("anyone by their size", w_0001={"stress": True}), ["size"])

    def test_who_is_spoken_to_is_not_the_news(self):
        self.assertNotIn("sir", self.hero("we won the final sir"))


class RoomTests(unittest.TestCase):
    def test_a_square_clip_leaves_room_for_its_words(self):
        room, filled = adapt_frame(720, 720, film=True, type_stage=True)["dst"], adapt_frame(720, 720, film=True)["dst"]
        self.assertLessEqual(room[3], filled[3] - TYPE_STAGE + 2)

    def test_telugu_case_words_are_known_only_where_the_speech_mixes(self):
        g = PH.grammar()
        self.assertIn("lo", PH.postpositions(g, "tenglish"))
        self.assertNotIn("lo", PH.postpositions(g, "english"))


if __name__ == "__main__":
    unittest.main()
