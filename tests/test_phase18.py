"""Phase 18 sound: beat grammar, take leveling, room tone, music dip, and the audio graph (real FFmpeg for levels).

Everything here is deterministic: synthetic prosody, fake kits, lavfi sources. No video is rendered."""

import re
import shutil
import subprocess
import unittest
from pathlib import Path

from reels.asr.base import Word
from reels.plan import inserts as ins
from reels.plan import sfx, sound
from reels.plan.schema import Resolved
from reels.render.graph import gain_filter, mix_chain

HAS_FFMPEG = shutil.which("ffmpeg") is not None
ALL = {"pop", "tick", "tick.crisp", "whoosh.short", "suck", "land.light", "bell", "snap"}


def insert(iid, start, length, template="", mode="overlay"):
    return ins.Insert(iid, f"inserts/{iid}.mov", start, start + length, 0.5, 0.3, 0.5, "r", mode=mode, template=template)


class FamilyTests(unittest.TestCase):
    def test_template_decides_the_family_and_mode_is_the_fallback(self):
        self.assertEqual(sound.family("stat-split"), "number")
        self.assertEqual(sound.family("notification"), "notice")
        self.assertEqual(sound.family("never-heard-of-it", "card"), "card")
        self.assertEqual(sound.family("", "stage"), "stage")
        self.assertEqual(sound.family("", "overlay"), "overlay")

    def test_every_family_in_the_table_has_a_grammar_row(self):
        for fam in set(sound.TEMPLATE_FAMILY.values()) | {"overlay", "card", "stage"}:
            self.assertIn(fam, sound.BEAT_GRAMMAR)

    def test_every_template_in_the_table_exists(self):
        repo = Path(__file__).resolve().parents[1]
        have = {p.name for p in (repo / "hyperframes" / "templates").iterdir()}
        self.assertEqual(sorted(set(sound.TEMPLATE_FAMILY) - have), [])

    def test_every_grammar_role_is_a_role_both_kits_answer_to(self):
        from reels.plan.sfx_wyzowl import ALIASES

        roles = {r for enter, leave in sound.BEAT_GRAMMAR.values() for r in (*enter, *leave)}
        self.assertEqual(sorted(roles - set(ALIASES)), [])


class BeatCueTests(unittest.TestCase):
    def cues(self, inserts, auto=None, emphasis=(), quiet=(), roles=ALL):
        return sound.beat_cues(inserts, roles, -4.0, auto or {}, list(emphasis), list(quiet))

    def test_entry_sound_follows_the_graphic_family(self):
        cues, _ = self.cues([insert("a", 2.0, 2.0, "stat-split"), insert("b", 6.0, 2.0, "notification"),
                             insert("c", 10.0, 2.0, "chapter-card", "card"), insert("d", 14.0, 2.0, "search-pill")])
        self.assertEqual([c.role for c in cues], ["land.light", "bell", "whoosh.short", "pop"])

    def test_a_card_whooshes_just_before_its_first_word(self):
        cues, _ = self.cues([insert("c", 3.0, 2.0, "ui-steps", "card")])
        self.assertAlmostEqual(cues[0].time, 3.0 - 0.18)

    def test_nothing_sounds_during_a_graphic_under_a_second(self):
        cues, notes = self.cues([insert("blink", 2.0, 0.8, "search-pill")])
        self.assertEqual(cues, [])
        self.assertTrue(any("no sound" in n for n in notes))

    def test_the_kit_decides_which_role_answers(self):
        cues, _ = self.cues([insert("a", 2.0, 2.0, "stat-split")], roles={"tick.crisp", "pop"})
        self.assertEqual(cues[0].role, "tick.crisp")          # land.light missing: the next preference
        cues, _ = self.cues([insert("a", 2.0, 2.0, "stat-split")], roles={"whoosh.short"})
        self.assertEqual(cues, [])                            # nothing in the kit fits: silence, not a wrong sound

    def test_exit_sound_only_when_asked_and_only_for_a_long_graphic(self):
        short, long_ = insert("s", 2.0, 1.5, "chapter-card", "card"), insert("l", 8.0, 3.0, "chapter-card", "card")
        off, _ = self.cues([short, long_])
        self.assertEqual([c.id for c in off], ["beat-s-in", "beat-l-in"])
        on, _ = self.cues([short, long_], {"beat_out": True})
        self.assertEqual([c.id for c in on], ["beat-s-in", "beat-l-in", "beat-l-out"])
        self.assertEqual(on[-1].role, "suck")

    def test_a_quiet_moment_stays_silent(self):
        cues, _ = self.cues([insert("a", 2.0, 2.0, "search-pill")], quiet=[(1.5, 2.5)])
        self.assertEqual(cues, [])

    def test_no_more_than_two_cues_in_one_second(self):
        crowd = [insert(f"i{n}", 2.0 + n * 0.3, 2.0, "search-pill") for n in range(5)]
        cues, notes = self.cues(crowd)
        self.assertLessEqual(len(cues), sound.MAX_PER_WINDOW + 1)
        for a in cues:
            self.assertLessEqual(len([b for b in cues if 0 <= b.time - a.time < sound.WINDOW_S]), sound.MAX_PER_WINDOW)
        self.assertTrue(notes)

    def test_emphasis_ticks_keep_apart_and_stay_off_graphic_edges(self):
        emph = [("w1", 5.0), ("w2", 7.0), ("w3", 12.0), ("w4", 20.0)]
        cues, _ = self.cues([insert("a", 12.1, 2.0, "search-pill")], {"emphasis": True}, emph)
        ticks = [c.time for c in cues if c.id.startswith("beat-emph")]
        self.assertEqual(ticks, [5.0, 20.0])          # 7.0 is within 6 s of 5.0; 12.0 hugs the graphic's entry
        self.assertTrue(all(b - a >= sound.EMPHASIS_GAP_S for a, b in zip(ticks, ticks[1:])))

    def test_emphasis_is_off_by_default(self):
        cues, _ = self.cues([], {}, [("w1", 5.0)])
        self.assertEqual(cues, [])


