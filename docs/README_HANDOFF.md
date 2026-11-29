# College Ballroom Competition App — 12-screen code handoff

## What is included
- `00_all_12_screens_contact_sheet.png`: visual overview of all 12 screens.
- `01_*.png` through `12_*.png`: separate high-resolution (780 × 1688 pixel) visual references, rendered from 390 × 844 logical-pixel screens.
- Matching `01_*.html` through `12_*.html`: actual reference HTML/CSS with layout, icons, and image assets (STATIC, not the final functional app).
- `assets/`: cropped, generated concept imagery. Keep alongside the HTML files.
- `manifest.json`: exact order and filenames.
- `College Ballroom Comp App Product and Build Spec (v1.3).pdf`: product source, included for the next chat.

**Important:** These images and HTML files are static, controlled mockups. The controls and flows should be rebuilt in Streamlit (MVP) or a native stack, then wired to a database. All displayed competition names, dancers, scores, payments, timestamps, and heat status are fictitious sample data. None of the screenshot information is a claim about a real event.

## Approved design and language
- Pinterest-inspired **dark-plum** aesthetic: photography on discovery cards, larger clean cards, low clutter, rounded UI, high-contrast text, lilac CTAs.
- Fixed competitor bottom navigation: **Explore / My Events / Schedule / Results / Profile**.
- **My Profile** instead of “My Career.” No “By Partner” analytics tab.
- **Round & Final Results** instead of “Judge Placements.” Preliminary rounds still show individual judge recall marks; finals still show each judge’s rank/placement mark.
- **Season at a Glance** stays on the home screen.
- Recent competitions in Profile are a simple clickable list **without one overall placement badge**. Clicking a competition opens its multi-event results list; then an event opens detailed round/final results.
- Avoid callback rate as a headline metric: small competitions may start directly in finals, distorting the meaning of such a rate.

## Screen map
| Page | Name | Main behavior / coding requirement |
|---|---|---|
| 01 | Home | Greeting, next competition, season counters, quick actions, notification bell. |
| 02 | Find Competitions | Search, Upcoming/Live/Past/All, filters, image-led competition cards, saves. |
| 03 | Competition Info | Hero, overview/events/schedule/results, venue, rules, eligibility, deadlines, registration CTA. Nonofficial events informational only. |
| 04 | Register & Pay | School, dancer role, eligible age division, separate level per style; continue to event sign-up; cost from organizer config. |
| 05 | Sign Up for Events | Select eligible dances; named partner by account code, TBA pool, **Solo Proficiency as separate event type**; fee calculation; bulk selection stretch. |
| 06 | My Entries & TBA | Confirmed entries, pending entries, TBA proposal with Accept/Decline. Cross-school rule hard; both must accept. |
| 07 | My Schedule | My vs full schedule, current heat, ring status, confidence-labeled ETA, delay and on-deck alerts. |
| 08 | Live Results | Per-competition results lists and round statuses, click an event to Page 09. |
| 09 | Round & Final Results | Round-by-round callbacks and judge votes; finals judge ranking marks, official placement, Skating System explainer. |
| 10 | My Profile | Dancer identity, season KPIs, chart filtered by style-level-dance, clickable competition list. |
| 11 | Notifications | In-app inbox and preference groups. Native push is NOT in Streamlit MVP. |
| 12 | Organizer Console | Setup Wizard and Demo Control states together to keep this package to 12 screens; demo actions simulate running heats, delay, matching, callbacks, and finals. |

## Core flow
`02 Find -> 03 Info -> 04 Registration -> 05 Event Selection -> Review & Pay (secondary step) -> Confirm -> 06 Entries/TBA -> 07 Schedule -> 08 Results -> 09 Rounds -> 10 Profile`

Notifications accessible via the bell. Organizer setup/demo are separate permission-controlled views of the same system.

