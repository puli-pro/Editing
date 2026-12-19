"""Objective 2: automatic visual selection inside the existing Visual Plan (2026-12-19).

Realistic talking-head lines (English and Telugu-English) with small asset libraries and stock search results. Every
test names the editorial rule it protects: restraint first, a picture only when it shows the line, the Story Graph's
signals read as given, the creator's overrides kept, and Visual QA catching what is measurable."""
import json
import tempfile
import unittest
from pathlib import Path

from reels.plan import assets as A
from reels.plan import fetch as F
from reels.plan import sources as SRC
from reels.plan import story as S
from reels.plan import visuals as V
from reels.plan.schema import Resolved
from tests.test_phase16 import narrate

SPEND = ["most people waste their salary every single month",
         "they spend money on things they never actually need",
         "one late night online sale and the whole budget is gone",
         "so wait one full day before you buy anything online",
         "i saved three thousand rupees in one month this way",
         "follow for more money habits"]


def clip(name, tags, size=(1920, 1080), lic="Pexels licence", dur=20.0, kind="broll"):
    return A.Asset(f"project:stock/{name}.mp4", Path(f"{name}.mp4"), kind, tags, lic, "project", dur, size)


MONEY = clip("money-stack", ["money", "cash", "people"])
CART = clip("cart-mall", ["shopping", "impulse", "sale", "online", "cart", "late", "night"])
LAPTOP = clip("laptop-sale", ["online", "shopping", "sale", "laptop", "night"], (1280, 720))
BROWSE = clip("laptop-browse", ["laptop", "shopping", "online"])
TALL = clip("tall-sale", ["online", "sale", "shopping", "night", "late"], (1080, 1920))


def run(sents=SPEND, assets=(), edit=None, picks=None, engine=None, opts=None):
    w = narrate(sents)
    segs = [Resolved("a", "a.mp4", w[0].start, w[-1].end, 1.0, None, [x.id for x in w], "", "", 0)]
    story = S.draft(w, segs)
    if edit:
        edit(story["nodes"])
    return story, V.plan(w, segs, {}, (), story, list(assets), picks=picks, engine=engine, opts=opts)


def item(doc, nid):
    return next(i for i in doc["items"] if i["node"] == nid)


def reviewed(n, query, **meaning):
    n["meaning"] = {"stock_query": query, "_status": "reviewed", **meaning}
    n.pop("uncertain", None)


class ConceptTests(unittest.TestCase):
    """Stage A: what to look for comes from the idea's meaning, never one transcript word."""

    def test_the_claim_gives_named_things_not_fillers(self):
        c = SRC.concept({"claim": "Most people spend money on things they don't actually need"}, [])
        self.assertEqual(c["phrase"], "spend money")
        self.assertFalse(c["sure"])                                # a draft reading: the pick is marked for review

    def test_the_reviewed_meaning_wins_and_is_searched_as_said(self):
        c = SRC.concept({"claim": "they spend money on things", "broll_query": "money",
                         "meaning": {"stock_query": "impulse shopping online", "_status": "reviewed",
                                     "entities": ["shopping cart"]}}, [])
        self.assertEqual((c["phrase"], c["source"], c["sure"]), ("impulse shopping online", "meaning", True))
        self.assertIn("cart", c["words"])

    def test_a_telugu_claim_falls_back_to_the_english_loanwords_said(self):
        c = SRC.concept({"claim": "మీ ఫోన్ battery త్వరగా అయిపోతుంటే"}, ["మీ", "phone", "battery", "త్వరగా"])
        self.assertEqual((c["source"], c["phrase"]), ("words", "phone battery"))
        self.assertEqual(SRC.concept({"claim": "మీ గది చాలా బాగుంది"}, ["మీ", "గది"])["queries"], [])


