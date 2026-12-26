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
3. **Ingest.** `uv run reels ingest <slug>`. Re-running with unchanged takes is a cache hit; A changed
   language or glossary in the brief transcribes again by itself; `--force` redoes everything. If it prints ACTION REQUIRED about the language, ask the user, then run the
   matching command it lists before planning.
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
9. **Understand before pictures (your judgment).** `plan build` (9a) drafts these when missing, but the pictures are
   only as good as your review, so do it first:
   - `uv run reels asr-fix <slug> --apply`: sure near misses go into `word_overrides` (`"auto": true`); ask the
     creator about the doubtful ones. Graphics are built from these words.
   - `uv run reels prosody <slug>`, then `uv run reels story <slug>` (`analysis/story.md`): what each idea is FOR.
     Fix each role, write the claim in the speaker's meaning, keep 0-2 emphasis words per idea (stress is only a
     measurement; meaning decides), set `hook_formula` on the hook, link `open_loop_id` to its `payoff_id`, set `need`
     (face, demo, metric, list, contrast). Then read how the ideas connect: confirm or fix each `links` entry (an
     earlier idea this one contradicts, proves, answers, explains, exemplifies, results_from, delivers, restates,
     corrects, refines or qualifies; a corrected slip's wrong value never goes on screen: `visuals` keeps a slip on the
     face, captions never emphasise it, and `reels qa` fails a hand edit that draws or emphasises it), set
     `importance` (core never trims; trimmable = a restatement you will cut: cut its words in the plan and delete its
     node, which needs approval again like any cut), `viewer_effect`
     (curiosity, surprise, clarity, reassurance, urgency: what the viewer should feel, not how it was said; set it
     only where it matters, since each one steers pacing), confirm or rename the drafted `section`s (multi-topic
     videos only; delete them if the reel is one topic), and clear each `uncertain` field you have judged; leave it where the words truly do
     not say. Then `"status": "reviewed"` and `reels story <slug> --check` (it lists the calls still open).
   - `uv run reels semantics <slug>` (`analysis/semantics.md`): what each idea MEANS. Exact UI labels in the order
     meant, codes as key items, `show: stock` with a short English `stock_query` where real footage helps,
     `show: face` where nothing should compete; `"status": "reviewed"` and `--check`.
9a. **Build the plan (code).** `uv run reels plan build <slug>` (or `uv run reels next <slug>`, which runs it when
   its inputs changed). One command, never the planners one by one: it applies asr-fix, makes look and hands when
   missing, then runs profile, style, visuals, pacing, layouts and speech until the plan stops changing, fetches web stock
   when the brief allows it and a key is set, and ends with `reels enhance --apply`. It renders nothing. Then read what it decided, and change only what you
   disagree with:
   - `analysis/visuals.md`: one picture per idea with fallbacks, word moments, slideshow risk. Fill any `?` field
     from the words (exact labels, the real code) or ask; drop a picture the face carries better; write overrides in
     `visual_overrides.json` (they win over the automatic pick and survive the next build). Each item shows the
     concept it looked for, the pick, every runner-up with its exact swap line, what was passed over and why, and an
     unsure fit. Per idea id: `use` (`face`, a primitive or `asset:<id>`), `reject` (clip ids), `accept: true` (clears
     an unsure fit) and `from_word` (keeps the entry on its idea when the story is re-drafted; an entry that matches
     nothing is reported). A drafted concept is always flagged: confirm it in `semantics.json` (`stock_query`).
   - `analysis/phrases.md` (which words of each phrase go large, one, several or all: correct `hero_words` and `emphasis` in `phrases.json`, set `"status": "reviewed"`,
     `uv run reels phrases <slug> --check`) and `analysis/speech_design.md` (how each phrase is set, where, and why one
     fell back). A changed Phrase Map needs another `plan build`. `"speech_design": false` turns it off.
   - `analysis/style.md` (preset, the measured mood and what it chose, caption words and motion, rhythm, zoom cap, sound level) and the pacing and layout
     lines in the plan. A segment you pace by hand gets `"pacing": "manual"`, so the build keeps it.
   - The rules the build follows: 6-10 pictures per 45-60 s tutorial, hook and call to action on the face, a face
     check-in after 2 graphics in a row, one focal graphic at a time, nothing on a face (a full card shows the speaker
     in a shaped window), the surface from this footage (`glass_dark`, `clean_light`, `minimal_card`), never the
     reference's paint. UI demos show only the labels the speaker names plus neutral filler; never a real app's screens.
   - Reports, not planners: `reels beats` (the Visual Plan idea by idea), `reels moments` and `reels devices` (cue
     words). Read them only for an idea the Visual Plan missed; add it by hand with a reason (`techniques check` names
     it as your judgment).