WORDS = [Word(f"w_{n:04d}", f"word{n}", n * 1.0, n * 1.0 + 0.4, 0.9, "s_001", "a.mp4") for n in range(1, 11)]
SEGS = [Resolved("a", "a.mp4", 1.0, 3.6, 1.0, None, ["w_0001", "w_0002", "w_0003"], "", "", 78)]
FAKE_KIT = {"dir": Path("."), "roles": {r: {"takes": [{"file": "x.wav", "onset_s": 0.0, "peak_s": 0.1, "duration_s": 0.2}]}
                                       for r in ALL}}


class ResolveTests(unittest.TestCase):
    def setUp(self):
        import reels.plan.sfx as s
        self._take = s._take
        s._take = lambda kit, role, n: (f"sfx/{role}.wav", 0.0)

    def tearDown(self):
        import reels.plan.sfx as s
        s._take = self._take

    def test_beats_replace_the_older_insert_rule_instead_of_doubling_it(self):
        chip = insert("chip", 2.6, 1.5, "stat-split")
        old, _, _ = sfx.resolve({}, SEGS, WORDS, [chip], {"sfx": {"level_db": -4, "auto": {"insert_in": "pop"}}}, FAKE_KIT)
        new, _, _ = sfx.resolve({}, SEGS, WORDS, [chip], {"sfx": {"level_db": -4, "auto": {"insert_in": "pop", "beats": True}}}, FAKE_KIT)
        self.assertEqual([c.sound for c in old], ["pop"])
        self.assertEqual([c.sound for c in new], ["land.light"])      # one sound, chosen by the family

    def test_an_explicit_cue_on_an_insert_is_never_doubled(self):
        chip = insert("chip", 2.6, 1.5, "stat-split")
        plan = {"sfx": [{"id": "x", "sound": "tick", "at_insert": "chip", "reason": "r"}]}
        cues, _, _ = sfx.resolve(plan, SEGS, WORDS, [chip], {"sfx": {"auto": {"beats": True}}}, FAKE_KIT)
        self.assertEqual([c.id for c in cues], ["x"])

    def test_plan_can_switch_automatic_sounds_off(self):
        chip = insert("chip", 2.6, 1.5, "stat-split")
        cues, _, _ = sfx.resolve({"sfx_auto": False}, SEGS, WORDS, [chip], {"sfx": {"auto": {"beats": True}}}, FAKE_KIT)
        self.assertEqual(cues, [])

    def test_emphasis_words_come_from_the_caption_plan(self):
        plan = {"captions": {"emphasis": ["w_0002"]}}
        cues, _, _ = sfx.resolve(plan, SEGS, WORDS, [], {"sfx": {"auto": {"beats": True, "emphasis": True}}}, FAKE_KIT)
        self.assertEqual([c.sound for c in cues], ["tick.crisp"])
        self.assertAlmostEqual(cues[0].time, 1.0, places=2)            # w_0002 is 1.0 s into the reel


