# From a prompt-driven pipeline to a proactive one (2026-12-18)

**Ask (creator, 2026-12-18).** Review the whole pipeline with a fresh eye, study Anthropic's research on agents, then
design and build what makes the system notice work by itself, act on it inside safe limits, learn from its own
history and improve, without adding complexity that does not pay for itself. Build it in parts, and skip what needs
no change.

**Short answer.** The pipeline's core is already the right shape: a deterministic workflow (code measures and
executes), Claude at the judgment points, and the creator at the approval gate. What it lacks is the layer *around*
that core: nothing watches the projects, nothing remembers what ran, and the learning loop only moves when someone
types a command. So the change is not a new multi-agent system. It is four small pieces of code that give the
existing workflow eyes, a memory and a habit of acting: a **run journal**, an **observer** (`reels status`), an
**autopilot** for safe steps (`reels next`, `reels watch`), and **insights** across projects (`reels insights`).

---

## 1. The pipeline as it runs today (traced)

```
raw/ ─► ingest (GPU ASR, faces) ─► asr-fix ─► prosody ─► story* ─► semantics* ─► look ─► hands
                                                            │ (* Claude reviews the draft)
plan build: profile ► style ► visuals ► pacing ► layouts, repeated until the plan stops changing; web stock
                                                            │
Claude writes plan.md + edit_plan.json (word IDs) ─► validate ─► insert per graphic ─► render --draft ─► qa (--fix)
                                                            │
frame-qa subagent ─► creator's notes ─► reels-edit diffs ─► … ─► creator runs `reels approve` ─► render --final
                                                            │
learn: `reels learn` → glossary, `/reels-learn` → LESSONS.md, `reels techniques rate` → technique stats
```

About 22,600 lines of Python in 45 commands, 59 test files, 96 techniques, 593 relations, 33 templates.

### What already works (keep it)
| Strength | Why it matters for autonomy |
|---|---|
| **A workflow, not a free agent, for everything measurable** (`plan build` runs fixed steps until a fixed point) | Anthropic's first rule: use a predefined code path where the steps are known. It is cheap, repeatable and testable |
| **Programmatic gates between steps** (`plan validate`, `techniques check`, pre-compose check, `compose` size floor, QA blockers) | This is the "prompt chaining with gates" pattern; failures stop early instead of compounding |
| **An evaluator-optimizer loop with clear criteria** (`qa --fix` patches whitelisted fields; creative failures go back to the plan) | Iteration only where the criteria are measurable, as the research recommends |
| **Narrow subagents with isolated context** (`frame-qa`, `insert-builder`, `ref-analyst`) that return a few lines | Exactly the "explore in a clean window, return a condensed summary" use of subagents |
| **A human checkpoint that code enforces** (hash-bound `approved.json`, a PreToolUse hook, `permissions.deny`) | Autonomy can grow everywhere else because this one boundary cannot be crossed by mistake |
| **Structured, file-based memory** (`analysis/*.json`, `history/`, `learnings/`, the technique library) loaded just in time | The context-engineering pattern: identifiers on disk, read on demand, never the whole library in context |
| **Caches by content hash** (ingest, inserts, segments) | A re-run that changes nothing costs nothing, which is what makes repeated automatic runs affordable |

### What is missing (found in the code and on disk)
| Gap | Evidence |
|---|---|
| **Nobody notices waiting work.** | `original`, `telugu` and `video-two` have had takes in `raw/` and no ingest since they were added. Nothing reported it except a one-line stage in the session-start hook, which says *where* a project is, not *what to do next* or *who* should do it |
| **No execution history.** | Every run's output was kept by hand: `projects/two-tutorials/r.ps1` is a home-made logger, and `logs/` holds 30+ ad-hoc files (`build-0215b.log`, `build-draft8.log`). No exit codes, durations or environment are recorded in one place, so a failure pattern or a slow step is invisible |
| **The orchestration lives in throwaway scripts.** | `draft.ps1` … `draft6.ps1`, `frames.ps1`, `commit.ps1` in the project folder: the same sequence (insert → validate → check → draft → qa) typed again each round |
| **The learning loop is starved.** | `learnings/ratings.jsonl` has **1** rating; `technique_stats.json` has 1 technique with any evidence; `LESSONS.md` has 3 rules. The two-tutorials final is rendered, but `reels learn` and `reels techniques rate` were never run on it (no `corrections/two-tutorials.json`). Learning that waits for a command nobody remembers does not happen |
| **Outcomes are not compared across videos.** | QA reports, capability gaps (`capability_gaps.md`), fetch refusals and decision logs are written per project and never read together. A gap that appears in every video never becomes a build task (pipeline audit 2026-12-15 §4 left this open) |
| **Blockers that only the creator can clear are buried.** | "Add a stock key", "type the 1.8 s of missing words", "approve again" sit inside long Markdown reports |

### What is unnecessarily complex (and what I left alone)
- `reels beats`, `reels moments` and `reels devices` overlap with `visuals` (pipeline audit §5). They are reports now,
  not decision makers, so they cost nothing at run time. Merging them is a refactor with no measurable gain for
  this ask, so it is **not** part of this change.
