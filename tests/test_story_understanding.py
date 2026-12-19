"""Story understanding (2026-12-19): typed links, importance, viewer effect, sections and uncertainty inside the one
Story Graph, and the planners, QA and learning that read them. Transcripts are the kinds of talking heads reels edits."""
import copy
import unittest

from reels.asr.base import Word
from reels.learn.corrections import candidate_lessons, story_diff
from reels.plan import pacing, story
from reels.plan.qa_feedback import LEVERS
from reels.plan.schema import Resolved
from reels.qa.story import check_hook_payoff, check_story_judgment


def words_of(sentences, gap=0.5):
    out, t = [], 0.0
    for sent in sentences:
        for tok in sent.split():
            out.append(Word(f"w_{len(out) + 1:04d}", tok, round(t, 2), round(t + 0.4, 2), 0.9, "s_001", "a.mp4"))
            t += 0.45
        t += gap
    return out


def seg(words, sid="a"):
    return Resolved(sid, "a.mp4", words[0].start, words[-1].end, 1.0, None, [w.id for w in words], "", "", 0)


def node(nid, role, a, z, **k):
    return {"id": nid, "role": role, "from_word": a, "to_word": z, "emphasis": [], **k}


# The belief -> contradiction -> promise opening from the brief, said slowly enough for three ideas.
CONTRAST = ["most people honestly think that working harder is the secret to success",
            "but actually working on the right things matters much more than effort",
            "let me explain the three principles behind this idea today"]
# A tutorial with a restatement: the fourth idea says the second one again.
TUTORIAL = ["this one setting doubles your phone battery life",
            "open settings and turn off background refresh for apps",
            "then set the screen timeout to thirty seconds",
            "remember turn off background refresh for apps first",
            "follow for more phone tips every week"]
# Telugu-English mix: the cue words are English loanwords inside Telugu speech.
MIXED = ["ee chinna trick tho mee bill sagam taggutundi",
         "but actually chala mandi ee setting chudaru",
         "mee app lo settings open cheyandi"]