class FromPlanTests(unittest.TestCase):
    def test_inserts_resolve_carries_the_template(self):
        words = [Word(f"w_{n:04d}", f"word{n}", n * 1.0, n * 1.0 + 0.4, 0.9, "s_001", "a.mp4") for n in range(1, 11)]
        seg = [Resolved("a", "a.mp4", 1.0, 9.0, 1.0, None, [w.id for w in words], "", "", 0)]
        plan = {"inserts": [{"id": "k", "template": "stat-split", "file": "inserts/k.mov", "from_word": "w_0002",
                             "to_word": "w_0004", "x": 0.5, "y": 0.3, "scale": 0.5, "reason": "r"}]}
        got, errors, _ = ins.resolve(plan, seg, words, 8.0)
        self.assertEqual(errors, [])
        self.assertEqual(got[0].template, "stat-split")


def pros(levels: dict[str, float]) -> dict:
    return {w: {"id": w, "db": db} for w, db in levels.items()}


def seg(sid, source, start, end, words):
    return Resolved(sid, source, start, end, 1.0, None, words, "", "", 0)


class LevelingTests(unittest.TestCase):
    def test_contiguous_segments_share_one_gain(self):
        segs = [seg("a", "t1", 0, 2, ["a1", "a2", "a3"]), seg("b", "t1", 2.0, 4, ["b1", "b2", "b3"]),
                seg("c", "t2", 0, 2, ["c1", "c2", "c3"])]
        p = pros({"a1": -30, "a2": -30, "a3": -30, "b1": -30, "b2": -30, "b3": -30, "c1": -24, "c2": -24, "c3": -24})
        gains, _ = sound.take_gains(segs, p)
        self.assertEqual(gains[0], gains[1])                  # a picture-only cut never steps in level
        self.assertNotEqual(gains[0], gains[2])

    def test_a_quiet_take_comes_up_toward_the_median_and_a_loud_one_down(self):
        segs = [seg("a", "t1", 0, 2, ["a1", "a2", "a3"]), seg("b", "t2", 0, 2, ["b1", "b2", "b3"]),
                seg("c", "t3", 0, 2, ["c1", "c2", "c3"])]
        p = pros({"a1": -30, "a2": -30, "a3": -30, "b1": -26, "b2": -26, "b3": -26, "c1": -22, "c2": -22, "c3": -22})
        gains, notes = sound.take_gains(segs, p)
        self.assertEqual(gains, [4.0, 0.0, -4.0])             # capped at LEVEL_MAX_DB each way
        self.assertEqual(len(notes), 2)

    def test_takes_within_the_tolerance_do_not_move(self):
        segs = [seg("a", "t1", 0, 2, ["a1", "a2", "a3"]), seg("b", "t2", 0, 2, ["b1", "b2", "b3"])]
        p = pros({"a1": -26, "a2": -26, "a3": -26, "b1": -25, "b2": -25, "b3": -25})
        self.assertEqual(sound.take_gains(segs, p)[0], [0.0, 0.0])

    def test_one_take_or_no_measurement_changes_nothing(self):
        segs = [seg("a", "t1", 0, 2, ["a1", "a2", "a3"])]
        self.assertEqual(sound.take_gains(segs, pros({"a1": -30, "a2": -30, "a3": -30}))[0], [0.0])
        two = [seg("a", "t1", 0, 2, ["a1"]), seg("b", "t2", 0, 2, ["b1"])]
        self.assertEqual(sound.take_gains(two, {})[0], [0.0, 0.0])

    def test_a_silent_word_is_not_counted_as_a_level(self):
        segs = [seg("a", "t1", 0, 2, ["a1", "a2", "a3", "a4"]), seg("b", "t2", 0, 2, ["b1", "b2", "b3"])]
        p = pros({"a1": -30, "a2": -30, "a3": -30, "a4": -80, "b1": -30, "b2": -30, "b3": -30})
        self.assertEqual(sound.take_gains(segs, p)[0], [0.0, 0.0])


