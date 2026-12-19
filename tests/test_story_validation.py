"""Validation pass on the Story Graph (2026-12-19): realistic arguments, edits and reviews, one scenario per test.
Each test states what an editor would expect; a limitation the draft cannot meet is asserted as the honest current
behaviour (marked LIMITATION) so a later improvement shows up as a deliberate test change, not a silent one."""
import copy
import unittest

from reels.learn.corrections import story_diff
from reels.plan import pacing, story
from reels.qa.story import check_hook_payoff, check_story_judgment
from test_story_understanding import node, seg, words_of

EDUCATIONAL = ["most diets fail within the first three months",
               "but actually the diet is rarely the real problem here",
               "studies show eighty percent of people quit because of hunger",
               "for example my client cut sugar and felt starving every night",
               "so the fix is eating more protein at breakfast",
               "follow for the full meal plan next week"]
MOTIVATIONAL = ["nobody is coming to save you and that is good news",
                "because it means you get to decide what happens next",
                "every morning you wake up with a choice to make",
                "you can scroll for an hour or you can move for an hour",
                "nobody is coming to save you so decide today",
                "share this with someone who needs it"]
STORYTELLING = ["three years ago i lost everything i owned in one night",
                "my business partner emptied the account and disappeared",
                "i slept on my brother's couch for six months straight",
                "but that couch is where i wrote my first online course",
                "last month that course made more than the old business ever did",
                "and that is why losing everything was the best thing that happened"]


def draft(sents):
    w = words_of(sents)
    return w, story.draft(w, [seg(w)])


def links(n):
    return [(x["type"], x["to"]) for x in story.links_of(n)]


class RelationshipTests(unittest.TestCase):
    def test_complex_argument_links_belief_turn_and_proof(self):
        w, d = draft(EDUCATIONAL)
        n = d["nodes"]
        self.assertEqual(story.validate(d, w, [seg(w)]), [])
        self.assertEqual(links(n[1]), [("contradicts", "n01")])
        self.assertEqual(links(n[2]), [("proves", "n02")])
        self.assertEqual(links(n[3]), [("exemplifies", "n02")])          # "for example": a case of the turn's point
        self.assertNotIn("role", n[3]["uncertain"])

    def test_self_correction_is_a_correction_not_a_contradiction(self):
        w, d = draft(["you need twenty grams of protein per meal",
                      "actually sorry thirty grams is the right number for most adults",
                      "eat it within an hour of waking up"])
        fix = d["nodes"][1]
        self.assertEqual(links(fix), [("corrects", "n01")])
        self.assertEqual((fix["role"], fix["viewer_effect"]), ("claim", "clarity"))    # no turn, no flash
        self.assertIn("claim", d["nodes"][0]["uncertain"])             # the hook holds the slip: review its value
        self.assertEqual(story.validate(d, w, [seg(w)]), [])

    def test_refinement_is_not_called_a_contradiction(self):
        w, d = draft(["saving money is about cutting costs",
                      "well more precisely it is about cutting the costs you never notice",
                      "subscriptions you forgot you signed up for are the worst"])
        self.assertFalse(any(t == "contradicts" for n in d["nodes"] for t, _ in links(n)))

    def test_promise_and_delivery_pay_the_hook(self):
        w, d = draft(["i will show you how i doubled my sales in one week",
                      "first i stopped posting every single day",
                      "then i started answering every comment personally",
                      "that is how i doubled my sales in one week",
                      "comment sales and i will send you the checklist"])
        pay = next(n for n in d["nodes"] if n["role"] == "payoff")
        self.assertEqual(links(pay), [("delivers", "n01")])            # the hook promised to show it
        self.assertEqual(d["nodes"][0]["payoff_id"], pay["id"])
        self.assertEqual([f.level for f in check_hook_payoff(d)], ["pass"])

    def test_links_survive_merge_and_split_or_fail_loudly(self):
        w = words_of(["a b c", "d e f", "g h i", "j k l"])
        base = {"nodes": [node("n1", "hook", "w_0001", "w_0003", payoff_id="n4"), node("n2", "claim", "w_0004", "w_0006"),
                          node("n3", "proof", "w_0007", "w_0009", links=[{"type": "proves", "to": "n2"}]),
                          node("n4", "payoff", "w_0010", "w_0012", links=[{"type": "answers", "to": "n1"}])]}
        ok = lambda s: story.validate(s, w, [seg(w)])                               # noqa: E731
        merged = copy.deepcopy(base)                                               # proof folded into its claim
        merged["nodes"][1]["to_word"] = "w_0009"
        del merged["nodes"][2]
        self.assertEqual(ok(merged), [])
        split = copy.deepcopy(base)                                                # claim split in two, ids kept
        split["nodes"][1]["to_word"] = "w_0005"
        split["nodes"].insert(2, node("n2b", "claim", "w_0006", "w_0006"))
        self.assertEqual(ok(split), [])
        orphan = copy.deepcopy(base)                                               # merged away the idea a link names
        orphan["nodes"][1]["to_word"] = "w_0009"
        del orphan["nodes"][1 + 1]
        orphan["nodes"].append(node("n5", "claim", "w_0013", "w_0013", links=[{"type": "explains", "to": "n3"}]))
        self.assertTrue(any("dangling" in e for e in story.validate(orphan, words_of(["a b c", "d e f", "g h i", "j k l", "m"]),
                                                                     None)))
        lost_payoff = copy.deepcopy(base)                                          # merged away the hook's payoff
        lost_payoff["nodes"][2]["to_word"] = "w_0012"
        del lost_payoff["nodes"][3]
        self.assertTrue(any("payoff_id" in e for e in ok(lost_payoff)))


