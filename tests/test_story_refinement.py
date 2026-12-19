"""Story understanding refinement (2026-12-19): relationships read in context, drafted sections, pacing from all five
viewer effects, and the two older validation issues (reordered takes, trimmed first words). One regression per
problem the brief named."""
import copy
import unittest

from reels.asr.base import Word
from reels.plan import pacing, story
from reels.plan import story_reading as R
from reels.plan.schema import Resolved
from test_story_understanding import node, seg, words_of
from test_story_validation import STORYTELLING, pace


def draft(sents):
    w = words_of(sents)
    return w, story.draft(w, [seg(w)])


def links(n):
    return [(x["type"], x["to"]) for x in story.links_of(n)]


def by_claim(d, start):
    return next(n for n in d["nodes"] if n["claim"].startswith(start))


class RelationshipTests(unittest.TestCase):
    def test_correction_in_one_breath_becomes_slip_and_fix(self):
        w, d = draft(["use twenty grams actually sorry thirty grams", "mix it into your morning oats",
                      "do this every day for a month"])
        slip, fix = d["nodes"][0], d["nodes"][1]
        self.assertEqual(slip["claim"], "use twenty grams")
        self.assertEqual(links(fix), [("corrects", slip["id"])])
        self.assertEqual(story.validate(d, w, [seg(w)]), [])

    def test_price_slip_is_corrected_and_the_wrong_price_is_marked(self):
        w, d = draft(["this editing course is a great start", "it costs ninety nine dollars sorry forty nine dollars",
                      "it covers everything about reels", "link in my bio"])
        slip = by_claim(d, "it costs ninety nine")
        fix = by_claim(d, "sorry forty nine")
        self.assertEqual(links(fix), [("corrects", slip["id"])])
        self.assertEqual(slip["importance"], "trimmable")              # the wrong price must not reach the screen
        self.assertTrue(any("corrected" in x for x in story.review_notes(d)))

    def test_an_intended_price_change_is_not_a_correction(self):
        _, d = draft(["this course used to cost ninety nine dollars", "now it is only forty nine for this week",
                      "grab it from the link in my bio"])
        self.assertFalse(any(t == "corrects" for n in d["nodes"] for t, _ in links(n)))
        _, d = draft(["it was ninety nine dollars", "sorry i mean it was ninety nine and now it is forty nine",
                      "grab it today"])
        self.assertFalse(any(t == "corrects" for n in d["nodes"] for t, _ in links(n)))

    def test_qualification_and_refinement_are_not_contradictions(self):
        _, d = draft(["cold showers boost your energy", "but only if you do them in the morning",
                      "try it for one week and see", "follow for more"])
        q = d["nodes"][1]
        self.assertEqual(links(q), [("qualifies", "n01")])
        self.assertNotEqual(q["role"], "turn")                         # a limit, not a reveal: no flash
        _, d = draft(["saving money is about cutting costs",
                      "well more precisely it is about cutting the costs you never notice",
                      "subscriptions you forgot are the worst"])
        self.assertEqual(links(d["nodes"][1]), [("refines", "n01")])

    def test_contradiction_still_reads_as_a_turn(self):
        _, d = draft(["most people think working harder is the secret",
                      "but actually working on the right things matters more", "here are three ways to start"])
        self.assertEqual(links(d["nodes"][1]), [("contradicts", "n01")])
        self.assertEqual(d["nodes"][1]["viewer_effect"], "surprise")

    def test_example_explanation_evidence_and_restatement(self):
        _, d = draft(["consistency matters more than intensity",
                      "for example exercising three times a week beats one long session",
                      "because your body adapts to what you repeat",
                      "studies show regular exercisers keep the habit for years",
                      "in other words consistency beats intensity", "follow for the full plan"])
        self.assertEqual(links(d["nodes"][1]), [("exemplifies", "n01")])
        self.assertEqual(links(d["nodes"][2]), [("explains", "n02")])
        self.assertEqual(links(d["nodes"][3])[0][0], "proves")
        self.assertEqual(links(d["nodes"][4])[0][0], "restates")

    def test_semantic_payoff_matches_lost_and_losing(self):
        _, d = draft(STORYTELLING)
        pay = d["nodes"][-1]
        self.assertEqual(pay["role"], "payoff")
        self.assertEqual(links(pay), [("answers", "n01")])
        self.assertEqual(R.stem("lost"), R.stem("losing"))

    def test_no_false_payoff_from_an_early_echo_or_a_step(self):
        _, d = draft(["how i saved money on groceries every week", "i saved money by planning meals on sunday",
                      "first write the list then shop once", "next buy store brands for basics",
                      "it adds up faster than you think", "follow for more"])
        self.assertNotIn("payoff_id", d["nodes"][0])                   # n02 echoes the hook but is too early

    def test_links_stay_valid_after_a_reviewer_merges_the_fix_into_the_slip(self):
        w, d = draft(["use twenty grams actually sorry thirty grams", "mix it into your morning oats",
                      "do this every day for a month"])
        merged = copy.deepcopy(d)
        merged["nodes"][0]["to_word"] = merged["nodes"][1]["to_word"]
        del merged["nodes"][1]
        self.assertEqual(story.validate(merged, w, [seg(w)]), [])