class RestraintTests(unittest.TestCase):
    """The face is a first-class choice: no footage just to keep the screen busy."""

    def test_mood_footage_never_fills_a_line(self):
        _, doc = run(assets=[MONEY])
        self.assertFalse([i for i in doc["items"] if i["choice"]["type"] == "asset"])
        ok, passed = A.rank([MONEY], SRC.concept({"claim": SPEND[1]}, []), 3.0)
        self.assertEqual(ok, [])
        self.assertIn("mood words", passed[0]["why"])                       # "money" alone is not the idea

    def test_one_word_of_a_draft_reading_is_not_enough(self):
        _, doc = run(assets=[BROWSE])
        self.assertEqual(item(doc, "n04")["choice"]["type"], "face")       # "online" alone, from a guessed reading
        self.assertTrue(any("one word" in p["why"] for p in item(doc, "n04")["passed_over"]))

    def test_a_reviewed_meaning_decides_where_one_word_was_too_little(self):
        _, doc = run(assets=[BROWSE], edit=lambda ns: reviewed(ns[3], "online shopping laptop"))
        self.assertEqual(item(doc, "n04")["choice"].get("asset"), BROWSE.id)
        self.assertNotIn("fit", item(doc, "n04"))                           # sure: no review flag


class RankingTests(unittest.TestCase):
    """Stage B: several candidates, ranked by plain tests, each pick explained against the runner-up."""

    def test_the_line_gets_the_clip_that_names_it_with_the_runner_up_recorded(self):
        _, doc = run(assets=[MONEY, LAPTOP, CART])
        it = item(doc, "n03")
        self.assertEqual(it["choice"]["asset"], CART.id)
        self.assertEqual([c["id"] for c in it["candidates"]], [CART.id, LAPTOP.id])
        self.assertIn("beat " + LAPTOP.id, it["reason"])
        self.assertTrue(it["fit"].startswith("uncertain"))                 # drafted concept: Claude confirms
        self.assertEqual(it["layout_mode"], "lower_stage")

    def test_a_clip_plays_once_per_reel(self):
        both = lambda ns: [reviewed(ns[2], "late night online sale"), reviewed(ns[3], "online sale shopping night")]
        _, doc = run(assets=[CART], edit=both)
        shown = [i["choice"].get("asset") for i in doc["items"] if i["choice"]["type"] == "asset"]
        self.assertEqual(shown, [CART.id])
        self.assertIn("already shown", json.dumps(item(doc, "n04").get("passed_over")))

    def test_stock_cropped_away_on_the_wide_stage_is_refused_but_own_footage_only_warned(self):
        _, doc = run(assets=[TALL])
        self.assertEqual(item(doc, "n03")["choice"]["type"], "face")
        self.assertIn("survives the stage crop", json.dumps(item(doc, "n03")["passed_over"]))
        own = clip("own-sale", TALL.tags, (1080, 1920), lic="own")
        _, doc = run(assets=[own])
        self.assertEqual(item(doc, "n03")["choice"].get("asset"), own.id)
        self.assertTrue(any("stage crop" in w for w in V.check(doc, [own])["warnings"]))

    def test_no_library_clip_leaves_a_request_with_a_meaning_grounded_query(self):
        def need(ns):
            ns[2].update(visual_need="real_world_broll", visual_why="a late-night online sale")
            ns[2].pop("uncertain", None)
        _, doc = run(edit=need)
        req = doc["requests"][0]
        self.assertEqual(req["queries"][0], "late night online")
        self.assertIn("confirm", req)                                      # a drafted concept asks Claude first
        self.assertFalse(req["concept"]["sure"])


