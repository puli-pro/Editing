"""`reels plan build <slug>`: the planners in one fixed order, repeated until the plan stops changing, then the
enhancement stage (`reels enhance --apply`: colour, sound, steadying).

Audit 2026-12-13: `visuals`, `pacing` and `layouts` read what the others wrote, so running them once by hand gave a
different plan from running them twice. Here they run until a round changes nothing, so a second build is identical.
Nothing is rendered and nothing is approved.
"""
from __future__ import annotations

from typing import Callable

from reels.project import Project

ONCE = (("asr-fix", "--apply"),)                                        # caption spelling first: graphics are built on it
# style before the pictures: words per card, caption motion and the punch strength are read by visuals and pacing.
# Speech Design last: the pictures, the cuts and the layouts decide where the free space is; each phrase is then set in
# what they leave (plan/speech_design.py). It never moves a picture, so the round still converges.
ROUND = (("profile",), ("style", "--apply"), ("visuals", "--apply"), ("pacing", "--apply"), ("layouts", "--apply"),
         ("speech", "--apply"))
MAX_ROUNDS = 6


def build(project: Project, run: Callable[[list[str]], int], log=print) -> dict:
    """`run` executes one `reels` command line. {"rounds": n, "converged": bool}; raises RuntimeError on a failed step."""
    def step(cmd: tuple) -> None:
        argv = [cmd[0], project.slug, *cmd[1:]]
        log(f"build: reels {' '.join(argv)}")
        if run(argv) != 0:
            raise RuntimeError(f"`reels {' '.join(argv)}` failed; fix it and build again")

    # The plan records the transcript its word IDs were written against; a later re-transcription is then refused
    # (plan validate) instead of silently moving the cuts. Only a plan that records none is stamped here.
    import json

    from reels.plan.fingerprints import transcript_hash

    plan = json.loads(project.plan_path.read_text(encoding="utf-8"))
    if not plan.get("transcript") and transcript_hash(project):
        plan["transcript"] = transcript_hash(project)
        project.plan_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        log("build: the plan now records which transcript its word IDs refer to")
    # Caption spelling first: the story draft and every graphic are built on these words.
    for cmd in ONCE:
        step(cmd)
    # Cuts already in the footage (edited sources): the story draft, pacing and QA read them. Older projects were
    # ingested before shots.json existed; it is measured once here (FFmpeg only, no model).
    if not (project.analysis / "shots.json").exists():
        from reels.ingest import shots as shots_mod

        log("build: measuring the cuts already in the footage (analysis/shots.json)")
        shots_mod.load(project, make=True, log=log)
    # Measurements and the story draft are made only when missing: a reviewed story is never overwritten.
    from reels.plan import prosody as _pros

    if not _pros.current(_pros.load(project)):       # missing, or measured before pitch and lengthening existed
        step(("prosody",))
    if not (project.analysis / "story.json").exists():
        step(("story",))
    # Meaning before pictures (audit 2026-12-15): the planners read analysis/semantics.json before keywords. A draft is
    # made from the story's claims only when missing; a reviewed one is never overwritten.
    if not (project.analysis / "semantics.json").exists():
        step(("semantics",))
    # Measurements the render and QA read but no planner made (audit 2026-12-15): the footage's look (theme, halo, grade)
    # and the speaker's hands (captions and graphics keep off them) are made once when missing. Hands only when the
    # pinned model is already on disk: the build never downloads anything without the creator's OK.
    if not (project.analysis / "look.json").exists():
        step(("look",))
    if not (project.analysis / "hands.json").exists() and _hand_model_ready():
        step(("hands",))
    res = _rounds(step, project)
    # Web stock (creator's OK 2026-12-15): when the brief allows it and a key is in .env, the open stock requests are
    # fetched inside the build, then the rounds run again so the new clips are matched as library assets.
    got = fetch_stock(project, log)
    if got:
        res = _rounds(step, project)
        res["fetched"] = got
    # The enhancement stage last (it reads the profile and the format the rounds settled, and nothing reads it back):
    # colour correction and grade, the voice chain and mix, steadying, from measurements cached per take.
    step(("enhance", "--apply"))
    return res


def _hand_model_ready() -> bool:
    try:
        from reels.ingest import hands as hd

        return hd.model_path().exists()
    except Exception:                       # mediapipe missing: hands are optional, the build goes on without them
        return False


def _rounds(step, project: Project) -> dict:
    seen = [project.plan_path.read_bytes()]
    for n in range(1, MAX_ROUNDS + 1):
        for cmd in ROUND:
            step(cmd)
        now = project.plan_path.read_bytes()
        if now == seen[-1]:
            return {"rounds": n, "converged": True}
        if now in seen:                                                  # it swings between plans: more rounds will not help
            return {"rounds": n, "converged": False}
        seen.append(now)
    return {"rounds": MAX_ROUNDS, "converged": False}


def fetch_stock(project: Project, log=print, fetch=None) -> int:
    """Fetch the Visual Plan's open stock requests when the brief allows it; a missing key is a note, not a failure.
    Returns how many clips were fetched."""
    from reels.plan import fetch as fx

    if not (project.brief().get("visuals") or {}).get("allow_web_media"):
        return 0
    if not fx.pending(project):
        return 0
    res = (fetch or fx.fetch)(project, log=lambda m: log(f"build: stock: {m}"))
    if res.get("refused"):
        log(f"build: stock not fetched: {res['refused']}")
        return 0
    for sk in res.get("skipped") or []:
        log(f"build: stock: {sk['node']} ({sk['query']!r}) skipped: {sk['why']}")
    return len(res.get("fetched") or [])