class DraftUnderstandingTests(unittest.TestCase):
    def test_belief_then_contradiction_is_linked_not_just_labelled(self):
        w = words_of(CONTRAST)
        s = story.draft(w, [seg(w)])
        self.assertEqual(story.validate(s, w, [seg(w)]), [])
        n1, n2, n3 = s["nodes"]
        self.assertEqual((n1["role"], n2["role"]), ("hook", "turn"))
        self.assertIn({"type": "contradicts", "to": n1["id"]}, [{k: x[k] for k in ("type", "to")} for x in n2["links"]])
        self.assertEqual((story.viewer_effect_of(n1), story.viewer_effect_of(n2)), ("curiosity", "surprise"))
        self.assertEqual(story.importance_of(n2), "core")                # the turn is the point: never trimmed
        # The promise of three principles has no cue word the draft can read: it says so instead of inventing a role.
        self.assertIn("role", n3.get("uncertain", []))
        self.assertIn("links", n2["uncertain"])                          # a cue word is a guess until reviewed

    def test_restatement_is_found_and_marked_trimmable(self):
        w = words_of(TUTORIAL)
        s = story.draft(w, [seg(w)])
        restate = [n for n in s["nodes"] if any(x["type"] == "restates" for x in story.links_of(n))]
        self.assertEqual(len(restate), 1)
        self.assertEqual(restate[0]["importance"], "trimmable")
        self.assertIn("importance", restate[0]["uncertain"])
        self.assertTrue(any("trimmable" in x for x in story.review_notes(s)))
        self.assertEqual(s["nodes"][-1]["importance"], "core")            # the cta

    def test_mixed_language_turn_reads_the_loanword_cue(self):
        w = words_of(MIXED)
        s = story.draft(w, [seg(w)])
        self.assertEqual(story.validate(s, w, [seg(w)]), [])
        turn = next(n for n in s["nodes"] if n["role"] == "turn")
        self.assertEqual(story.links_of(turn)[0]["type"], "contradicts")

    def test_brief_must_keep_and_cta_become_core(self):
        w = words_of(TUTORIAL)
        s = story.apply_brief(story.draft(w, [seg(w)]), {"must_keep": ["set the screen timeout to thirty seconds"]})
        keep = next(n for n in s["nodes"] if n.get("must_keep"))
        self.assertEqual(keep["importance"], "core")

    def test_brief_cta_settles_the_drafts_doubts(self):
        w = words_of(["this one habit changed my mornings", "i wake up and drink water first thing",
                      "it keeps me sharp until lunch every day", "you should really give it a try tomorrow"])
        d = story.draft(w, [seg(w)])
        self.assertIn("role", d["nodes"][-1].get("uncertain", []))     # no cue word: the draft guessed claim
        s = story.apply_brief(d, {"call_to_action": "give it a try tomorrow"})
        cta = s["nodes"][-1]
        self.assertEqual((cta["role"], cta["importance"], cta["viewer_effect"]), ("cta", "core", "urgency"))
        self.assertNotIn("role", cta.get("uncertain", []))
        self.assertEqual(story.validate(s, w, [seg(w)]), [])


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.w = words_of(["a b c", "d e f", "g h i", "j k l"])
        self.segs = [seg(self.w)]
        self.base = {"nodes": [node("n1", "hook", "w_0001", "w_0003"), node("n2", "claim", "w_0004", "w_0006"),
                               node("n3", "proof", "w_0007", "w_0009"), node("n4", "claim", "w_0010", "w_0012")]}

    def check(self, mod):
        s = copy.deepcopy(self.base)
        mod(s["nodes"])
        return story.validate(s, self.w, self.segs)

    def test_old_graphs_without_the_new_fields_stay_valid(self):
        self.assertEqual(story.validate(self.base, self.w, self.segs), [])
        self.assertEqual(story.importance_of(self.base["nodes"][1]), "supporting")

    def test_links_must_point_back_to_a_real_node(self):
        self.assertEqual(self.check(lambda n: n[2].update(links=[{"type": "proves", "to": "n2"}])), [])
        self.assertTrue(any("dangling" in e for e in self.check(lambda n: n[2].update(links=[{"type": "proves", "to": "n9"}]))))
        self.assertTrue(any("forward" in e for e in self.check(lambda n: n[1].update(links=[{"type": "explains", "to": "n3"}]))))
        self.assertTrue(any("needs a type" in e for e in self.check(lambda n: n[2].update(links=[{"type": "loves", "to": "n2"}]))))

    def test_contradictory_links_are_caught(self):
        errs = self.check(lambda n: n[3].update(links=[{"type": "restates", "to": "n2"}, {"type": "contradicts", "to": "n2"}]))
        self.assertTrue(any("cannot be both" in e for e in errs))

    def test_trimmable_cannot_drop_what_the_story_needs(self):
        self.assertTrue(any("hook" in e for e in self.check(lambda n: n[0].update(importance="trimmable"))))
        self.assertTrue(any("depends on it" in e for e in self.check(
            lambda n: (n[1].update(importance="trimmable"), n[2].update(links=[{"type": "proves", "to": "n2"}])))))
        self.assertTrue(any("must_keep" in e for e in self.check(lambda n: n[1].update(importance="trimmable", must_keep=True))))
        self.assertTrue(any("pays the hook" in e for e in self.check(
            lambda n: (n[0].update(payoff_id="n3"), n[2].update(importance="trimmable")))))

    def test_a_core_idea_cut_from_the_reel_is_an_error(self):
        segs = [seg(self.w[:7] + self.w[9:])]                        # cuts w_0008, w_0009 out of the proof
        s = copy.deepcopy(self.base)
        self.assertFalse(any("core idea" in e for e in story.validate(s, self.w, segs)))   # supporting: allowed
        s["nodes"][2]["importance"] = "core"
        self.assertTrue(any("core idea" in e for e in story.validate(s, self.w, segs)))

    def test_field_values_are_checked(self):
        self.assertTrue(any("importance" in e for e in self.check(lambda n: n[1].update(importance="vital"))))
        self.assertTrue(any("viewer_effect" in e for e in self.check(lambda n: n[1].update(viewer_effect="joy"))))
        self.assertTrue(any("uncertain" in e for e in self.check(lambda n: n[1].update(uncertain=["vibes"]))))
        self.assertTrue(any("section" in e for e in self.check(lambda n: n[1].update(section=" "))))