class StockRankingTests(unittest.TestCase):
    concept = {"phrase": "phone battery low", "words": ["phone", "battery", "low"]}

    def cand(self, i, page, w=1920, h=1080, dur=10.0, author="A", tags=()):
        return {"provider": "pexels", "id": str(i), "url": f"https://x/{i}.mp4", "width": w, "height": h,
                "duration": dur, "page": page, "author": author, "tags": list(tags)}

    def test_relevance_crop_and_repetition_decide_with_reasons(self):
        cands = [self.cand(1, "https://www.pexels.com/video/money-on-a-table-1/"),
                 self.cand(2, "https://www.pexels.com/video/phone-battery-charging-2/"),
                 self.cand(3, "https://www.pexels.com/video/phone-battery-low-3/", 1080, 1920),
                 self.cand(4, "https://www.pexels.com/video/phone-battery-dying-4/"),
                 self.cand(5, "https://www.pexels.com/video/low-battery-phone-5/", author="B")]
        ok, out = F.rank_stock(cands, self.concept, 6.0, taken={"pexels-4"}, authors={"B"})
        self.assertEqual([c["id"] for c in ok], ["5", "2"])                # the reel's own series breaks the tie
        why = {c["id"]: c["why"] for c in out}
        self.assertIn("does not show the line", why["1"])
        self.assertIn("survives the crop", why["3"])
        self.assertIn("another idea", why["4"])

    def test_nothing_that_shows_the_line_downloads_nothing(self):
        ok, out = F.rank_stock([self.cand(1, "https://www.pexels.com/video/sunset-beach-1/")], self.concept, 4.0)
        self.assertEqual(ok, [])

    def test_held_requests_are_never_fetched(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "analysis").mkdir()
        (tmp / "analysis" / "visuals.json").write_text(json.dumps({"items": [], "requests": [
            {"node": "n02", "kind": "stock_media", "queries": ["phone battery"], "status": "held: unsure"},
            {"node": "n03", "kind": "stock_media", "queries": ["phone battery"], "status": "needs your approval"}]}),
            encoding="utf-8")
        from reels.project import Project

        self.assertEqual([r["node"] for r in F.pending(Project("t", tmp))], ["n03"])


class StoryWiringTests(unittest.TestCase):
    """Part 4: Objective 1's fields read as given."""

    def test_a_restatement_and_a_trimmable_idea_get_no_new_picture(self):
        def edit(ns):
            reviewed(ns[2], "late night online sale")
            ns[2]["links"] = [{"type": "restates", "to": "n02"}]
            reviewed(ns[3], "online shopping laptop")
            ns[3]["importance"] = "trimmable"
        _, doc = run(assets=[CART, LAPTOP], edit=edit)
        for nid, word in (("n03", "restates"), ("n04", "trimmable")):
            it = item(doc, nid)
            self.assertEqual(it["choice"]["type"], "face")
            self.assertIn(word, it["reason"])
            self.assertTrue(it["held"])

    def test_the_payoff_and_a_surprise_keep_the_speaker_full_frame(self):
        def edit(ns):
            reviewed(ns[2], "late night online sale")
            ns[2]["role"] = "payoff"
            reviewed(ns[3], "online shopping laptop")
            ns[3]["viewer_effect"] = "surprise"
        _, doc = run(assets=[CART, LAPTOP], edit=edit)
        for nid in ("n03", "n04"):
            it = item(doc, nid)
            self.assertNotEqual(it["choice"]["type"], "asset")
            self.assertIn("speaker stays full frame", it["held_back"])

    def test_an_uncertain_idea_is_held_not_fetched(self):
        def need(ns):
            ns[2].update(visual_need="real_world_broll", visual_why="a late-night sale", uncertain=["role"])
        _, doc = run(edit=need, opts={"allow_web_media": True})
        self.assertTrue(doc["requests"][0]["status"].startswith("held"))

    def test_a_link_names_the_picture_type(self):
        sents = ["this one change cut my phone bill in half", "most plans charge you for data you never use",
                 "my old plan cost 999 rupees and the new one costs 499 rupees", "switch in the app under plans",
                 "follow for more"]
        _, doc = run(sents, edit=lambda ns: ns[2].update(links=[{"type": "contradicts", "to": "n02"}]))
        it = item(doc, "n03")
        self.assertEqual(it["intent"], "comparison")
        self.assertIn("contradicts n02", it["story"])
        self.assertIn("link to an earlier idea", it["story_pick"])

    def test_a_corrected_slip_with_a_picture_forced_on_it_is_an_error(self):
        doc = {"items": [{"node": "n02", "role": "claim", "intent": "quantity", "start": 0.0, "end": 3.0,
                          "layout_mode": "full_bleed", "story": ["corrected by n03"],
                          "choice": {"type": "primitive", "name": "stat_split_card", "data": {"at": "w_0001"}}}],
               "coverage": {"showable": 1, "with_picture": 1, "graphics": 1, "families": 1, "ideas": 1}}
        self.assertTrue(any("holds back" in e for e in V.check(doc)["errors"]))

    def test_each_section_may_open_with_the_same_picture_type(self):
        def it(nid, sec, start):
            return {"node": nid, "role": "step", "section": sec, "start": start, "end": start + 4, "score": 1.0,
                    "chain": ["ui_mockup"], "_data": {"ui_mockup": {}},
                    "choice": {"type": "primitive", "name": "ui_mockup", "template": "ui-steps", "data": {}},
                    "reason": "process"}
        items = [it("n01", "credit transfer", 0), it("n02", "wifi scanning", 5)]
        V._restrain(items, 60.0)
        self.assertEqual([i["choice"]["type"] for i in items], ["primitive", "primitive"])
        items = [it("n01", None, 0), it("n02", None, 5)]
        V._restrain(items, 60.0)
        self.assertEqual(items[1]["choice"]["type"], "face")           # one topic: a repeat back to back