class CoreProtectionTests(unittest.TestCase):
    TEXT = "so um basically the real secret is you know sleeping eight hours every single night"

    def setUp(self):
        self.w = words_of([self.TEXT])
        # Starts at "the" so trimming the opening fillers keeps the idea's first word (that rule predates this pass).
        self.s = {"nodes": [node("n1", "turn", "w_0004", self.w[-1].id, emphasis=["w_0006"])]}

    def keep_without(self, cut):
        kept = [x for x in self.w if x.id not in cut]
        return [e for e in story.validate(self.s, self.w, [seg(kept)]) if "core idea" in e]

    def test_trimming_fillers_and_tightening_is_allowed(self):
        self.assertEqual(self.keep_without({"w_0001", "w_0002", "w_0003", "w_0008", "w_0009"}), [])   # so um basically, you know
        self.assertEqual(self.keep_without({"w_0008", "w_0009", "w_0013", "w_0014"}), [])             # also "every single"

    def test_cutting_the_meaning_is_caught_even_when_most_words_stay(self):
        self.assertTrue(self.keep_without({"w_0010", "w_0011", "w_0012"}))                             # sleeping eight hours

    def test_the_emphasis_word_must_stay(self):
        self.assertTrue(any("emphasis" in e for e in self.keep_without({"w_0006"})))                   # "secret"

    def test_supporting_ideas_can_be_shortened_freely(self):
        self.s["nodes"][0].update(role="claim", importance="supporting")
        self.assertEqual(self.keep_without({"w_0010", "w_0011", "w_0012"}), [])

    def test_paraphrase_lives_in_the_claim_not_the_words(self):
        # A rewritten claim (the reviewer's paraphrase) never touches the spoken words or the check.
        self.s["nodes"][0]["claim"] = "sleep, not effort, is the real secret"
        self.assertEqual(self.keep_without({"w_0001", "w_0002", "w_0003"}), [])


def pace(spec, n_words=14):
    w = words_of([" ".join(f"x{i}" for i in range(n_words))] * len(spec), gap=0.0)
    segs = [seg(w[i:i + n_words], f"s{i // n_words}") for i in range(0, len(spec) * n_words, n_words)]
    nodes = [node(f"n{i + 1}", r, w[i * n_words].id, w[i * n_words + n_words - 1].id, **kw) for i, (r, kw) in enumerate(spec)]
    return pacing.plan(segs, w, {"nodes": nodes}, None)["segments"]


