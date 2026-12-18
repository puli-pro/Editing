---
name: reels-plan
description: Plans a 9:16 reel (Instagram Reels, YouTube Shorts) from ANY speech footage: phone talking head, retakes, one long take, interview or podcast clip, screen recording with voice-over, landscape or 1080p source, English, Telugu, Tenglish or Hindi. Runs `reels ingest`, reads the packed transcript, picks the best take of each line, shapes the hook and beats, reviews caption spelling, and writes plan.md plus an edit_plan.json anchored to word IDs, then renders the first draft. Use whenever the user drops new footage, takes or a clip, or asks to plan, cut, trim, pick takes, find the hook, or turn a video into a reel or short, even if they never say 'plan'. Stops at the first draft; feedback and revisions belong to reels-edit; looks, presets and effects belong to reels-style.
---

# reels-plan

## Hard rules (read first)
1. **Never run `reels approve`, and never create, edit or delete `approved.json`.** The user runs `uv run reels approve <slug>` in their own terminal, even when they ask Claude to run it (the hook and the console check refuse it by design): prepare everything, then ask them to run the one command.
2. Segments are word ranges (`from_word`, `to_word`). Never write seconds into `edit_plan.json`.
3. Never edit `analysis/words.json`. Fix caption text with `word_overrides`, recording what it replaced:
   `"w_0042": {"text": "Claude", "was": "cloud"}`. Only write overrides the user confirmed, plus the sure ones from
   `reels asr-fix --apply` (marked `"auto": true`, listed in plan.md with timestamps for veto).
