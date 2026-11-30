# College Ballroom Comp App: Product Spec (v1.4)

Consolidated from spec v1.3, the BCE/O2CM screenshots, the 12-screen design handoff, and the team's decisions. Where this file conflicts with `docs/design/README_HANDOFF.md` on a design question, the design README wins. Where it conflicts with `PROJECT-NOTES.md`, the notes win.

## 1. Overview

A competitor-facing layer on top of **O2CM** and **Ballroom Comp Express (BCE)** for **college ballroom competitions**. Dancers find and register for comps, sign up for events, follow a live schedule with delay alerts, see round and final results with judge marks, and track progress on a profile. Judges and organizers keep scoring and running comps in O2CM/BCE. The app is a layer, not a replacement.

**Context.** Class project for OM286 Digital Product & Process Management (McCombs MSBA), two-person team. We must deliver a working MVP demo, slides, and a short report. The course values problem relevance, user value, experimentation, and honest labeling of what is real vs simulated.

**The gap.** College comps run on two browser-only platforms. Neither has a native mobile app. Existing apps (DanceComp, BallroomGO, FALive, Dance Vision Circuit) target pro/am and studio circuits. BCE's notification preferences are email-only, and O2CM's strengths are email and a separate live page. No competitor-facing mobile app exists for college comps.

**Principles**
- Layer, not replacement. Scoring and comp operations stay in O2CM/BCE.
- Entries are matched by **registration ID** (unique per comp), never by name.
- No manual per-event re-entry of data that exists in the source platform (dancers often enter about 20 events per comp).
- Official events only.
- Be honest about what is simulated (payment, live heat timing, source data).

**MVP demo constraint.** Python + Streamlit + SQLite on a laptop. Seeded fake data. One competitor browser window and one organizer/Demo Control window sharing one database. In-app inbox and toasts instead of native push. Simulated payments labeled test mode.

**Non-goals for the MVP:** real O2CM/BCE integration, real payments, native push, scoring or the skating system, team/captain features, non-official events (three-person waltz, team matches, custom fun rounds), the O2CM-style results layout.

## 2. Users

| User | Description | Needs |
|---|---|---|
| **Maya Chen** (primary competitor) | UT Austin sophomore, Follow, dances Latin, Smooth, Rhythm, about 20 entries per comp, several partners | Entries without re-typing, live ETAs and on-deck alerts, round and final results with judge marks, history across comps |
| **Sam** (organizer) | Student or alumni director who builds and runs a comp | A wizard for styles x levels x dances, schedule rings, judges and rules, delay announcements |
| **Demo operator** | One of us during the class demo | A Demo Control panel to simulate a comp day |

## 3. Functional requirements

Screen numbers refer to `docs/design/NN_*.html/png`.

### 3.1 Accounts (screens 10, 04)
- Create an account and log in. Profile: first and last name, email, **school** (verified by school email domain), role preference (Lead / Follow / Both), optional city and state. No phone or full birthdate.
- Each person has a short public **account code** (for example `MC-4821`) for unambiguous partner lookup. Search by name is a convenience only.
- Demo: a "log in as" persona picker replaces full authentication.

### 3.2 Find competitions (screens 01, 02, 03)
- Search by name, school, city. Tabs: Upcoming, Live, Past, All. Filter chips: Location, Style, Level, Date. Save (heart) a comp.
- Cards show hero image, status badge (Registration Open, Opens Dec 1, Live), name, date, city, and style tags.
- Comp Info: hero, tabs Overview / Events / Schedule / Results, host, type, number of styles, About, Rules & Information (Venue & Directions, Rules & Dress Code, Special Events as plain text), Register CTA.
- Directory covers collegiate comps only. MVP uses a seeded list plus organizer-published comps.

