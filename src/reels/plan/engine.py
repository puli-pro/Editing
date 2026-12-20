"""The Compatibility Engine as the one selector: every planner asks it before putting something on screen.

A library technique binds what it is made of (`apply.insert_template`, `insert_effect`, `moment`, `transition`). For a
planner's choice: `chosen` when one of those techniques is in this video's recipe, `rejected` (with the engine's own
reason) when the library covers it and the recipe took none of them, `unjudged` when no technique covers it yet. Only
`rejected` blocks: a gap in the library is reported, not punished.
"""
from __future__ import annotations

from dataclasses import dataclass

from reels.project import Project
from reels.refs import techniques as tq

KINDS = ("insert_template", "insert_effect", "moment", "transition")
NUMERIC_EFFECTS = ("number-count-up",)          # only right for a number, so never a stand-in for another effect


@dataclass
class Engine:
    recipe: dict
    items: list[dict]

    @classmethod
    def for_project(cls, project: Project) -> "Engine":
        from reels.refs.profile import load, write

        prof = load(project) or (write(project) and load(project))
        from reels.refs.playbook import format_for

        items = tq.load()
        return cls(tq.select(items, prof, fmt=format_for(prof, project)), items)

    def _bound(self, kind: str, name: str) -> list[str]:
        def binds(v) -> bool:
            return name in v if isinstance(v, list) else v == name
        return [t["id"] for t in self.items if binds((t.get("apply") or {}).get(kind))]

    def judge(self, kind: str, name: str) -> tuple[str, float, str]:
        """(verdict, score, why) for one thing a planner wants to use."""
        bound = self._bound(kind, name)
        if not bound:
            return "unjudged", 0.0, f"no technique in the library covers {name}"
        got = [c for c in self.recipe["chosen"] if c["id"] in bound]
        if got:
            best = max(got, key=lambda c: c["score"])
            return "chosen", best["score"], best["id"]
        left = {x["id"]: x["why"] for x in self.recipe["left_out"]}
        return "rejected", 0.0, "; ".join(f"{i}: {left.get(i, 'not chosen')}" for i in bound)

    def allows(self, kind: str, name: str) -> bool:
        return self.judge(kind, name)[0] != "rejected"

    def chose(self, technique_id: str) -> bool:
        return any(c["id"] == technique_id for c in self.recipe["chosen"])

    def effect_for(self, wanted: str) -> str:
        """The kinetic effect to use: the wanted one unless the engine took another for this reel."""
        if self.judge("insert_effect", wanted)[0] != "rejected" or wanted in NUMERIC_EFFECTS:
            return wanted
        picked = [(c["score"], (c.get("apply") or {}).get("insert_effect")) for c in self.recipe["chosen"]]
        picked = [(s, e) for s, e in picked if e and e not in NUMERIC_EFFECTS]
        return max(picked)[1] if picked else wanted

    def transition(self, wanted: str) -> str:
        return wanted if self.allows("transition", wanted) else "ease"

    # Stages at which a rejection means "this video is the wrong place for it" (its signals, its energy, its format).
    # A rejection for density or a taken slot is about graphics competing for the screen; a transition lives on a cut,
    # and plan/transitions.py keeps its own budget, so those do not block it.
    FIT_STAGES = ("retrieve", "filter", "format", "complement")

    def transition_fits(self, wanted: str) -> tuple[bool, str]:
        """(usable, why) for a typed transition: blocked only when the video does not fit the technique behind it."""
        verdict, _, why = self.judge("transition", wanted)
        if verdict != "rejected":
            return True, why
        bound = set(self._bound("transition", wanted))
        stages = {x["id"]: x.get("stage") for x in self.recipe.get("left_out") or []}
        unfit = [i for i in bound if stages.get(i) in self.FIT_STAGES]
        return (not unfit or len(unfit) < len(bound)), why