MULTI = ["three phone settings that save your battery every day", "first turn off background refresh for your apps",
         "then lower the screen brightness to half", "your battery will last almost twice as long",
         "next tip is about your bank account and hidden fees", "check your statement for monthly maintenance charges",
         "call the bank and ask them to waive those charges", "most banks remove the fees if you simply ask",
         "follow for more money and phone tips"]
ONE_TOPIC = ["here is how to brew better coffee at home", "start with fresh beans ground right before brewing",
             "use water just off the boil around ninety degrees", "pour slowly in circles so the coffee grounds bloom",
             "wait four minutes then press the plunger down slowly", "the coffee tastes sweeter and far less bitter",
             "save this for your next coffee morning"]


class SectionTests(unittest.TestCase):
    def test_a_new_tutorial_starts_a_section(self):
        _, d = draft(MULTI)
        sec = [n.get("section") for n in d["nodes"]]
        self.assertEqual(len(set(sec)), 2)
        self.assertEqual(sec.index(sec[-1]), 4)                        # "next tip is about your bank account"
        self.assertIn("section", d["nodes"][4]["uncertain"])
        self.assertIn("bank", sec[-1])

    def test_one_topic_with_pauses_and_new_words_is_one_section(self):
        _, d = draft(ONE_TOPIC)
        self.assertFalse(any(n.get("section") for n in d["nodes"]))
        _, d = draft(STORYTELLING)                                       # chapters of one story, not topics
        self.assertFalse(any(n.get("section") for n in d["nodes"]))

    def test_an_ordinal_step_is_not_a_new_topic(self):
        _, d = draft(["this is the hook line for you today", "claim about the money here today and why",
                      "first step open the app now and wait", "second step tap the button there and wait",
                      "proof it works every single time you try", "closing line goes right here for you"])
        self.assertFalse(any(n.get("section") for n in d["nodes"]))

    def test_short_reels_are_never_split(self):
        _, d = draft(MULTI[:2] + MULTI[4:6])
        self.assertFalse(any(n.get("section") for n in d["nodes"]))

    def test_linked_ideas_stay_in_one_section(self):
        nodes = [{"id": f"n{k}", "claim": c, "role": "claim"} for k, c in enumerate(MULTI)]
        nodes[5]["links"] = [{"type": "explains", "to": "n3"}]             # the bank idea explains a battery one
        self.assertIsNone(R.draft_sections(nodes, 40.0))

    def test_the_reviewer_can_rename_or_remove_sections(self):
        w, d = draft(MULTI)
        for n in d["nodes"]:
            n.pop("section")
        self.assertEqual(story.validate(d, w, [seg(w)]), [])


