---
ref_id: creator-edit
judged:
  hook: {value: "Small serif lead 'mee daggara' over a big caps word that swaps on each spoken brand (VIVO, REDMI), then a '3 SETTINGS' header (orange numeral, white condensed caps) pinned above the head; a red EMERGENCY tag on the chest on the key word", confidence: 0.9, evidence: ["0.0s", "1.5s", "3.0s", "5.0s"]}
  structure: {value: "Promise header, then per setting: a chapter card over the blurred speaker (Step 01/02/03, progress pills, spaced label), props on the chest while it is explained, a full-screen orange UI demo where a cursor performs the spoken steps, back to the speaker; a recap checklist and the header return at the end with a follow pill", confidence: 0.85, evidence: ["10.0s", "16.17s", "30.33s", "44.0s", "55.83s"]}
  pacing_feel: {value: "One continuous take; measured 15 visual changes (2.3 per 10 s) but only 1 hard cut: energy comes from soft transitions into cards and demos, about half the time on cutaways (measured 0.50)", confidence: 0.8, evidence: ["10.0s", "11.33s", "16.17s", "28.0s"]}
  transitions: {value: "blur-in to chapter cards, a theme-colour flash and a horizontal slide between demo and speaker; no hard cuts on speech", confidence: 0.6, evidence: ["10.0s", "45.6s", "47.6s"]}
  typography:
    value: {class: "heavy condensed caps for headers and numerals; clean sans for captions and UI; italic serif for one key word; spaced caps for breadcrumbs", case: as-spoken, words_per_card: 2, position: "lower middle on the speaker, docked above the panel on demos", animation: pop}
    confidence: 0.8
    evidence: ["1.5s", "7.3s", "16.5s", "25.5s"]
  colour_grade: {value: "Cool grey wall graded darker with a strong vignette; one orange carries header numeral, chips, toggles, buttons and the fluted card surface; phone colours kept for battery and toggles", confidence: 0.85, evidence: ["7.3s", "16.5s", "33.2s", "40.0s"]}
  sfx_music: {value: "loudness -11.1 LUFS, no clear beat; sounds not judged from frames", confidence: 0.2, evidence: []}
  replicability: {value: "high for header, chapter cards, props, UI demo and recap (templates exist); medium for the slide transition and lock-screen demo (not built)", confidence: 0.7, evidence: ["10.0s", "16.5s", "50.0s"]}