4. Every segment, moment and insert needs a `reason` the user can read in one breath.
5. Read `takes_packed.md`. Do not open `words.json` whole; use `reels captions` for word-level detail.
6. Never assume the footage matches the last project. Classify it first ([references/footage-situations.md](references/footage-situations.md)) and tell the user about anything the tool cannot do (for example Hindi captions) before spending time on it.
7. No video renders unless the user asks for one (core development rule); a first draft for a real reel is asked for.
The finished look follows `docs/creative-direction.md` (reference: https://santoshclaudeskill.pages.dev/), decided
from this footage: theme from `reels look`, techniques from `reels techniques select`, graphics from the words.
8. **Pipeline first, not just the video.** Any correction or input from the creator must go into the pipeline (code, rules, presets, templates, skills) or into the learning we have built (`reels learn` → glossary and LESSONS.md, `reels techniques rate` → technique stats, the technique library and relations), not only into one video's plan. Fix the video too, but the fix that matters is the one every future video inherits.

## Steps
0. **Where things stand.** `uv run reels status <slug>` lists what needs attention and who owns it. Let
   `uv run reels next <slug>` run the safe steps (ingest, plan build, qa without --fix); it stops at the first step
   that needs your judgment or the creator's ask. Never work from memory of an earlier session.
0b. **Guard.** Claude Code must be started in the repo folder, or the approval hook, rules and `frame-qa` do not load.
   If unsure, run `uv run reels doctor` and check the `claude guard` line.
1. **Lessons.** Read `learnings/LESSONS.md` (rules from the creator's past corrections) and apply every one that fits
   this footage; name the ones you applied in plan.md. `reels captions` (step 12) marks words fixed before as KNOWN.
2. **Project.** If `projects/<slug>/` does not exist, run `uv run reels new <slug>` and copy or ask for the takes in
   `raw/` (one project per video: every file in `raw/` is treated as a take). Read `brief.yaml`; ask only about blanks
   that change the cut: goal, target length, must-keep lines, `handle` for follow graphics.
3. **Ingest.** `uv run reels ingest <slug>`. Re-running with unchanged takes is a cache hit; `--force` only if the
   brief's language or glossary changed.
4. **Classify and read.** Compare `analysis/probe.json`, `diagnostics.json` and the take headers in
   `analysis/takes_packed.md` with [references/footage-situations.md](references/footage-situations.md): language,
   aspect and resolution, face or no face, one take or many, music bed, several speakers, length. Write the findings
   in plan.md's first lines. Then read `takes_packed.md` (‹n› = `w_{n:04d}` every 3rd word, ‖x = pause, `word?` =
   low confidence). Read the `Audio:` and `Untranscribed speech` lines first:
   - **Music bed**: no pauses to trim, tightening is off and every cut also cuts the music: prefer contiguous
     segments and cuts at sentence ends, and tell the user that a voice-only recording gives a tighter reel.
   - **Untranscribed speech**: keep that stretch inside a segment, list it in plan.md and ask for the words.
5. **Provisional plan.** The analysis commands (`look`, `profile`, `techniques`, `devices`, `moments`) read a valid
   plan. Write a one-segment `edit_plan.json` over the whole take (reason: "provisional, for analysis"), run
   `uv run reels plan validate <slug>`, then replace it in step 10. Learning ignores everything before the first draft.
6. **Pick takes** ([references/take-selection.md](references/take-selection.md)): for each line the last complete,
   clean take; cut dead air and filler between lines; never inside a word.
7. **Shape and pace.** The hook's first word within 0.3 s; build, payoff, then a loop or one ask at the end. Drop
   repeats. Aim inside `target_seconds`. Something changes every 2.5-4 s, no hold past the preset's limit: split at
   sentence breaks. Natural zoom (Revision 6): hold 1.00; a slow `push` up to 1.12 on the hook or an emotional
   beat; a punch-in of 1.18-1.22 only on a topic shift, a return from a graphic or a jump cut (less on 1080p
   sources; they upscale). Never alternate small zooms cut after cut: `plan validate` warns on it.
8. **Retrieve techniques.** First `uv run reels playbook <slug>` (`analysis/playbook.md`): the likely format, three
   story spines to compare, hook archetypes and a pacing mode, from `library/playbook/`. Compare the three spines,
   score them 0-3 on the rubric in `library/playbook/decision_policy.md` section 7, and write the winner and why in
   plan.md; the format's preset is the nearest one, not an order. The format also steers technique selection; if it
   is the wrong shape for this video, fix it with `uv run reels playbook <slug> --format <id>` before selecting. Then `uv run reels look <slug>`, then `uv run reels techniques select <slug>` (profile in
   `analysis/profile.json`, recipe in `analysis/techniques.md`): only what this video's signals earn, judged as a
   combination against this footage. Then `uv run reels techniques blueprint <slug>` (`analysis/blueprint.md`): the
   best recipe atom per technique (parameters to adapt, from which reference), word windows, relations with their
   basis (validated > observed > curated > predicted). Plan from the blueprint; depart from it only with a reason in
   plan.md. More: `uv run reels techniques search <words> --for <slug>`.
9. **Caption spelling first, then the Story Graph.** As soon as `edit_plan.json` has its segments, run `uv run reels asr-fix <slug> --apply` and ask the creator about the doubtful ones: graphics are built from these words. Once the story is reviewed, `uv run reels plan build <slug>` runs profile, style (the look from the content: `analysis/style.md`), visuals, pacing and layouts in order until the plan stops changing (use it instead of running those one by one; it renders nothing). Run `uv run reels prosody <slug>` then `uv run reels story <slug>`: a draft of what each idea is FOR (`analysis/story.json`, `story.md`). You judge it: fix the role of each idea, write the claim in the speaker's meaning, keep 0-2 emphasis words per idea (the stressed words are only a measurement; the speaker's meaning decides), set `hook_formula` on the hook, link an `open_loop_id` to its later `payoff_id`, set `need` (face, demo, metric, list, contrast), then set `"status": "reviewed"` and run `reels story <slug> --check`. `reels beats` follows the story. Then `uv run reels semantics <slug>` (`analysis/semantics.md`): what each idea MEANS, drafted from your claims. Review it: the exact UI labels in the order the speaker means them, codes as key items, `show: stock` with a short English `stock_query` where real footage helps, `show: face` where nothing should compete; set `"status": "reviewed"` and run `--check`. Pictures are built from this before keywords. Then run `uv run reels visuals <slug>` (`analysis/visuals.md`): one picture per idea, with fallbacks, plus a slideshow-risk check; fill its `?` fields, keep the high-scoring ones, and add them to `inserts`. Drop an idea's picture if the face carries it better. `uv run reels beats <slug>` shows the same plan idea by idea (`analysis/beats.md`): what the viewer
   SEES for every idea, every 4-6 s, from the primitives `flow_diagram`, `code_or_search_pill`, `comparison_strike`,
   `stat_split_card`, `step_checklist`, `ui_mockup`. A tutorial of 45-60 s carries 6-10 beats; the hook and the
   call to action stay on the face; after 2 graphics in a row the face checks in (~1.5 s); one focal graphic at a time;
   nothing ever covers the face (a full card shows the speaker in a shaped window: data `speaker`). Fill every `?`
   from the words (exact labels, the real code) or ask; pick the surface from this video (`glass_dark` default,
   `clean_light` in a light room, `minimal_card`), never the reference's paint. Graphics enter with a bridge
   (blur-through for UI cards, an eased 180 ms slide with a soft pop for overlays). Then
   `uv run reels moments <slug>` (beats: secret, reveal, question, warning, number, ask,
   pause) and `uv run reels devices <slug>` (header, chapter cards, props, UI demo, recap, follow, kinetic text)
   for what the beat script did not cover. One device on screen at a time, one per idea, each on its word
   ([references/creative-pass.md](references/creative-pass.md) 4b-4d). A payoff the hook promised may earn a moment
   with no cue word: add it with a reason (`techniques check` will name it as your judgment). UI demos show only the
   labels the speaker names plus neutral filler ("Other"); never imitate a real app's screens.
