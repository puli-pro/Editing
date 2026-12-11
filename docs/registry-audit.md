# HyperFrames registry audit (2026-12-11)

Approved by the creator: download and inspect. Source: `heygen-com/hyperframes`, `registry/`, commit
`2c9e16fa2e295215b667d5fb57f4bb8151823089` (456 items: 238 components, 210 blocks, 8 examples). Everything below was
read from that commit. Files went to a scratch folder; **nothing from the registry is vendored in this repo.**

## Licence and redistribution
- The repository is **Apache-2.0** (root `LICENSE`, GitHub reports Apache-2.0). Items carry no licence field of their own and there is no `NOTICE`, so the repo licence applies: copying and modifying is allowed with the licence text and a notice of changes.
- Some items name an author (a HeyGen contributor) and some bundle files with their own licences that the item does not state: fonts (Caveat, Barlow Condensed, Permanent Marker, Courier Prime) and images (`card-image.jpg`, `avatar.jpg`). **Rule: nothing with a bundled font or image is adopted until its own licence is read.** None was.
- Every item loads **GSAP 3.14.2 from the jsDelivr CDN**. GSAP's package licence is the "Standard 'no charge' license" (gsap.com/standard-license), not an OSI licence, so we do not copy `gsap.min.js` into the repo. Several items also pull Google Fonts or D3 from CDNs.

## Compatibility with the pinned HyperFrames 0.10.34
- `hyperframes add native-notification-pop lt-clean-bar` works on 0.10.34 (installed into a scratch project, `ok: true`, no warnings). No item declares a minimum version, so this was tested, not read.
- Fit with our architecture is the real problem, not the CLI: registry blocks are 1920x1080 landscape (ours are 9:16), use their own fixed palette and timings (ours take the theme from `reels look` and every move from a word id), need the network at render time (ours render offline), and have no `latin_only` or Telugu font handling.

## Comparison with what we already have
| Registry item(s) | Our equivalent | Verdict |
|---|---|---|
| `count-up`, `number-wheel`, `number-pop-in` | `kinetic-text` `number-count-up`, planned by `reels visuals` | duplicate |
| `before-after-wipe`, `comparison-split` | `before-after`, `stat-split`, `comparison-strike` | duplicate |
| `chart-story`, `data-chart`, `mk-line-graph`, `animated-bar-chart` | `chart-story` (bars, line) | duplicate |
| `hw-callout-circle`, `hw-arrow`, `cursor-annotate` | `annotation` (ring, arrow) | duplicate (a hand-drawn look is a style, not a gap) |
| `marker-checklist-card`, `settings-toggle-flow` | `checklist`, `prop-toggles`, `ui-steps` | duplicate |
| `flowchart`, `onboarding-stepper-flow` | `flow-diagram`, `timeline` | duplicate |
| `lt-*`, `yt-lower-third`, `lower-third-bild` | `title-header`, `handle-mark`, `section-chip` | overlap; a lower third also sits in the caption band |
| `transitions-*`, `whip-pan`, `*-wipe` | Phase 17 compositor (typed transitions) | belongs to Phase 17 |
| `aurora`, `plasma`, `starfield`, shaders | none needed: the speaker is the background | not wanted |
| `world-map`, `us-map`, `spain-map` | none | a real gap for "place", but no India map and D3/TopoJSON from a CDN: deferred |
| `chat-thread`, `message-thread-reveal`, `thread-message-stack` | none | real gap (a WhatsApp or UPI conversation); heavy, 24-223 KB each: deferred until a clip needs it |
| `code-typing`, `terminal-simulator` | none | gap for developer content, not for this audience yet: deferred |
| `star-rating-fill`, `social-proof-card`, `trust-strip` | none | gap (proof), niche: deferred |
| `native-notification-pop`, `notification-stack`, `macos-notification` | none | **genuine gap, and the most relevant to fintech and app tutorials** (an OTP, a credit, a payment alert) |

## Decision
Adopt **one idea, not any file**: a notification. It is written in our own style in `render/primitives_html.py` (template
`notification`): 9:16 overlay, surface and accent from the footage, entry timed to a word id, pure CSS, Telugu font fallback,
no CDN, no registry code or asset. `reels visuals` plans it (intent `notice`) from alert words (otp, sms, alert, credited,
debited, received, notification) and leaves `?` fields for the title, one body line and the app name. Because no registry
file was copied, no licence row or NOTICE entry is needed; the registry stays a design reference.

Revisit chat-thread, a map, star rating and code typing when a real clip needs one, each as our own word-timed template.