class RoomToneTests(unittest.TestCase):
    def diag(self, *floors, bed=False):
        return {"sources": {f"s{i}": {"noise_floor_db": f, "music_bed": bed} for i, f in enumerate(floors)}}

    def test_off_unless_asked_for(self):
        self.assertIsNone(sound.room_tone_db(self.diag(-46.0), {}))
        self.assertIsNone(sound.room_tone_db(self.diag(-46.0), {"room_tone": False}))

    def test_auto_follows_the_footage_floor_inside_the_range(self):
        self.assertEqual(sound.room_tone_db(self.diag(-47.2), {"room_tone": "auto"}), -47.2)
        self.assertEqual(sound.room_tone_db(self.diag(-70.0), {"room_tone": "auto"}), -50.0)   # a studio: no louder than the range allows
        self.assertEqual(sound.room_tone_db(self.diag(-30.0), {"room_tone": "auto"}), -45.0)   # a loud room: capped, not amplified

    def test_never_on_a_music_bed_or_without_a_measurement(self):
        self.assertIsNone(sound.room_tone_db(self.diag(-46.0, bed=True), {"room_tone": "auto"}))
        self.assertIsNone(sound.room_tone_db(None, {"room_tone": "auto"}))

    def test_a_number_is_taken_as_set_and_the_plan_wins_over_the_preset(self):
        self.assertEqual(sound.room_tone_db(None, {"room_tone": "auto"}, {"room_tone": -48}), -48.0)
        self.assertIsNone(sound.room_tone_db(self.diag(-46.0), {"room_tone": "auto"}, {"room_tone": False}))


class MusicDipTests(unittest.TestCase):
    def test_off_by_default_and_a_negative_number_sets_it(self):
        self.assertIsNone(sound.music_dip({}))
        self.assertEqual(sound.music_dip({"music_dip_db": -3.5}), (2000.0, -3.5))
        self.assertEqual(sound.music_dip({"music_dip_db": True})[1], -3.5)

    def test_a_boost_or_an_extreme_dip_is_not_accepted(self):
        self.assertIsNone(sound.music_dip({"music_dip_db": 3}))
        self.assertEqual(sound.music_dip({"music_dip_db": -20})[1], -6.0)
        self.assertEqual(sound.music_dip({"music_dip_db": -4}, {"music_dip_db": False}), None)


class GraphTests(unittest.TestCase):
    def test_no_phase_18_option_means_the_graph_is_what_it_was(self):
        self.assertEqual(mix_chain(10.0), ([], "acat"))
        self.assertEqual(gain_filter(None, 0), "")
        self.assertEqual(gain_filter([0.0, 2.0], 0), "")
        self.assertEqual(gain_filter([0.0, 2.0], 1), ",volume=+2.00dB")
        chains, label = mix_chain(10.0, polish=True)
        self.assertNotIn("anoisesrc", "".join(chains))
        self.assertNotIn("equalizer", "".join(chains))

    def test_room_tone_alone_builds_a_mix(self):
        chains, label = mix_chain(10.0, room_tone_db=-48.0)
        text = ";".join(chains)
        self.assertIn("anoisesrc=d=10.0000", text)
        self.assertEqual(label, "amix")

    def test_music_dip_sits_on_the_music_path_only(self):
        chains, _ = mix_chain(10.0, music={"idx": 3, "gain_db": -18, "duck": True}, music_dip=(2000.0, -3.5))
        mus = next(c for c in chains if c.startswith("[3:a]"))
        self.assertIn("equalizer=f=2000:t=q:w=0.8:g=-3.5", mus)
        self.assertEqual(sum("equalizer" in c for c in chains), 1)


def volumedetect(args: list[str]) -> float:
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *args, "-af", "volumedetect", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8")
    m = re.search(r"mean_volume: (-?[\d.]+) dB", p.stderr)
    assert m, p.stderr[-400:]
    return float(m.group(1))


