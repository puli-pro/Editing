"""Root-cause fixes from the creator's review of two-tutorials (2026-12-14): one speaker on screen, layouts that rotate,
spoken actions drawn as actions (typing, pressing, money moving), named apps, codes completed and kept, a CTA button
without a handle. Unit tests only: nothing here renders a video."""
import re
import unittest

from reels.plan import beats as B
from reels.plan import compose as C
from reels.plan import visuals as V
from reels.plan import visuals_apply as VA
from reels.render import layout as L
from reels.render.beats_html import flow_diagram
from reels.render.devices_html import make_resolver, row_icon, surface_css, ui_steps

THEME = {"THEME_ACCENT": "#FFC24A", "DEEP": "#B07A00", "WALL_LUMA": "0.3"}


def toks(text: str):
    return [(f"w_{i:04d}", t, t) for i, t in enumerate(text.split())]


class OneSpeakerTests(unittest.TestCase):
    def test_a_window_layout_never_paints_the_footage_behind_itself(self):
        for mode in ("lower_stage", "blur_chapter"):
            self.assertEqual(L.resolve({"mode": mode}).background, "wall", mode)
        self.assertEqual(L.resolve({"mode": "lower_stage", "background": "blur"}).background, "blur")   # by name only

    def test_ui_card_ground_is_opaque_once_in(self):
        for surface in ("glass_dark", "clean_light", "minimal_card"):
            css, _ = surface_css(surface, 4.0)
            scrim = re.search(r"\.bg::after \{[^}]*background: ([^;]*);", css).group(1)
            self.assertNotIn("rgba(", scrim, surface)


class CompositionScoreTests(unittest.TestCase):
    def test_a_bigger_stage_stops_winning_once_the_graphic_reads(self):
        big = C.score_move(3.6, 0.84, 0, False, False, "step")
        aside = C.score_move(3.9, 0.66, 0, False, True, "step")
        self.assertGreater(aside, big)

    def test_repeats_cost_more_each_time(self):
        self.assertLess(C.score_move(3.6, 0.8, 2, False, False, None), C.score_move(3.6, 0.8, 1, False, False, None))

    def test_a_cut_out_is_favoured_on_an_idea_that_stands_out(self):
        self.assertGreater(C.score_move(3.6, 0.6, 0, False, True, "payoff"), C.score_move(3.6, 0.6, 0, False, True, "step"))


class SpokenActionTests(unittest.TestCase):
    def ui(self, text):
        return next(c for c in B.read_window(toks(text)) if c["primitive"] == "ui_mockup")

    def test_enter_becomes_a_typing_step_on_its_field(self):
        c = self.ui("open the app select credit card then enter amount and pay")
        kinds = {(t["row"], t.get("do", "tap")) for t in c["data"]["taps"]}
        self.assertIn(("Amount", "type"), kinds)
        self.assertIn(("Pay", "button"), kinds)
        self.assertEqual(c["data"]["domain"], "payment")

    def test_typing_and_the_button_survive_into_the_template_data(self):
        d = VA._template_data("ui-steps", self.ui("open the app select credit card then enter amount and pay")["data"])
        screen = d["screens"][0]
        self.assertIn({"label": "Amount", "field": ""}, screen["rows"])
        self.assertEqual(screen["button"], "Pay")
        self.assertIn({"do": "type", "row": "Amount", "at": "w_0007"}, d["steps"])
        self.assertEqual(d["domain"], "payment")

    def test_the_builder_types_into_the_field_and_presses_the_button(self):
        data = {"screens": [{"title": "Housing", "rows": ["Credit", {"label": "Amount", "field": ""}], "button": "Pay"}],
                "steps": [{"do": "tap", "row": "Credit", "at": "w_0001"}, {"do": "type", "row": "Amount", "at": "w_0002"},
                          {"do": "tap", "row": "Pay", "at": "w_0003"}], "domain": "payment"}
        out = ui_steps(data, make_resolver({"w_0001": 0.5, "w_0002": 1.2, "w_0003": 2.2}, 3.0), 3.0, THEME)
        self.assertIn("₹", out["BODY_HTML"])                  # a masked amount, never an invented number
        self.assertIn("tf0_1", out["DEVICE_CSS"])            # typed character by character
        self.assertIn("press", out["DEVICE_CSS"])
        self.assertNotIn("Search settings", out["BODY_HTML"])

    def test_an_unnamed_row_is_not_a_settings_gear_on_a_payment_screen(self):
        self.assertEqual(row_icon("Housing", "rupee"), "rupee")
        self.assertEqual(row_icon("Bank details", "rupee"), "bank")

    def test_money_moving_rides_the_arrow(self):
        c = next(c for c in B.read_window(toks("transfer money from credit card to bank")) if c["primitive"] == "flow_diagram")
        self.assertEqual(c["data"]["payload"], "rupee")
        out = flow_diagram(c["data"], make_resolver({f"w_{i:04d}": 0.3 * i for i in range(8)}, 3.0), 3.0, THEME)
        self.assertIn('class="tok', out["BODY_HTML"])
        self.assertIn("ride1", out["DEVICE_CSS"])


class NamedThingsTests(unittest.TestCase):
    def test_the_demonstrated_app_is_named_from_the_reel(self):
        self.assertEqual(V.app_named({"n1": toks("download housing app from play store")}, ()), "Housing")
        self.assertEqual(V.app_named({"n1": toks("open housing and pay")}, ("Housing", "WiFi")), "Housing")
        self.assertIsNone(V.app_named({"n1": toks("turn off wifi")}, ("WiFi",)))

    def test_a_partly_heard_code_is_completed_from_the_brief_and_kept(self):
        self.assertEqual(V.resolve_code("HS", ("Housing", "HSF100")), "HSF100")
        self.assertIsNone(V.resolve_code("HS", ("HSF100", "HS200")))     # two candidates: never a guess
        items = [{"node": "n7", "reason": "lookup", "score": 3.0,
                  "choice": {"type": "primitive", "name": "code_or_search_pill", "data": {"text": "HS", "kind": "code"}}}]
        confirm = ["n7: w_0277 read as the letters HS: confirm the exact code"]
        V._prioritise_codes(items, ("HSF100",), confirm)
        self.assertEqual(items[0]["choice"]["data"]["text"], "HSF100")
        self.assertTrue(items[0]["priority"])
        self.assertEqual(confirm, [])

    def test_a_cta_without_a_handle_is_a_button_with_the_spoken_verb(self):
        t = toks("please follow for more")
        prim, data, conf = V._cta_pill(t, t, None)
        self.assertEqual((prim, data["text"], conf), ("follow_button", "Follow", []))
        prim, data, _ = V._cta_pill(t, t, "sravan")
        self.assertEqual(prim, "follow_pill")
        prim, data, _ = V._cta_pill(toks("subscribe now"), toks("subscribe now"), None)
        self.assertEqual(data["text"], "Subscribe")

    def test_the_button_entry_carries_its_word(self):
        e = VA._entry("n12-follow-button", "follow-cta", {"text": "Follow", "at": "w_0190"}, "w_0189", "w_0191", "cta")
        self.assertEqual(e["text"], "Follow")


if __name__ == "__main__":
    unittest.main()
