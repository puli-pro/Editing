"""Technique library (Reference Intelligence v2): validation, retrieval, selection, plan checks, outcomes, extraction."""

import json
import tempfile
import unittest
from pathlib import Path

from reels.refs import techniques as tq
from reels.refs.profile import SIGNALS

REPO = Path(__file__).resolve().parents[1]


def tech(tid, **kw):
    base = {"id": tid, "category": "graphics", "name": tid, "summary": "s", "status": "built", "cost": 1,
            "character": {"energy": 2, "attention": "secondary", "register": []},
            "signals": {"any": ["list_content"]}, "apply": {"insert_template": "checklist"},
            "verify": ["v"], "evidence": [{"source": "ref:x", "kind": "observed", "confidence": 0.6}]}
    base.update(kw)
    return base


class LibraryTests(unittest.TestCase):
    def test_the_library_is_valid(self):
        items = tq.load(REPO)
        errors, _ = tq.validate(items, REPO)
        self.assertEqual(errors, [])
        self.assertGreaterEqual(len(items), 60)
        self.assertEqual({t["category"] for t in items} - set(tq.CATEGORIES), set())

    def test_validator_catches_inaccurate_entries(self):
        bad = [tech("a", signals={"any": ["not_a_signal"]}),
               tech("b", evidence=[]),
               tech("c", apply={"insert_template": "no-such-template"}),
               tech("d", apply={"preset": {"captions.nonexistent_key": "any"}}),
               tech("e", conflicts=["ghost"]),
               tech("f", apply={"moment": "no-such-moment"})]
        errors, _ = tq.validate(bad, REPO)
        text = "\n".join(errors)
        for needle in ("unknown signal", "no evidence", "does not exist", "in no preset", "unknown technique",
                       "not in library/moments.yaml"):
            self.assertIn(needle, text)

    def test_every_signal_has_a_description(self):
        self.assertTrue(all(isinstance(v, str) and v for v in SIGNALS.values()))

    def test_evidence_counts_one_vote_per_source(self):
        t = tech("x", evidence=[{"source": "ref:a", "kind": "observed", "confidence": 0.6},
                                {"source": "ref:a", "kind": "measured", "confidence": 0.7},
                                {"source": "ref:b", "kind": "observed", "confidence": 0.5}])
        self.assertEqual(tq.evidence_weight(t), 1.2)

    def test_search_ranks_by_words_and_profile(self):
        items = tq.load(REPO)
        hits = [t["id"] for _, t in tq.search(items, "secret music")]
        self.assertIn("sound-music-drop-on-secret", hits[:3])
        boosted = tq.search(items, "", category="structure", signals={"list_content": "3"})
        self.assertIn(boosted[0][1]["id"], {"structure-chapter-cards", "structure-section-card-pip",
                                            "structure-breadcrumb", "structure-recap-checklist", "structure-claim-cutaway"})


class SelectTests(unittest.TestCase):
    def test_relevance_rules(self):
        self.assertFalse(tq.relevant(tech("a", signals={"all": ["list_content"]}), {})[0])
        self.assertFalse(tq.relevant(tech("a", avoid=["close_up"]), {"list_content": 1, "close_up": 1})[0])
        self.assertFalse(tq.relevant(tech("a", signals={}), {"list_content": 1})[0])      # generic, not core
        self.assertTrue(tq.relevant(tech("a", signals={}, core=True), {})[0])

    def test_slots_conflicts_requires_budget_and_candidates(self):
        items = [tech("a", slot="s", evidence=[{"source": "ref:1", "kind": "observed", "confidence": 0.9}]),
                 tech("b", slot="s"),
                 tech("c", conflicts=["a"]),
                 tech("d", requires=["b"]),
                 tech("e", requires=["a"]),
                 tech("f", status="candidate"),
                 tech("g", cost=50)]
        r = tq.select(items, {"slug": "t", "duration_s": 30, "signals": {"list_content": "3"}})
        chosen = {c["id"] for c in r["chosen"]}
        why = {x["id"]: x["why"] for x in r["left_out"]}
        self.assertIn("a", chosen)
        self.assertIn("slot", why["b"])
        self.assertIn("conflicts", why["c"])
        self.assertIn("needs one of", why["d"])
        self.assertIn("e", chosen)
        self.assertIn("candidate", why["f"])
        self.assertIn("budget", why["g"])

    def test_recipe_follows_the_video(self):
        items = tq.load(REPO)
        list_reel = {"slug": "l", "duration_s": 45, "signals": {s: "x" for s in (
            "list_content", "number_in_hook", "tutorial_steps", "spoken_levels", "close_up", "flat_light",
            "cool_backdrop", "mixed_language", "lang_telugu", "medium_reel")}}
        story = {"slug": "s", "duration_s": 40, "signals": {s: "x" for s in ("story", "calm_speech", "lang_english",
                                                                             "medium_reel", "wide_shot")}}
        a = {c["id"] for c in tq.select(items, list_reel)["chosen"]}
        b = {c["id"] for c in tq.select(items, story)["chosen"]}
        for want in ("structure-chapter-cards", "graphics-ui-demo", "caption-dock-on-demo", "colour-vignette-flat-light"):
            self.assertIn(want, a)
        self.assertNotIn("structure-chapter-cards", b)
        self.assertNotIn("graphics-ui-demo", b)
        self.assertIn("composition-nothing-on-the-face", b)                 # core craft everywhere
        self.assertNotIn("caption-dock-on-demo", b)                         # needs the demo it leans on