- The 45-command surface is large for an agent to choose from. Anthropic's tool-writing guidance is to consolidate
  workflows into fewer, higher-level tools. `reels next` does that for the common path without removing anything.

---

## 2. Research mapped to this system

| Principle (source) | What it means here | Where it lands |
|---|---|---|
| Start with the simplest thing; workflows for known steps, agents for open-ended ones (*Building effective agents*) | Measuring, planning rounds, QA and bookkeeping are known steps: code. Story reading, meaning, creative calls and notes are open-ended: Claude | Autopilot runs only code steps; Claude is woken for judgment items |
| Agents get ground truth from the environment each step, with stopping conditions (*Building effective agents*) | Decide the next step from files on disk, not from memory; cap the steps | `reels status` reads disk only; `reels next` stops at the first gate or after N steps |
| Multi-agent wins on broad, parallel work; costs about 15x chat tokens; poor fit when agents share context and depend on each other (*Multi-agent research system*) | A reel is a chain: ingest → story → meaning → visuals → render, each step reading the last. GPU steps must run one at a time on 6 GB. There is little to parallelise and much shared context | **No new agents.** Keep the three narrow subagents. Parallel subagents stay reserved for broad research tasks (reference mining, stock search over many queries) |
| Resumable state, checkpoints, deterministic retries (*Multi-agent research system*) | Every run should leave a record a later session can resume from | Run journal |
| Long-running work across sessions: a progress file, a JSON feature list with pass flags, a clean start-up routine, incremental steps (*Effective harnesses for long-running agents*) | Each new session should start from facts: what ran, what passed, what is next | `reels status --json` is the progress file; the session-start hook prints it; one step at a time |
| Consolidate tools, return high-signal concise output, actionable errors (*Writing tools for agents*) | One command that says the next action and its exact command line, in a few lines | `reels status` (concise by default, `--json` for detail), `reels next` |
| Context is a finite attention budget; just-in-time retrieval; structured notes outside the window (*Effective context engineering*) | Do not paste reports into context; point at them | Attention items carry a path and a command, not report text |
| Tool search and programmatic tool calling pay off above ~10K tokens of tool definitions or 3+ dependent calls (*Advanced tool use*) | Our tools are one CLI invoked through Bash, not API tool definitions; the dependent chain already runs inside one process (`plan build`) | Nothing to add: `plan build` and `reels next` are our "programmatic tool calling" |
| Infrastructure noise moves agent scores by several points; pin and record the environment, separate a guaranteed floor from a hard limit (*Infrastructure noise*) | Render speed, NVENC, FFmpeg build, model versions and free disk change outcomes. A step that fails once on a busy GPU is not a pipeline regression | Journal records the environment and duration of every run; insights separate infrastructure failures from logic failures and flag slow outliers; `tools.lock.yaml` + `doctor` stay the pin |
| Evals: grade outcomes, start from 20-50 real failures, regression suites near 100%, read transcripts (*Demystifying evals*) | QA is the outcome grader; real failures are in QA reports and the journal | Insights collect recurring QA failures across videos as the seed of an eval set; golden snapshots stay the regression suite |
| Gather context → act → verify → repeat (*Claude Agent SDK*) | The autonomous loop is: status (gather) → next (act) → validate/qa (verify) → journal (remember) | §3 |

None of the articles covers proactive triggering itself. The pattern here (an event source on a schedule, a
deterministic observer, an LLM only where judgment is needed) follows from their cost and simplicity principles.

---

## 3. Architecture decision

**Chosen: a hybrid, event-driven workflow with one orchestrating agent.**

| Option | Verdict | Reason |
|---|---|---|
| Single agent that does everything by prompt | No | Re-derives state every session, forgets runs, burns tokens on work code can do |
| Multi-agent (planner, critic, sound agent, visuals agent…) | No | Steps depend on each other and share one plan; about 15x token cost; GPU serial; the research names this as a poor fit. Benefit not measurable here |
| Hierarchical orchestrator over worker agents | Partly, already | Claude orchestrates; the three narrow subagents are the workers. No new layer |
| Always-on LLM daemon | No | Most of the time nothing has changed. A model that wakes every few minutes to learn that would cost money and GPU for no output |
| **Event-driven observer in code + autopilot for safe steps + Claude woken only for judgment** | **Yes** | Cheap when idle (a status pass reads JSON files in well under a second), acts on its own where the step is safe, and spends model tokens only where a decision needs judgment |

