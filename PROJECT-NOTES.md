# PROJECT-NOTES.md

Read this file first in every session. Update it whenever a decision changes.

## 1. What we are building

A competitor-facing layer on top of O2CM and Ballroom Comp Express (BCE) for **college ballroom competitions**. Dancers find and register for comps, sign up for events (partner, Solo Proficiency, or TBA), follow a live schedule with delay alerts, see round and final results with judge marks, and track their progress on a profile. O2CM/BCE remain the source of truth for scoring and running comps. We never replace them.

Class project (OM286, two-person team). The MVP runs on a laptop: **Python + Streamlit + SQLite**, seeded fake data, one competitor browser window and one organizer/Demo Control window. Payments are simulated and labeled test mode. There is no real push. Use an in-app inbox and toasts.

## 2. Source-of-truth order

1. This file (v1.4 decisions in section 3).
2. `docs/design/README_HANDOFF.md` and the 12 screens in `docs/design/` (HTML/CSS is a visual guide, not working code).
3. `docs/SPEC.md` (the consolidated v1.4 product spec) and `docs/BUILD_PLAN.md` (architecture, phases, seed data, tests). Where they conflict with 1 or 2, those win.
4. `docs/CLAUDE_CODE_PROMPTS.md` has the prompts used to drive the build.

Files expected in the repo (`docs/design/` holds the handoff): `docs/design/01_*.html/png` through `12_*.html/png`, `style.css`, `manifest.json`, and `assets/` (`dancefloor.jpg`, `dancers.jpg`, `stage.jpg`, `tower.jpg`).

## 3. v1.4 decisions (override spec v1.3)

| Topic | Decision |
|---|---|
| Names | "My Profile" (not Career), "Round & Final Results" (not Judge Placements). No "By Partner" tab. |
| Results layout | **BCE-style only** for the MVP (judge names or labels in columns, check marks for callbacks, place plus per-judge marks for finals). The O2CM-style view is moved to Later. |
| Profile chart | **No percentile.** Chart raw finishing place per final, labeled with field size ("3rd of 15"). A placement-count table sits under the chart (see section 5). |
| Non-finalists | No chart point. Show round reached in the list instead. |
| Registration and payment | Step 1 creates a **pending registration** with a registration ID. Steps 3 to 4 (Review & Pay, Confirm) mark it paid and show a test-mode receipt. |
| Solo chip | The "Solo*" chip selects the separate **Solo Proficiency event** (role-specific, leaders' or followers'), not a mode on the partnered event. |
| TBA | Always cross-school, hard rule. Both dancers must accept. Decline or timeout returns both to the pool. |
| Named partner | Both have accounts. FYI notification, no acceptance step. |
| Payment | Each dancer pays for themselves. No team or captain features anywhere. |
| Fees | One flat registration fee per comp covers as many events as the dancer enters (no per-event fee). |
| Non-official events | Informational text in Comp Info only. Not sign-up or scored events. |
| Dates | All seed dates are **relative to today**, never hard-coded. |

## 4. Screen map (from the handoff)

Competitor bottom nav: **Explore / My Events / Schedule / Results / Profile**. Organizer nav: Directory / Setup / Live Demo / Results / Profile.

| # | Screen | Notes |
|---|---|---|
| 01 | Home | Greeting, next comp, season counters, quick actions, bell |
| 02 | Find Competitions | Search, Upcoming/Live/Past/All, filter chips, image cards, save heart |
| 03 | Competition Info | Hero, Overview/Events/Schedule/Results tabs, rules, venue, Register CTA |
| 04 | Register & Pay | School, role, age division, level per style, fee, step indicator |
| 05 | Sign Up for Events | Style tabs, per-dance checkbox, With Partner/TBA/Solo chips, fee total |
| 06 | My Entries & TBA | My Entries / TBA Matching / Requests tabs, proposal card, entries with status |
| 07 | My Schedule | My Events / Full Schedule, up-next card with ETA, ring status, timeline |
| 08 | Live Results | Competition result list, status chips, tap into 09 |
| 09 | Round & Final Results | Rounds / Final Scores / About Scoring tabs |
| 10 | My Profile | Identity, season KPIs, chart, recent competitions list |
| 11 | Notifications | Tabs All/Heats/Partners/Results, unread dots |
| 12 | Organizer Console | Setup Wizard tab and Demo Control tab |

Flow: `02 -> 03 -> 04 -> 05 -> Review & Pay -> Confirm -> 06 -> 07 -> 08 -> 09 -> 10`. Notifications via the bell.