class OverrideTests(unittest.TestCase):
    """Part 7: the creator swaps, rejects or holds the face; overrides survive a re-drafted story."""

    def test_swap_to_the_runner_up_and_reject_a_candidate(self):
        _, doc = run(assets=[CART, LAPTOP], picks={"n03": {"use": "asset:" + LAPTOP.id}})
        self.assertEqual(item(doc, "n03")["choice"]["asset"], LAPTOP.id)
        self.assertTrue(item(doc, "n03")["manual"])
        _, doc = run(assets=[CART, LAPTOP], picks={"n03": {"reject": [CART.id]}})
        self.assertEqual(item(doc, "n03")["choice"]["asset"], LAPTOP.id)
        self.assertIn("rejected by the creator", json.dumps(item(doc, "n03")["passed_over"]))

    def test_speaker_only_is_kept(self):
        _, doc = run(assets=[CART], picks={"n03": {"use": "face"}})
        self.assertEqual(item(doc, "n03")["choice"]["type"], "face")

    def test_an_override_follows_its_word_and_a_lost_one_is_reported(self):
        w = narrate(SPEND)
        _, doc = run(assets=[CART, LAPTOP], picks={"n09": {"use": "face", "from_word": "w_0021"},
                                                   "n10": {"use": "face"}})
        holder = next(i["node"] for i in doc["items"] if i["from_word"] <= "w_0021" <= i["to_word"])
        self.assertEqual(item(doc, holder)["choice"]["type"], "face")
        self.assertTrue(any("n10" in x and "not applied" in x for x in doc["warnings"]))
        self.assertTrue(any("follows the word" in x for x in doc["warnings"]))
        self.assertTrue(w)

    def test_a_swap_to_a_clip_not_in_the_library_keeps_the_automatic_choice(self):
        _, doc = run(assets=[CART], picks={"n03": {"use": "asset:project:stock/missing.mp4"}})
        self.assertEqual(item(doc, "n03")["choice"]["asset"], CART.id)
        self.assertTrue(any("missing.mp4" in x for x in doc["warnings"]))