class CompatibilityTests(unittest.TestCase):
    """The Creative Compatibility Engine: footage character, attention, motion consistency, combinations."""

    def test_candidates_excluded_unless_asked(self):
        items = [tech("built"), tech("idea", status="candidate")]
        prof = {"duration_s": 30, "signals": {"list_content": "x"}}
        self.assertNotIn("idea", {c["id"] for c in tq.select(items, prof)["chosen"]})
        self.assertIn("idea", {c["id"] for c in tq.select(items, prof, include_candidates=True)["chosen"]})

    def test_energy_filter_and_motion_consistency(self):
        loud = tech("snap", category="motion", character={"energy": 3, "attention": "secondary", "register": []})
        soft = tech("lean", category="motion", character={"energy": 1, "attention": "ambient", "register": []})
        calm = {"duration_s": 40, "signals": {"list_content": "x", "calm_speech": "x"},
                "direction": {"energy": 1, "registers": ["editorial"]}}
        r = tq.select([loud, soft], calm)
        self.assertEqual([c["id"] for c in r["chosen"]], ["lean"])
        self.assertIn("too loud", {x["id"]: x["why"] for x in r["left_out"]}["snap"])
        loud2 = tech("snap", category="motion", signals={"all": ["list_content"]},
                     character={"energy": 3, "attention": "secondary", "register": []})
        r2 = tq.select([loud2, soft], {"duration_s": 40, "signals": {"list_content": "x"},
                                       "direction": {"energy": 2, "registers": []}})
        self.assertEqual(len(r2["chosen"]), 1)                          # a snap and a lean-in never share a reel

    def test_primary_attention_is_capped_by_length(self):
        items = [tech(f"p{k}", character={"energy": 2, "attention": "primary", "register": []}, cost=0.1)
                 for k in range(5)]
        r = tq.select(items, {"duration_s": 24, "signals": {"list_content": "x"}})
        self.assertEqual(len(r["chosen"]), 2)
        self.assertTrue(any("compete for attention" in x["why"] for x in r["left_out"]))

    def test_demanded_beats_generic_in_a_slot(self):
        generic = tech("board", slot="demo", evidence=[{"source": f"ref:{k}", "kind": "observed", "confidence": 0.9}
                                                       for k in range(4)])
        demanded = tech("demo", slot="demo", signals={"all": ["list_content"]})
        r = tq.select([generic, demanded], {"duration_s": 40, "signals": {"list_content": "x"}})
        self.assertIn("demo", {c["id"] for c in r["chosen"]})

    def test_rated_clash_blocks_a_combination(self):
        a, b = tech("a", cost=0.1), tech("b", cost=0.1)
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            (repo / "library" / "techniques").mkdir(parents=True)
            (repo / "library" / "techniques" / "combinations.json").write_text(json.dumps(
                {"a|b": {"observed": [], "rated_good": 0, "rated_bad": 2}}), encoding="utf-8")
            r = tq.select([a, b], {"duration_s": 40, "signals": {"list_content": "x"}}, repo=repo)
        self.assertEqual(len(r["chosen"]), 1)
        self.assertEqual(r["left_out"][0]["stage"], "complement")

    def test_generalises_beyond_the_training_reel(self):
        """The creator's list reel is in the evidence; an unseen story or cinematic clip must not get its recipe."""
        items = tq.load(REPO)
        listicle = {"hook-number-promise-header", "structure-chapter-cards", "structure-recap-checklist",
                    "graphics-ui-demo", "transition-flash-into-chapter"}
        story = {"duration_s": 23, "signals": {s: "x" for s in ("story", "secret_or_reveal", "fast_speech",
                                                                "wide_shot", "lang_english", "short_reel")}}
        cinematic = {"duration_s": 20, "signals": {s: "x" for s in ("visual_led", "no_face", "calm_footage",
                                                                    "short_reel")}}
        a = {c["id"] for c in tq.select(items, story)["chosen"]}
        b = {c["id"] for c in tq.select(items, cinematic, include_candidates=True)["chosen"]}
        self.assertFalse(a & listicle)
        self.assertFalse(b & listicle)
        self.assertIn("motion-snap-reveal", a)                          # energetic footage: snap, not lean-in
        self.assertNotIn("hook-text-in-first-second", b)                # the picture leads a cinematic reel
        self.assertTrue(b & {"hook-slow-cinematic-reveal", "typography-elegant-serif-minimal", "motion-parallax-push"})