9b. **Composition, only after the inserts exist.** `uv run reels eyes <slug>` (older projects: adds eye points),
    `uv run reels hands <slug>` (CPU, cached; needs `reels setup --hands` once and the creator's OK to download),
    then `uv run reels pacing <slug>` (glide length and where the framing moves, from the clip's own energy) and
    `uv run reels layouts <slug>` (speaker compositions from `library/compositions.yaml`, only those the technique recipe chose, placed by eye-line; a move makes room for the graphic. `reels visuals` also adds word moments: check their words for misheard spellings. Fallback when none is earned: a large graphic makes the speaker step into a window; the graphic is fitted to the
    stage). Read what they propose, then `--apply` what you agree with (both change the plan: re-approval). Set
    `framing: {"grid": "eyes"}` so every crop puts the eyes on the eye-line and follows them. Give automatic graphics
    `place: auto`. Nothing is placed from a fixed position: faces, eyes and hands decide, and the render warns when
    no free space exists (read it, do not hide it).
9c. **Sound.** `uv run reels sound <slug>` shows what the render will do: leveling between takes, room tone, the music dip, and every sound cue with its reason (graphics sound by what they are; nothing under 1 s). Change a cue with a plan `sfx` entry (it is never doubled), or switch automatic sounds off with `"sfx_auto": false`. A source with music under the voice cannot be tightened: say so, and recommend a voice-only recording next time.
10. **Write two files**:
    - `edit_plan.json`, exactly as in [references/edit-plan-schema.md](references/edit-plan-schema.md) (inserts carry
      `template` + `data` with word IDs in `at`).
    - `plan.md`: one line per segment with the spoken text and its reason, the creative choices, total length,
      and anything you were unsure about.
11. **Check and validate.** `uv run reels techniques check <slug>` (conflicts, density, one ask, bookends, contrast;
    writes `qa/visual_checklist.md`), then `uv run reels plan validate <slug>` until `plan is valid` with no pacing
    warnings. Wrong text means a wrong word ID.
12. **Review captions.** `uv run reels asr-fix <slug> --apply` first: high-confidence English near misses
    (సెలెట్ → select) go into `word_overrides` marked `"auto": true` (the creator's rule, 2026-12-10); list them in
    plan.md under "Applied automatically (veto any)". Every near miss you report, applied or asked, carries its reel
    time and source time (the creator's rule, 2026-12-10); copy the rows from `analysis/asr_fixes.md`. Then `uv run reels captions <slug>` for the rest (names,
    brands, the ambiguous near misses from `analysis/asr_fixes.md`): a table `w_id: was -> text` in plan.md, and ask
    before writing those. Copy `was` from words.json. Choose `captions.display`: `hybrid` (default: captions on
    talking-head bridges only), `key_phrases`, or `full` when asked. Any plan change sets the old qa_patch aside.
13. **First draft (when asked).** `uv run reels insert <slug> <id>` for each insert, `uv run reels render <slug>
    --draft`, `uv run reels qa <slug> --fix --no-drift`, `frame-qa` on `qa/sheet.jpg` + `qa/visual_checklist.md`,
    then `uv run reels techniques rate <slug> --source review --good ... --bad ...`. Reading QA and fixing it is
    **reels-edit**'s job. Tell the user the draft path, the QA result and the verdict. Never hide a failure.
14. **Stop.** Ask the user to watch the draft and to confirm the caption fixes. From here **reels-edit** owns notes,
    re-renders and the final. Only the user approves: `uv run reels approve <slug>` in their own terminal.

## Captions and Telugu
- `captions.mode`: `te-mixed` (default for `te-en`: Telugu script, English loanwords in English), `tenglish`
  (all Latin letters), `te-script` (everything as spoken), `english` (English speech only; no translation).
  The plan's mode wins, then the brief's `caption_mode`, then the language default.
- Loanwords (card, bank, store, app, transfer...) are recovered from Telugu script automatically; near misses
  (సెలెట్ for select) are fixed by `reels asr-fix --apply` when sure, asked when ambiguous (క్లీడ్: click or code?).
- `captions.display` (what shows) is separate from `captions.mode` (which script). Captions sit in the platform's
  `caption_band` (~73% of the height, below hands and chest); graphics stay above it.
- Add names and brand words to the brief's `glossary`: they help transcription and te-mixed recognition.
- Framing follows the person talking in each segment; set `center` only to override it.
- For real accuracy numbers: `uv run reels reference init <slug>`, the user corrects `reference.txt`, then
  `uv run reels reference score <slug>`.