## 5. Metric definitions

- **Placement**: the published official place. Never compute it by averaging marks.
- **Field size (N)**: number of couples in the event's **largest round**. Show it next to every place ("3rd of 15"). "3rd of 6" on screen 09 is the final size, so show "of N entered" separately.
- **No percentile or other derived score.** Show raw places and counts only.
- **Season Progress chart** (screen 10): filter by style, level and dance first. One point per final, x = competition date, y = finishing place with 1st at the top, each point labeled "3rd of 15". Finals only. Change the design's "Finishing percentile / better" labels to "Finishing place / 1st at top".
- **Non-finalists**: no chart point. They appear in the competition results list with the round reached.
- **Placement-count table** under the chart for the selected style, level and dance. Rows are competitions, columns are 1st, 2nd, 3rd, Final, Semifinal, Quarterfinal. This answers "Bronze Latin Cha Cha placements in Comp A vs Comp B."
- **Podium**: place 1 to 3 in a final.
- Do not show callback rate as a headline metric (small comps may start in finals).

## 6. Demo scenario and consistency rules

The mockups are **composites from different moments of the day**. Do not copy their numbers literally. The database state decides what each screen shows, and Demo Control moves it between stages.

Persona: **Maya Chen**, UT Austin, Follow, levels Latin Silver, Smooth Silver, Rhythm Bronze, Standard Silver. Comp: **Lone Star Collegiate Classic** (host UT Austin, Gregory Gymnasium), registration fee $25 (one flat fee, all events included), 2 rings (Floor A and Floor B).

Contradictions in the mockups to resolve in the seed data:

1. **Schedule vs results.** Screen 07 shows Heat 47 (Silver Latin Cha Cha) not yet started (ETA 11:18), while screens 08 and 09 show its final as 3rd of 6. Use stages: **A** pre-comp, **B** comp day live (delay shown), **C** results posted. Results for Cha Cha exist only in stage C.
2. **Bronze Smooth Waltz** is a pending TBA entry (screen 06) but also has a quarterfinal result (screen 08). A pending TBA cannot have results. Either the match is accepted before the heat, or the result card shows a different confirmed event.
3. **Hard-coded dates.** The mock comp date (Nov 28, 2026) is already in the past, so Upcoming/Registration Open would break. Compute all dates from today.
4. **"Next competition" vs "Recent competitions".** Lone Star appears in both Home (next) and Profile (recent with results). Define a status: upcoming, live, past. A live comp can appear in both.
5. **TBA window.** Screen 11 says the proposal was "Yesterday" and screen 06 says "8h remaining." Use a window (for example 24h) in the seed and derive the countdown from `expires_at`.

Seed scenario targets (adjust to the final schema):

- Entries: Silver Latin Cha Cha and Rumba with Alex R. (UT Austin, Lead), confirmed. Bronze Smooth Waltz TBA, proposal from Jordan Lee (Rice University, Lead) accepted by Jordan, waiting on Maya.
- Schedule (Floor A): Heat 45 Rumba 10:52 AM completed; Heat 47 Cha Cha scheduled 11:06 AM, estimated 11:18 AM (+12 min, Confirmed); Heat 61 Waltz 12:10 PM; Lunch 1:35 PM (30 min).
- Results (stage C): Silver Latin Cha Cha final, 7 judges, couple #214, marks J1 to J7 = 3, 2, 4, 3, 2, 3, 3, official place 3rd of 6 finalists, from 15 couples entered (consistent with a majority of marks at 3rd or better). Silver Latin Rumba semifinal advanced, 6 of 7 judges. Add a quarterfinal advanced result for a confirmed event.
- Past comps with results for the profile: Hill Country Invitational (Oct) and two others, so season counters (4 comps, 18 events, 3 finals) are computed from data, not typed.
- Fake names only. Never reuse real dancer or judge names from BCE or O2CM screenshots.

## 7. Data model deltas from the designs

These are already included in the schema in `docs/SPEC.md` section 5. Listed here for emphasis:

- `competitions.hero_image` (one of the four assets) and `competitions.status` (upcoming, live, past).
- `saved_comps(profile_id, comp_id)` for the heart icon.
- `registrations.status` (pending, paid) for the registration-first flow; `orders.receipt_no` and a test-mode flag.
- `tba_proposals` (proposal_id, event_id, entry_a, entry_b, proposed_at, expires_at, accepted_a, accepted_b, status) because the card shows per-person acceptance.
- `notifications.category` (heats, partners, results, registration) for the tab filter, plus `read_at`.
- `judges.label` (J1 to J7) and `judges.full_name`. Show the label with the name where provided.
- `final_results.field_size` (N) and `final_results.round_reached`.
- Seasons derived from competition dates (season selector on the profile).