@unittest.skipUnless(HAS_FFMPEG, "needs ffmpeg")
class RealAudioTests(unittest.TestCase):
    def render_chain(self, chains: list[str], label: str, inputs: list[str], seconds: float = 3.0) -> float:
        graph = ";".join(chains)
        p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *inputs, "-filter_complex",
                            f"{graph};[{label}]volumedetect[o]", "-map", "[o]", "-f", "null", "-"],
                           capture_output=True, text=True, encoding="utf-8")
        m = re.search(r"mean_volume: (-?[\d.]+) dB", p.stderr)
        self.assertTrue(m, p.stderr[-600:])
        return float(m.group(1))

    def test_room_tone_fills_silence_near_the_requested_level(self):
        chains, label = mix_chain(3.0, room_tone_db=-48.0)
        # an all-silent voice: the mix is only the room
        voice = "anullsrc=r=48000:cl=stereo,atrim=duration=3,asetpts=PTS-STARTPTS[acat]"
        level = self.render_chain([voice, *chains], label, [])
        self.assertAlmostEqual(level, -48.0, delta=1.5)        # the room really sits at the level asked for

    def test_the_room_is_the_same_every_render(self):
        chains, label = mix_chain(2.0, room_tone_db=-48.0)
        voice = "anullsrc=r=48000:cl=stereo,atrim=duration=2,asetpts=PTS-STARTPTS[acat]"
        self.assertEqual(self.render_chain([voice, *chains], label, []), self.render_chain([voice, *chains], label, []))

    def test_the_music_dip_lowers_two_khz_and_leaves_the_low_end_alone(self):
        def tone(freq, dip):
            chains, label = mix_chain(3.0, music={"idx": 0, "gain_db": 0, "duck": False}, music_dip=dip)
            voice = "anullsrc=r=48000:cl=stereo,atrim=duration=3,asetpts=PTS-STARTPTS[acat]"
            return self.render_chain([voice, *chains], label, ["-f", "lavfi", "-i", f"sine=f={freq}:d=3"])
        flat_2k, dipped_2k = tone(2000, None), tone(2000, (2000.0, -3.5))
        flat_200, dipped_200 = tone(200, None), tone(200, (2000.0, -3.5))
        self.assertAlmostEqual(flat_2k - dipped_2k, 3.5, delta=0.8)
        self.assertAlmostEqual(flat_200 - dipped_200, 0.0, delta=0.3)

    def test_gain_filter_moves_a_segment_by_exactly_its_gain(self):
        base = ["-f", "lavfi", "-i", "sine=f=440:d=2"]

        def through(gains):
            graph = f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo{gain_filter(gains, 0)}[o]"
            return self.render_chain([graph], "o", base)
        self.assertAlmostEqual(through([2.5]) - through(None), 2.5, delta=0.1)


class ReportTests(unittest.TestCase):
    def test_report_says_what_the_render_will_do(self):
        segs = [seg("a", "t1", 0, 2, ["a1", "a2", "a3"]), seg("b", "t2", 0, 2, ["b1", "b2", "b3"]),
                seg("c", "t3", 0, 2, ["c1", "c2", "c3"])]
        p = pros({"a1": -30, "a2": -30, "a3": -30, "b1": -26, "b2": -26, "b3": -26, "c1": -22, "c2": -22, "c3": -22})
        cue = sfx.Cue("beat-x-in", "pop", 2.0, 2.0, "sfx/pop.wav", -1.0, "beat: x appears")
        lines = sound.report(segs, p, {"sources": {"t": {"noise_floor_db": -47.0}}}, {"room_tone": "auto", "music_dip_db": -3.5}, {}, [cue])
        text = "\n".join(lines)
        self.assertIn("leveling: 2 of 3 segments move", text)
        self.assertIn("room tone: -47.0 dB", text)
        self.assertIn("music dip: -3.5 dB at 2000 Hz", text)
        self.assertIn("beat: x appears", text)

    def test_missing_prosody_is_said_not_hidden(self):
        lines = sound.report([seg("a", "t1", 0, 2, ["a1"])], {}, None, {}, {}, [])
        self.assertIn("no analysis/prosody.json", lines[0])


if __name__ == "__main__":
    unittest.main()