class EngineAndQaTests(unittest.TestCase):
    def test_a_reel_whose_recipe_took_no_footage_window_keeps_the_face(self):
        class NoWindow:
            items = [{"id": V.FOOTAGE_WINDOW, "apply": {}}]
            recipe = {"chosen": [], "left_out": [{"id": V.FOOTAGE_WINDOW, "why": "a calm story reel"}]}

            def chose(self, tid):
                return False

            def allows(self, kind, name):
                return True

            def judge(self, kind, name):
                return "unjudged", 0.0, ""

            def effect_for(self, e):
                return e

        _, doc = run(assets=[CART], engine=NoWindow())
        self.assertEqual(item(doc, "n03")["choice"]["type"], "face")
        self.assertIn("no footage window", item(doc, "n03")["reason"])
        self.assertTrue(any(V.FOOTAGE_WINDOW in x for x in doc["engine"]))

    def test_qa_catches_a_repeated_clip_and_flags_an_uncertain_fit(self):
        _, doc = run(assets=[CART, LAPTOP])
        self.assertTrue(any("uncertain" in w for w in V.check(doc, [CART, LAPTOP])["warnings"]))
        twin = dict(item(doc, "n03"), node="n04")
        doc["items"].append(twin)
        self.assertTrue(any("already plays" in e for e in V.check(doc, [CART, LAPTOP])["errors"]))

    def test_the_review_page_shows_line_pick_runner_up_and_swap(self):
        _, doc = run(assets=[CART, LAPTOP])
        md = V.markdown("spend", doc)
        self.assertIn('- said: "one late night online sale', md)
        self.assertIn("runner-up: `" + LAPTOP.id, md)
        self.assertIn('"use": "asset:' + LAPTOP.id, md)


class TeluguEnglishTests(unittest.TestCase):
    TE = ["మీ phone battery త్వరగా అయిపోతుందా", "రాత్రి మొత్తం wifi scanning on లో ఉంటుంది",
          "settings లో location ఓపెన్ చేసి scanning off చేయండి", "ఇలా చేస్తే battery రోజంతా వస్తుంది",
          "మరిన్ని tips కోసం follow చేయండి"]
    BATTERY = clip("battery-low", ["phone", "battery", "low", "warning"])

    def test_a_telugu_line_matches_footage_through_its_reviewed_english_meaning(self):
        # n04: "ఇలా చేస్తే battery రోజంతా వస్తుంది" (do this and the battery lasts all day)
        _, doc = run(self.TE, assets=[self.BATTERY], edit=lambda ns: reviewed(ns[3], "phone battery full all day"))
        it = item(doc, "n04")
        self.assertEqual(it["candidates"][0]["id"], self.BATTERY.id)
        self.assertEqual(it["concept"]["source"], "meaning")
        # n02 and n03 already carry graphics: restraint still wins, and says so (a third in a row reads as a slideshow)
        self.assertIn("third graphic in a row", it["reason"])

    def test_without_a_reviewed_meaning_one_loanword_is_not_enough(self):
        _, doc = run(self.TE, assets=[self.BATTERY])
        self.assertFalse([i for i in doc["items"] if i["choice"]["type"] == "asset"])
        self.assertIn("one word (battery)", json.dumps(item(doc, "n04")["passed_over"], ensure_ascii=False))


