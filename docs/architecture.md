# Architecture

The full reasoning and sources are in [plan.md](plan.md); later revisions there win over earlier text.
Current state and settled decisions: [../HANDOFF.md](../HANDOFF.md).

## The one rule

**Code measures and executes. Claude judges and plans. You approve.**
Anything that must hold every time lives in the CLI or a hook, not in skill prose. Creative choices are decided
from the content (measured signals), never from constants.

## Pipeline at a glance

Every diagram here is Mermaid source: GitHub renders it, and you edit it as text in this file. When a stage changes,
change its diagram in the same commit. Legend used throughout: rounded boxes are commands run by code, rectangles
are files, diamonds are decisions, and the hexagon is a human step. Colours: blue = measurement, purple = Claude's
judgment, green = the creator, orange = rendering, grey = files.

```mermaid
flowchart TD
    raw[/"raw/ takes, 9:16 or landscape"/]:::file

    subgraph S1["1 · Measure (code)"]
        ingest("reels ingest<br/>(+ eye points; reels eyes backfills)"):::code
        hands("reels hands<br/>MediaPipe hands, CPU, kept ranges only"):::code
        look("reels look"):::code
        profile("reels profile"):::code
        asrfix("reels asr-fix --apply"):::code
        separate("reels separate (optional)<br/>Demucs voice/music stems,<br/>isolated uv worker"):::code
    end

    subgraph S2["2 · Understand and propose (code)"]
        select("reels techniques select<br/>Compatibility Engine"):::code
        prosody("reels prosody<br/>loudness · pace · pauses"):::code
        story("reels story<br/>Story Graph: roles, links, importance,<br/>viewer effect, sections (Claude reviews)"):::code
        semantics("reels semantics<br/>what each idea means:<br/>labels, codes, stock query (Claude reviews)"):::code
        build("reels plan build<br/>asr-fix, then profile → style → visuals →<br/>pacing → layouts → speech until the plan stops changing"):::code
        beats("reels beats (report)<br/>the Visual Plan idea by idea"):::code
        styl("reels style<br/>preset, captions, rhythm, zoom cap, sound level,<br/>art direction (from content + brief)"):::code
        speech("reels phrases · reels speech<br/>each phrase's large words, face, size,<br/>place and motion; punches on peaks"):::code
        pacing("reels pacing<br/>glide length, where the framing moves,<br/>cut rhythm (from energy + story)"):::code
        layouts("reels layouts<br/>speaker compositions by eye-line,<br/>chosen by the Compatibility Engine"):::code
        visuals("reels visuals<br/>Visual Plan + pre-compose check<br/>+ caption impact + persistent title<br/>+ word moments"):::code
        needs("needs detection<br/>static stretch · topic shift · stress ·<br/>numbers · contrast · steps · state"):::code
        caps[("library/capabilities.yaml<br/>what we can show, per need")]:::file
        ladder("sources ladder, tiers 1-5<br/>drawn primitive → library →<br/>web stock (opt-in) → generated (opt-in) → face"):::code
        gaps("analysis/capability_gaps.md"):::file
        overrides[/"visual_overrides.json<br/>your manual picks (optional)"/]:::file
        assets[("assets/<br/>sidecar + licence")]:::file
        devmom("reels moments · reels devices<br/>(reports: what the words earn)"):::code
        blueprint("reels techniques blueprint"):::code
        enhance("reels enhance --apply<br/>scenes · colour correction + grade ·<br/>voice chain + mix · steadying<br/>(last step of plan build)"):::code
    end

    subgraph S3["3 · Plan (Claude, reels-plan skill)"]
        write["Claude reads what plan build decided,<br/>edits edit_plan.json, writes plan.md<br/>(visual_overrides.json survive the next build)"]:::claude
        check("reels techniques check"):::code
        validate("reels plan validate"):::code
        valid{"plan valid,<br/>no pacing or zoom warnings?"}
        captions("reels captions<br/>ambiguous fixes asked"):::code
    end

    subgraph S4["4 · Build and check (only when asked)"]
        insert("reels insert per beat or device<br/>HyperFrames → transparent .mov"):::render
        sound("reels sound<br/>leveling · room tone · music dip · cues"):::code
        draft("reels render --draft<br/>eye-line grid, layouts, caption routing,<br/>placement off faces and hands<br/>opt-in --segment-cache (never --final)"):::render
        qa("reels qa --fix --no-drift<br/>+ story and motion rows"):::code
        qaok{"QA pass?"}
        frameqa["frame-qa subagent<br/>contact sheet + visual checklist"]:::claude
        notes{"creator's notes?"}
    end

    subgraph S5["5 · Approve and deliver"]
        approve{{"creator runs reels approve<br/>(never Claude)"}}:::human
        final("reels render --final<br/>refused unless hashes match"):::render
        deliver("reels qa · reels cover · reels golden snapshot"):::code
    end

    subgraph S6["6 · Learn (every note feeds the pipeline)"]
        rate("reels techniques rate"):::code
        learn("reels learn → /reels-learn"):::code
        pipe["pipeline change:<br/>code, rules, presets, templates, skills"]:::claude
    end

    raw --> ingest --> look --> profile --> select
    ingest --> asrfix
    select --> blueprint
    profile --> beats
    ingest --> prosody --> story --> beats
    story --> semantics --> visuals
    story --> pacing
    build -. "runs in order" .-> styl & visuals & pacing & layouts & speech
    prosody --> speech
    story --> speech
    speech -- "--apply: lockups + quiet lines (source: speech)" --> write
    build -. "then" .-> enhance
    enhance -. "per-segment grade, steadying crop,<br/>measured voice chain, ducking, fades" .-> draft
    qa -. "qa_constraints.json: story and motion findings" .-> build
    separate -. "stems, when the plan opts in" .-> draft
    visuals -. "a large graphic over the speaker" .-> layouts
    layouts -- "--apply: layout · graphic slot · eye grid" --> write
    ingest --> hands
    hands -. "analysis/hands.json: placement and caption routing at render" .-> draft
    prosody -. "word levels: take leveling" .-> sound
    sound -. "same functions as the render" .-> draft
    prosody --> pacing
    pacing -- "--apply: zoom · transition · ramp_ms" --> write
    plan_fixed["plan's punch-ins · caption pops · kinetic titles"]:::file --> visuals
    assets --> visuals
    visuals --> needs --> caps
    caps -- "a capability serves it,<br/>slots filled from the transcript" --> visuals
    caps -- "no capability serves it" --> ladder --> gaps
    overrides -. "use · reject · accept · from_word:<br/>beats every automatic pick" .-> visuals
    visuals -- "--apply: source:auto entries" --> write
    visuals --> write
    prosody --> profile
    asrfix --> beats
    asrfix --> devmom
    beats -. "read for a missed idea" .-> write
    devmom -. "read for a missed idea" .-> write
    blueprint --> write
    write --> check --> validate --> valid
    valid -- "no: wrong word ID, pacing, zoom" --> write
    valid -- yes --> captions --> insert --> draft --> qa --> qaok
    qaok -- "mechanical fail: qa_patch.json" --> draft
    qaok -- "creative fail: plan change" --> write
    qaok -- pass --> frameqa --> notes
    notes -- "yes: reels-edit diffs the plan" --> write
    notes -- "no" --> approve --> final --> deliver --> rate --> learn
    notes -. "every note" .-> pipe
    learn -.-> pipe
    pipe -. "next video inherits it" .-> ingest

    classDef code fill:#E8F1FF,stroke:#3B6FD8,color:#0B1B3A
    classDef claude fill:#F1E9FF,stroke:#7B4BD6,color:#20113D
    classDef human fill:#E6F7EC,stroke:#2E9B57,color:#0C2E19
    classDef render fill:#FFF0E0,stroke:#D9822B,color:#3A1F05
    classDef file fill:#F2F2F2,stroke:#888888,color:#222222
```

### Decision points