### 3.3 Register and pay (screens 04, 05, then Review & Pay and Confirm steps)
- Four steps: 1 Registration, 2 Events, 3 Review & Pay, 4 Confirm.
- Step 1: school/team, dancer role, age division (Collegiate), **level per style**, registration fee from the organizer config. Continue creates a **pending registration** with a registration ID.
- Step 3: itemized total (registration fee plus events), test-mode payment. Step 4: confirmation with an order receipt. Payment sets the registration to paid.
- Each dancer pays for their own registration and events. Registrations can be made by someone else (`registered_by`), who must notify the registered person.
- Orders have an order number, date, amount.
- All payments are simulated and labeled **TEST MODE**.

### 3.4 Event sign-up (screen 05)
- Style tabs (Latin, Smooth, Rhythm, Standard, plus Country Western and Night Club where the comp offers them). Show only eligible events for the dancer's level in that style, with a "Change level" link.
- Each dance row has a checkbox, price, and three chips: **With Partner**, **TBA**, **Solo\***.
  - With Partner: pick by name or account code. Both must have accounts. No acceptance needed. FYI notification to the partner.
  - TBA: the matcher assigns a partner (3.5). Role (lead/follow) is taken from the registration.
  - Solo\*: selects the separate **Solo Proficiency** event for that dance (role-specific). It is not a solo entry in a couples event.
- Running fee total, conflict checks (same-heat clashes, entry limits), statuses: confirmed, pending_partner, tba, scratched.
- Bulk select ("all Silver Latin") is a stretch goal.

### 3.5 My Events and TBA (screen 06)
- Tabs: My Entries, TBA Matching, Requests.
- TBA proposal card: cross-school badge, time remaining, event, my role, the other dancer (name, school, role) with their acceptance state, Decline and Accept Match buttons.
- Entries list with status chips: Confirmed (green), Pending (amber).
- Rules in section 6.1.

### 3.6 Schedule (screen 07)
- Toggle My Events / Full Schedule. Full schedule by ring or floor and day.
- Ring status banner, for example "LIVE DEMO · FLOOR A, Running +12 min behind".
- Up Next card: heats away, estimated start, event, heat number, floor, partner, original time, delay with confidence label ("+12 MIN CONFIRMED").
- Timeline rows: time, event, heat number, status (Completed, Now estimated 11:18, Pending partner), lunch/break rows.
- Footer: time updates are simulated, confidence is confirmed, likely, or scheduled. Delay logic in 6.2.

### 3.7 Results (screens 08, 09)
- Results list per competition ("My Results" / "All Results"), filter by style and level, a "Round results posted" status line, and cards per event with status chips (Final, Advanced).
- Tapping an event opens **Round & Final Results** with a header card ("Final: 3rd of 6", event, comp, couple number) and tabs **Rounds / Final Scores / About Scoring**.
  - **Rounds:** one row per round (Quarterfinal, Semifinal, Final): "5 of 7 judges voted to recall you" with Advanced / "3rd of 6". Tapping a round expands the **per-judge recall marks** (J1 to J7, marked or not) and the full callback matrix in BCE style (number, entrants, one column per judge with a check mark, total; non-advancers greyed).
  - **Final placement marks:** per-judge place chips (J1 to J7).
  - **Final Scores:** all finalists by judge, official place, BCE style.
  - **About Scoring:** explainer that official places come from the Skating System as published. The app never computes places by averaging marks.
- Judge names are shown when provided by the source (the label J1 to J7 stays with a name list).
- Highlight my own row. Notify when a round posts. Some couples skip early rounds (byes), and rounds can include repechage.

### 3.8 My Profile (screen 10)
- Identity card (name, school, role, styles), season selector (derived from comp dates).
- Season counters: comps, events, finals (and podiums on Home).
- **Season Progress chart:** user selects style, level, dance. One point per **final**, x = competition date, y = finishing place (1st at the top), each point labeled with field size ("3rd of 15"). Finals only. **No percentile.**
- **Placement-count table** under the chart for the selected style, level, dance: rows = competitions, columns = 1st, 2nd, 3rd, Final, Semifinal, Quarterfinal. This answers "Bronze Latin Cha Cha placements in Comp A vs Comp B."
- Recent Competitions list (no overall placement badge): tap a comp to see its event results list, then an event's Round & Final Results.
- Claim past results: a dancer links earlier registrations by registration ID with verification (simulated code in the demo). Never link by name.
- Do not show callback rate as a headline metric.

