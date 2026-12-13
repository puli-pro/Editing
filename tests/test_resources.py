"""Resources catalogue (library/resources): schema, licence rules, links to techniques, search."""

import unittest
from pathlib import Path

from reels.refs import resources as rs
from reels.refs import techniques as tq

REPO = Path(__file__).resolve().parents[1]


def tool(rid, **kw):
    base = {"id": rid, "name": rid, "url": "https://example.org/" + rid, "licence": "MIT", "use": "reuse",
            "status": "reference", "areas": ["colour"], "what": "w", "sources": ["Library.md 1"]}
    base.update(kw)
    return base


class ResourcesTests(unittest.TestCase):
    def test_the_catalogue_is_valid_and_linked(self):
        tools, rules, items = rs.load(REPO), rs.load_rules(REPO), tq.load(REPO)
        self.assertEqual(rs.validate(tools, rules, items), [])
        self.assertGreaterEqual(len(tools), 50)
        self.assertGreaterEqual(len(rules), 15)

    def test_every_research_citation_points_at_a_resource(self):
        ids = {r["id"] for r in rs.load(REPO)}
        cited = {e["source"][len(rs.CITE):] for t in tq.load(REPO) for e in t.get("evidence") or []
                 if str(e.get("source", "")).startswith(rs.CITE)}
        self.assertTrue(cited)
        self.assertEqual(cited - ids, set())

    def test_licence_decides_the_use(self):
        bad = [tool("a", licence="AGPL-3.0"), tool("b", licence="none"),
               tool("c", licence="PolyForm-Shield-1.0.0", use="external"), tool("d", licence="WTFPL", use="study")]
        errors = rs.validate(bad, [], [])
        self.assertTrue(any("tools.yaml:a" in e and "permissive" in e for e in errors))
        self.assertTrue(any("tools.yaml:b" in e and "permissive" in e for e in errors))
        self.assertTrue(any("tools.yaml:c" in e and "never wired" in e for e in errors))
        self.assertTrue(any("tools.yaml:d" in e and "licence" in e for e in errors))
        self.assertEqual(rs.validate([tool("e", licence="GPL-3.0", use="external")], [], []), [])

    def test_unknown_links_are_caught(self):
        t = [tool("x", techniques=["no-such-technique"])]
        rules = [{"id": "r", "area": "qa", "rule": "r", "sources": ["missing"], "reels": {"status": "maybe"}}]
        cites = [{"id": "k", "_file": "f.yaml", "evidence": [{"source": "research:resources/ghost"}]}]
        errors = rs.validate(t, rules, cites)
        self.assertTrue(any("unknown technique" in e for e in errors))
        self.assertTrue(any("rules.yaml:r: source" in e for e in errors))
        self.assertTrue(any("reels.status" in e for e in errors))
        self.assertTrue(any("research:resources/ghost" in e for e in errors))

    def test_search_filters_and_ranks(self):
        tools = rs.load(REPO)
        hits = [r["id"] for _, r in rs.search(tools, "lut", area="colour")]
        self.assertIn("spectral-film-lut", hits)
        self.assertTrue(all("colour" in r["areas"] for _, r in rs.search(tools, "", area="colour")))
        self.assertTrue(all(r["licence"] in rs.PERMISSIVE for _, r in rs.search(tools, "", use="reuse", limit=500)))
        self.assertIn("ghost-editor", [r["id"] for r in rs.for_technique(tools, "transition-whip-slide")])


class ConsolidatedTechniquesTests(unittest.TestCase):
    def test_new_entries_broaden_beyond_one_style(self):
        items = {t["id"]: t for t in tq.load(REPO)}
        grades = [t for t in items.values() if t.get("slot") == "colour.grade"]
        self.assertGreaterEqual(len(grades), 5)
        registers = {r for t in items.values() for r in (t.get("character") or {}).get("register") or []}
        self.assertEqual(registers, set(tq.REGISTERS))
        for tid in ("caption-caps-chunks", "sound-take-leveling", "sound-room-tone-seams", "typography-reading-hold",
                    "structure-last-clean-take"):
            self.assertEqual(items[tid]["status"], "built", tid)

    def test_built_preset_entries_are_realised_by_the_presets_that_set_them(self):
        from reels.project import load_yaml

        items = {t["id"]: t for t in tq.load(REPO)}
        punch = load_yaml(REPO / "presets" / "clean-punch.yaml")
        editorial = load_yaml(REPO / "presets" / "editorial.yaml")
        self.assertTrue(tq.realised(items["caption-caps-chunks"], {}, punch))
        self.assertFalse(tq.realised(items["caption-caps-chunks"], {}, editorial))
        self.assertTrue(tq.realised(items["sound-room-tone-seams"], {}, editorial))


if __name__ == "__main__":
    unittest.main()