## 8. Building the look in Streamlit

- Use the HTML/CSS and `style.css` as the visual guide. Do not redraw the PNGs.
- Tokens: page `#130D19`, surfaces `#2E2037` / `#392840`, lavender accent `#D995FF`, CTA `#EDAFFF` to `#BB74E7`, text `#FFF9FF`, muted `#C6B6CE`. Padding about 17px, large card radius 16 to 20px, CTA height about 43px. Green for confirmed, amber for pending, lavender for selected.
- Render a centered column about 390 to 430px wide. Inject CSS with `st.markdown(..., unsafe_allow_html=True)`. Streamlit has no fixed bottom nav, so approximate it with custom HTML/CSS or a bottom row of buttons. Accept a close approximation.
- Keep the logged-in persona in `st.session_state`. Live pages (schedule, inbox) refresh with `st.fragment(run_every=...)`; new notifications use `st.toast`.
- Label simulated parts clearly: payments (test mode), heat timing ("Mock live status"), source data ("Demo source").

## 9. Delay confidence tiers

- **Confirmed**: direct floor signal (organizer or volunteer tap in Demo Control).
- **Likely**: repeated indirect evidence (results post late twice in a row).
- **Scheduled**: no live evidence. Show scheduled times and say "not live."
- Never claim live data when it is simulated. "Start Next Heat" implicitly ends the previous heat; log both events.

## 10. Design status and gaps

**Updated mockups.** `docs/design/09_round_final_results.html` and `docs/design/10_my_profile.html` were revised after the PNGs were exported. **The HTML wins; the PNGs for 09 and 10 are out of date.**
- 09 now shows per-judge recall marks (J1 to J7) under the Quarterfinal and Semifinal rows and "15 couples entered" in the header.
- 10 no longer has a percentile. The chart shows finishing place (1st at top) with "of N" labels, and a "Placements by Competition" table sits below it.

**Screens not designed yet.** Claude Code should build these itself in the **same visual style**, reusing the existing components and tokens in `style.css` and the HTML (cards, chips, pills, step bar, segmented tabs, list rows, panels, primary and secondary buttons, bottom nav). Do not invent a new look. Keep them simple:
- Setup Wizard tab (styles x levels x dances matrix, schedule rings, judges and rules, preview and publish).
- Review & Pay and Confirmation (test-mode receipt), as steps 3 and 4 of the same step bar used on screens 04 and 05.
- Create account, claim past results (verified), partner lookup by account code.
- Delay states "Likely" and "Scheduled / not live" (variants of the ring status banner and Up Next card on screen 07).
- TBA unmatched, waitlisted, declined, expired (variants of the proposal card on screen 06).
- Final Scores tab (full scoresheet by judge) and About Scoring tab on screen 09.
- Notification preferences, Full Schedule tab, All Results tab, and the competition results list opened from the profile.
- Demo Control: a "Simulate results posted late" button.

If the team has extra designs for any of these, add them to `docs/design/` and they override this list.

## 11. Working rules

- Build one phase at a time. Phases: 1 foundation, 2 register and sign up, 3 TBA and entries, 4 live day, 5 results and profile, 6 polish and test, 7 wrap-up.
- Person A owns `core/` and `seed/`. Person B owns `app/`. Separate Git branches, small commits, run each other's work before merging.
- Adapter boundary: pages never read source data directly. A MockAdapter maps a fake O2CM-style export into the canonical SQLite schema.
- Verify profile totals against a hand-counted dancer.
- Never commit secrets or real personal data.

## 12. Decisions made while building (v1.5, approved at the phase checkpoints)

Data and scenario
- The TBA entry in the demo is **Silver Smooth Waltz** (not Bronze): Maya is Smooth Silver and sign-up only offers the registered level per style.
- Lone Star is seeded at today + 2 days. Stage A uses the real clock; stages B and C use a simulated comp-day clock in `demo_state`. Comp status (upcoming/live/past) is always derived from the clock.
- Season counters with the canonical entries: before Lone Star results 3 comps, 14 events, 2 finals, 0 podiums; after Post Finals 4, 18, 3, 1. "Finals" = entries with a published final place. Extra entries made during the demo change the counts honestly.
- The "another confirmed event advanced from the quarterfinal" target is **Silver Smooth Foxtrot** (with Alex). Its semifinal is danced before Post Callbacks, so its card shows the semifinal; the quarterfinal advance is on its detail page.
- The chart for Silver Latin Cha Cha has 3 points (Autumn 5th of 9, Hill Country 4th of 11, Lone Star 3rd of 15). Gulf Coast (semifinal) has no point but is in the table.
- If the operator skips Maya's sign-up, Start Next Heat creates her canonical entries (labeled in Demo Control).
- Unclaimed last-season registration `SBC-0001` (Spring Bluebonnet) exists for the claim flow.
- Six extra fake dancers seed the TBA pool with same-school traps and a lead/follow imbalance.

