"""Structure checks for the three Claude skills (the model-based trigger evals are separate:
tests/skills/trigger_prompts.json). These keep the hard rules at the top, descriptions disjoint
and sizes inside the limits that survive compaction."""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / ".claude" / "skills"
NAMES = ("reels-plan", "reels-edit", "reels-style")
ALL = (*NAMES, "reels-learn")


def parse(name: str) -> tuple[dict, str]:
    text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
    head, body = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S).groups()
    meta = dict(re.match(r"([\w-]+): (.*)", line).groups() for line in head.splitlines())
    return meta, body


class SkillTests(unittest.TestCase):
    def test_learn_skill_is_manual_only(self):
        meta, body = parse("reels-learn")
        self.assertEqual(meta.get("disable-model-invocation"), "true")   # costs nothing until /reels-learn
        self.assertIn("reels approve", body.split("## Steps")[0])

    def test_frontmatter_and_size(self):
        for name in ALL:
            meta, body = parse(name)
            self.assertEqual(meta["name"], name)
            self.assertLess(len(meta["description"]), 1024, name)
            self.assertLess(len(body.splitlines()), 500, name)

    def test_hard_rules_come_first_and_forbid_approval(self):
        for name in NAMES:
            _, body = parse(name)
            self.assertIn("## Hard rules", body, name)
            rules = body.split("## Hard rules")[1].split("\n## ")[0]
            self.assertIn("reels approve", rules, name)
            self.assertIn("approved.json", rules, name)
            self.assertEqual(body.split("\n## ")[1].split("\n")[0], "Hard rules (read first)", name)

    def test_each_skill_points_elsewhere_for_what_it_does_not_own(self):
        descs = {n: parse(n)[0]["description"] for n in NAMES}
        self.assertIn("reels-edit", descs["reels-plan"])
        self.assertIn("reels-style", descs["reels-plan"])
        self.assertIn("reels-plan", descs["reels-edit"])
        self.assertIn("reels-style", descs["reels-edit"])
        self.assertIn("reels-edit", descs["reels-style"])

    def test_references_exist(self):
        for name in NAMES:
            _, body = parse(name)
            for rel in re.findall(r"\]\((references/[^)]+)\)", body):
                self.assertTrue((SKILLS / name / rel).is_file(), f"{name}: {rel}")

    def test_trigger_prompts_cover_every_skill(self):
        data = json.loads((ROOT / "tests" / "skills" / "trigger_prompts.json").read_text(encoding="utf-8"))
        counts = {}
        for p in data["prompts"]:
            counts[p["expect"]] = counts.get(p["expect"], 0) + 1
        for name in NAMES:
            self.assertGreaterEqual(counts.get(name, 0), 10, name)
        self.assertGreaterEqual(counts.get(None, 0), 5)


if __name__ == "__main__":
    unittest.main()