class PlanCheckTests(unittest.TestCase):
    PRESET = {"captions": {"highlight": "keywords", "emphasis_style": "auto"}}

    def test_realised_reads_the_plan(self):
        plan = {"inserts": [{"id": "c1", "template": "chapter-card"}, {"id": "f", "file": "inserts/follow-cta.mov"}],
                "moments": [{"type": "secret"}], "segments": [{"transition": "flash"}]}
        by = {t["id"]: t for t in tq.load(REPO)}
        self.assertTrue(tq.realised(by["structure-chapter-cards"], plan, self.PRESET))
        self.assertTrue(tq.realised(by["graphics-follow-chip"], plan, self.PRESET))
        self.assertTrue(tq.realised(by["motion-moment-lean-in"], plan, self.PRESET))
        self.assertTrue(tq.realised(by["transition-flash-into-chapter"], plan, self.PRESET))
        self.assertTrue(tq.realised(by["caption-serif-accent-latin"], plan, self.PRESET))
        self.assertFalse(tq.realised(by["graphics-ui-demo"], plan, self.PRESET))
        self.assertIsNone(tq.realised(by["composition-nothing-on-the-face"], plan, self.PRESET))

    def test_check_flags_conflicts_double_asks_and_writes_a_checklist(self):
        items = tq.load(REPO)
        plan = {"inserts": [{"id": "a", "template": "chapter-card"}, {"id": "b", "template": "section-card", "pip": True},
                            {"id": "f1", "template": "follow-cta"}, {"id": "f2", "template": "follow-profile"}],
                "segments": []}
        prof = {"duration_s": 40, "signals": {"list_content": "3", "follow_ask": "x", "has_handle": "x"}}
        rep = tq.check(items, plan, self.PRESET, prof, None, {"accent_contrast": 3.2}, 40)
        text = "\n".join(m for _, m in rep["lines"])
        self.assertEqual(rep["verdict"], "FAIL")
        self.assertIn("conflict", text)
        self.assertIn("follow asks", text)
        self.assertIn("accent contrast", text)
        self.assertTrue(any("[structure-chapter-cards]" in c for c in rep["checklist"]))


