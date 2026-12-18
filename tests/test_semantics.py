"""The meaning layer (analysis/semantics.json) and its connections: visuals read it before keywords, plan build makes
it when missing and fetches web stock when the brief allows it (audit 2026-12-15)."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from reels.plan import build as BL
from reels.plan import semantics as S


STORY = {"nodes": [
    {"id": "n01", "role": "hook", "claim": "If you knew this, you would not borrow", "from_word": "w_0001", "to_word": "w_0003"},
    {"id": "n04", "role": "step", "need": "demo", "claim": "Step 2: open the app, tap Pay on Credit, choose tuition fee",
     "from_word": "w_0004", "to_word": "w_0009"},
    {"id": "n07", "role": "payoff", "claim": "Enter the code: the convenience fee is now zero percent",
     "from_word": "w_0010", "to_word": "w_0012"},
    {"id": "n10", "role": "step", "claim": "Turn off Wi-Fi scanning and Bluetooth scanning", "from_word": "w_0013", "to_word": "w_0016"},
]}


class StepsFromClaim(unittest.TestCase):
    def test_taps_in_order_with_the_labels_said(self):
        self.assertEqual(S.steps_from("Step 2: open the app, tap Pay on Credit, choose tuition fee"),
                         [{"do": "tap", "label": "Pay on Credit"}, {"do": "tap", "label": "Tuition Fee"}])

    def test_toggles_split_into_one_step_each(self):
        self.assertEqual([s["label"] for s in S.steps_from("Turn off Wi-Fi scanning and Bluetooth scanning")],
                         ["Wi-Fi Scanning", "Bluetooth Scanning"])

    def test_typing_and_the_final_button(self):
        self.assertEqual(S.steps_from("enter the amount, then pay"),
                         [{"do": "type", "label": "Amount"}, {"do": "button", "label": "Pay"}])


class Draft(unittest.TestCase):
    def test_draft_reads_the_claims(self):
        doc = S.draft(STORY, ("Housing", "HSF100"))
        n = doc["nodes"]
        self.assertEqual(doc["status"], "draft")
        self.assertEqual(n["n01"]["show"], "face")
        self.assertEqual(n["n04"]["show"], "ui")
        self.assertEqual(n["n07"]["key_items"], ["HSF100"])         # "enter the code" + the one code in the brief
        self.assertEqual(n["n07"]["show"], "code")
        self.assertNotIn("ui_steps", n["n07"])                       # the code is the pill, not a typed row
        self.assertEqual(S.validate(doc), [])

    def test_validate_refuses_telugu_queries_and_unknown_kinds(self):
        bad = {"status": "reviewed", "nodes": {"n1": {"show": "movie", "stock_query": "ఫోన్ బ్యాటరీ",
                                                      "ui_steps": [{"do": "swipe", "label": ""}]}}}
        self.assertEqual(len(S.validate(bad)), 3)


class Merge(unittest.TestCase):
    def test_stock_meaning_marks_the_need_and_the_query(self):
        doc = {"status": "reviewed", "nodes": {"n04": {"show": "stock", "stock_query": "phone battery low"}}}
        n = next(x for x in S.merge(STORY, doc)["nodes"] if x["id"] == "n04")
        self.assertEqual(n["visual_need"], "real_world_broll")
        self.assertEqual(n["broll_query"], "phone battery low")
        self.assertEqual(n["meaning"]["_status"], "reviewed")

    def test_no_file_changes_nothing(self):
        self.assertIs(S.merge(STORY, None), STORY)


TOKS = [("w_0004", "app", "యాప్"), ("w_0005", "open", "ఓపెన్"), ("w_0006", "credit", "క్రెడిట్"),
        ("w_0007", "click", "క్లిక్"), ("w_0008", "then", "తరువాత"), ("w_0009", "tuition", "ట్యూషన్")]


class Apply(unittest.TestCase):
    def test_keyword_rows_take_the_meanings_labels(self):
        cands = [{"primitive": "ui_mockup", "score": 2.0, "cues": [], "confirm": [],
                  "data": {"taps": [{"row": "App", "at": "w_0005"}, {"row": "Credit", "at": "w_0007"}], "domain": "payment"}}]
        out, notes = S.apply(cands, {"show": "ui", "ui_steps": [{"do": "open", "label": "Housing"},
                                                               {"do": "tap", "label": "Pay on Credit"},
                                                               {"do": "tap", "label": "Tuition Fee"}]}, TOKS)
        d = out[0]["data"]
        self.assertEqual(d["rows"], ["Pay on Credit", "Tuition Fee"])
        self.assertEqual(d["domain"], "payment")
        self.assertEqual(d["taps"][1]["at"], "w_0009")              # the step lands where "tuition" is said
        self.assertTrue(notes)

    def test_meaning_builds_a_demo_the_keywords_missed(self):
        out, _ = S.apply([], {"show": "ui", "ui_steps": [{"do": "tap", "label": "Wi-Fi Scanning"},
                                                         {"do": "tap", "label": "Bluetooth Scanning"}]}, TOKS)
        self.assertEqual(out[0]["primitive"], "ui_mockup")
        self.assertEqual(len(out[0]["data"]["taps"]), 2)

    def test_key_item_becomes_the_code_pill_and_wins(self):
        cands = [{"primitive": "kinetic_text", "score": 3.0, "cues": [], "confirm": [], "data": {}}]
        out, _ = S.apply(cands, {"show": "code", "key_items": ["HSF100"]}, TOKS)
        self.assertEqual(out[0]["primitive"], "code_or_search_pill")
        self.assertEqual(out[0]["data"]["text"], "HSF100")

    def test_silent_meaning_keeps_the_keyword_reading(self):
        cands = [{"primitive": "flow_diagram", "score": 2.0, "cues": [], "confirm": [], "data": {"nodes": [{"label": "Card"}, {"label": "Bank"}]}}]
        self.assertEqual(S.apply(cands, None, TOKS)[0], cands)


class ModelPass(unittest.TestCase):
    def test_model_reading_is_validated_into_the_same_file(self):
        reply = {"nodes": [{"id": "n04", "show": "ui", "ui_steps": [{"do": "tap", "label": "Pay on Credit"}],
                            "entities": ["Housing"], "key_items": [], "stock_query": "", "why": "the menu to pick"}]}
        sent = {}

        def create(**kw):
            sent.update(kw)
            return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=json.dumps(reply))])

        client = SimpleNamespace(messages=SimpleNamespace(create=create))
        doc = S.model_draft(STORY, {"n04": "యాప్ ఓపెన్ చేసి పే ఆన్ క్రెడిట్"}, ("Housing",), client=client)
        self.assertEqual(doc["source"], "model")
        self.assertEqual(doc["nodes"]["n04"]["ui_steps"][0]["label"], "Pay on Credit")
        self.assertNotIn("stock_query", doc["nodes"]["n04"])
        self.assertEqual(sent["output_config"]["format"]["type"], "json_schema")
        self.assertEqual(doc["model"], "claude:" + S.MODELS["claude"])

    def test_gemini_reading_goes_through_the_same_validation(self):
        reply = {"nodes": [{"id": "n04", "show": "ui", "ui_steps": [{"do": "tap", "label": "Pay on Credit"}],
                            "entities": ["Housing"], "key_items": [], "stock_query": "", "why": "the menu to pick"}]}
        sent = {}

        def generate_content(**kw):
            sent.update(kw)
            return SimpleNamespace(text=json.dumps(reply))

        client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
        doc = S.model_draft(STORY, {"n04": "పే ఆన్ క్రెడిట్"}, ("Housing",), client=client, provider="gemini")
        self.assertEqual(doc["nodes"]["n04"]["ui_steps"][0]["label"], "Pay on Credit")
        self.assertTrue(doc["model"].startswith("gemini:"))
        self.assertEqual(sent["config"]["response_mime_type"], "application/json")
        self.assertIs(sent["config"]["response_json_schema"], S.SCHEMA)

    def test_gemini_with_no_text_says_why(self):
        client = SimpleNamespace(models=SimpleNamespace(generate_content=lambda **kw: SimpleNamespace(
            text=None, candidates=[SimpleNamespace(finish_reason="SAFETY")])))
        with self.assertRaisesRegex(RuntimeError, "SAFETY"):
            S.model_draft(STORY, {}, (), client=client, provider="gemini")

    def test_provider_choice(self):
        self.assertEqual(S.pick_provider("gemini", {}), "gemini")
        self.assertEqual(S.pick_provider(None, {"GEMINI_API_KEY": "x"}), "gemini")
        self.assertEqual(S.pick_provider("auto", {"GOOGLE_API_KEY": "x"}), "gemini")
        self.assertEqual(S.pick_provider(None, {"GEMINI_API_KEY": "x", "ANTHROPIC_API_KEY": "y"}), "claude")
        self.assertEqual(S.pick_provider(None, {"GEMINI_API_KEY": "x", "ANTHROPIC_API_KEY": "y",
                                                "REELS_MEANING_PROVIDER": "gemini"}), "gemini")
        with self.assertRaises(RuntimeError):
            S.pick_provider(None, {})
        with self.assertRaises(RuntimeError):
            S.pick_provider("openai", {})


class BuildConnections(unittest.TestCase):
    def _project(self, allow: bool, requests: list):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "analysis").mkdir()
        (tmp / "analysis" / "visuals.json").write_text(json.dumps({"items": [{"node": "n09", "start": 0, "end": 4}],
                                                                   "requests": requests}), encoding="utf-8")
        return SimpleNamespace(analysis=tmp / "analysis", root=tmp, brief=lambda: {"visuals": {"allow_web_media": allow}})

    REQ = [{"node": "n09", "kind": "stock_media", "queries": ["phone battery low"], "status": "allowed"}]

    def test_no_ok_no_fetch(self):
        called = []
        self.assertEqual(BL.fetch_stock(self._project(False, self.REQ), log=lambda m: None,
                                        fetch=lambda *a, **k: called.append(1)), 0)
        self.assertEqual(called, [])

    def test_missing_key_is_a_note_not_a_failure(self):
        logs = []
        n = BL.fetch_stock(self._project(True, self.REQ), log=logs.append,
                           fetch=lambda p, log: {"fetched": [], "skipped": [], "refused": "no API key: add PEXELS_API_KEY to .env"})
        self.assertEqual(n, 0)
        self.assertIn("PEXELS_API_KEY", logs[-1])

    def test_fetched_clips_are_counted(self):
        n = BL.fetch_stock(self._project(True, self.REQ), log=lambda m: None,
                           fetch=lambda p, log: {"fetched": [{"node": "n09"}], "skipped": [], "refused": None})
        self.assertEqual(n, 1)

    def test_build_makes_meaning_before_the_rounds(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "analysis").mkdir()
        for f in ("prosody.json", "story.json", "look.json", "hands.json"):
            (tmp / "analysis" / f).write_text("{}", encoding="utf-8")
        plan = tmp / "edit_plan.json"
        plan.write_text(json.dumps({"transcript": "x"}), encoding="utf-8")
        project = SimpleNamespace(slug="t", analysis=tmp / "analysis", root=tmp, plan_path=plan,
                                  brief=lambda: {"visuals": {"allow_web_media": False}})
        ran = []
        BL.build(project, lambda argv: ran.append(argv[0]) or 0, log=lambda m: None)
        self.assertLess(ran.index("semantics"), ran.index("visuals"))


if __name__ == "__main__":
    unittest.main()