class DownstreamTests(unittest.TestCase):
    def test_pacing_reads_sections_restatements_and_surprise(self):
        n = 14                                                          # ~6.3 s an idea: longer than the dwell
        w = words_of([" ".join(f"x{k}" for k in range(n))] * 4, gap=0.0)
        segs = [seg(w[i:i + n], f"s{i // n}") for i in range(0, 4 * n, n)]
        span = lambda k: (w[k * n].id, w[k * n + n - 1].id)            # noqa: E731
        nodes = [node("n1", "hook", *span(0)), node("n2", "claim", *span(1), section="sleep"),
                 node("n3", "claim", *span(2), section="money"),
                 node("n4", "proof", *span(3), links=[{"type": "restates", "to": "n3"}], viewer_effect="surprise")]
        out = pacing.plan(segs, w, {"nodes": nodes}, None)["segments"]
        self.assertEqual(out[2]["kind"], "topic")                       # claim -> claim, but a new section
        self.assertIn("section", out[2]["reason"])
        self.assertNotEqual(out[3]["kind"], "topic")                    # a restatement is not a new idea
        self.assertEqual(out[3]["transition"], "flash")                 # a surprise lands with a flash, not only turns
        plain = pacing.plan(segs, w, {"nodes": [{k: v for k, v in x.items() if k != "section"} for x in nodes]},
                            None)["segments"]
        self.assertNotEqual(plain[2]["kind"], "topic")                  # without sections: same role, no shift

    def test_one_unnamed_section_is_not_a_topic_shift(self):
        n = 14
        w = words_of([" ".join(f"x{k}" for k in range(n))] * 3, gap=0.0)
        segs = [seg(w[i:i + n], f"s{i // n}") for i in range(0, 3 * n, n)]
        span = lambda k: (w[k * n].id, w[k * n + n - 1].id)            # noqa: E731
        nodes = [node("n1", "hook", *span(0)), node("n2", "claim", *span(1)), node("n3", "claim", *span(2), section="money")]
        out = pacing.plan(segs, w, {"nodes": nodes}, None)["segments"]
        self.assertNotEqual(out[2]["kind"], "topic")

    def test_hook_paid_by_an_answers_link(self):
        nodes = [node("n1", "hook", "w_0001", "w_0003", hook_formula="curiosity_gap", open_loop_id="n2"),
                 node("n2", "claim", "w_0004", "w_0006"),
                 node("n3", "payoff", "w_0007", "w_0009", links=[{"type": "answers", "to": "n1"}])]
        found = check_hook_payoff({"nodes": nodes})
        self.assertEqual([f.level for f in found], ["pass"])

    def test_qa_asks_for_open_story_calls_only_when_reviewed(self):
        trim = node("n2", "claim", "w_0004", "w_0006", importance="trimmable", links=[{"type": "restates", "to": "n1"}])
        s = {"status": "draft", "nodes": [node("n1", "hook", "w_0001", "w_0003", uncertain=["links"]), trim]}
        self.assertEqual(check_story_judgment(s), [])
        s["status"] = "reviewed"
        self.assertEqual(check_story_judgment(s)[0].level, "warn")          # a restatement still in the reel
        s["nodes"].pop()
        found = check_story_judgment(s)[0]
        self.assertEqual(found.level, "pass")       # a field left uncertain after review is a record, not a nag
        self.assertEqual(found.data["uncertain"], 1)
        self.assertEqual(LEVERS["story judgment"], "claude")


class LearningTests(unittest.TestCase):
    def test_review_corrections_are_recorded_by_transcript_word(self):
        w = words_of(CONTRAST)
        drafted = story.draft(w, [seg(w)])
        reviewed = copy.deepcopy(drafted)
        reviewed["status"] = "reviewed"
        n3 = reviewed["nodes"][2]
        n3.update(role="setup", viewer_effect="curiosity", claim="three principles explain the argument")
        n3["links"] = [{"type": "explains", "to": "n02"}]
        n3.pop("uncertain", None)
        kinds = {x["kind"] for x in story_diff(drafted, reviewed)}
        self.assertTrue({"story_role_changed", "story_viewer_effect_changed", "story_link_added",
                         "story_claim_rewritten"} <= kinds)
        self.assertEqual(story_diff(drafted, {**drafted, "status": "draft"}), [])     # nothing until reviewed
        merged = copy.deepcopy(reviewed)
        merged["nodes"][1]["to_word"] = merged["nodes"][2]["to_word"]
        del merged["nodes"][2]
        self.assertIn("story_merged", {x["kind"] for x in story_diff(drafted, merged)})
        trimmed = copy.deepcopy(reviewed)
        del trimmed["nodes"][2]                                         # its words cut from the reel
        self.assertIn("story_removed", {x["kind"] for x in story_diff(drafted, trimmed)})
        lessons = candidate_lessons({"changes": [], "qa_patches": [], "word_fixes": [],
                                     "story_corrections": story_diff(drafted, reviewed)})
        self.assertTrue(any("claim->setup" in x for x in lessons))


if __name__ == "__main__":
    unittest.main()