### 3.9 Notifications (screen 11)
- Tabs: All, Heats, Partners, Results. Unread dots and "Mark all as read."
- Types: on-deck alert, schedule delay (confirmed or likely), round posted, TBA match proposed, TBA matched (shows partner name and school), partner request/FYI, signed up by someone, registration confirmed.
- Demo channel: in-app inbox plus `st.toast`. Per-type opt-out preferences. Native push is out of scope.

### 3.10 Organizer Console (screen 12)
Two tabs.

**Setup Wizard** (organizer creates and publishes a comp):
1. Basics and venue: name, host school, dates, venue, rings, fees (flat registration fee covering all events, late fee), registration open/close, TBA deadline.
2. **Styles x levels x dances matrix:** toggle each style on or off (not every comp offers Country Western or Night Club), choose levels per style, choose dances per level. Templates and "copy from a previous comp."
3. Schedule and rings: assign events to rings and time blocks, durations, breaks (auto-draft, then edit).
4. Judges (names) and rules/info pages.
5. Preview and publish to the directory.

**Demo Control** (simulated actions, labeled TEST MODE):
Run TBA Matching, Start Next Heat (implicitly ends the previous heat), Add 12-min Delay, Post Callbacks, Post Finals, Send Announcement, simulate "results posted late," Reset Demo Scenario.

### 3.11 Styles, dances, levels (reference data, not hardcoded)

| Style | Example dances (verify against real event lists) |
|---|---|
| Standard | Waltz, Tango, Viennese Waltz, Foxtrot, Quickstep |
| Smooth (American Smooth) | Waltz, Tango, Foxtrot, Viennese Waltz |
| Latin | Cha Cha, Samba, Rumba, Paso Doble, Jive |
| Rhythm (American Rhythm) | Cha Cha, Rumba, Swing, Bolero, Mambo |
| Country Western | Cha Cha, Two Step, Polka, Waltz, East Coast Swing, Triple Two |
| Night Club / Social | Nightclub Two-Step, Salsa, Bachata, Merengue, Hustle, West Coast Swing |

Levels vary by platform, style and comp: Newcomer, Novice, Beginner, Bronze, Silver, Gold, Intermediate/Advanced, Open. Store the raw level name and a normalized `level_rank` via a `level_map`. Not every comp offers every style.

## 4. What BCE and O2CM actually show (design inputs)

This comes from screenshots and O2CM's features page, not verified data access.

- **BCE results (MVP layout):** per-event page with a round selector. Callback rounds show number, entrants ("A & B"), one column per judge (full name) with a check mark, and total marks; non-advancers are greyed. Finals show number, entrants, place, and each judge's placement.
- **BCE account pages:** Notifications ("X has registered you for Y"), Profile, Partners (search by name), My Orders (order number, date, amount), Preferences (email only: partner requests, accepts, sign-ups, org adds, TBA partner requests, registrations for my comp).
- **O2CM:** judge numbers with a legend, X-mark callback sheets, multi-dance sheets with cumulative totals and skating tabulation, and a live page (on floor, on deck, heat lists, recently posted marks). The O2CM layout is a later adapter, not in the MVP.
- Event naming: BCE `{Category} {Age Division} {Level} {Style} {Dance}`; O2CM `{Division} {Age} {Skill} {Style}`.
- Public results show competitor numbers and names, not registration IDs. Schools are inconsistent in public results, so the app uses its own verified school field.
- Automated access to O2CM results pages was refused in testing. Treat scraping as unavailable. Real data would come from an export or partnership.

## 5. Data model

Canonical SQLite schema. Every source-backed table also has `source_system` (mock, bce, o2cm), `source_id`, `last_synced_at`.