9b. **Composition.** Older projects without eye points: `uv run reels eyes <slug>`, then build again. Hands are
    measured by the build when the model is on disk (`reels setup --hands` needs the creator's OK to download).
    Framing is `{"grid": "eyes"}` and automatic graphics are `place: auto`: faces, eyes and hands decide placement,
    and the render warns when no free space exists (read it, do not hide it).
9c. **Sound.** `uv run reels sound <slug>` shows what the render will do: leveling between takes, room tone, the music dip, and every sound cue with its reason (graphics sound by what they are; nothing under 1 s). Change a cue with a plan `sfx` entry (it is never doubled), or switch automatic sounds off with `"sfx_auto": false`. A source with music under the voice cannot be tightened: say so, and recommend a voice-only recording next time.
10. **Write two files**:
    - `edit_plan.json`, exactly as in [references/edit-plan-schema.md](references/edit-plan-schema.md) (inserts carry
      `template` + `data` with word IDs in `at`).
    - `plan.md`: one line per segment with the spoken text and its reason, the creative choices, total length,
      and anything you were unsure about.
11. **Check and validate.** `uv run reels techniques check <slug>` (conflicts, density, one ask, bookends, contrast;
    writes `qa/visual_checklist.md`), then `uv run reels plan validate <slug>` until `plan is valid` with no pacing
    warnings. Wrong text means a wrong word ID.
12. **Review captions.** `plan build` already applied the sure near misses (`"auto": true`). List them in plan.md
    under "Applied automatically (veto any)", each with its reel time and source time (the creator's rule,
    2026-12-10; copy the rows from `analysis/asr_fixes.md`). Then `uv run reels captions <slug>` for the rest (names,
    brands, the ambiguous near misses): a table `w_id: was -> text` in plan.md, and ask before writing those. Copy
    `was` from words.json. Choose `captions.display`: `hybrid` (default: captions on talking-head bridges only),
    `key_phrases`, or `full` when asked. Any plan change sets the old qa_patch aside.
13. **First draft (when asked).** `uv run reels insert <slug> <id>` for each insert, `uv run reels render <slug>
    --draft`, `uv run reels qa <slug> --fix --no-drift`, `frame-qa` on `qa/sheet.jpg` + `qa/visual_checklist.md`,
    then `uv run reels techniques rate <slug> --source review --good ... --bad ...`. Reading QA and fixing it is
    **reels-edit**'s job. Tell the user the draft path, the QA result and the verdict. Never hide a failure.
14. **Stop.** Ask the user to watch the draft and to confirm the caption fixes. From here **reels-edit** owns notes,
    re-renders and the final. Only the user approves: `uv run reels approve <slug>` in their own terminal.

## Captions and Telugu
- One caption format per video (creator, 2026-12-20). `captions.mode`: `tenglish` (**the default for any Telugu
  speech**: "Nenu meeting ki velthunna"), `te-mixed` ("Mix": Telugu script, English words in English, "నేను meeting కి
  వెళ్తున్నా"), `te-script` ("Telugu": everything in Telugu script), `english` (English speech only; no translation).
  The plan's mode wins, then the brief's `caption_mode` (`tenglish`, `mix`, `telugu` also accepted), then the default.
  Don't write a mode into the plan unless the creator chose one. `reels captions <slug> --formats` previews the three
  for choosing; the render burns in and writes (`<render>.<format>.srt`) only the chosen one.
- Loanwords (card, bank, store, app, transfer...) are recovered from Telugu script automatically; near misses
  (సెలెట్ for select) are fixed by `reels asr-fix --apply` when sure, asked when ambiguous (క్లీడ్: click or code?).
- Speech design sets the spoken phrases as type; plain captions carry only what it leaves (unsure words, slips, no
  free room). Tenglish words start upper case.
- `captions.display` (what shows) is separate from `captions.mode` (which script). Captions sit in the platform's
  `caption_band` (~73% of the height, below hands and chest); graphics stay above it.
- Add names and brand words to the brief's `glossary`: they help transcription and loanword recognition.
- Framing follows the person talking in each segment; set `center` only to override it.
- For real accuracy numbers: `uv run reels reference init <slug>`, the user corrects `reference.txt`, then
  `uv run reels reference score <slug>`.