| Decision | Who | Where it is enforced |
|---|---|---|
| Is the plan valid (word IDs, overrides, pacing, zoom)? | code | `plan/schema.py` `validate`, `zoom_warnings`, `pacing_warnings` |
| Does the technique combination hold together? | code | `refs/techniques.py` check, `qa/visual_checklist.md` |
| Which picture does each idea get? | code proposes (`reels plan build`), Claude decides | `plan/visuals.py` (reads `semantics.json` and the Story Graph's links, importance, effects, sections and uncertainty; asks `plan/engine.py`), clips ranked by `plan/assets.rank` and stock by `plan/fetch.rank_stock` against `plan/sources.concept`, `visual_overrides.json` (use / reject / from_word), plan `inserts`; `reels beats` is a report of it (`docs/visual-selection-2026-12-19.md`) |
| What does each idea mean, and how does it link to the others? | code drafts, Claude reviews | `plan/story.py`, `plan/story_reading.py`, `plan/semantics.py` (`--check`) |
| Is a caption fix sure or ambiguous? | code | `plan/asr_fix.py` (auto vs ask) |
| Does QA pass, and is a failure mechanical or creative? | code | `qa/checks.py`, `qa_patch.json` whitelist |
| How is each spoken phrase set, or left to plain captions? | code drafts, Claude reviews the Phrase Map | `plan/phrases.py` (`--check`), `plan/speech_design.py`, `library/playbook/speech_grammar.yaml` |
| Which faces, entrances, ink, accent and transitions suit this video? | code | `plan/art_direction.py`, `library/creative/art_direction.yaml` (written to `style.art`) |
| Where does a graphic or caption go? | code, at render time | `plan/placement.py`, `plan/caption_routing.py` (one obstacle list: faces, fixed graphics, caption strips, automatic graphics; hands as hard then soft obstacles); unsolved moments warn, never hide |
| Is the draft good? | frame-qa subagent, then the creator | `.claude/agents/frame-qa.md`, `reels techniques rate` |
| Is the plan approved? | the creator only | `reels approve` + `require_approval.py` hook + hash check in `render --final` |

## 1 · Ingest and measurement

```mermaid
flowchart LR
    raw[/"raw/*.mp4<br/>one project = one video,<br/>every file a take"/]:::file
    probe("probe<br/>ffprobe: size, fps, rotation, audio"):::code
    audio("speech audio<br/>16 kHz mono, voice band"):::code
    asr("ASR adapter<br/>IndicWhisper medium, windowed<br/>faster-whisper for English"):::code
    snap("word snapping<br/>to the audio envelope"):::code
    sil("silences + diagnostics<br/>music bed? untranscribed speech?"):::code
    faces("faces<br/>MediaPipe on CPU, sampled"):::code
    shots("source shots<br/>cuts already in the footage<br/>(plan build measures them when missing)"):::code
    pack("takes_packed.md<br/>‹n› word IDs, ‖ pauses, word? low confidence"):::code

    words["analysis/words.json<br/>immutable"]:::file
    probej["analysis/probe.json"]:::file
    facesj["analysis/faces.json"]:::file
    diag["analysis/diagnostics.json<br/>silences.json"]:::file
    packed["analysis/takes_packed.md"]:::file

    raw --> probe --> probej
    raw --> audio --> asr --> snap --> words
    audio --> sil --> diag
    raw --> faces --> facesj
    raw --> shots --> shotsj["analysis/shots.json"]:::file
    words --> pack
    diag --> pack
    pack --> packed

    classDef code fill:#E8F1FF,stroke:#3B6FD8,color:#0B1B3A
    classDef file fill:#F2F2F2,stroke:#888888,color:#222222
```

Re-running `reels ingest` with unchanged takes is a cache hit (content hash). GPU steps run one at a time.

### Which language is spoken (2026-12-26)

```mermaid
flowchart TD
    brief{"speech_language<br/>in brief.yaml?"}
    names("languages.py<br/>telugu → te-en · hindi → hi-en ·<br/>an unknown name is refused"):::code
    vote("diagnose.probe_language<br/>the whole clip + up to six speech regions"):::code
    sure{"sure?<br/>(English inside Telugu-English is expected)"}
    ask{{"at a terminal: ask which language and<br/>caption format, save them in the brief"}}:::human
    asr("transcribe in that language"):::code
    loop{"does the transcript<br/>repeat itself?"}
    warn("ACTION REQUIRED: the exact commands;<br/>plan validate warns until the brief is set"):::code
    ok["analysis/words.json"]:::file

    brief -- "set, or --language" --> names --> asr
    brief -- "blank or auto" --> vote --> sure
    sure -- yes --> asr
    sure -- "no, a person is there" --> ask --> asr
    sure -- "no, unattended" --> warn
    warn -. "carries on with the best guess" .-> asr
    asr --> loop
    loop -- no --> ok
    loop -- "yes: likely made-up speech" --> warn

    classDef code fill:#E8F1FF,stroke:#3B6FD8,color:#0B1B3A
    classDef human fill:#FFF3D6,stroke:#C98A00,color:#3A2A00
    classDef file fill:#F2F2F2,stroke:#888888,color:#222222
```

`manifest.json` records the language really used (`detected` when ingest found it), so confirming the same language, or
choosing only a caption format, is a cache hit; a different language transcribes again.

## 2 · Creative intelligence: from references to this video's recipe

```mermaid
flowchart TD
    subgraph LIB["Repo-level knowledge (grows with every reference and rating)"]
        refs[/"reference reels"/]:::file
        analyze("reels refs analyze<br/>hard cuts, soft changes, cutaways"):::code
        card["ref-analyst card<br/>library/refs/#lt;id#gt;.md"]:::claude
        atomize("reels refs atomize"):::code
        recipes["library/recipes/#lt;ref-id#gt;.json<br/>recipe atoms: layout + paint"]:::file
        extract("reels refs extract"):::code
        techniques["library/techniques/*.yaml<br/>signals · apply · verify · status"]:::file
        relbuild("reels relations build"):::code
        relations["library/relations.json<br/>complements · conflicts · requires<br/>basis: validated › observed › curated › predicted"]:::file
        stats["learnings/technique_stats.json<br/>ratings capped ±25%"]:::file
    end

    subgraph VID["This video"]
        lookj["analysis/look.json<br/>theme, halo, grade, wall_luma"]:::file
        prof["analysis/profile.json<br/>measured signals<br/>(vocabulary of 59)"]:::file
        engine("reels techniques select"):::code
        retrieve["retrieve by signals"]
        filter{"fits this footage?<br/>close-up, light, motion, script"}
        complement["complement: core › demanded › generic<br/>one technique per slot"]
        evaluate{"attention cap,<br/>density budget,<br/>colour and motion consistent?"}
        declutter["declutter, decision log"]
        recipe["analysis/techniques.md<br/>learnings/decisions/#lt;slug#gt;.json"]:::file
        bp("reels techniques blueprint"):::code
        split{"recipe parameter<br/>is paint?"}
        layout["layout to adapt"]
        paint["reference paint: do not copy<br/>decide from reels look + surface rule"]
        bpj["analysis/blueprint.md"]:::file
    end

    refs --> analyze --> card --> atomize --> recipes
    card --> extract --> techniques
    techniques --> relbuild
    recipes --> relbuild --> relations
    lookj --> prof --> engine
    techniques --> engine
    relations --> engine
    stats --> engine
    engine --> retrieve --> filter
    filter -- no --> declutter
    filter -- yes --> complement --> evaluate
    evaluate -- "too much" --> declutter
    evaluate -- ok --> recipe
    declutter --> recipe
    recipe --> bp
    recipes --> bp --> split
    split -- no --> layout --> bpj
    split -- yes --> paint --> bpj

    classDef code fill:#E8F1FF,stroke:#3B6FD8,color:#0B1B3A
    classDef claude fill:#F1E9FF,stroke:#7B4BD6,color:#20113D
    classDef file fill:#F2F2F2,stroke:#888888,color:#222222
```

The entity model behind this (reference → recipe → technique → relation → evaluation → decision) is drawn in
[creative-intelligence-schema.md](creative-intelligence-schema.md).

## 3 · Visual Beat Script (`reels beats`)

What the viewer sees for every idea. Since Phase 19.5 this is a report: the Visual Plan (`reels visuals`, run inside
`reels plan build`) decides the pictures and writes `source: auto` inserts, and `reels beats` shows that decision idea
by idea with what the Compatibility Engine rejected. The cue-family scoring below is the fallback the Visual Plan
uses when the story and meaning say nothing more specific.

```mermaid
flowchart TD
    kept["kept words, as the viewer reads them<br/>overrides · glossary · loanwords → English"]:::file
    win["windows of 4-6 s<br/>cut at segment ends and pauses"]
    role{"role of the window?"}
    hook["hook: face, slow push 1.00 → 1.12"]:::face
    cta["call to action: face, captions on"]:::face
    read["score the cue families<br/>English + Telugu script + letter names"]
    best{"strongest cue in the window?"}
    none["no picture: talking-head bridge<br/>captions carry it"]:::face

    pill["code_or_search_pill → search-pill"]:::beat
    split["stat_split_card → stat-split"]:::beat
    strike["comparison_strike → comparison-strike"]:::beat
    fd["flow_diagram → flow-diagram"]:::beat
    mock["ui_mockup → ui-steps<br/>speaker in a shaped window"]:::beat
    chk["step_checklist → checklist"]:::beat

    target{"beats within target?<br/>6-10 per 45-60 s"}
    run{"more than 2 graphics<br/>in a row?"}
    checkin["face check-in ~1.5 s<br/>then the graphic"]:::face
    merge["adjacent UI steps merge<br/>into one demo ≤ 9 s"]
    out["analysis/beats.md + beats.json<br/>needs-confirmation list"]:::file

    kept --> win --> role
    role -- "first 3 s" --> hook
    role -- "last window with share / follow" --> cta
    role -- body --> read --> best
    best -- "a code or app name" --> pill
    best -- "two numbers" --> split
    best -- "a better way vs a cost" --> strike
    best -- "money or data moving" --> fd
    best -- "taps on a screen" --> mock
    best -- "a spoken step" --> chk
    best -- "nothing showable" --> none
    pill & split & strike & fd & mock & chk --> target
    target -- "too many: weakest becomes a bridge" --> none
    target -- ok --> run
    run -- yes --> checkin --> merge
    run -- no --> merge
    hook & cta & none --> out
    merge --> out

    classDef beat fill:#FFF0E0,stroke:#D9822B,color:#3A1F05
    classDef face fill:#E6F7EC,stroke:#2E9B57,color:#0C2E19
    classDef file fill:#F2F2F2,stroke:#888888,color:#222222
```

The cue families are scored together; on a tie the most specific wins (code, numbers, comparison, flow, screen, step).

## 4 · Plan validation and caption fixes

```mermaid
flowchart LR
    plan["edit_plan.json<br/>segments as word ranges,<br/>word_overrides, inserts, captions"]:::file
    schema{"schema and word IDs ok?"}
    ov{"override 'was' still<br/>matches words.json?"}
    pace{"holds ≤ preset limit?<br/>target length?"}
    zoom{"micro-zooms 1.01-1.12<br/>or reframing at most cuts?"}
    ins{"inserts resolve to output time,<br/>off every face, above the caption band?"}
    mode{"captions.mode and display valid?<br/>latin_only effect on Telugu?"}
    ok(["plan is valid"]):::code
    err(["errors: fix the plan"]):::bad
    warn(["warnings: re-cut or justify in plan.md"]):::warn

    plan --> schema
    schema -- no --> err
    schema -- yes --> ov
    ov -- no --> warn
    ov -- yes --> pace
    pace -- no --> warn
    pace -- yes --> zoom
    zoom -- yes --> warn
    zoom -- no --> ins
    ins -- "on a face: free_spot suggests x, y" --> err
    ins -- yes --> mode
    mode -- no --> err
    mode -- yes --> ok

    classDef file fill:#F2F2F2,stroke:#888888,color:#222222
    classDef code fill:#E8F1FF,stroke:#3B6FD8,color:#0B1B3A
    classDef bad fill:#FFE5E5,stroke:#C93C3C,color:#3A0B0B
    classDef warn fill:#FFF6D6,stroke:#C9A23C,color:#3A2E0B
```

```mermaid
flowchart LR
    w["Telugu-script word"] --> exact{"exact sound match<br/>to an English word?"}
    exact -- yes --> auto0["shown in English automatically<br/>loanwords.to_english"]:::code
    exact -- no --> shape{"loanword shape?<br/>virama or long-vowel ending,<br/>not a native ending"}
    shape -- no --> keep["native word: never touched"]
    shape -- yes --> score["sound score vs vocabulary<br/>+ context bonus"]
    score --> sure{"score ≥ 0.85 with margin,<br/>or ≥ 0.78 with a wide margin?"}
    sure -- yes --> apply["word_overrides, auto: true<br/>listed with reel + source time for veto"]:::code
    sure -- "no, ≥ 0.72" --> ask["asked in plan.md<br/>with reel + source time"]:::human
    sure -- "below 0.72" --> keep

    classDef code fill:#E8F1FF,stroke:#3B6FD8,color:#0B1B3A
    classDef human fill:#E6F7EC,stroke:#2E9B57,color:#0C2E19
```

## 5 · Inserts and render

```mermaid
flowchart TD
    entry["plan inserts[] entry<br/>template · data with word IDs · from_word / to_word"]:::file
    meta["template.json<br/>size · mode · zone · builder"]:::file
    builder("builder: devices_html.py or beats_html.py<br/>BODY_HTML + word-timed DEVICE_CSS"):::code
    theme["theme tokens from look.json<br/>accent, deep, panel, wall_luma"]:::file
    clip{"needs the speaker clip?<br/>card surfaces, chapter card"}
    spec("card_clip_spec<br/>framed window + face position,<br/>no cutting yet"):::code
    key("cache key: sha256 of template files, fonts, page code,<br/>insert data, look tokens, duration · fps · size,<br/>HyperFrames version, clip window + source stamp, filled page"):::code
    hit{"inserts/.cache/key hit?"}
    guard("free-space guard<br/>project + temp drive"):::code
    cardclip("build_clip → pip.mp4"):::code
    hf("HyperFrames render<br/>pure CSS animation, offline"):::render
    mov["inserts/#lt;id#gt;/#lt;id#gt;.mov<br/>transparent"]:::file
    cache["inserts/.cache/key.mov<br/>pruned by last use"]:::file

    entry --> builder
    meta --> builder
    theme --> builder
    builder --> clip
    clip -- yes --> spec --> key
    clip -- no --> key
    key --> hit
    hit -- "hit: copy, no render" --> mov
    hit -- miss --> guard --> cardclip --> hf
    guard --> hf
    hf --> mov
    hf --> cache
    cache -.-> hit

    classDef code fill:#E8F1FF,stroke:#3B6FD8,color:#0B1B3A
    classDef render fill:#FFF0E0,stroke:#D9822B,color:#3A1F05
    classDef file fill:#F2F2F2,stroke:#888888,color:#222222
```

One FFmpeg filtergraph renders the reel in a single encode:

```mermaid
flowchart LR
    segc[("renders/.segcache<br/>draft, opt-in: finished picture + audio at 48 kHz stereo<br/>for each unchanged segment (never --final)")] -. "cache hit replaces<br/>trim to flash" .-> concat
    seg["per segment<br/>trim / atrim"] --> crop["crop + scale<br/>eyes on the eye-line, window follows the speaker<br/>(plan/tracking.py, crop_at)"]
    crop --> lay["layout (if any)<br/>lower_stage · split_50_50 · blur_chapter ·<br/>cutout_foreground (RVM matte) · framed (whole source<br/>as a card); glide between layouts"]
    lay --> grade["grade eq<br/>from look.json"]
    grade --> zp["zoompan<br/>1.00 baseline, eased push,<br/>punch on shifts"]
    zp --> vig["vignette"]
    vig --> flash["chapter flash<br/>theme colour"]
    flash --> concat["concat<br/>audio fades only at real jumps"]
    concat --> ov["overlay inserts: placed off faces, hands and torso;<br/>stage clips in the free stage; behind-the-head mattes"]
    ov --> ass["ass captions last<br/>caption band ~73%, routed to a free strip<br/>when a face or hand sits in it"]
    ass --> mix["voice chain · take leveling · room tone ·<br/>SFX (beat grammar) sidechained ·<br/>music: speech dip + envelope"]
    mix --> loud["two-pass loudnorm<br/>-14 LUFS"]
    loud --> enc[["one encode 1080x1920"]]
```

Captions: what shows and when. Since 2026-12-21 this applies to the words Speech Design did not set: a phrase set as a
lockup or a quiet line leaves the running captions (`captions_ass.timeline_words(skip_words)`).

```mermaid
flowchart TD
    card["a caption card<br/>1-2 words, key word accented"] --> disp{"captions.display"}
    disp -- full --> every["every card"]
    disp -- key_phrases --> key{"card has a key word?"}
    key -- no --> drop["not shown"]
    key -- yes --> big["key word only, larger, pop"]
    disp -- hybrid --> quiet{"overlaps a graphic or card?"}
    quiet -- no --> every
    quiet -- yes --> dock{"card docks captions<br/>as its heading?"}
    dock -- yes --> head["shown as the card heading"]
    dock -- no --> edge{"where does it overlap?"}
    edge -- "starts before the graphic" --> cut["ends one frame before entry"]
    edge -- "still spoken after it leaves" --> resume["resumes on the exit frame<br/>100 ms fade, no pop"]
    edge -- "inside it" --> drop
    every & big & cut & resume & head --> band["drawn in the caption band<br/>below hands and chest"]
```

## 6 · Approval gate

```mermaid
sequenceDiagram
    autonumber
    actor Creator
    participant Claude
    participant Hook as require_approval.py hook
    participant CLI as reels CLI
    participant Disk as projects/#lt;slug#gt;/

    Claude->>CLI: reels render --draft
    CLI->>Disk: renders/drafts/…mp4
    Claude->>Creator: draft path, QA result, frame-review verdict
    Claude-xHook: reels approve (attempt)
    Hook-->>Claude: denied by design
    Creator->>CLI: reels approve (own terminal)
    CLI->>Disk: approved.json = hash(edit_plan.json + preset)
    Claude->>CLI: reels render --final
    CLI->>Disk: read approved.json, re-hash plan and preset
    alt hashes match
        CLI->>Disk: renders/final/#lt;slug#gt;.mp4
    else plan or preset changed
        CLI-->>Claude: refused: approve again
    end
```

## 7 · QA and the learning loop

```mermaid
flowchart TD
    draft["draft render"]:::render --> qa("reels qa<br/>spec · loudness · safe zone · faces ·<br/>contrast · sync · SFX · retention ·<br/>flicker · seek · reading time · opening frame · clipping ·<br/>story: coverage · variety · density · hook payoff · pacing ·<br/>motion: eye jump · steady speaker · cut rhythm · skin tone"):::code
    qa --> kind{"failure kind?"}
    kind -- "mechanical<br/>words_per_card, halo, offsets" --> patch["qa_patch.json<br/>whitelisted, bound to the plan hash"]:::file --> draft
    kind -- creative --> replan["plan change<br/>new approval"]:::claude
    kind -- none --> fq["frame-qa subagent<br/>sheet.jpg + visual_checklist.md<br/>incl. motion checks"]:::claude
    fq --> rate("reels techniques rate --source review"):::code
    fq --> creator{{"creator watches the draft"}}:::human
    creator --> crate("reels techniques rate --source human"):::code
    creator --> approved{{"reels approve"}}:::human
    approved --> learn("reels learn<br/>diff: first rendered draft → approved plan"):::code
    learn --> gloss["learnings/glossary.yaml<br/>confirmed + unvetoed auto fixes"]:::file
    learn --> corr["learnings/corrections/"]:::file
    corr --> lessons("/reels-learn<br/>creator confirms each rule"):::claude --> L["learnings/LESSONS.md"]:::file
    rate & crate --> stats["learnings/technique_stats.json<br/>ratings.jsonl · combinations.json"]:::file
    stats --> engine("next reels techniques select"):::code
    gloss --> nextasr("next ingest and asr-fix"):::code
    L --> nextplan("next reels-plan"):::claude
    creator -. "any note" .-> pipe["pipeline change first:<br/>code, presets, templates, skills"]:::claude
    pipe -.-> nextplan

    classDef code fill:#E8F1FF,stroke:#3B6FD8,color:#0B1B3A
    classDef claude fill:#F1E9FF,stroke:#7B4BD6,color:#20113D
    classDef human fill:#E6F7EC,stroke:#2E9B57,color:#0C2E19
    classDef render fill:#FFF0E0,stroke:#D9822B,color:#3A1F05
    classDef file fill:#F2F2F2,stroke:#888888,color:#222222
```

## 8 · Data flow: which command writes and reads which file

```mermaid
flowchart LR
    ingest("ingest"):::code --> words["words.json"]:::file & faces["faces.json"]:::file & probe["probe.json"]:::file & packed["takes_packed.md"]:::file
    look("look"):::code --> lookj["look.json"]:::file
    profile("profile"):::code --> prof["profile.json"]:::file
    select("techniques select"):::code --> tech["techniques.md / .json"]:::file
    beats("beats"):::code --> beatsj["beats.md / .json"]:::file
    asrfix("asr-fix"):::code --> fixes["asr_fixes.md"]:::file
    hands("hands"):::code --> handsj["hands.json"]:::file
    story("story · prosody"):::code --> storyj["story.json · prosody.json"]:::file
    sem("semantics"):::code --> semj["semantics.json"]:::file
    sty("style"):::code --> styj["style.json / .md"]:::file
    spe("phrases · speech"):::code --> spj["phrases.json/.md ·<br/>source: speech inserts"]:::file
    enh("enhance"):::code --> enhj["enhance.json/.md"]:::file
    sep("separate (optional)"):::code --> stems["stems/(take)/"]:::file
    visuals("visuals · layouts · pacing"):::code --> visj["visuals.json/.md · capability_gaps.md"]:::file
    claude["Claude"]:::claude --> plan["edit_plan.json + plan.md"]:::file
    creator{{"creator"}}:::human --> approved["approved.json"]:::file
    insert("insert"):::code --> movs["inserts/*.mov"]:::file
    render("render"):::render --> mp4["renders/drafts · final"]:::file
    qa("qa"):::code --> report["qa_report.json · sheet.jpg ·<br/>qa_patch.json · qa_constraints.json"]:::file

    words --> profile & beats & asrfix & plan & render
    faces --> render & insert & look & hands
    handsj --> render & qa
    words --> story
    storyj --> beats & visuals & sem
    semj --> visuals
    styj --> visuals
    stems --> render
    visj --> claude
    storyj --> spe
    spj --> plan
    enhj --> render
    probe --> look & render
    packed --> claude
    lookj --> profile & insert & render
    prof --> select
    tech --> claude
    beatsj --> claude
    fixes --> plan
    plan --> insert & render & qa
    approved --> render
    movs --> render
    mp4 --> qa
    report --> render
    report -. "qa_constraints.json" .-> visuals

    classDef code fill:#E8F1FF,stroke:#3B6FD8,color:#0B1B3A
    classDef claude fill:#F1E9FF,stroke:#7B4BD6,color:#20113D
    classDef human fill:#E6F7EC,stroke:#2E9B57,color:#0C2E19
    classDef render fill:#FFF0E0,stroke:#D9822B,color:#3A1F05
    classDef file fill:#F2F2F2,stroke:#888888,color:#222222
```

## Visual storytelling layer (Revision 6)

| Concern | Where | Rule |
|---|---|---|
| What the viewer sees per idea | `plan/beats.py` → `analysis/beats.md` | 6-10 beats per 45-60 s, one focal graphic at a time |
| Beat primitives | `render/beats_html.py` + `hyperframes/templates/{flow-diagram,search-pill,comparison-strike,stat-split}` | layout only; surface `glass_dark` / `clean_light` / `minimal_card` |
| Visual Plan (Phase 16) | `plan/visuals.py` → `analysis/visuals.md` | intent per story idea → primitive or asset with fallbacks; the planner places each graphic's entry clear of the plan's punch-ins, caption pops and kinetic titles (0.5 s), then the pre-compose check verifies (slideshow risk, focal pile-up, assets; since Objective 2 also a picture on a corrected slip or a clip played twice as errors, and a picture on a restatement or trimmable idea, footage on a payoff or surprise, a stage crop under 50 % or an upscale, and an unsure fit as warnings). Phase 16.5 adds state toggles, level meter, waveform (from prosody), counter stack, recap pills, follow pill and device screen, a persistent series title, and `plan/caption_impact.py` (the words to pick out: colour, size, serif; written to `captions`) |
| Picture sources and tiers (Phase 16.7) | story `visual_need` / `visual_why` / `broll_query`; `plan/visuals.py` `_requests`; `brief.yaml` `visuals:` | Every idea is placed on a tier (1 primitive, 2 library, 3 web stock, 4 generated, 5 face). Tiers 3-4 are opt-in per brief, requested not fetched, English queries only, capped per minute together; the face holds the idea until a source is approved |
| Creative auto-discovery (Phase 16.6) | `plan/needs.py`, `library/capabilities.yaml` + `plan/capabilities.py`, `plan/autofill.py`, `plan/sources.py`, `plan/visuals_apply.py`; `projects/<slug>/visual_overrides.json` | The planner decides what each idea needs from the content (a long face stretch, a topic shift, stress, numbers, contrast, steps, state changes; vocabulary is supporting evidence, not the trigger), matches the need to a capability the registry lists (never an unlisted picture type), fills slots from the transcript (`auto_filled`, listed for veto), and records a gap with a sources ladder when nothing serves it. `--apply` writes `source: auto` entries into the plan; hand-written entries and `visual_overrides.json` always win; nothing downloads or renders without the creator's OK |
| Phase 16 primitives | `render/primitives_html.py` + `hyperframes/templates/{annotation,timeline,chart-story,before-after,definition-card,notification}` | same contract as the beat primitives; word-timed, surface from the footage |
| Asset library | `plan/assets.py`, `assets/`, `projects/<slug>/assets/` | sidecar + licence row; `assets.rank` gates each clip (licence clean, not rejected, not already in this reel, long enough, names the idea's `sources.concept`, survives the stage crop: stock under 35 % kept is refused, own footage only warned) and orders the rest by relevance, crop, no upscale, own footage, series author; a clip plays only in the `lower_stage` window, placed by the Phase 17 compositor (`docs/visual-selection-2026-12-19.md`) |
| UI demo paint | `render/devices_html.py` `SURFACES`, `pick_surface` | speaker blurred behind by default; `ribbed` opt-in |
| Caption display | `captions.display` (plan, else preset) | `hybrid` default, `key_phrases`, `full` |
| Caption format (2026-12-20) | `plan/schema.caption_mode`, `project.speech_language`, `render/caption_formats.py` | the language is the brief's, else what ingest detected, else the transcript's; Tenglish words start upper case; one per video: `tenglish` by default for Telugu speech, `te-mixed` (Mix) or `te-script` (Telugu) when the brief or plan chooses; burned in and written as `<render>.<format>.srt`; `reels captions --formats` previews the three on the same cards |
| Caption type and motion (2026-12-20) | `render/fonts.py` + `fonts/catalog.yaml`; `render/captions_ass.py` + `library/creative/caption_motions.yaml` | `reels style` picks a type system (body, key, punch, hook, note faces per script), a caption motion and a text treatment from the reel's mood and the library's `choose` rules; Telugu display faces are scaled by their measured letter height; per-word motions are ASS templates in the library |
| Creative library (2026-12-20) | `src/reels/creative.py`, `library/creative/README.md` | fonts, transitions and caption motions are data; `reels creative check --ffmpeg` proves every entry usable, `add-font` brings a licensed face in |
| Caption handoff | `captions_ass.handoff` | leave one frame before a graphic enters; resume on its exit frame with a 100 ms fade |
| Speaker during a full card | `devices_html.speaker_window` | sharp, in a shaped window under the panel (rounded default); face from faces.json |
| Contrast in motion | `tests/test_storytelling.py` MotionContrastTests | every surface holds text over pure white and black (overlays have no backdrop blur) |
| Caption position | platform `caption_band` → `captions_ass.caption_zone` | text centre ~73%; graphics stay above it |
| Zoom | `plan/schema.py` `zoom_warnings`, `JUMP_ZOOM` | 1.00 baseline, slow push ≤ 1.12, punch 1.18-1.22 on shifts |
| ASR near misses | `plan/asr_fix.py` | auto-apply sure fixes (`"auto": true`), ask ambiguous; every row has reel and source timestamps |

## Compositor (Phase 17, built)

One composition per frame, decided from what is detected in that frame, not from fixed positions. The diagram shows
what the render reads and what each part decides. Report with evidence: [phase-17-compositor-audit.md](phase-17-compositor-audit.md).

```mermaid
flowchart TD
    faces[/"faces.json<br/>boxes + eye points"/]:::file
    handsj[/"hands.json<br/>boxes, gesturing or resting"/]:::file
    plan[/"edit_plan.json<br/>framing.grid · eye_line · follow · layout ·<br/>inserts (place: auto) · captions.routing"/]:::file

    track("plan/tracking.py<br/>median of 3 · dead band · persistence · speed limit"):::code
    crop("render/run._grid_crop → graph.Crop<br/>eyes on the eye-line, hair never cropped,<br/>punch-in pivots on Crop.eye_y"):::render
    frame("render/run._frame_data<br/>faces and hands in OUTPUT coordinates,<br/>computed once per render"):::code
    obs{"one obstacle list<br/>faces › fixed graphics + stage ›<br/>caption strips › automatic graphics"}
    route("plan/caption_routing.routes<br/>captions to the nearest free strip"):::code
    place("plan/placement.place<br/>lead-room side, shrink to 60%,<br/>gesturing hands hard, resting soft"):::code
    lay("render/layout.py<br/>layouts · silhouette · stage slots · glide"):::render
    warn["render warnings:<br/>no eye data · overlaps · no free caption strip"]:::file
    qa("qa/checks: faces_in_output,<br/>hands_in_output (map through the crop path)"):::code

    faces --> track --> crop
    plan --> crop
    plan --> lay
    crop --> frame
    lay --> frame
    handsj --> frame
    faces --> frame
    frame --> obs --> route & place
    place --> warn
    route --> warn
    crop & lay & place & route --> qa

    classDef code fill:#E8F1FF,stroke:#3B6FD8,color:#0B1B3A
    classDef render fill:#FFF0E0,stroke:#D9822B,color:#3A1F05
    classDef file fill:#F2F2F2,stroke:#888888,color:#222222
```

| Part | Where | Rule |
|---|---|---|
| Eye-line grid | `framing.grid: "eyes"`, `framing.eye_line` (0.25-0.45, default 0.355), `framing.follow` | A configurable default, not a fact about the footage; a manual `center` wins; no eye data warns and falls back to the face box |
| Following window | `plan/tracking.follow`, `graph.crop_at`, `graph.crop_filter` | Time-keyed crop path (at most 12 keys), so a speaker who leans is followed inside one segment |
| Framed card (2026-12-20 to 12-24) | `render/layout.adapt_frame`, `plan/layouts.framed` | A square or landscape source that a 9:16 fill would enlarge past 2x, or finished film footage, plays whole over a gradient of its own colours: wide sources run edge to edge (1080 px, square corners), square ones fill the height between y 270 and 1320, both centred there. When Speech Design is on, a square card gives up 170 px of that height and sits at the top, so the words get one stage under it; a wide card already leaves room above and below. A source 1.2 or taller fills the frame |
| Layouts | `render/layout.py`, plan `layout` per segment, `reels layouts` (compositions below; a cut-out may lean 18% past the frame) | Speaker window or matte over a clean background, a stage for a clip or graphic; faces map through the window; absent layout = the old graph |
| Stage clips and slots | `plan/inserts.py` `mode: stage`, `slot: full|left|right|top|bottom` | Opaque clip in the free stage; before/after is the raw clip small beside the result |
| Captions | `plan/caption_routing.py`, `render/captions_ass.py` | Move only where a face core (or a hand that stays twice within 0.8 s) sits in the band; the face rule wins |
| Placement | `plan/placement.py`, inserts with `place: auto` | Off the face, hands and torso, on the lead-room side, clear of captions and other graphics |
| Hands | `ingest/hands.py`, `reels hands`, `reels setup --hands` | Pinned, sha-checked Hugging Face model, CPU, 3 fps over the kept ranges only, cached on model hash + source size + ranges |
| Pacing | `plan/pacing.py`, `reels pacing` | Glide length and framing changes from the clip's own energy; the preset hold limit measures the longest stretch with no change of picture, and a graphic's entry or exit counts as one (Phase 19 audit: framing changed at 11 of 11 cuts before, 6 of 11 after) |
| Eye height across cuts | `render/run._match_neighbours` | A window that can slide takes the eye height of an adjacent pinned cut when they differ by more than 60 px, as far as the frame edge allows (196 px to 37 px on video-2); a creator's `eye_line`, layouts and other sources are never touched |
| Typed transitions (2026-12-20) | `render/transitions.py`, `plan/transitions.py`, `library/creative/transitions.yaml` | 20 in the library (cut, ease, 15 hand-built, 3 composed from primitives): in-place effects on the tail and head of a cut, never an overlap, so timing and audio stay put. `reels pacing` gives them to cuts that mean something (warning, surprise, section, time, reveal, contrast, idea), within a budget (one per ~7 s, loud ones at most twice, never the same twice in a row), vetoed by the engine through each transition's technique; the cut's sound comes from the same entry |
| Open | hand-safe zoom, the matte's table edge | see `docs/phases.md` Phase 17 |

## One build, one selector, nothing silent (Phase 19.5, 2026-12-13)

```mermaid
flowchart LR
  ingest[reels ingest] -->|near misses| fix[asr-fix --apply]
  fix --> prof[profile] --> sty[style] --> vis[visuals] --> pace[pacing] --> lay[layouts] --> spe[speech]
  spe -->|plan changed| prof
  spe -->|unchanged| enh[enhance --apply] --> done[plan settled]
  engine[Compatibility Engine] -.-> vis & pace & lay
```

| Part | Where | Rule |
|---|---|---|
| One build | `plan/build.py`, `reels plan build` | Fixed order, repeated until a round changes nothing (6 at most; a swing is reported) |
| One selector | `plan/engine.py` | A choice whose template, effect, moment or transition the library covers is used only if the recipe took it; uncovered things are not judged. `visuals`, `pacing`, `layouts`, `moments`, `devices` and word moments ask it; `beats` is a view of the Visual Plan |
| Approval covers the inputs | `plan/fingerprints.py`, `plan/approval.py` | `approved.json` also holds hashes of words.json, the brief, the caption glossary and every graphic; `--final` names what changed. Older approvals are not blocked |
| Stale graphics | `reels insert` writes `inserts/<id>.src.json` | `plan validate` fails when the plan entry changed since the graphic was drawn (graphics drawn earlier are not judged) |

## The style from the content (2026-12-14)

`reels style` (`plan/style.py`) turns the playbook's format and pacing mode into decisions: it picks the base preset
and writes a `style` block into the plan (words per card, caption motion, art direction, faces, emphasis, case, display, size,
cut rhythm, punch cap, sound level, ending), each with its reason in `analysis/style.md`. Every reader of a preset
reads `style.effective(preset, plan)`, so validation, render, QA and pacing see one look, and the approval hash covers
it. TASTE decisions yield to a preset named in the brief or `style_source: manual`; FIT decisions (punch cap from the
source's pixels, sound under a music bed) always apply. The brief's tone, audience, call to action and must_keep lines
are profile signals (`refs/profile.brief_signals`), story input (`story.apply_brief`) and a validation check
(`plan/brief_check.py`). Stock B-roll requests are served by `reels assets <slug> --fetch` (`plan/fetch.py`): searched
landscape for the ~2.16:1 stage, ranked by `fetch.rank_stock` against the idea's concept, and nothing is downloaded
when no candidate shows the line.
Details and what is still fixed: `docs/content-aware-pass-2026-12-14.md`.

## Speech design and art direction (2026-12-20 to 2026-12-26)

Spoken phrases are the unit of design; plain captions are the fallback. Full pages:
[speech-design-2026-12-20.md](speech-design-2026-12-20.md), [art-direction-2026-12-24.md](art-direction-2026-12-24.md).

```mermaid
flowchart LR
    pros["prosody.json<br/>loudness, pitch, length, pauses"]:::file --> phr
    sto["story.json · semantics.json"]:::file --> phr
    phr("reels phrases<br/>breath groups, large words,<br/>form, feeling"):::code --> review["Claude reviews<br/>phrases.json"]:::claude
    review --> spk("reels speech<br/>treatment · size · place · sequence"):::code
    sig["profile signals, voice energy,<br/>feelings, format"]:::file --> art("reels style: art direction<br/>six mood axes, nearest wins"):::code
    lib[("fonts/catalog.yaml<br/>library/creative/*.yaml<br/>each entry has a feel")]:::file --> art
    art -- "style.art" --> spk
    room["faces and hands per shot,<br/>other graphics, framed card"]:::file --> spk
    spk --> lock["lockups<br/>(source: speech)"]:::file
    spk --> quiet["quiet lines<br/>in or near the band"]:::file
    spk --> plain["plain captions: unsure words, slips,<br/>a graphic owns the moment, no free room"]:::file
    spk --> cuts("speech_cuts: punch on the peak,<br/>landing held, reaction kept"):::code

    classDef code fill:#E8F1FF,stroke:#3B6FD8,color:#0B1B3A
    classDef claude fill:#F1E9FF,stroke:#7B4BD6,color:#20113D
    classDef file fill:#F2F2F2,stroke:#888888,color:#222222
```

| Part | Where | Rule |
|---|---|---|
| Phrase Map | `plan/phrases.py`, `reels phrases` | Breath groups of 2-7 words, never across an idea; case words (lo, ki, tho) stay with their noun; as many large words as the scene asks (one, a pair, a unit, several, the whole line, or none); an unsure word is never picked on its own |
| Lockups | `plan/speech_design.py`, `render/lockup_html.py`, template `speech-lockup` | Treatment from the intent and its context, size from the job, place from the free space; words between two large ones stay small (`stacked`, `inline`), and when large words crowd each other the lightest steps down (`phrases.step_down`); at most 2, 3 or 4 designs in any 10 s (low, mid, high energy) with 0.3 s between them; two confident designs needed, one in a clip of six phrases or fewer |
| Quiet lines | `speech_design.quiet_lines` | Every other confident phrase is still set, small, in the band or the free spot nearest to it; they run even when no large design was kept |
| Reading time | `speech_design.settle` | A design stays whole 0.75 s after its last word starts (0.45 s for a quiet line): it holds over the next phrase until something needs the place, else its later words arrive up to 0.25 s early |
| Mood | `plan/art_direction.py`, `library/creative/art_direction.yaml` | Energy, weight, drama, warmth, play and polish, each -1 to 1, from the video's evidence; faces, 12 entrances, 6 exits, 5 inks, the accent's hue, caption motion and transition families carry a `feel` and the nearest wins; each phrase leans the point its own way. The same video always gets the same answer |
| Compatibility | plan `style.art` absent | The plan draws as it did before |

## Speaker compositions (2026-12-13)

```mermaid
flowchart LR
  ref[Reference reels + creator notes] --> tech[library/techniques/composition.yaml]
  prof[reels profile: signals] --> engine[Compatibility Engine]
  tech --> engine
  engine -->|chosen + score| comp[plan/compose.py]
  lib[library/compositions.yaml] --> comp
  eyes[eye points: faces.json] --> comp
  gfx[graphics: size from render or template.json] --> comp
  comp -->|layout + graphic slot, source auto| plan[edit_plan.json]
```

`reels layouts` offers only the moves whose technique the engine chose for this video, sizes and places the speaker so
the eyes land on the move's eye-line (cut-outs may lean past the frame edge), rejects a move whose graphic would be
under 50% size or cover the face, and picks by technique score + graphic size - repeating the last move. It writes
`framing.grid: "eyes"` with the layouts. With no move earned or no eye data it falls back to the crowded-face window.
Not built: moving within one cut (a layout holds a whole segment), and drawing elements around the silhouette.

## Words as the picture (2026-12-13)

| Part | Where | Rule |
|---|---|---|
| Word moments (the fallback while Speech Design stands aside or is off) | `plan/wordplay.py`, called by `plan/visuals.plan`, written by `reels visuals --apply` as `source: auto` `word-swap` inserts (`*-word`) | Where no graphic is on screen, the English term being said goes up large above the head, led by the words before it; a second term swaps in place (accent colour). Only words the captions would write in English; 1.3-2.8 s, never over another picture, never repeated; the subtitle steps aside (`hybrid`). Not counted by QA variety |

## Sound (Phase 18, built)

| Part | Where | Rule |
|---|---|---|
| Beat cues | `plan/sound.beat_cues`, `plan/sfx.resolve` (`sfx.auto.beats`) | A graphic sounds by its family (`BEAT_GRAMMAR`: card / stage whoosh, number lands, notice rings, mark snaps, build ticks, overlay pops) with roles both kits share; silent under 1 s, at most 2 cues per second, quiet moments stay quiet; `beat_out` and `emphasis` opt-in |
| Take leveling | `plan/sound.take_gains`, `graph.gain_filter` | Median voiced word level per run of picture-only cuts (from `analysis/prosody.json`); off-median runs move at most 4 dB; contiguous segments share a gain |
| Room tone | `plan/sound.room_tone_db`, `graph.mix_chain` | Seeded brown noise at the measured floor (-50..-45 dB), not ducked; never on a music bed |
| Music dip | `plan/sound.music_dip`, `graph.mix_chain` | 2 kHz cut on the music path only |
| Report | `reels sound <slug>` | The render calls the same functions, so the report is what is rendered |
| Settings | preset `audio:` and `sfx.auto:`; plan `audio:` wins | `level_takes`, `room_tone`, `music_dip_db`, `beats`, `beat_out`, `emphasis` |
| Voice / music separation (optional, 2026-12-19) | `reels separate`, `audio/separate.py`, `audio/demucs_worker.py` | For footage with music under the voice. Demucs 4.1.0 (`htdemucs`) runs in an isolated `uv run --isolated` worker with its own pinned PyTorch (CUDA build when the GPU has 2.5 GB free, otherwise the CPU; an out-of-memory error retries on the CPU), so reels never imports PyTorch. Weights are fetched on first use into `models/demucs/`. Stems go to `analysis/stems/<take>/` with their measurements (time, memory, split quality, sync against the take). The take is never touched: the render uses the stems only when the plan sets `audio.separation.use: true` (approval then covers the stems), or for a draft with `--audio separated`; missing stems keep the original on a draft and stop a final. Controls: `voice_db`, `music_db`, `duck_db`, `attack_ms`, `release_ms` (the music ducks under the transcript's phrases, not under loud music). Never run by `plan build` or the autopilot |

## Enhancement stage and keyframes (2026-12-20)

Full page: [enhance-2026-12-20.md](enhance-2026-12-20.md). `reels enhance` (the last step of `reels plan build`)
measures every take once (`enhance/measure.py` → `analysis/enhance.json`: scenes and lighting sections, colour per
scene, camera shake, the speech's level, floor, peaks and spectrum), decides per scene and per reel
(`enhance/color.py`, `enhance/audio.py`, `enhance/stability.py`, every decision with its reason in
`analysis/enhance.md`) and writes the plan's `enhance` block: only what it decided, the look and its strength
(`stage: 2`, each value also under `auto`). Precedence (`enhance/config.py`): preset < brief < the stage's decision
(it only fills what is still `auto`) < the creator's edit (a changed value or a key the stage never writes, kept as
`source: manual`); an approved plan is never rewritten unless `--update-approved`. The measurements are cached by
content (`measure.content_stamp`) and a fingerprint of the measuring constants. The render (`enhance/render.py`)
then gives each continuous stretch of a take one correction toward the reel's reference (face-led exposure, a change
budget) and, as a separate layer, the reel's look (`color.correct` and `look` switch them apart; the render report
lists both), steadies shaky takes by moving the crop every frame, swaps the fixed
voice polish for the measured chain (each other take balanced in level and matched in tone first), ducks the music
keyed on the cleaned voice and fades in and out around the words. `reels qa` checks the result for grade seams. A plan
without the block renders exactly as before. `render/keyframes.py` is the one keyframe engine (17 easing curves as
data, exact FFmpeg expressions, the same curve in Python): segment zoom/pan/rotation (`keyframes` or a named `move`),
overlay drift and opacity, stage-clip speed ramps, eased caption reveals, and the steadying path.
`reels reframe <slug> --aspect 1:1` plans subject-keeping windows for other shapes (dead-zone follow, `fit: pad`
suggested when a crop would cut the person) with a still sheet.

## Story and motion QA, draft cache (Phase 19, built)

| Part | Where | Rule |
|---|---|---|
| Story checks | `qa/story.py`, called from `qa/run.story_findings` | Beat coverage (an idea that asks for a picture has one; a recorded gap only warns), variety, visual changes per 10 s, hook payoff (`open_loop_id` to `payoff_id`), pacing against `energy_target`, persistent title, caption impact |
| Motion checks | `qa/story.py` | Eye-line jump between adjacent cuts (> 60 px), speaker steady inside a segment, cut rhythm (framing changes at 80% of cuts fails), skin-tone hue shift after the grade (frames from the render and the source) |
| Frame review | `.claude/agents/frame-qa.md` | The mute test, and colour / eye-line jumps across the sheet |
| Visual Plan decisions in coverage | `qa/story.check_beat_coverage`, `qa/run.story_findings` | A deliberate face hold (`choice.type: face` with a reason) passes (warns above 6 s); a picture drawn but held for open `?` fields warns naming them; a capability gap warns; an idea with no record still fails |
| Tap rows | `plan/autofill.py` `_before_noun` | A UI tap cue with nothing usable after it takes the nearest spoken Latin noun within four words before it, so a mockup is not held for an empty row |
| Skin tone sampling | `qa/story.face_visible` | Skips moments a card, stage clip or overlay hides the face |
| Segment cache | `render/segment_cache.py`, `graph.segment_video_chain`, `graph.cacheable` | Draft only, opt-in: a cacheable segment's picture (with its audio already converted by the graph's own `aformat`, 48 kHz stereo float PCM, so cached and normal audio are sample-identical; schema 2) is rendered once into `renders/.segcache/` and read back by the one-pass graph; keyed by the filter text, the source's size and mtime, the cut window and the FFmpeg build. Layout segments stay live. Measured on a 49.6 s draft: warm 28% faster, cold about 9 s slower, one edit rebuilds 2 of 12 segments, 117 MB (`docs/test-runs/phase-19-audit.md`) |

```mermaid
flowchart LR
    plan["plan + story.json + visuals.json<br/>+ render.json"]:::data --> story["qa/story: coverage, variety,<br/>10 s density, hook payoff, pacing,<br/>title, caption impact"]:::code
    plan --> motion["qa/story: eye jump, steady speaker,<br/>cut rhythm, skin tone"]:::code
    story --> report["qa_report.json<br/>(fail / warn / pass)"]:::data
    motion --> report
    report --> review["frame-qa: mute test<br/>(Claude judges)"]:::claude
    seg["cacheable segments"]:::code --> cache["renders/.segcache<br/>picture + float audio"]:::data --> draftg["one-pass draft graph"]:::code
    classDef code fill:#E8F0FE,stroke:#3367D6,color:#0B1F4D
    classDef data fill:#F1F3F4,stroke:#80868B,color:#202124
    classDef claude fill:#FFF3E0,stroke:#E8710A,color:#4A2300
```

## Target architecture: understand, intend, draw, check, learn (Phases 15-19 built, 20 planned)

This is the shape `docs/plan.md` Revision 7 commits to. Built (Phases 15-19): prosody, the Story Graph, the Visual Plan,
the compositor and hands, sound, story and motion QA, which are drawn in the diagrams above. Still planned (marked NEW below): the sparse vision pass,
the rubric and the notes ledger. Nothing in the approval gate, word-ID contract or one-pass render
changes. When a phase lands, move its boxes into the diagrams above in the same commit.

```mermaid
flowchart TD
    takes[/"takes_packed.md + speech audio + footage"/]:::file
    pros("reels prosody (built)<br/>energy, rate, pauses per word"):::code
    vis("NEW sparse vision pass<br/>gesture, held object, screen"):::code
    story["reels story (built): Claude writes the Story Graph<br/>idea units on word IDs: role, entities, relations,<br/>emphasis, visual intent, hook and loop candidates"]:::claude
    sval{"story valid?<br/>full coverage, one hook, legal order"}
    priors("existing cue families<br/>priors and fallback"):::code
    visuals("reels visuals (built)<br/>intent to primitive or asset,<br/>layout mode; sound cues: Phase 18 (built)"):::code
    lib[/"primitive library: beat primitives, registry blocks,<br/>user assets, icons"/]:::file
    pre{"pre-compose validator<br/>slideshow risk, assets, durations"}
    plan["Claude: edit_plan.json + plan.md<br/>layout_mode per segment"]:::claude
    comp("render: layout modes, matte layer, glide, placement and<br/>hands, typed transitions (all built)"):::render
    qa("QA (built): existing checks + story coverage,<br/>variety, density, hook payoff, motion, flicker,<br/>text clipping, reading time"):::code
    fq["frame-qa + rubric<br/>hook, coherence, emotion, value, payoff"]:::claude
    ledger("NEW notes ledger<br/>every creator note typed, linked to its destination"):::code
    pipe["pipeline change, rating or rule"]:::claude

    takes --> pros --> story
    takes --> vis --> story
    priors --> story
    story --> sval
    sval -- no --> story
    sval -- yes --> visuals
    lib --> visuals --> pre
    pre -- fail --> visuals
    pre -- ok --> plan --> comp --> qa --> fq --> ledger --> pipe
    pipe -. "next video inherits it" .-> takes

    classDef code fill:#E8F1FF,stroke:#3B6FD8,color:#0B1B3A
    classDef claude fill:#F1E9FF,stroke:#7B4BD6,color:#20113D
    classDef render fill:#FFF0E0,stroke:#D9822B,color:#3A1F05
    classDef file fill:#F2F2F2,stroke:#888888,color:#222222
```

| Was (Phase 14) / built since | Becomes | Kept |
|---|---|---|
| `reels beats` windows of 4-6 s scored by cue words | `reels visuals` over Story Graph idea units | cue families as priors, the primitives, run cap and face check-ins |
| key word by number, glossary, English term | stressed word from prosody, confirmed by the Story Graph | `captions.emphasis` override |
| Cutout and speaker glide (Phase 17, slice 3) | `render/layout.py` (`cutout_foreground`, `chains` glide layer), `render/graph.layout_glide`, `render/run._layout_mattes`, `cutout/run.make_matte` | A `cutout_foreground` segment gets its person matte (cached, parity-checked) and is composited over a wall-colour background; a layout change on continuous speech glides over `ramp_ms` instead of cutting |
| Hands (Phase 17) | `ingest/hands.py`, `reels hands`, `qa/checks.hands_in_output`, `plan/placement.py`, `plan/caption_routing.py` | Hand landmarks (pinned Hugging Face model, CPU) over the kept ranges only, cached; each hand is gesturing or resting. Graphics keep clear of gesturing hands, captions move off a hand that stays in the band, the face rule still wins |
| Speaker following and shared collisions (Phase 17 audit) | `plan/tracking.py`, `render/graph.crop_filter/crop_at`, `render/run._grid_crop/fixed_rects/caption_conflicts`, `plan/placement.py`, `plan/caption_routing.py` | `framing.grid: "eyes"`: the crop window puts the detected eyes on a configurable eye-line and follows them (dead band, persistence, speed limit), never cropping the hair; the punch-in pivots on the real eye position. Captions, the creator's graphics, stage clips and automatic graphics share one obstacle list (face first, then fixed graphics, then caption strips, then automatic graphics); a conflict is reported, never hidden. Details and evidence: `docs/phase-17-compositor-audit.md` |
| Transition and zoom pacing (Phase 17, slice 2) | `plan/pacing.py`, `reels pacing`, `render/run.plan_motion` | Glide length per segment (`ramp_ms`) from the clip's own energy; the framing holds at 1.00 and moves only at an idea shift or a jump cut, never closer than the dwell, never held past the preset's limit; `check()` is the cut-rhythm check (framing change at most cuts, changes too close, glides too fast for a calm clip) |
| Compositor layouts (Phase 17, slice 1) | `render/layout.py`, `render/graph.py`, `plan/inserts.py` (`mode: stage`), `qa/checks.faces_in_output` | A segment may carry `layout` `{mode, speaker:{scale,x,y}}`: the speaker becomes a rounded window over a blurred, dimmed copy of the same footage; the free `stage` holds a library clip or a graphic. `faces_in_output` maps every face through the window, so the face, caption and insert checks see where the face really is. No `layout` = the same graph as before |
| one layout (full-bleed speaker, cards) | `layout_mode` per segment | full-bleed stays the default; absent field = today's render |
| matte only for text behind the head | matte as a general layer | RVM worker isolation, MediaPipe fallback |
| QA proves compliance | plus story coverage and motion checks | every existing check and the patch whitelist |
| notes as chat and `plan.md` prose | typed notes ledger | `reels learn`, `reels techniques rate` |

## Autonomy layer: observe, act, remember, learn (2026-12-18)

Around the workflow above, four pieces of code let the pipeline notice work, act on the safe part of it, remember
what ran, and learn across videos. Reasons, research and what was deliberately not built:
[autonomy-architecture-2026-12-18.md](autonomy-architecture-2026-12-18.md).

```mermaid
flowchart LR
    disk[/"projects/*: raw, analysis, plan,<br/>renders, qa, approved.json"/]:::file --> status("reels status<br/>attention items: owner, why, command"):::code
    status -- "owner auto: ingest · plan build · qa" --> next("reels next / reels watch<br/>locked, step-capped, stops at a gate"):::code
    next --> disk
    status -- "owner Claude: review, plan, learn" --> claude["Claude (session start prints the list)"]:::claude
    status -- "owner you: approve, key, ask for a render" --> creator{{"creator"}}:::human
    next & claude --> journal[/"logs/journal.jsonl<br/>every command: exit, seconds, error kind, env"/]:::file
    journal --> insights("reels insights<br/>recurring gaps and QA findings,<br/>failing and slow steps, learning debt"):::code
    disk --> insights
    insights -- "proposals" --> status

    classDef code fill:#E8F1FF,stroke:#3B6FD8,color:#0B1B3A
    classDef claude fill:#F1E9FF,stroke:#7B4BD6,color:#20113D
    classDef human fill:#E6F7EC,stroke:#2E9B57,color:#0C2E19
    classDef file fill:#F2F2F2,stroke:#888888,color:#222222
```

| Part | Where | Rule |
|---|---|---|
| Run journal | `reels/journal.py`, wrapped around every CLI command in `cli.main` | Terminal runs and the commands they start; tests calling `main([...])` are not recorded; `REELS_JOURNAL=0` turns it off; an error is `infrastructure` (disk, memory, GPU, locked file, network) or `pipeline`; never fails a command |
| Observer | `reels/status.py`, `reels status`, session-start hook | Reads disk only; items sorted creator blockers › safe code steps › judgment › render asks › learning debt; an approved plan is never marked for an automatic rebuild |
| Autopilot | `reels/autopilot.py`, `reels next`, `reels watch` | Runs only `auto` items whose command is in `SAFE` (ingest, plan build, qa, doctor) and never `--fix`, `--draft`, `--final`, `insert` or approval; one at a time (`logs/autopilot.lock`), at most N steps, stops on a failure or a step that changed nothing |
| QA feedback | `plan/qa_feedback.py`; `reels qa` writes `analysis/qa_constraints.json` | Story and motion findings of the last draft go to the part that can act: a still 10 s window or an uncovered idea becomes a strong need for `visuals` (usual limits hold), framing at too many cuts lengthens the `pacing` dwell, story findings go to Claude, motion findings the plan cannot fix to `insights`. `status` asks for a rebuild when the constraints are newer than the Visual Plan (never automatically on an approved plan) |
| Insights | `reels/insights.py`, `reels insights` → `logs/insights.md` | A finding in 2+ videos is a pattern; two identical failures in a row stop retries; a run 3x its own median is slow; proposals only, never a rule or rating by itself |

## Files that carry state (per project)

| File | Written by | Rule |
|---|---|---|
| `analysis/words.json` | ASR adapter | Immutable. Same schema for every engine |
| `analysis/look.json` | `reels look` | Measured theme; templates and captions read it |
| `analysis/profile.json`, `techniques.json/.md` | `reels profile`, `reels techniques select` | The recipe the plan follows |
| `analysis/beats.md/.json`, `asr_fixes.md` | `reels beats`, `reels asr-fix` | Proposals; Claude chooses, the plan records |
| `analysis/story.json`, `prosody.json` | `reels story`, `reels prosody` | The Story Graph (Claude reviews the draft, then `reviewed`): roles, typed links to earlier ideas, importance (core ideas must stay whole in the cut), viewer effect, sections, uncertainty (`docs/story-understanding-2026-12-19.md`); a corrected slip is never emphasised or drawn (`story.superseded`, read by `visuals` and `caption_impact`, checked by QA `slip shown`); and how each word was said |
| `analysis/story.draft.json` | `reels story` (a fresh draft) | The machine draft as written, so `reels learn` records what the review changed |
| `analysis/semantics.json/.md` | `reels semantics` (drafted by `plan build` when missing) | What each idea means (show, UI steps with exact labels, entities, key items, stock query); Claude reviews and sets `reviewed`; `visuals` reads it before keywords; never overwritten once reviewed |
| `analysis/shots.json` | `reels plan build`, when missing | The cuts already in the footage; read by pacing, validation, the story draft, caption routing, Speech Design and QA |
| `analysis/phrases.json/.md` | `reels phrases` | The Phrase Map; Claude reviews it and sets `reviewed`, never overwritten after that |
| `analysis/enhance.json/.md` | `reels enhance` | Measurements per take (cached by content) and every colour, sound and steadying decision with its reason |
| `analysis/style.json/.md`, `playbook.json/.md` | `reels style`, `reels playbook` | The look from the content (art direction included) and its reasons; the format, spines, hooks and pacing mode |
| `analysis/qa_constraints.json` | `reels qa` | Story and motion findings of the last draft that the next `plan build` acts on (`plan/qa_feedback.py`) |
| `analysis/stems/<take>/` | `reels separate` (optional) | Voice and music stems with their measurements; used only when the plan sets `audio.separation.use` (approval covers them) |
| `analysis/visuals.json/.md`, `capability_gaps.md` | `reels visuals` | The Visual Plan: picture per idea, tiers, requests, gaps; per clip pick the `concept` looked for, `candidates` (pick and runners-up with why), `passed_over`, `compat` and an unsure `fit`; `visual_overrides.json` (yours: `use`, `reject`, `accept`, `from_word`) beats it |
| `analysis/hands.json` | `reels hands` | Hand boxes and gesturing flags; cached on model hash, source size and kept ranges; absent = no hand avoidance (a render note says so) |
| `edit_plan.json` | Claude (reels-plan / reels-edit) | Word IDs, never seconds. Caption fixes in `word_overrides`. Inserts carry `template` + `data` |
| `approved.json` | `reels approve`, run by you | Claude may not write it (hook + `permissions.deny`) |
| `qa_patch.json` | QA loop | Only whitelisted mechanical fields, bound to the plan hash |
| `qa/qa_report.json`, `qa/visual_checklist.md` | `reels qa`, `reels techniques check` | Every check; what the frame review must confirm |
| `history/` | validate and render | One snapshot per distinct plan, for `reels learn` |

## Knowledge that grows (repo level)

| Where | What |
|---|---|
| `library/techniques/*.yaml` | the technique library (including `text_animations.yaml` kinetic text slot/script rules): evidenced, validated, searchable; `INDEX.md` generated |
| `library/techniques/evidence.json`, `inbox.md` | evidence from references (`reels refs extract`): time, frames, reason, conditions; ideas waiting to become techniques |
| `library/recipes/<ref-id>.json`, `library/references.json` | creative atoms extracted from each reference (`source_reference_id`), and the reference index |
| `library/relations.json` | the typed relation graph (complements, conflicts, requires, alternative, co_occurs; basis validated/observed/curated) |
| `library/techniques/combinations.json` | how techniques were used together (relation, source, time, reason) and how combinations were rated |
| `library/refs/<id>.md` | one card per reference (judged fields + technique links) |
| `library/devices.yaml`, `library/moments.yaml` | device vocabulary and beat recipes |
| `library/capabilities.yaml`, `assets/` | what the pipeline can show per need (kept in step with the code by a test); the licensed B-roll and screen-recording library |
| `learnings/` | LESSONS.md, glossary.yaml, corrections/ (including story review changes), technique_stats.json (observed + rated), ratings.jsonl, decisions/ |
| `library/creative/`, `fonts/catalog.yaml` | the creative library: faces, transitions, caption motions and exits, text treatments, grading looks, easings, moves, and the art direction vocabulary |
| `library/playbook/`, `library/resources/` | formats, story spines, hooks, pacing modes, the decision policy and the release checklist; tools, repos, licences and production rules |
| `logs/` (gitignored) | `journal.jsonl` (every command run), `insights.md` (patterns across videos), `autopilot.lock` |

## Skills, subagents, hooks

```mermaid
flowchart LR
    footage[/"new footage"/] --> plan["reels-plan<br/>status → ingest → story + meaning review →<br/>plan build → plan → first draft"]
    plan --> edit["reels-edit<br/>notes → plan diffs → draft → QA → final"]
    rstyle["reels-style<br/>looks, presets, captions, inserts"] <--> plan
    rstyle <--> edit
    edit --> learn["/reels-learn<br/>manual: confirmed rules → LESSONS.md"]
    plan -. spawns .-> ib["insert-builder"]
    edit -. spawns .-> fq["frame-qa"]
    rstyle -. spawns .-> ra["ref-analyst"]
    hook1{{"require_approval.py<br/>PreToolUse: blocks reels approve"}} -. guards .-> edit
    hook2{{"reinject_state.py<br/>SessionStart: state + attention list"}} -. feeds .-> plan
```


| Name | Kind | Job |
|---|---|---|
| `reels-plan` | Skill | status → ingest → recipe → story and meaning review → `plan build` → plan → check → validate → first draft |
| `reels-edit` | Skill | notes → plan diffs → draft → QA → frame review → hand over |
| `reels-style` | Skill | looks, presets, captions, inserts, references |
| `reels-learn` | Manual skill (`/reels-learn`) | corrections → short rules in LESSONS.md |
| `frame-qa` | Subagent | judges one contact sheet and the visual checklist |
| `insert-builder` | Subagent | one insert per spawn, placed off every face |
| `ref-analyst` | Subagent | one reference card per spawn, linked to technique ids |
| `require_approval.py` | PreToolUse hook | blocks `reels approve` and approval edits |
| `reinject_state.py` | SessionStart hook (startup, compaction, resume) | one line of state per project, the `reels status` attention list and the lesson count |

## Support modules (no creative decisions)

Code the diagrams above leave out because it measures, guards or keeps house rather than choosing anything.

| Module | Job |
|---|---|
| `doctor.py`, `lockfile.py`, `winenv.py` | `reels doctor` checks the machine and writes `.platform.json`; `reels lock` pins FFmpeg, Node, HyperFrames, models, fonts and SFX in `tools.lock.yaml` and doctor warns on drift; NVIDIA DLL paths for the GPU steps on Windows |
| `env.py`, `paths.py` | `.env` loaded into the environment (shell wins, never printed); repo and project folders |
| `diskguard.py` | A render or insert refuses to start when the drive is too full to finish |
| `maintain.py` | `reels clean` (old drafts, `--cache`) and `reels reference init\|score` (word and character error rate against a corrected transcript) |
| `golden.py` | `reels golden snapshot\|check`: fingerprint of cuts, captions, filtergraph, inserts and cues, so a code change is proven not to alter a reel (`tests/golden/`) |
| `asr/` (`registry`, `faster_whisper`, `refine`, `bench`), `ingest/transcribe.py`, `ingest/diagnose.py` | Speech-to-text engines (IndicWhisper medium windowed for Telugu, Whisper for English), word edges snapped at pauses, `reels asr bench`; audio facts (music bed, untranscribed speech, language, a transcript that repeats itself) |
| `languages.py` | The speech languages reels transcribes and the plain names for them; anything else is refused |
| `plan/captions_review.py`, `plan/load.py`, `plan/sfx_wyzowl.py`, `learn/history.py` | `reels captions` (every caption word with flags, `analysis/caption_review.md`); a project's plan with what validation needs; the CC0 wyzowl SFX kit (`reels setup --sfx-kit`); a plan snapshot in `history/` on every distinct version, which `reels learn` diffs |
| `qa/checks.py`, `qa/readcheck.py`, `qa/framecheck.py`, `qa/glyphs.py`, `qa/drift.py`, `qa/sheet.py` | QA rows: spec, loudness, safe zone, faces and the other render checks; reading hold and opening frame; one-frame flicker and seek determinism; every caption character in a bundled font; caption sync by re-transcribing the render (`--no-drift` skips it); the contact sheet |
| `ingest/shots.py`, `creative.py` | Cuts already in the source footage; `reels creative list\|check\|add-font` |
| `render/insert_cache.py`, `render/segment_cache.py`, `render/translit.py`, `render/icons.py` | `inserts/.cache` and `renders/.segcache`; Telugu to Tenglish captions; icon drawing for primitives |
| `refs/measure.py`, `refs/cut_sheet.py`, `refs/aggregate.py`, `refs/resources.py` | `reels refs analyze\|sheet\|aggregate`; `reels resources` over `library/resources/` |

## Rendering

One FFmpeg filtergraph: per segment `trim`/`atrim` → `crop` + `scale` → grade (`eq`) → zoom motion (`zoompan`, eased
keys from framing changes, push-ins and moments) → vignette → chapter flash (`fade` through the theme colour) →
`concat` (audio fades only at real jumps) → inserts and behind-the-head mattes (`overlay`) → `ass` captions last →
voice chain (the voice stem and a speech-ducked music stem when the plan opts into separation) with take leveling, room tone, SFX (beat grammar, sidechained under the voice) and music (speech dip, envelope) → two-pass loudnorm → one encode at 1080x1920.
Expensive inputs (transcripts, mattes) are cached by content hash.

## GPU budget (RTX 3050, 6 GB)

GPU steps run one at a time. Whisper is unloaded before matting; RVM runs in an isolated worker with a free-VRAM
check. Demucs (optional `reels separate`) runs in its own isolated worker too and uses the GPU only when 2.5 GB are
free, otherwise the CPU. Face detection runs on CPU.
