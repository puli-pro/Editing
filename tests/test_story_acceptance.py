"""Objective 1 acceptance checks (2026-12-19), set by the creator before merging:
1. correction safety: a slip's value is never presented as fact, also when the fix comes in the next sentence or a
   few ideas later;
2. sections: a single-topic reel with a hook-like question or example in the middle stays one section;
3. pacing: adjacent ideas with different viewer effects never conflict."""
import itertools
import unittest

from reels.plan import caption_impact, pacing, story
from reels.plan import visuals as V
from reels.plan.story import VIEWER_EFFECTS
from reels.qa.story import check_slips_shown
from test_story_understanding import seg, words_of
from test_story_validation import pace


def draft(sents):
    w = words_of(sents)
    return w, story.draft(w, [seg(w)])


def links(n):
    return [(x["type"], x["to"]) for x in story.links_of(n)]


def by_claim(d, start):
    return next(n for n in d["nodes"] if n["claim"].startswith(start))


def span_words(w, n):
    return [x for x in w if n["from_word"] <= x.id <= n["to_word"]]


PRICE_NEXT = ["this editing course is a great start", "it costs 99 dollars", "sorry i mean 49 dollars",
              "it covers everything about reels", "link in my bio"]
PRICE_BREATH = ["this editing course is a great start", "it costs ninety nine dollars sorry forty nine dollars",
                "it covers everything about reels", "link in my bio"]
SALT_LATE = ["here is my simple brine for juicy chicken", "mix 20 grams of salt into the water",
             "stir it for one full minute", "oh sorry that should be 30 grams of salt", "then let it rest overnight",
             "follow for more"]


class CorrectionSafetyTests(unittest.TestCase):
    def test_the_fix_in_the_next_sentence_finds_its_slip(self):
        _, d = draft(PRICE_NEXT)
        slip, fix = by_claim(d, "it costs 99"), by_claim(d, "sorry i mean 49")
        self.assertEqual(links(fix), [("corrects", slip["id"])])
        self.assertEqual(slip["importance"], "trimmable")

    def test_a_late_fix_reaches_back_to_the_same_thing_not_the_idea_before(self):
        _, d = draft(SALT_LATE)
        slip, stir, fix = by_claim(d, "mix 20"), by_claim(d, "stir it"), by_claim(d, "oh sorry")
        self.assertEqual(links(fix), [("corrects", slip["id"])])
        self.assertNotEqual(stir.get("importance"), "trimmable")      # a different number alone is not a slip
        self.assertNotEqual(fix["role"], "payoff")                    # a fix never pays the hook

    def test_a_bare_fix_corrects_only_the_value_just_said(self):
        _, d = draft(["this editing course is a great start", "it costs 99 dollars", "sorry 49",
                      "link in my bio"])
        self.assertEqual(links(by_claim(d, "sorry 49")), [("corrects", by_claim(d, "it costs")["id"])])
        _, d = draft(["this editing course is a great start", "it covers everything about reels", "sorry 49",
                      "link in my bio"])
        self.assertFalse(any(t == "corrects" for n in d["nodes"] for t, _ in links(n)))

    def test_captions_never_emphasise_a_slip(self):
        for sents, wrong in ((PRICE_NEXT, {"99"}), (PRICE_BREATH, {"ninety"}), (SALT_LATE, {"20"})):
            w, d = draft(sents)
            picks = caption_impact.plan(w, [seg(w)], {}, (), d)["picks"]
            inside = story.in_slip(d)
            self.assertFalse([p for p in picks if inside(p["id"])], sents[1])
            self.assertFalse({p["text"] for p in picks} & wrong, sents[1])

    def test_no_picture_or_large_word_is_built_from_a_slip(self):
        for sents in (PRICE_NEXT, PRICE_BREATH, SALT_LATE):
            w, d = draft(sents)
            doc = V.plan(w, [seg(w)], {}, (), d)
            slips = story.superseded(d)
            for it in doc["items"]:
                if it["node"] in slips and it["role"] not in ("hook", "cta"):
                    self.assertEqual(it["choice"]["type"], "face", it)
                    self.assertIn("corrected by", it["reason"])
            inside = story.in_slip(d)
            self.assertFalse([m for m in doc["wordplay"] if inside(m["from_word"])])

    def test_qa_fails_a_slip_put_back_on_screen_by_hand(self):
        w, d = draft(PRICE_NEXT)
        slip = by_claim(d, "it costs 99")
        wrong = next(x.id for x in span_words(w, slip) if x.text == "99")
        plan = {"captions": {"emphasis": [wrong]},
                "inserts": [{"id": "price", "from_word": slip["from_word"], "to_word": slip["to_word"]}]}
        found = check_slips_shown(d, plan)
        self.assertEqual(found[0].level, "fail")
        fixed = by_claim(d, "sorry i mean 49")
        ok = {"captions": {"emphasis": [next(x.id for x in span_words(w, fixed) if x.text == "49")]},
              "inserts": [{"id": "price", "from_word": fixed["from_word"], "to_word": fixed["to_word"]}]}
        self.assertEqual(check_slips_shown(d, ok)[0].level, "pass")
        self.assertEqual(check_slips_shown({"nodes": []}, plan), [])

    def test_an_intended_change_is_still_shown(self):
        w, d = draft(["this course used to cost 99 dollars", "now it is only 49 dollars for this week",
                      "grab it from the link in my bio"])
        self.assertEqual(story.superseded(d), {})
        self.assertIn("49", {p["text"] for p in caption_impact.plan(w, [seg(w)], {}, (), d)["picks"]})