class OutcomeAndExtractTests(unittest.TestCase):
    def test_outcomes_update_stats(self):
        items = [tech("keep", apply={"insert_template": "checklist"}),
                 tech("drop", apply={"insert_template": "prop-meter"}),
                 tech("add", apply={"insert_template": "prop-tap"})]
        first = ({"inserts": [{"template": "checklist"}, {"template": "prop-meter"}]}, {})
        last = ({"inserts": [{"template": "checklist"}, {"template": "prop-tap"}]}, {})
        with tempfile.TemporaryDirectory() as d:
            change = tq.record_outcomes(items, first, last, Path(d), slug="r1")
            stats = json.loads((Path(d) / "learnings" / "technique_stats.json").read_text(encoding="utf-8"))
        self.assertEqual(change, {"kept": ["keep"], "removed": ["drop"], "added": ["add"]})
        self.assertEqual(stats["drop"]["observed"]["removed"], 1)
        self.assertEqual(stats["keep"]["rated"], {})                      # surviving is not a rating

    def test_kept_alone_is_not_success_and_learning_is_capped(self):
        kept = tech("k")
        kept["_stats"] = {"observed": {"used": 9, "kept": 9}, "rated": {}}
        self.assertEqual(tq.learning_modifier(kept), 0.0)
        loved = tech("x")
        loved["_stats"] = {"observed": {"used": 40}, "rated": {"good": 40}}
        hated = tech("y")
        hated["_stats"] = {"observed": {"removed": 40}, "rated": {"bad": 40}}
        self.assertLessEqual(tq.outcome_score(loved, 4.0), 4.0 * tq.LEARN_CAP + 1e-9)
        self.assertGreaterEqual(tq.outcome_score(hated, 4.0), -4.0 * tq.LEARN_CAP - 1e-9)
        early = tech("e")
        early["_stats"] = {"observed": {}, "rated": {"good": 1}}
        self.assertLess(tq.learning_modifier(early), 0.3)               # one early rating barely moves it

    def test_rating_and_promotion_need_explicit_evaluations(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            (repo / "library" / "techniques").mkdir(parents=True)
            known = {"a", "b", "c"}
            tq.rate("r1", ["a"], [], "good", "clean", ["a", "b"], known, repo=repo)
            tq.rate("r2", ["a"], ["c"], "bad", "busy", ["a", "c"], known, source="review", repo=repo)
            stats = json.loads((repo / "learnings" / "technique_stats.json").read_text(encoding="utf-8"))
            combos = json.loads((repo / "library" / "techniques" / "combinations.json").read_text(encoding="utf-8"))
            log = (repo / "learnings" / "ratings.jsonl").read_text(encoding="utf-8").splitlines()
            with self.assertRaises(ValueError):
                tq.rate("r3", ["ghost"], [], None, "", [], known, repo=repo)
        self.assertEqual(stats["a"]["rated"]["good"], 2)
        self.assertEqual(sorted(stats["a"]["reels"]), ["r1", "r2"])
        self.assertEqual(combos["a|b"]["rated_good"], 1)
        self.assertEqual(combos["a|c"]["rated_bad"], 1)
        self.assertEqual(len(log), 2)
        t = tech("a")
        t["_stats"] = stats["a"]
        self.assertEqual(tq.promotions([t])[0]["advice"], "promote to proven")
        c = tech("c")
        c["_stats"] = {"observed": {"removed": 2}, "rated": {"bad": 1}, "reels": ["r2"]}
        self.assertTrue(tq.promotions([c])[0]["advice"].startswith("review"))

    def test_extract_links_measured_carded_and_queues_unknown_ideas(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            (repo / "refs" / "r1").mkdir(parents=True)
            (repo / "library" / "refs").mkdir(parents=True)
            (repo / "library" / "techniques").mkdir(parents=True)
            (repo / "refs" / "r1" / "measured.json").write_text(json.dumps(
                {"pacing": {"cuts_per_10s": 4.0}, "visual": {"cutaway_share": 0.3}, "palette": []}), encoding="utf-8")
            (repo / "library" / "refs" / "r1.md").write_text(
                "---\nref_id: r1\njudged:\n  typography: {value: {class: condensed caps}, confidence: 0.6, evidence: []}\n"
                "techniques:\n  - {id: linked, at: \"1-2s\", confidence: 0.8, evidence: [\"1.0s\"], reason: \"lands the claim\","
                " with: [partner], applies_when: [list_content, bogus_signal]}\n"
                "  - {id: partner, at: \"1.5s\", confidence: 0.6, evidence: [\"1.5s\"]}\n---\n\n# r1\n\n"
                "What to borrow (one line each, each tied to a field above):\n"
                "- a spinning globe behind the speaker on travel facts\n- tie (technique: linked)\n\nWhat not to borrow:\n- x\n",
                encoding="utf-8")
            items = [tech("measured", measure={"field": "pacing.cuts_per_10s", "op": ">=", "value": 3}),
                     tech("partner"),
                     tech("carded", card_match={"field": "typography", "any": ["condensed"]}),
                     tech("linked"), tech("other", measure={"field": "visual.cutaway_share", "op": ">=", "value": 0.5})]
            r = tq.extract("r1", items, repo)
            ev = json.loads((repo / "library" / "techniques" / "evidence.json").read_text(encoding="utf-8"))
            inbox = (repo / "library" / "techniques" / "inbox.md").read_text(encoding="utf-8")
            combos = json.loads((repo / "library" / "techniques" / "combinations.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(r["matched"]), ["carded", "linked", "measured", "partner"])
        self.assertEqual(ev["linked"][0]["confidence"], 0.8)
        self.assertEqual(ev["linked"][0]["note"], "lands the claim")
        self.assertEqual(ev["linked"][0]["applies_when"], ["list_content"])
        self.assertTrue(any("bogus_signal" in w for w in r["warnings"]))
        rel = {o["relation"] for o in combos["linked|partner"]["observed"]}
        self.assertEqual(rel, {"used together", "same moment"})
        self.assertIn("spinning globe", inbox)
        self.assertNotIn("tie (technique", inbox)


if __name__ == "__main__":
    unittest.main()
