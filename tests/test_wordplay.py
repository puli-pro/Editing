"""Words as the picture (plan/wordplay.py): the named term set large on stretches no graphic holds."""
import unittest

from reels.plan import wordplay as WP


def scene(said: list[tuple[str, float]], seg: str = "s1"):
    toks = [(f"w_{i:04d}", t, t) for i, (t, _) in enumerate(said, 1)]
    times = {f"w_{i:04d}": (at, at + 0.3) for i, (_, at) in enumerate(said, 1)}
    return [("n01", toks)], times, {w: seg for w in times}


HOOK = [("మీ", 0.0), ("దగ్గర", 0.2), ("vivo", 0.6), ("లేదంటే", 1.0), ("ఏ", 1.4), ("brand", 1.7), ("ఉన్నా", 2.2), ("సరే", 2.6)]


class MomentTests(unittest.TestCase):
    def test_a_named_list_swaps_in_place_from_the_first_name(self):
        out = WP.moments(*scene(HOOK), busy=[])
        self.assertEqual([w["text"] for w in out[0]["data"]["words"]], ["vivo", "brand"])
        self.assertEqual(out[0]["data"]["lead"], "మీ దగ్గర")
        self.assertEqual(out[0]["template"], "word-swap")
        self.assertTrue(out[0]["id"].endswith("-word"))

    def test_it_ends_before_the_next_graphic_and_never_sits_on_one(self):
        nodes, times, seg = scene(HOOK)
        out = WP.moments(nodes, times, seg, busy=[(2.3, 5.0)])
        self.assertLessEqual(times[out[0]["to_word"]][1], 2.3)
        self.assertEqual(WP.moments(nodes, times, seg, busy=[(0.0, 5.0)]), [])

    def test_fillers_actions_and_unsure_words_are_never_set_large(self):
        said = [("సో", 0.0), ("click", 0.4), ("ఫైపస్", 0.8), ("please", 1.2), ("సరే", 1.6), ("ఉంది", 2.0)]
        self.assertEqual(WP.moments(*scene(said), busy=[]), [])

    def test_a_term_is_shown_once_even_as_a_plural(self):
        said = [("setting", 0.0), ("ఉంది", 0.5), ("సరే", 1.0), ("ఇక", 1.5), ("ఆ", 6.0), ("settings", 8.0), ("ఉంది", 8.5), ("సరే", 9.2)]
        shown = [w["text"] for m in WP.moments(*scene(said), busy=[]) for w in m["data"]["words"]]
        self.assertEqual(shown, ["setting"])


if __name__ == "__main__":
    unittest.main()