techniques:
  - {id: hook-word-swap-names, confidence: 0.85, evidence: ["0.0s", "1.5s"], params: {lead: "small italic serif ('mee daggara')", word: "condensed caps, white, ~170 px", swap: "on each spoken brand", position: "above the head"}, at: "0-2.5s", reason: "the brands viewers own land on screen as they are said"}
  - {id: hook-number-promise-header, at: "2.5-10s, 55-64s", confidence: 0.9, evidence: ["3.0s", "7.3s", "56.0s"], reason: "the number is the promise; holding it keeps the viewer counting", with: [structure-bookend, hook-word-swap-names], applies_when: [number_in_hook, list_content], params: {numeral: "theme-hue gradient, ~1.35x the word", word: "white condensed caps", position: "above the head", hold_s: 7.5, returns: "last 6-9 s"}}
  - {id: caption-alert-tag, confidence: 0.8, evidence: ["5.0s"], params: {words: 1, case: "upper", box: "alert red", position: "chest"}, at: "5-6.5s", reason: "EMERGENCY is the stake of the whole reel"}
  - {id: graphics-follow-profile, confidence: 0.9, evidence: ["7.3s", "60.0s"], params: {avatar: "initials on theme gradient", button: "Follow -> Following ✓", cursor: "taps on 'follow'", position: "chest"}, at: "7-10s, 60-63s", reason: "the ask shown as the real interaction"}
  - {id: structure-chapter-cards, at: "10-11.3s, 30.3-31.3s, 44-45.3s", confidence: 0.9, evidence: ["10.0s", "30.33s", "44.0s"], reason: "announce each setting so the viewer knows where they are in the list", with: [transition-blur-into-card, structure-breadcrumb], applies_when: [list_content], params: {lead: "Step (italic serif)", numeral: "01-03 theme gradient ~380 px", pills: "progress 01 02 03", label: "spaced caps", background: "speaker blurred ~26 px, darkened", duration_s: 1.3}}
  - {id: transition-blur-into-card, confidence: 0.8, evidence: ["10.0s"], params: {blur_px: 26, in_s: 0.4, out_s: 0.4}, at: "10-11.3s", reason: "the speaker stays present under the card"}
  - {id: structure-breadcrumb, confidence: 0.8, evidence: ["12.0s", "33.2s"], params: {format: "01 // LABEL", type: "spaced caps", position: "top of safe zone"}, at: "12-64s", reason: "keeps the viewer oriented inside a chapter"}
  - {id: graphics-level-meter, at: "11-14s, 33-35s", confidence: 0.9, evidence: ["11.2s", "33.2s"], reason: "volume full and battery drain are levels; a moving number proves the claim", with: [composition-props-on-chest, colour-real-world-semantics], applies_when: [spoken_levels], params: {volume: "75 -> 100 %", battery: "80 -> 19 %, green to red", count: "number counts with the bar"}}
  - {id: graphics-ui-demo, at: "16-28s, 33-40s, 47-53s", confidence: 0.9, evidence: ["16.5s", "25.5s", "47.0s"], reason: "the speaker names a path in Settings; showing it lets the viewer copy it", with: [caption-dock-on-demo, colour-theme-from-footage], applies_when: [tutorial_steps], params: {surface: "fluted theme-hue gradient", panel: "near-white, 780 px, rounded", steps: "type in search -> tap row -> toggle", cursor: "white arrow, taps on the word", captions: "docked as the panel heading"}}
  - {id: caption-dock-on-demo, confidence: 0.9, evidence: ["16.5s", "25.5s"], params: {position: "between breadcrumb and panel", style: "sans + italic serif key word"}, at: "16-28s", reason: "the spoken step names the screen"}
  - {id: graphics-waveform-on-sound, confidence: 0.7, evidence: ["27.0s"], params: {style: "orange waveform across the chest"}, at: "26-28s", reason: "sound becomes visible"}
  - {id: graphics-toggle-tiles, confidence: 0.9, evidence: ["40.0s", "42.0s"], params: {tiles: "Wi-Fi, Bluetooth", off: "red slash + OFF badge on the word"}, at: "40-43s", reason: "turning things off is a physical act"}
  - {id: graphics-tap-actions, confidence: 0.85, evidence: ["45.6s", "57.0s"], params: {buttons: "like, save (share at the end)", press: "fills theme hue", cursor: true}, at: "45.6-47s, 57-59s", reason: "the viewer copies the gesture"}
  - {id: transition-flash-into-chapter, confidence: 0.6, evidence: ["47.6s"], params: {colour: "theme deep", frames: 3}, at: "47.6s", reason: "a chapter change felt, not just seen"}
  - {id: transition-whip-slide, confidence: 0.6, evidence: ["45.6s"], params: {direction: "horizontal", motion_blur: true}, at: "45.6s", reason: "card hands back to the speaker with momentum"}
  - {id: graphics-lock-screen-demo, confidence: 0.8, evidence: ["50.0s", "52.0s"], params: {device: "phone frame", screen: "10:24 lock screen, notification", effect: "edge lighting"}, at: "50-53s", reason: "the feature lives on the lock screen"}
  - {id: structure-recap-checklist, confidence: 0.85, evidence: ["54.0s", "55.0s"], params: {items: 3, style: "white pills, theme check", stagger: "on each item's word"}, at: "54-56s", reason: "the viewer leaves with the whole list"}
  - {id: structure-bookend, confidence: 0.8, evidence: ["55.0s", "62.0s"], params: {returns: "the 3 SETTINGS header"}, at: "55-64s", reason: "closes the loop the hook opened"}
  - {id: caption-serif-accent-latin, confidence: 0.85, evidence: ["7.3s", "45.6s"], params: {key_word: "italic serif, accent colour, ~18% larger", rest: "clean sans, lowercase"}, at: "7.3s, 45.6s", reason: "one word carries the point"}
  - {id: colour-theme-from-footage, confidence: 0.85, evidence: ["7.3s", "16.5s", "40.0s"], params: {hue: "orange", against: "cool grey wall"}, at: "7-64s", reason: "one hue ties every graphic"}
  - {id: colour-vignette-flat-light, confidence: 0.8, evidence: ["1.5s", "11.2s"], params: {strength: "strong", edges: "darkened"}, at: "0-64s", reason: "the face leads on a flat-lit wall"}
  - {id: colour-real-world-semantics, confidence: 0.8, evidence: ["33.2s", "40.0s"], params: {battery: "green -> red", toggles: "red OFF"}, at: "33-43s", reason: "states read instantly"}
  - {id: graphics-handle-signature, confidence: 0.7, evidence: ["1.5s", "11.2s"], params: {text: "@handle", opacity: 0.55, position: "mid-right"}, at: "0-64s", reason: "quiet signature"}
  - {id: typography-type-roles, confidence: 0.8, evidence: ["1.5s", "16.5s", "25.5s"], params: {display: "condensed caps", ui: "clean sans", accent: "italic serif", labels: "spaced caps"}, at: "0-64s", reason: "each family keeps one job"}
  - {id: typography-condensed-display, confidence: 0.8, evidence: ["3.0s", "10.0s"], params: {use: "header and numerals", case: "upper"}, at: "3-10s", reason: "big words fit above the head"}
---

# creator-edit

Why the creator picked it (from note.md): their own hand edit of my-first-reel, the ideas they want the pipeline to learn and generalise.

What to borrow (one line each, each tied to a field above):
- structure: announce each item, then show it, then return to the speaker; orientation (pills, breadcrumb) never lost (0.85). (technique: structure-chapter-cards)
- pacing_feel: carry a single take with soft transitions into graphics rather than hard cuts (0.8). (technique: transition-blur-into-card)
- colour_grade: one hue for every graphic, chosen against the footage, with phone colours kept for real states (0.85). (technique: colour-theme-from-footage)
- hook: the screen shows the words the viewer would search for, the moment they are said (0.85). (technique: hook-word-swap-names)

What not to borrow:
- The exact orange: it suited this cool grey wall; another video gets its own hue from `reels look`.
- The handle and the brand names: they belong to this creator and this topic.
- Timings as fixed numbers: every move is tied to its spoken word.