ONE_TOPIC = {
    "a did-you-know example": [
        "want to save ten thousand rupees this year without earning more",
        "the trick is to track every small expense you make each day",
        "write each expense in a notes app the moment you pay",
        "at the end of the week add up all the small expenses",
        "did you know a daily coffee costs you thirty thousand rupees a year",
        "that single habit is the kind of expense this tracking catches",
        "so track every expense for one month and cut the worst three",
        "follow for more money tips"],
    "a what-if example": [
        "here's how to remember anything you study in half the time",
        "the method is called spaced repetition and it works with flash cards",
        "you review each card right before you are about to forget it",
        "what if you could learn a whole language vocabulary in three months",
        "a friend used flash cards every morning and learned two thousand words",
        "so make your cards tonight and review them on a schedule",
        "the schedule is one day three days then a week",
        "follow for more study tips"],
    "a why question": [
        "this one habit fixed my sleep in a week",
        "i stopped looking at my phone one hour before bed",
        "why does that work so well for your sleep",
        "phone light tells your brain it is still daytime outside",
        "so your body delays the hormone that makes you sleepy",
        "put the phone in another room and read a paper book instead",
        "within a week falling asleep took ten minutes for me",
        "follow for more sleep tips"],
}


class SingleTopicSectionTests(unittest.TestCase):
    def test_a_hook_like_question_inside_one_topic_starts_no_section(self):
        for name, sents in ONE_TOPIC.items():
            _, d = draft(sents)
            self.assertEqual({n.get("section") for n in d["nodes"]}, {None}, name)

    def test_a_real_second_topic_opened_like_a_hook_still_splits(self):
        _, d = draft(["this trick moves money from your credit card to any bank",
                      "open the payment app and tap pay on credit",
                      "enter the amount you want to send to the bank",
                      "choose the bank and add the account details",
                      "confirm with your card and the transfer is complete",
                      "if your phone battery drains fast try this",
                      "turn off wifi scanning and bluetooth scanning in location settings",
                      "those scans keep running in the background all day",
                      "follow for more phone tips"])
        names = [n.get("section") for n in d["nodes"]]
        self.assertEqual(len(set(names)), 2, names)
        self.assertEqual(names.index(names[-1]), 5)                    # the battery question opens the new part


class AdjacentEffectTests(unittest.TestCase):
    """Every ordered pair (and a sample of runs of three) of the five effects, on short and long ideas."""
    EFFECTS = sorted(VIEWER_EFFECTS)

    def _check(self, out, spec):
        for k, o in enumerate(out):
            eff = spec[k][1].get("viewer_effect")
            self.assertIn(o["transition"], ("open", "ease", "cut", "flash"))
            lo, hi = min(pacing.GLIDE_MS), max(*pacing.GLIDE_MS, pacing.CLARITY_GLIDE_MS)
            self.assertTrue(lo <= o["ramp_ms"] <= hi, o)
            if eff == "clarity":
                self.assertGreaterEqual(o["ramp_ms"], pacing.CLARITY_GLIDE_MS)
            if eff == "urgency":
                self.assertLessEqual(o["ramp_ms"], pacing.GLIDE_MS[1])
            # One reason per decision: an urgency cut and a surprise flash never land on the same boundary.
            self.assertFalse("urgency" in o["reason"] and o["transition"] == "flash", o)

    def test_every_pair_of_effects_side_by_side(self):
        for n_words in (5, 8, 14):
            for a, b in itertools.product(self.EFFECTS, repeat=2):
                spec = [("hook", {}), ("claim", {"viewer_effect": a}), ("proof", {"viewer_effect": b}),
                        ("claim", {})]
                out = pace(spec, n_words=n_words)
                self._check(out, spec)
                plain = pace([(r, {}) for r, _ in spec], n_words=n_words)
                extra = sum(o["changed"] for o in out) - sum(o["changed"] for o in plain)
                self.assertLessEqual(extra, 0, (n_words, a, b))            # no effect adds a framing change
                self.assertEqual(out, pace(spec, n_words=n_words))      # deterministic

    def test_runs_of_three_effects(self):
        for trio in itertools.product(self.EFFECTS, repeat=3):
            spec = [("hook", {})] + [("claim", {"viewer_effect": e}) for e in trio] + [("cta", {})]
            out = pace(spec, n_words=5)
            self._check(out, spec)
            self.assertLessEqual([o["transition"] for o in out].count("flash"), 2, trio)

    def test_the_hold_limit_still_wins_between_holding_effects(self):
        spec = [("hook", {})] + [("claim", {"viewer_effect": e}) for e in ("curiosity", "reassurance") * 3]
        out = pace(spec, n_words=14)
        held = 0.0
        for o in out:
            held = 0.0 if o["changed"] else held + 14 * 0.45
            self.assertLessEqual(held, 8.0 + 14 * 0.45, out)


if __name__ == "__main__":
    unittest.main()