| Table | Key fields |
|---|---|
| `schools` | school_id, name, abbreviation, email_domain |
| `dancer_profiles` | profile_id, account_code, first_name, last_name, email, school_id, role_pref |
| `competitions` | comp_id, name, host_school_id, venue, city, state, start_date, end_date, registration_open, registration_close, tba_deadline, status (upcoming/live/past), hero_image, platform, website_url |
| `saved_comps` | profile_id, comp_id |
| `comp_info_sections` | comp_id, section_type (venue/rules/dress_code/special/faq), title, body |
| `styles`, `dances`, `levels`, `style_levels` | reference tables |
| `level_map` | platform, style_family, level_name_raw, level_rank |
| `comp_styles`, `comp_levels`, `comp_dances` | per-comp config from the wizard |
| `rings` | ring_id, comp_id, name |
| `events` | event_id, comp_id, style_id, level_id, dance_id, name, role_restriction (leader/follower/none), is_solo_proficiency, fee, round_structure |
| `registrations` | registration_id, comp_id, profile_id, registered_by, status (pending/paid), levels_json, age_division, order_id |
| `registration_claims` | claim_id, profile_id, registration_id, method, verified_at |
| `orders`, `payments` | order_id, order_no, date, amount, status, receipt_no, test_mode |
| `entries` | entry_id, event_id, lead_registration_id, follow_registration_id (null for solo), couple_number, status |
| `tba_pool` | pool_id, entry_id, event_id, role, requested_at, status |
| `tba_proposals` | proposal_id, event_id, entry_a, entry_b, proposed_at, expires_at, accepted_a, accepted_b, status |
| `rounds` | round_id, event_id, name (Quarterfinal/Semifinal/Final/...), sequence |
| `heats` | heat_id, round_id, ring_id, heat_number, scheduled_start, duration_min, status |
| `schedule_items` | item_id, comp_id, ring_id, type (heat/break/awards), start, duration_min |
| `heat_status_log` | log_id, heat_id, status (called/started/ended), ts, source (organizer/volunteer/crowd/results_late/sim) |
| `judges`, `event_judges` | judge_id, label (J1..J7), full_name; event_id, round_id |
| `callback_marks` | round_id, entry_id, judge_id, marked |
| `round_results` | round_id, entry_id, total_marks, advanced |
| `final_marks` | round_id, entry_id, judge_id, placement_given |
| `final_results` | entry_id, event_id, final_place, field_size, round_reached, placement_bucket |
| `notifications` | notification_id, profile_id, category (heats/partners/results/registration), type, payload_json, created_at, read_at |
| `demo_state` | key, value (stage A/B/C, simulated clock) |

`field_size` is the number of couples in the event's largest round. `placement_bucket` is one of 1st, 2nd, 3rd, final, semifinal, quarterfinal, no_callback.

## 6. Rules and algorithms

### 6.1 TBA matching
Hard eligibility: same event, one lead and one follow, **different schools**, level-compatible under the comp's rule (couple dances at the higher partner's level, or within one level), no heat conflict for either dancer.
Ranking: earliest request, then fewest schedule conflicts.
Flow: group the pool by event and role; pair greedily; create a proposal with `expires_at`; both must accept; on both accept create the entry and notify both with partner name and school; on decline or timeout return both to the pool; unmatched at the TBA deadline notifies the dancer.
Edge cases: unequal lead/follow counts (waitlist and notify), scratch after match (partner returns to pool), same partner proposed across several events. Matching only applies to two-person events. Named-partner entries skip the proposal and send an FYI.

### 6.2 Delay detection (layered, with confidence)
- **Confirmed:** direct floor signal (organizer or volunteer tap, later platform live data).
- **Likely:** indirect: callbacks or results post later than scheduled end plus normal lag plus grace (about 5 min), only when it recurs on two consecutive events. Reconcile when a direct signal arrives.
- **Scheduled:** no live evidence. Show scheduled times labeled "not live."
- Estimate for heat H: `start(H) = last_confirmed_time + sum(duration + changeover for remaining heats before H) + breaks`, using a rolling average of recent actual durations per ring. Scheduled breaks absorb delay.
- Notify when the projected start of my next heat shifts by 10 minutes or more since the last alert, or on-deck thresholds are crossed (about 5 and 2 heats away), or the schedule is formally changed.
- Never claim live data when simulated.