```
                ┌──────────────────────── events ────────────────────────┐
                │ new takes in raw/ · plan or story changed · a draft     │
                │ rendered · QA written · approval given · a schedule     │
                └─────────────────────────┬──────────────────────────────┘
                                          ▼
 OBSERVE   reels status  ── reads disk only ──►  attention items: what, why, owner, priority, exact command
                                          │
 DECIDE    policy (code): owner = code & step is on the safe list?  ── yes ─► ACT
                                          │ no
                         owner = claude ──► woken (session start, or a scheduled session) to judge
                         owner = creator ─► told plainly what only they can do (approve, add a key, type words)
                                          │
 ACT       reels next / reels watch: runs safe code steps, one at a time, until a gate or a step limit
                                          │
 VERIFY    the existing gates: plan validate, techniques check, qa
                                          │
 REMEMBER  run journal (every command: exit, duration, environment, parent run)
                                          │
 LEARN     reels insights: recurring QA failures, recurring capability gaps, infrastructure vs logic failures,
           slow steps, learning debt (finals never rated or learned from) ─► proposals; the creator confirms
```

### Boundaries: what runs on its own and what never does
| Class | Examples | Rule |
|---|---|---|
| **Safe, automatic** | `ingest` (cached, measures only), `plan build` (renders nothing), `plan validate`, `techniques check`, `qa` on an existing render, reports | The autopilot may run them unasked. They write analysis and plans only, which are reversible and versioned (`history/`) |
| **Needs the creator's ask** | `insert`, `render --draft`, web stock fetch beyond the brief, model downloads | Core development rule 1-4: no video is generated unless asked. The observer lists them; it never runs them |
| **Claude's judgment** | story and meaning review, the plan, creative fixes, notes into the pipeline | Surfaced as items for Claude; a session can be scheduled to pick them up |
| **Creator only, never automated** | `reels approve`, `approved.json`, spending, secrets in `.env` | Unchanged: hook, deny rules, hash check |

### How the system improves itself, and the limit on it
- Evidence accumulates automatically (journal, QA reports, gaps). **Conclusions** are proposed by `reels insights`
  and only become rules, ratings or code when the creator confirms them. This keeps the project's rule "learn only
  from explicit evaluations, never from it was generated, so it worked".
- Learning debt is itself an attention item: a final that was never rated or learned from shows up until it is.

### Reliability, noise and scale
- **Failure recovery.** Every step is idempotent or cached, so the autopilot simply re-runs from the observed state.
  A step that fails twice in a row with the same error is not retried a third time; it becomes an item with the
  journal line.
- **Infrastructure noise.** Each journal entry records platform, Python, FFmpeg version and duration. Insights mark
  a failure as *infrastructure* when its error is an environment error (out of memory, disk full, missing binary,
  timeout) and compare durations against the step's own median, so a slow machine is not mistaken for a slow
  pipeline.
- **Concurrency.** One autopilot at a time (a lock file); GPU steps stay serial.
- **Scale.** The observer is linear in the number of projects and reads only small JSON files.

---

## 4. What gets built, in parts

| Part | What | Measurable benefit |
|---|---|---|
| 1 | **Run journal** (`logs/journal.jsonl`, written by the CLI itself; `reels journal`) | Every run has exit, duration, environment and parent; replaces `r.ps1` and ad-hoc logs |
| 2 | **Observer** (`reels status [slug] [--json]`), used by the session-start hook | Waiting work, stale artifacts and creator blockers listed with owner and exact command; today 3 un-ingested projects and 1 unlearned final are invisible |
| 3 | **Autopilot** (`reels next <slug>`, `reels watch`) for safe steps only, locked, step-capped, journaled | The repeated sequence runs without a prompt; a scheduled `reels watch` ingests new footage on its own |
| 4 | **Insights** (`reels insights`, `logs/insights.md`) | Recurring failures, gaps, noise and learning debt across all videos in one report; proposals, never auto-applied |
| 5 | Wiring: hook, `reels-plan` / `reels-edit` skills, `CLAUDE.md`, `architecture.md` | Every session starts from the attention list |

**Not built, on purpose:** new agents, an always-on model loop, a vector memory, automatic rule promotion,
auto-rendering. Each fails the "measurable benefit for this system" test above or breaks a rule the creator set.

**Proposed, not built (needs the creator):** registering `reels watch` as a Windows scheduled task (a persistent
change on the machine), and a 20-task capability eval set drawn from the insights report once there are more videos.

---

## Since this was written (as of 2026-12-19)

Parts 1-5 are built and in `main`; the current shape is in [architecture.md](architecture.md) (Autonomy layer).
What changed after this design:

- Insights are written to `logs/insights.md` (machine-specific, like the journal), not under `learnings/`.
- The observer judges approval by the final render's own gate (`approval_state`: `approved.json` must match the plan's
  hash) and watches every plan input; a delivered final is not reopened by a later input change, and re-planning an
  approved reel is a judgment item for Claude, never an automatic rebuild.
- `reels qa` writes `analysis/qa_constraints.json`; `plan/qa_feedback.py` routes its story and motion findings to
  `visuals`, `pacing`, Claude or `insights`, and the observer asks for a rebuild when the constraints are newer than
  the Visual Plan.
- The autopilot's safe list is `ingest`, `plan build`, `qa` and `doctor`; optional voice/music separation
  (`reels separate`) and web stock fetches are never run by it.
- Still proposed, not built: `reels watch` as a Windows scheduled task, and the capability eval set.
