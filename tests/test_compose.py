"""Speaker compositions (plan/compose.py): library moves, chosen by the engine, placed by the eye-line."""
import unittest

from reels.plan import compose as C
from reels.plan.inserts import Insert
from reels.plan.schema import Resolved
from reels.render import layout as L

EYES = {"eye": 0.40, "face": (0.50, 0.43, 0.26, 0.18)}
COMPS = C.load()


def seg(sid: str, start: float) -> Resolved:
    return Resolved(id=sid, source="a.mp4", start=start, end=start + 3, zoom=1.0, center=None, text="", reason="",
                    frames=90, word_ids=[])


def graphic(iid: str, start: float, w: int = 1000, h: int = 260) -> Insert:
    return Insert(iid, "", start, start + 2.5, 0.5, 0.2, 0.8, "", width=w, height=h)


def recipe(**scores) -> dict:
    return {"chosen": [{"id": f"composition-{k.replace('_', '-')}", "score": v} for k, v in scores.items()]}


class LibraryTests(unittest.TestCase):
    def test_every_move_names_a_technique_the_library_has(self):
        from reels.refs.techniques import load

        known = {t["id"] for t in load()}
        for c in COMPS:
            self.assertIn(c["technique"], known, c["id"])
            self.assertEqual(L.check({"mode": c["mode"], "background": c.get("background")}), [], c["id"])

    def test_the_eyes_land_on_the_composition_s_line_however_the_take_was_framed(self):
        move = next(c for c in COMPS if c["id"] == "window-below")
        for eye in (0.36, 0.46):
            lay = C.place(move, {**EYES, "eye": eye})
            sp = lay["speaker"]
            self.assertAlmostEqual(sp["y"] + (eye - 0.5) * sp["scale"], move["eye_line"], places=2)

    def test_an_aside_cut_out_really_leaves_the_middle(self):
        lay = C.place(next(c for c in COMPS if c["id"] == "aside-right"), EYES)
        x, _, w, _ = L.resolve(lay).dst
        self.assertGreater(x + w / 2, 0.70 * L.W)


class PlanTests(unittest.TestCase):
    def plan(self, rec, inserts, has_matte=True):
        segs = [seg("s1", 0), seg("s2", 3)]
        return C.plan(segs, inserts, COMPS, rec, {"s1": EYES, "s2": EYES}, has_matte)

    def test_only_the_moves_the_engine_chose_are_offered(self):
        out = self.plan(recipe(speaker_below_graphic=2.0), [graphic("g", 0.2)])
        self.assertEqual(out["offered"], ["window-below"])
        self.assertEqual(out["segments"][0]["layout"]["composition"], "window-below")
        self.assertEqual(self.plan(recipe(), [graphic("g", 0.2)])["segments"], [])

    def test_no_matte_model_no_cut_out_and_a_word_moment_never_moves_the_picture(self):
        out = self.plan(recipe(speaker_steps_aside=3.0), [graphic("g", 0.2)], has_matte=False)
        self.assertEqual((out["offered"], out["segments"]), ([], []))
        self.assertEqual(self.plan(recipe(speaker_below_graphic=2.0), [graphic("n01-word", 0.2)])["segments"], [])

    def test_the_next_graphic_gets_a_different_move(self):
        out = self.plan(recipe(speaker_steps_aside=3.0), [graphic("g1", 0.2, 500, 500), graphic("g2", 3.2, 500, 500)])
        moves = [s["layout"]["composition"] for s in out["segments"]]
        self.assertEqual(len(set(moves)), 2, moves)


if __name__ == "__main__":
    unittest.main()