class SecondPassTests(unittest.TestCase):
    """Review pass, 2026-12-19: gaps found after the first build."""

    def test_the_creator_can_accept_an_unsure_pick(self):
        _, doc = run(assets=[CART, LAPTOP], picks={"n03": {"accept": True}})
        it = item(doc, "n03")
        self.assertEqual(it["choice"]["asset"], CART.id)
        self.assertNotIn("fit", it)
        self.assertIn("accepted by the creator", it["accepted"])
        self.assertFalse(any("uncertain" in w for w in V.check(doc, [CART, LAPTOP])["warnings"]))

    def test_a_swap_is_the_creators_choice_and_is_not_flagged(self):
        _, doc = run(assets=[CART, LAPTOP], picks={"n03": {"use": "asset:" + LAPTOP.id}})
        self.assertNotIn("fit", item(doc, "n03"))

    def test_restraint_drops_a_supporting_picture_before_a_core_one(self):
        def it(nid, start, importance, score):
            return {"node": nid, "role": "step", "start": start, "end": start + 2.0, "score": score, "chain": ["x"],
                    "importance": importance, "choice": {"type": "primitive", "name": nid, "template": "t", "data": {}},
                    "reason": "r", "_data": {}}
        items = [it("a", 0, "core", 0.5), it("b", 2, "supporting", 0.9), it("c", 4, "core", 0.6)]
        V._restrain(items, 60.0)
        self.assertEqual([i["choice"]["type"] for i in items], ["primitive", "face", "primitive"])

    def test_a_stage_clip_never_plays_under_the_creators_own_insert(self):
        from reels.plan import visuals_apply as VA

        doc = {"items": [{"node": "n03", "role": "claim", "intent": "none", "from_word": "w_0010", "to_word": "w_0020",
                          "reason": "r", "choice": {"type": "asset", "asset": CART.id, "kind": "broll"}}]}
        plan = {"segments": [{"from_word": "w_0001", "to_word": "w_0040"}],
                "inserts": [{"id": "mine", "template": "stat-split", "from_word": "w_0012", "to_word": "w_0018"}]}
        new, _ = VA.apply(plan, doc)
        self.assertEqual([i["id"] for i in new["inserts"]], ["mine"])
        self.assertNotIn("layout", new["segments"][0])

    def test_stock_falls_back_to_the_next_query_when_the_first_shows_nothing(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "analysis").mkdir()
        (tmp / "brief.yaml").write_text("visuals: {allow_web_media: true}\n", encoding="utf-8")
        (tmp / "analysis" / "visuals.json").write_text(json.dumps({"items": [{"node": "n03", "start": 0, "end": 4}],
            "requests": [{"node": "n03", "kind": "stock_media", "status": "allowed by brief",
                          "queries": ["impulse shopping", "online sale cart"],
                          "concept": {"phrase": "impulse shopping", "words": ["impulse", "shopping", "online", "sale", "cart"]}}]}),
            encoding="utf-8")
        pages = {"impulse shopping": "sunset-beach", "online sale cart": "online-shopping-cart-sale"}
        asked = []

        def api(url, headers):
            q = next(k for k in pages if k.replace(" ", "+") in url)
            asked.append(q)
            return {"videos": [{"id": len(asked), "duration": 9, "url": f"https://www.pexels.com/video/{pages[q]}-{len(asked)}/",
                                "user": {"name": "A"}, "video_files": [{"link": "https://x/a.mp4", "width": 1920, "height": 1080}]}]}
        import os
        from reels.project import Project

        old = os.environ.get("PEXELS_API_KEY")
        os.environ["PEXELS_API_KEY"] = "test"
        try:
            res = F.fetch(Project("t", tmp), providers=("pexels",), get_json=api,
                          download=lambda u, d: d.write_bytes(b"x") or 1, log=lambda *_: None)
        finally:
            os.environ.pop("PEXELS_API_KEY") if old is None else os.environ.__setitem__("PEXELS_API_KEY", old)
        self.assertEqual(asked, ["impulse shopping", "online sale cart"])
        self.assertEqual(len(res["fetched"]), 1)

    def test_the_review_page_names_the_compatibility_fit_and_how_to_accept(self):
        _, doc = run(assets=[CART, LAPTOP])
        doc["items"][2]["compat"] = V.FOOTAGE_WINDOW + ": in this reel's recipe"
        md = V.markdown("spend", doc)
        self.assertIn("- compatibility: " + V.FOOTAGE_WINDOW, md)
        self.assertIn('"accept": true', md)
        self.assertIn(CART.id, V.beat_view("spend", doc))