Sign-up and entries
- Syllabus: from Bronze up each level offers the style's full dance set (Bronze Latin = Cha Cha, Rumba, Samba, Jive, Paso Doble); Newcomer offers a shorter set (2 to 4 dances).
- Collegiate norm in the seed: a couple dancing a style at a level enters every dance at that level; most dancers do all four core styles (about 17 couples entries each at Lone Star); about a quarter also dance a second, adjacent level in one style. Maya keeps her scripted entries so the demo story and counters hold.
- A registration can hold one level per style or two adjacent levels (e.g. Silver and Gold Latin); Sign Up shows each level as its own tab.
- **Solo\*** is an add-on chip: a dance row holds one couples entry (With Partner or TBA) plus an optional Solo Proficiency entry. Needed to reach 20 events.
- The partner is picked once per style (account code or name) and applied to that style's rows.
- An unregistered named partner gets a pending registration (`registered_by` = the dancer) and a notification; they pay for themselves.
- Partner FYIs are combined into one unread notification per partner.
- Same-heat conflict checks run in TBA matching and the heat-list builder (heats exist only after registration closes).

Matching and live day
- Level rule: the couple dances at the higher partner's level or one above it; nobody dances below their level.
- Demo Control auto-accepts proposals for everyone except Maya (toggle in Demo Control).
- Proposal window 24 hours, capped at the TBA deadline.
- Heat list: Floor A Latin and Smooth, Floor B Rhythm and Standard; solos on their style's floor. Floor A numbers 1..N with the anchors at heats 45/47/61; Floor B starts at 501. Morning: first rounds and straight finals; afternoon: semifinals, then finals.
- "Heats away" counts heats that must finish before yours (Heat 46 on the floor -> Heat 47 is 1 away).

Results and adapter
- Results enter only through `core/adapters/mock.py` (mock tabulator -> `mock_source_*` -> MockAdapter). The mock tabulator uses the single-dance Skating System so published places are consistent; the app shows published places only.
- Rounds are posted only when danced: Post Callbacks runs Floor A to the finals block; Post Finals runs through the Silver Latin Cha Cha final, so the Rumba final is not posted yet.
- Past comps use 5 judges; Lone Star uses 7.

History, personas and levels
- Levels: Newcomer, Bronze, Silver, Gold, Novice, Pre-Champ, Championship (Country Western and Night Club top out at Gold; Solo Proficiency is Bronze to Gold).
- Background dancers have careers over three seasons (seed/careers.py): start season, styles, starting level and pace of moving up; couples form per season, mostly within school, and usually keep their partner. Lone Star and every past comp use the couple's level for that season.
- Past comps: 3 this season, 5 last season, 3 the season before. Sizes: small (straight finals), medium, large (first rounds of 40+ couples, 24 recalled to the quarterfinal).
- Personas (seed/personas.py): 1 beginner Ellie Navarro, 2 intermediate Maya Chen (scripted; Bronze freshman season added), 3 experienced Camila Ortega (9 comps, Bronze to Novice, now Latin and Rhythm), 4 niche Jasmine Ruiz (Solo Proficiency, Country Western, Night Club). A per-style strength bias in the mock tabulator makes their results consistent.
- Profile adds All seasons, Level Progression (step chart and levels-by-season table) and Season Results (every event, finals or not).
- The full build is cached per day and code version in data/cache/ and copied for Reset, private rooms and tests.

Sharing
- The app seeds itself on first start and re-dates the data once per session when it was seeded on an earlier day (needed for Streamlit Community Cloud).
- Private demo rooms: `?room=<code>` selects `data/rooms/<code>.db`, so several presenters can demo from one link without affecting each other; the plain link is the shared demo.

UI
- Streamlit cannot place widgets inside HTML, so design cards are made clickable with an invisible full-size button; bottom-of-page expanders were replaced with toggles.
- Create Account was added (school verified by email domain, demo domains end in `.example`).