The **Review & Pay** and **Confirmation** steps are intentionally presented as steps in Pages 04–05, rather than counted as two extra top-level screens within the twelve-page limit. The code implementation must create those secondary states, including test-mode labeling and an order receipt. Similarly Page 12 has both Setup Wizard and Demo Control states, which should become separate tabs/forms in code.

## Style / layout tokens
- Logical reference viewport: `390 × 844` (portrait mobile); screenshots at 2× density.
- Page backdrop: `#130D19` with deep plum radial gradients. Surfaces `#2E2037` / `#392840`.
- Main lavender accent: `#D995FF`; brighter CTA lavender around `#EDAFFF`; active gradient to `#BB74E7`.
- Body type: system sans (SF Pro-like). Primary text `#FFF9FF`; muted `#C6B6CE`.
- Horizontal screen padding: ~17px. Rounded large cards: ~16–20px. CTA height: ~43px.
- Fixed bottom navigation, with scrollable central page content.
- Color is functional: green confirmation, amber caution/pending, lavender current selection.

## Data and implementation correctness rules (from v1.3)
1. App is a **competitor-facing layer** on top of O2CM and Ballroom Comp Express, **not a scoring engine or replacement**.
2. For the MVP, use **Python + Streamlit + SQLite** with seeded fake data; one competitor browser window and one Demo Control/organizer window. Use in-app inbox/toasts, not real native push. Simulated payments only, marked test mode.
3. Registration IDs (per competition) identify entries; do not auto-link results by name. Make previous-results claiming explicit and verified.
4. TBA matching: **different schools**, same event, complementary lead/follow roles, level compatibility, no schedule conflict, mutual confirmation, decline/timeout returns to pool.
5. Named-partner entry: both dancers have accounts; send FYI notification, no acceptance step. Solo means **Solo Proficiency event**, not dancing a partnered event alone.
6. Preliminary round callbacks show which judges recalled the dancer, when provided. Final scores show each judge's placement for each dance where available. Do not infer official results by averaging marks; use published placements.
7. Delay confidence tiers: **Confirmed** from direct floor signal, **Likely** from repeated indirect evidence, **Scheduled** when no live evidence. Do not claim live data when simulated.
8. Results parsing differs for O2CM vs BCE. Keep source adapters separate behind a common data model; source read-only access must be authorized. No unauthorized scraping.
9. Career data: filter by **style, level, dance** before comparing placements. Display field size alongside rank. Chart draft uses a **finishing percentile** Y-axis (higher better), not raw placements across mixed field sizes. Suggested formula for N > 1: `100 × (N – placement) / (N – 1)`. Define how to handle N=1, byes, no-final records, and level transitions before using a live metric. Percentile is descriptive, **not** a competition-strength-adjusted skill score.
10. No one overall finish per competition: each comp can have many dances/partners/events. Profile comp list leads to the detailed results filtered to that competition.
11. Organizer wizard: basics; styles × levels × dances; schedule rings; judges and rules; preview/publish. Demo Control: reset, run TBA matching, start/end heat, delay, post callbacks, post finals, send announcement.
12. Non-official fun events such as three-person waltz and team matches can appear in comp information but **not as supported sign-up/scored events in v1.3 MVP**.

## What the next coding chat should do
1. Open this README and the PDF first. Review the 12 PNGs and the HTML files.
2. Use the HTML/CSS as the **visual guide** rather than redrawing the images. Convert shared UI tokens and components into Streamlit styles/components.
3. Build one canonical SQLite model with an adapter boundary. Populate coherent fake data where payments, event level, round outcomes, match status and dates agree across screens.
4. Wire navigation and core demo functions; do not treat any static labels or controls as evidence that behavior is implemented.
5. Test complete flow end-to-end with simulated registrations, a cross-school TBA proposal, delay alert, published callbacks, and per-judge finals; check profile totals against hand-counted records.

Note: The screen set is intentionally a **visual reference**, not a full app source repository or production implementation.