class ViewerEffectPacingTests(unittest.TestCase):
    def test_surprise_flashes_but_never_back_to_back(self):
        out = pace([("hook", {}), ("claim", {"viewer_effect": "surprise"}), ("proof", {"viewer_effect": "surprise"}),
                    ("payoff", {"viewer_effect": "surprise"}), ("cta", {})], n_words=5)          # ~2 s ideas
        self.assertEqual([o["transition"] for o in out].count("flash"), 1)

    def test_effects_other_than_surprise_never_add_motion(self):
        calm = pace([("hook", {}), ("claim", {"viewer_effect": "curiosity"}), ("claim", {"viewer_effect": "clarity"}),
                     ("proof", {"viewer_effect": "reassurance"}), ("cta", {"viewer_effect": "urgency"})])
        plain = pace([("hook", {}), ("claim", {}), ("claim", {}), ("proof", {}), ("cta", {})])
        self.assertLessEqual(sum(o["changed"] for o in calm), sum(o["changed"] for o in plain))
        self.assertNotIn("flash", [o["transition"] for o in calm])

    def test_punch_ins_respect_the_dwell_on_short_ideas(self):
        out = pace([("hook", {}), ("turn", {}), ("turn", {}), ("turn", {}), ("claim", {}), ("cta", {})], n_words=5)
        self.assertLessEqual(sum(o["changed"] for o in out), 2)


class SectionTests(unittest.TestCase):
    def test_section_change_is_a_topic_shift_and_restatement_inside_is_not(self):
        out = pace([("hook", {}), ("claim", {"section": "sleep"}), ("proof", {"section": "sleep"}),
                    ("claim", {"section": "sleep", "links": [{"type": "restates", "to": "n2"}]}),
                    ("claim", {"section": "money"}), ("cta", {})])
        self.assertNotEqual(out[3]["kind"], "topic")                  # restates n2 two ideas back: not a new idea
        self.assertEqual(out[4]["kind"], "topic")
        self.assertIn("new section", out[4]["reason"])

    def test_a_callback_into_another_section_still_shifts(self):
        out = pace([("hook", {}), ("claim", {"section": "sleep"}), ("claim", {"section": "money"}),
                    ("claim", {"section": "sleep", "links": [{"type": "restates", "to": "n2"}]})])
        self.assertEqual(out[3]["kind"], "topic")                     # back to sleep: the section changed


class UncertaintyTests(unittest.TestCase):
    def test_review_resolves_or_keeps_uncertainty_on_purpose(self):
        w, d = draft(EDUCATIONAL)
        unsure = {n["id"]: n["uncertain"] for n in d["nodes"] if n.get("uncertain")}
        self.assertTrue(unsure)
        reviewed = copy.deepcopy(d)
        reviewed["status"] = "reviewed"
        for n in reviewed["nodes"]:
            n.pop("uncertain", None)
        reviewed["nodes"][3].update(role="claim", links=[{"type": "explains", "to": "n03"}], uncertain=["links"])
        self.assertEqual(story.validate(reviewed, w, [seg(w)]), [])
        self.assertEqual(check_story_judgment(reviewed)[0].level, "pass")    # kept on purpose: counted, not nagged
        self.assertEqual(check_story_judgment(reviewed)[0].data["uncertain"], 1)
        self.assertEqual(check_story_judgment(d), [])                         # a draft is not judged by QA


class LearningTests(unittest.TestCase):
    def test_corrections_are_traceable_and_never_touch_inputs(self):
        w, d = draft(STORYTELLING)
        reviewed = copy.deepcopy(d)
        reviewed["status"] = "reviewed"
        r = reviewed["nodes"]
        r[1]["to_word"] = r[2]["to_word"]                                     # merge: the loss in one idea
        del r[2]
        r[0].update(role="hook", viewer_effect="curiosity", open_loop_id="n06")
        r[2].update(links=[{"type": "contradicts", "to": "n02"}])
        r[-1]["claim"] = "losing everything led to something better"
        before_words = copy.deepcopy([x.__dict__ for x in w])
        snapshot = (copy.deepcopy(d), copy.deepcopy(reviewed))
        diff = story_diff(d, reviewed)
        kinds = {x["kind"] for x in diff}
        self.assertIn("story_merged", kinds)
        self.assertIn("story_claim_rewritten", kinds)
        self.assertTrue(all(x["from_word"].startswith("w_") for x in diff if "from_word" in x))   # by transcript word
        self.assertEqual((d, reviewed), snapshot)                            # inputs unchanged
        self.assertEqual([x.__dict__ for x in w], before_words)               # the transcript is never edited


if __name__ == "__main__":
    unittest.main()
