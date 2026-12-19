"""Footage beyond the talking head (drama test 2026-12-19): cuts already in the source, dialogue, a low-resolution
source, unsure words, a recogniser that splits hyphenated words. Each test names what an editor would expect; every
change is a no-op on a single-shot talking head (asserted too, so raw takes keep behaving exactly as before)."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from reels.asr.base import Word
from reels.ingest import shots as SH
from reels.plan import pacing, story
from reels.plan import wordplay as WP
from reels.plan.asr_fix import propose, split_compound
from reels.plan.schema import Resolved, pacing_warnings, zoom_warnings
from reels.qa.checks import visual_changes
from reels.qa.story import check_cut_rhythm, check_eye_jump
from test_story_understanding import words_of


def rs(sid, start, end, zoom=1.0, src="a.mp4", ids=None):
    return Resolved(sid, src, start, end, zoom, None, ids or [], "", "", 0)


SHOTS = {"a.mp4": [10.0, 20.0, 30.0]}


class ShotHelpers(unittest.TestCase):
    def test_cuts_inside_a_segment_stay_off_its_edges(self):
        self.assertEqual(SH.inside([5.0, 9.95, 12.0], 2.0, 10.0), [5.0])

    def test_a_cut_between_two_shots_changes_shot(self):
        self.assertTrue(SH.changes_shot(SHOTS, "a.mp4", 9.0, "a.mp4", 11.0))
        self.assertFalse(SH.changes_shot(SHOTS, "a.mp4", 11.0, "a.mp4", 15.0))

    def test_a_single_shot_take_never_changes_shot(self):
        self.assertFalse(SH.changes_shot({}, "a.mp4", 9.0, "a.mp4", 31.0))
        self.assertEqual(SH.output_edges([rs("x", 0, 40)], {}), [])

    def test_source_cuts_land_at_output_times(self):
        segs = [rs("a", 5.0, 12.0), rs("b", 25.0, 32.0)]
        self.assertEqual(SH.output_edges(segs, SHOTS), [5.0, 12.0])        # 10 -> 5 s in; 30 -> 7 + 5 s in
        self.assertEqual(SH.plan_cut_changes(segs, SHOTS), [True])

    def test_render_info_is_marked_for_qa(self):
        info = {"segments": [{"source": "a.mp4", "start": 5.0, "end": 12.0}, {"source": "a.mp4", "start": 25.0, "end": 32.0}]}
        SH.annotate(info, SHOTS)
        self.assertEqual(info["segments"][0]["shot_cuts"], [5.0])
        self.assertTrue(info["segments"][1]["shot_change"])

    def test_a_word_without_a_source_belongs_to_the_only_take(self):
        self.assertEqual(SH.cuts_for(SHOTS, None), [10.0, 20.0, 30.0])
        self.assertEqual(SH.cuts_for({"a": [1.0], "b": [2.0]}, None), [])


class PacingOnEditedFootage(unittest.TestCase):
    def setUp(self):
        self.w = words_of(["one two three four five six seven eight nine ten eleven twelve"] * 4, gap=0.0)
        n = 12
        self.segs = [Resolved(f"s{k}", "a.mp4", self.w[k * n].start, self.w[k * n + n - 1].end, 1.0, None,
                              [x.id for x in self.w[k * n:k * n + n]], "", "") for k in range(4)]

    def test_a_long_hold_is_broken_by_the_sources_own_cuts(self):
        held = pacing.plan(self.segs, self.w, None, max_hold=4.0)
        self.assertTrue(any(s["kind"] == "rest" for s in held["segments"]))          # a still shot needs a move
        cuts = [t for t in [2.5, 5.0, 7.5, 10.0, 12.5, 15.0, 17.5, 20.0]]
        moving = pacing.plan(self.segs, self.w, None, max_hold=4.0, source_edges=cuts)
        self.assertFalse(any(s["kind"] == "rest" for s in moving["segments"]))       # the footage moves by itself

    def test_a_jump_onto_a_new_shot_needs_no_punch_in(self):
        segs = [self.segs[0], self.segs[2]]                                           # a jump in the recording
        plain = pacing.plan(segs, self.w, None)["segments"][1]
        self.assertEqual(plain["kind"], "jump")
        onto_new = pacing.plan(segs, self.w, None, shot_cuts=[True])["segments"][1]
        self.assertEqual((onto_new["kind"], onto_new["zoom"]), ("shot", 1.0))

    def test_a_source_that_cannot_punch_cleanly_holds(self):
        segs = [self.segs[0], self.segs[2]]
        low = pacing.plan(segs, self.w, None, punch_max=1.1)
        self.assertFalse(low["punch_clean"])
        self.assertEqual([s["zoom"] for s in low["segments"]], [1.0, 1.0])
        self.assertIn("wobble", low["segments"][1]["reason"])
        sharp = pacing.plan(segs, self.w, None, punch_max=1.25)
        self.assertGreaterEqual(sharp["segments"][1]["zoom"], pacing.CLEAN_PUNCH)


class ValidateOnEditedFootage(unittest.TestCase):
    def test_a_long_segment_with_source_cuts_is_not_a_static_hold(self):
        long = [rs("scene", 0.0, 18.0)]
        self.assertTrue(pacing_warnings(long, 7.0, None))
        self.assertEqual(pacing_warnings(long, 7.0, None, {"a.mp4": [5.0, 11.0]}), [])

    def test_contiguous_segments_on_two_shots_are_two_holds(self):
        segs = [rs("a", 0.0, 6.0), rs("b", 6.0, 12.0)]
        self.assertTrue(pacing_warnings(segs, 7.0, None))                             # one 12 s hold
        self.assertEqual(pacing_warnings(segs, 7.0, None, {"a.mp4": [6.0]}), [])

    def test_a_zoom_reset_on_a_new_shot_is_not_restless_framing(self):
        segs = [rs("a", 0, 4, 1.0), rs("b", 10, 14, 1.2), rs("c", 20, 24, 1.0), rs("d", 30, 34, 1.2)]
        self.assertTrue(any("framing changes" in w for w in zoom_warnings(segs)))
        self.assertFalse(any("framing changes" in w for w in zoom_warnings(segs, {"a.mp4": [5.0, 15.0, 25.0]})))


class QaOnEditedFootage(unittest.TestCase):
    def info(self, marked: bool):
        """Six segments that alternate between two framings (a shot / reverse shot), each 6 s from its own shot."""
        segs = []
        for k in range(6):
            x, eye = (0, 0.30) if k % 2 == 0 else (300, 0.45)
            segs.append({"source": "a.mp4", "start": 10.0 * k, "end": 10.0 * k + 6.0, "zoom": 1.0,
                         "crop": {"x": x, "y": 0, "w": 9, "h": 16, "eye_y": eye}})
        info = {"segments": segs, "inserts": [], "duration": 36.0}
        cuts = [3.0] + [10.0 * k - 2.0 for k in range(1, 6)]      # one inside the first segment, one in every gap
        return SH.annotate(info, {"a.mp4": cuts}) if marked else info

    def test_source_cuts_count_as_picture_changes(self):
        self.assertIn(3.0, visual_changes(self.info(True)))
        self.assertNotIn(3.0, visual_changes(self.info(False)))

    def test_eye_line_and_rhythm_skip_cuts_that_change_shot(self):
        self.assertEqual(check_eye_jump(self.info(False))[0].level, "warn")
        self.assertEqual(check_eye_jump(self.info(True))[0].level, "pass")
        self.assertNotEqual(check_cut_rhythm(self.info(False))[0].level, "pass")
        self.assertEqual(check_cut_rhythm(self.info(True))[0].level, "pass")


class WordplayRespectsReview(unittest.TestCase):
    SAID = [("open", 0.0), ("settings", 0.4), ("then", 1.2), ("battery", 1.6), ("saver", 2.0), ("now", 2.6)]

    def scene(self):
        toks = [(f"w_{i:04d}", t, t) for i, (t, _) in enumerate(self.SAID, 1)]
        times = {f"w_{i:04d}": (at, at + 0.3) for i, (_, at) in enumerate(self.SAID, 1)}
        return [("n01", toks)], times, {w: "s1" for w in times}

    def test_baseline_sets_the_named_thing_large(self):
        self.assertTrue(WP.moments(*self.scene(), busy=[]))

    def test_an_unsure_word_is_never_set_large(self):
        out = WP.moments(*self.scene(), busy=[], unsure={"w_0002", "w_0004", "w_0005"})
        self.assertEqual(out, [])

    def test_an_idea_held_on_the_face_gets_no_words_either(self):
        self.assertEqual(WP.moments(*self.scene(), busy=[], held={"n01"}), [])


class HyphenatedWords(unittest.TestCase):
    def w(self, i, text, a, b, seg="s_001"):
        return Word(f"w_{i:04d}", text, a, b, 0.9, seg, "a.mp4")

    def test_a_split_compound_is_joined_and_its_tail_hidden(self):
        fixes = split_compound(self.w(1, "plus", 0.0, 0.2), self.w(2, "-size", 0.2, 0.4))
        self.assertEqual([(f["id"], f["text"]) for f in fixes], [("w_0001", "plus-size"), ("w_0002", "")])
        self.assertTrue(all(f["level"] == "auto" for f in fixes))

    def test_a_dash_after_a_pause_or_a_new_line_is_left_alone(self):
        self.assertIsNone(split_compound(self.w(1, "plus", 0.0, 0.2), self.w(2, "-size", 0.8, 1.0)))
        self.assertIsNone(split_compound(self.w(1, "plus", 0.0, 0.2), self.w(2, "-size", 0.2, 0.4, "s_002")))
        self.assertIsNone(split_compound(self.w(1, "so", 0.0, 0.2), self.w(2, "-", 0.2, 0.4)))

    def test_propose_lists_the_join_for_veto(self):
        words = [self.w(1, "a", 0.0, 0.1), self.w(2, "plus", 0.1, 0.3), self.w(3, "-size", 0.3, 0.5)]
        got = propose(words, [x.id for x in words], {})
        self.assertEqual({f["id"] for f in got if f.get("kind") == "join"}, {"w_0002", "w_0003"})
        self.assertEqual(propose(words, [x.id for x in words], {"w_0002": "plus"}), [])   # the creator's text wins


class StoryDraftOnDialogue(unittest.TestCase):
    def test_a_skip_in_the_recording_ends_the_idea_and_a_tiny_tail_joins_it(self):
        w = words_of(["we are not that kind of store at all you know", "no offense",
                      "x " * 20, "absolutely not you are way too big for them"], gap=0.5)
        kept1 = w[:12]                                     # first line + "no offense"
        kept2 = w[-9:]                                     # the line after a skipped stretch
        segs = [Resolved("hook", "a.mp4", kept1[0].start, kept1[-1].end, 1.0, None, [x.id for x in kept1], "", ""),
                Resolved("next", "a.mp4", kept2[0].start, kept2[-1].end, 1.0, None, [x.id for x in kept2], "", "")]
        nodes = story.draft(w, segs)["nodes"]
        self.assertEqual(nodes[0]["to_word"], kept1[-1].id)            # "no offense" stays with its line
        self.assertEqual(nodes[1]["from_word"], kept2[0].id)           # the next idea starts after the skip

    def test_a_speaker_turn_on_a_shot_cut_ends_the_idea(self):
        w = words_of(["what are you doing here", "this is my daughter"], gap=0.1)
        for x in w[5:]:
            x.segment = "s_002"
        segs = [Resolved("all", "a.mp4", w[0].start, w[-1].end, 1.0, None, [x.id for x in w], "", "")]
        one = story.draft(w, segs)["nodes"]
        cut = round((w[4].end + w[5].start) / 2, 3)
        two = story.draft(w, segs, shots={"a.mp4": [cut]})["nodes"]
        self.assertEqual(len(one), 1)
        self.assertEqual([n["to_word"] for n in two], [w[4].id, w[-1].id])


class ProfileSignals(unittest.TestCase):
    def project(self, cuts, segments_of_words):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "probe.json").write_text('{"a.mp4": {"duration": 60.0}}', encoding="utf-8")
        import json
        (tmp / "shots.json").write_text(json.dumps({"version": 1, "sources": {"a.mp4": cuts}}), encoding="utf-8")
        p = SimpleNamespace(analysis=tmp, read_json=lambda path: json.loads(Path(path).read_text(encoding="utf-8")))
        w = words_of(["line"] * len(segments_of_words), gap=1.0)
        for x, s in zip(w, segments_of_words):
            x.segment = s
        return p, w

    def test_dialogue_and_edited_source_are_measured(self):
        from reels.refs.profile import shot_signals

        w = words_of(["line"] * 6, gap=1.0)                # words every 1.45 s
        cuts = [round((a.end + b.start) / 2, 3) for a, b in zip(w, w[1:])]
        p, w = self.project(cuts, [f"s_{i}" for i in range(6)])
        got = shot_signals(p, w)
        self.assertIn("dialogue", got)
        self.assertIn("edited_source", got)

    def test_a_raw_take_lights_neither(self):
        from reels.refs.profile import shot_signals

        p, w = self.project([], [f"s_{i}" for i in range(6)])
        self.assertEqual(shot_signals(p, w), {})


if __name__ == "__main__":
    unittest.main()