### 6.3 Results and metrics
- Use published official places. Never average marks to infer a place.
- Preliminary rounds: per-judge recall marks. Finals: per-judge placement marks.
- Field size N = couples in the largest round. Show it next to every place.
- **No percentile.** Podium = 1st to 3rd in a final. Do not show callback rate as a headline metric.

### 6.4 Identity and claiming
Registration IDs identify entries. Never auto-link results by name. A dancer claims earlier registrations by ID plus verification (email match, one-time code, or organizer confirmation). Results belong to the couple, and each partner gets credit with the partner's name shown.

### 6.5 Notifications
Channels in the demo: in-app inbox and toast. Types listed in 3.9. Per-type opt-out. Delay alerts only fire per 6.2.

## 7. Demo scenario and seed data

All dates are computed from today. Never hard-code dates. See `docs/BUILD_PLAN.md` for stages and the seed generator spec.

- **Persona:** Maya Chen, UT Austin, Follow. Levels: Latin Silver, Smooth Silver, Rhythm Bronze, Standard Silver.
- **Live comp:** Lone Star Collegiate Classic, host UT Austin, Gregory Gymnasium, registration fee $25 (flat, all events included), 2 rings.
- **Stage A (pre-comp):** registration open; Jordan Lee (Rice, Lead) in the TBA pool for Bronze Smooth Waltz.
- **Stage B (live):** Heat 45 Rumba completed 10:52, Heat 47 Cha Cha scheduled 11:06 with +12 min delay (est. 11:18), Heat 61 Waltz 12:10, Lunch 1:35 for 30 min.
- **Stage C (results):** Silver Latin Cha Cha final with 7 judges, couple #214, marks 3, 2, 4, 3, 2, 3, 3, official place 3rd of 6 finalists from 15 entered; Silver Latin Rumba semifinal advanced (6 of 7); another confirmed event advanced from the quarterfinal.
- **History:** at least 3 past comps with full results (including Hill Country Invitational) so the profile shows real counts.
- About 120 dancers, about 12 schools, fake names only (never real names from the screenshots), TBA entries with lead/follow imbalance and same-school pairs the matcher must reject, 3 to 7 named judges per event, about 10 to 15 couples in a first round, 12 in a semifinal, 5 to 7 in a final.
- Country Western and Night Club events appear in some comps. At least one comp omits Country Western.

## 8. MVP scope, metrics, risks, open questions

**Must demo:** directory; login picker; register and simulated pay; organizer wizard (styles x levels x dances matrix); sign-up (partner, Solo Proficiency, TBA); cross-school matching with notifications; full and my schedule; layered delay alert; round and final results with per-judge marks (BCE style); comp info; profile with chart and placement table.
**Should:** partner lookup by account code; delay accuracy test; A/B tests (on-deck lead time; TBA accept-to-confirm vs auto-confirm); claim past results.
**Later:** native push, real adapters, O2CM-style results, skating-system calc, real payments, team/captain features, non-official events.
**Cut order if behind:** A/B experiments, then profile milestones, then the schedule builder (keep the matrix), then polish.
**Never cut:** register and pay, sign-up with TBA, a delay alert, results, profile.

**Success metrics:** time to enter 20 events at least 50% faster than the browser baseline; task completion 90% or better; SUS 75 or better; "would use at my next comp" 80% or better; TBA match rate 90% or better where supply exists; delay estimate median error 5 minutes or less at 5 heats ahead; notification latency under 1 minute; profile totals match a hand count.

**Risks:** no platform data access (mitigate with adapter layer and mock); live timing unavailable (layered signals, label simulation); inconsistent school/level names (own school field, `level_map`); identity linking errors (claim by ID); scope creep (cut order); no true push in Streamlit (inbox and toasts); fake data too clean (imbalances, byes, overruns).

**Open questions:** whether International Standard and Latin appear in collegiate comps; how Intermediate/Advanced maps to a normalized rank (default: Silver and above); who authors comp info and where the real directory comes from; whether the wizard mirrors a platform comp or links to it; results posting timestamps and a BCE live page; whether "bronze placements" means placements in Bronze-level events (assumed yes).