class OpenItemsTests(unittest.TestCase):
    """The three items left open by the review pass (2026-12-19)."""

    def test_a_clip_freed_by_restraint_goes_to_the_next_idea_that_ranked_it(self):
        items = [
            {"node": "n03", "role": "claim", "start": 0, "end": 4, "score": 1.0, "chain": [], "reason": "dropped",
             "choice": {"type": "face"}, "candidates": [{"id": CART.id, "why": "w"}]},
            {"node": "n04", "role": "claim", "start": 4, "end": 8, "score": 0.0, "chain": [], "reason": "face",
             "choice": {"type": "face"}, "passed_over": [{"id": CART.id, "why": "already shown in this reel"}],
             "_waiting": [{"id": CART.id, "why": "names online, sale (strong)", "level": "strong", "sure": True}]},
            {"node": "n05", "role": "claim", "start": 8, "end": 12, "score": 0.0, "chain": [], "reason": "face",
             "choice": {"type": "face"}}]
        V._reoffer(items, [CART])
        self.assertEqual(items[1]["choice"].get("asset"), CART.id)
        self.assertIn("n03's pick", items[1]["reason"])
        self.assertEqual(items[1]["passed_over"], [])
        self.assertNotIn("fit", items[1])

    def test_a_freed_clip_is_not_pushed_next_to_another_graphic(self):
        items = [{"node": "n03", "role": "step", "start": 0, "end": 4, "score": 1.0, "chain": ["ui_mockup"], "reason": "r",
                  "choice": {"type": "primitive", "name": "ui_mockup"}},
                 {"node": "n04", "role": "claim", "start": 4, "end": 8, "score": 0.0, "chain": [], "reason": "face",
                  "choice": {"type": "face"},
                  "_waiting": [{"id": CART.id, "why": "w", "level": "strong", "sure": True}]}]
        V._reoffer(items, [CART])
        self.assertEqual(items[1]["choice"]["type"], "face")
        self.assertNotIn("_waiting", items[1])

    def test_a_still_shown_clip_is_never_offered_twice(self):
        items = [{"node": "n03", "role": "claim", "start": 0, "end": 4, "score": 1.0, "chain": [], "reason": "r",
                  "choice": {"type": "asset", "asset": CART.id, "kind": "broll"}},
                 {"node": "n04", "role": "claim", "start": 4, "end": 8, "score": 0.0, "chain": [], "reason": "face",
                  "choice": {"type": "face"}, "_waiting": [{"id": CART.id, "why": "w", "level": "strong", "sure": True}]}]
        V._reoffer(items, [CART])
        self.assertEqual(items[1]["choice"]["type"], "face")

    def test_a_tease_stays_on_the_face_and_an_urgent_line_gets_a_graphic_first(self):
        tease = V.story_gate({"id": "n03", "role": "claim", "viewer_effect": "curiosity"})
        self.assertIn("curiosity", tease["no_asset"])
        urgent = V.story_gate({"id": "n04", "role": "claim", "viewer_effect": "urgency"})
        self.assertIn("urgent", urgent["primitive_first"])
        self.assertIsNone(V.story_gate({"id": "n01", "role": "hook", "viewer_effect": "curiosity"})["no_asset"])

    def test_the_answer_keeps_its_picture_before_a_supporting_idea(self):
        def it(nid, start, score, **extra):
            return {"node": nid, "role": "step", "start": start, "end": start + 2.0, "score": score, "chain": ["x"],
                    "choice": {"type": "primitive", "name": nid, "template": "t", "data": {}}, "reason": "r",
                    "_data": {}, **extra}
        items = [it("a", 0, 0.9), it("b", 2, 0.4, delivers=True), it("c", 4, 0.8)]
        V._restrain(items, 60.0)
        self.assertEqual([i["choice"]["type"] for i in items], ["primitive", "primitive", "face"])
        self.assertIn("answers n02", " ".join(V.story_gate(
            {"id": "n05", "role": "claim", "links": [{"type": "answers", "to": "n02"}]})["signals"]))


if __name__ == "__main__":
    unittest.main()