class EffectPacingTests(unittest.TestCase):
    def test_curiosity_holds_the_framing(self):
        out = pace([("hook", {}), ("claim", {"viewer_effect": "curiosity"}), ("proof", {})], n_words=8)
        self.assertEqual(pace([("hook", {}), ("claim", {}), ("proof", {})], n_words=8)[1]["zoom"], 1.16)   # would punch
        self.assertEqual(out[1]["zoom"], 1.0)
        self.assertIn("curiosity", out[1]["reason"])

    def test_reassurance_lands_on_the_open_frame(self):
        out = pace([("hook", {}), ("claim", {}), ("proof", {"viewer_effect": "reassurance"})])
        self.assertEqual(out[2]["zoom"], 1.0)
        out = pace([("hook", {}), ("proof", {"viewer_effect": "reassurance"})], n_words=8)
        self.assertEqual(out[1]["zoom"], 1.0)                           # no punch-in on reassurance (the preset's
        self.assertIn("reassurance", out[1]["reason"])                  # hold limit still wins, as for every idea)

    def test_clarity_glides_calmly_and_urgency_cuts_in(self):
        out = pace([("hook", {}), ("claim", {"viewer_effect": "clarity"}), ("cta", {"viewer_effect": "urgency"})])
        self.assertGreaterEqual(out[1]["ramp_ms"], pacing.CLARITY_GLIDE_MS)
        self.assertEqual(out[1]["ramp_ms"] % round(1000 / pacing.FPS), 0)      # whole frames
        self.assertEqual(out[2]["transition"], "cut")
        self.assertLessEqual(out[2]["ramp_ms"], pacing.GLIDE_MS[1])

    def test_unset_effects_change_nothing(self):
        spec = [("hook", {}), ("claim", {}), ("step", {}), ("proof", {}), ("cta", {})]
        out = pace(spec)
        self.assertFalse(any(r in o["reason"] for o in out for r in ("curiosity", "clarity", "reassurance", "urgency")))

    def test_effects_never_add_framing_changes(self):
        base = [("hook", {}), ("claim", {}), ("proof", {}), ("claim", {}), ("proof", {}), ("cta", {})]
        eff = [("hook", {"viewer_effect": "curiosity"}), ("claim", {"viewer_effect": "curiosity"}),
               ("proof", {"viewer_effect": "reassurance"}), ("claim", {"viewer_effect": "clarity"}),
               ("proof", {"viewer_effect": "reassurance"}), ("cta", {"viewer_effect": "urgency"})]
        self.assertLessEqual(sum(o["changed"] for o in pace(eff)), sum(o["changed"] for o in pace(base)))

    def test_qualification_does_not_punch_in(self):
        out = pace([("hook", {}), ("claim", {}), ("turn", {"links": [{"type": "qualifies", "to": "n2"}],
                                                          "viewer_effect": "clarity"})])
        self.assertNotEqual(out[2]["kind"], "topic")
        self.assertNotEqual(out[2]["transition"], "flash")


def take(src, texts, start_no):
    out, t = [], 0.0
    for k, tok in enumerate(" ".join(texts).split()):
        out.append(Word(f"w_{start_no + k:04d}", tok, round(t, 2), round(t + 0.4, 2), 0.9, "s", src))
        t += 0.45
    return out


class ValidationIssueTests(unittest.TestCase):
    def setUp(self):
        # Take 1 is said first in the recording but plays second in the reel (as in two-tutorials).
        self.t1 = take("t1.mp4", ["if your battery drains fast turn off wifi scanning now"], 1)
        self.t2 = take("t2.mp4", ["here is how to send money from a credit card to any bank account today"], 100)
        self.words = self.t1 + self.t2
        self.segs = [Resolved("a", "t2.mp4", self.t2[0].start, self.t2[-1].end, 1.0, None, [w.id for w in self.t2], "", "", 0),
                     Resolved("b", "t1.mp4", self.t1[0].start, self.t1[-1].end, 1.0, None, [w.id for w in self.t1], "", "", 0)]

    def test_reordered_takes_validate_in_reel_order(self):
        s = {"nodes": [node("n1", "hook", self.t2[0].id, self.t2[-1].id), node("n2", "claim", self.t1[0].id, self.t1[-1].id)]}
        self.assertEqual(story.validate(s, self.words, self.segs), [])
        backwards = {"nodes": list(reversed(copy.deepcopy(s["nodes"])))}
        self.assertTrue(any("overlaps" in e for e in story.validate(backwards, self.words, self.segs)))

    def test_a_fresh_draft_of_a_reordered_reel_validates_and_never_spans_takes(self):
        d = story.draft(self.words, self.segs)
        self.assertEqual(story.validate(d, self.words, self.segs), [])
        src = {w.id: w.source for w in self.words}
        self.assertTrue(all(src[n["from_word"]] == src[n["to_word"]] for n in d["nodes"]))

    def test_trimming_an_ideas_first_word_needs_no_story_edit(self):
        w = words_of(["so this is the real secret", "sleep eight hours every night"])
        s = {"nodes": [node("n1", "hook", "w_0001", "w_0006"), node("n2", "claim", "w_0007", "w_0011")]}
        trimmed = [seg([x for x in w if x.id not in ("w_0001", "w_0011")])]       # first word and last word cut
        self.assertEqual(story.validate(s, w, trimmed), [])
        gone = [seg([x for x in w if x.id <= "w_0006"])]                           # every word of n2 cut
        self.assertTrue(any("every word" in e for e in story.validate(s, w, gone)))


if __name__ == "__main__":
    unittest.main()
