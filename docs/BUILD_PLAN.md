# Build Plan: Streamlit Demo (v1.4)

Companion to `docs/SPEC.md`. Visual reference: `docs/design/` (12 screens). Read `PROJECT-NOTES.md` first.

## 1. Goal

A laptop demo anyone can run with two commands, showing the full flow: find a comp, register and pay (test mode), sign up (partner, Solo Proficiency, TBA), cross-school TBA match, live schedule with a delay alert, round and final results with per-judge marks, and a profile with a progress chart and placement table. A second browser window runs the Organizer Console and Demo Control.

```
pip install -r requirements.txt
python -m seed.generate_data      # builds data/ballroom.db
streamlit run app/Home.py         # competitor window (http://localhost:8501)
# open a second window at ?view=organizer for the organizer console
```

## 2. Stack

| Need | Choice |
|---|---|
| Language | Python 3.11+ |
| UI | Streamlit (pinned in `requirements.txt`); check the installed version supports `st.container(key=...)`, `st.fragment(run_every=...)`, `st.toast`, `st.query_params` |
| Database | SQLite via stdlib `sqlite3`, WAL mode, one file `data/ballroom.db`. No ORM. |
| Data/charts | pandas, plotly (or altair) |
| Tests | pytest |
| Seed data | Python script, fake names only |

No network calls, no real payments, no secrets. `data/*.db` is gitignored.

## 3. Repo layout

```
ballroom-demo/
  PROJECT-NOTES.md
  README.md                    # how to run, demo script
  requirements.txt
  docs/
    SPEC.md  BUILD_PLAN.md
    design/                    # 01..12 .html/.png, style.css, assets/, manifest.json, README_HANDOFF.md
  data/                        # ballroom.db (gitignored), seed CSVs if any
  seed/
    generate_data.py           # builds schema + fake data (calls core.db.init_db)
    names.py                   # fake first/last names, schools, judges
  core/
    schema.sql
    db.py                      # connection helper (WAL, row factory) + ALL data functions (the contract)
    clock.py                   # get_now(): simulated clock in live stage, real time otherwise
    matching.py                # TBA engine
    delay.py                   # delay engine and ETA estimates
    results.py                 # round/final shaping for the UI
    profile_stats.py           # counters, chart points, placement-count table
    notify.py                  # creates notifications
    adapters/
      base.py                  # DataSource interface (capability flags)
      mock.py                  # MockAdapter (reads mock_source tables, writes canonical)
  app/
    Home.py                    # entry: page config, CSS, persona picker, router
    ui/
      theme.py                 # CSS from design tokens
      components.py            # cards, chips, step bar, status pills, bottom nav
    views/                     # one module per screen: home.py, find.py, comp_info.py,
                               # register.py, signup.py, my_events.py, schedule.py,
                               # results.py, round_detail.py, profile.py, notifications.py,
                               # organizer_wizard.py, demo_control.py
  tests/
    test_matching.py  test_delay.py  test_profile_stats.py  test_flow.py
```

Pages never query source data directly. They call `core.db` functions. Adapters are the only code that knows about O2CM/BCE formats (MVP: a mock O2CM-style export in a `mock_source` schema, mapped into the canonical tables, to prove the swap).

## 4. Streamlit implementation notes

- **Design source of truth:** the HTML files in `docs/design/`. Screens 09 and 10 were revised after their PNGs were exported, so use the HTML for those two. Screens without a design (Setup Wizard, Review & Pay, Confirmation, claim past results, Final Scores, About Scoring, delay and TBA state variants) must be built in the same visual style by reusing the existing components; see `PROJECT-NOTES.md` section 10.

- **Look:** use `docs/design/style.css` and the HTML as a visual guide. Port tokens into `app/ui/theme.py` and inject with `st.markdown(css, unsafe_allow_html=True)`. Tokens: page `#130D19`, surfaces `#2E2037` / `#392840`, lavender `#D995FF`, CTA `#EDAFFF` to `#BB74E7`, text `#FFF9FF`, muted `#C6B6CE`, padding about 17px, card radius 16 to 20px, CTA height about 43px. Green = confirmed, amber = pending, lavender = selected.
- **Layout:** centered column about 390 to 430px wide, with the page backdrop and plum gradients. Desktop shows a phone-like column. Hide Streamlit's default header, footer, and sidebar.
- **Routing:** one entry file with a router based on `st.session_state.page` (and `st.query_params["view"]` for `organizer`). Competitor nav: Explore / My Events / Schedule / Results / Profile. Organizer nav: Directory / Setup / Live Demo / Results / Profile.
- **Bottom nav:** Streamlit has no fixed bottom bar. Build it with `st.container(key="bottomnav")` plus a row of buttons, positioned with CSS on `.st-key-bottomnav` (`position: fixed; bottom: 0`). Accept a close approximation, not pixel-perfect.
- **Persona picker:** "Log in as" dropdown at the top of Home (Maya by default). Keep `profile_id` in `st.session_state`.
- **Live updates:** `st.fragment(run_every="3s")` for the schedule, notifications badge, and TBA proposal card. New notifications trigger `st.toast`.
- **Two windows:** competitor and organizer are separate sessions sharing one SQLite file. Use WAL, short transactions, `PRAGMA foreign_keys=ON`.
- **Images:** use `docs/design/assets/` (`dancefloor.jpg`, `dancers.jpg`, `stage.jpg`, `tower.jpg`) as comp hero images, assigned in `competitions.hero_image`. Embed as base64 in HTML cards or use `st.image`.
- **Charts:** plotly line chart for Season Progress (y inverted so 1st is at the top, point labels "3rd of 15"). No percentile.
- **Labeling:** show "TEST MODE" on payment and Demo Control, "Mock live status" on the schedule, "Demo source" on results.
- **Honesty:** never present simulated data as live. A heat-ETA's confidence label (Confirmed / Likely / Scheduled) comes from `core.delay`.

## 5. Demo state, clock, and stages

A `demo_state` table holds `stage` (A, B, C) and the simulated clock. All "now" calls go through `core.clock.get_now()`. All seed dates are relative to today (for example the live comp is "today" in stage B and C, or `today + N days` in stage A). The mockups are composites, so the database state decides what each screen shows.

| Stage | Meaning | State |
|---|---|---|
| **A** pre-comp | Registration open | Maya not yet registered for Lone Star; other dancers already registered with entries; Jordan Lee (Rice, Lead) in the TBA pool for Bronze Smooth Waltz; lead/follow imbalances and same-school pairs in the pool |
| **B** live day | Comp running on 2 floors | Heat 45 (Silver Latin Rumba) completed 10:52; Heat 47 (Silver Latin Cha Cha) scheduled 11:06; after "Add 12-min Delay" the ETA is 11:18 with +12 min Confirmed; Heat 61 Bronze Smooth Waltz 12:10; Lunch 1:35 for 30 min |
| **C** results posted | Callbacks and finals posted | Silver Latin Cha Cha final: couple #214, 7 judges, marks 3, 2, 4, 3, 2, 3, 3, official place 3rd of 6 finalists from 15 entered; Silver Latin Rumba semifinal advanced with 6 of 7 recalls; another confirmed event advanced from the quarterfinal |

Demo Control transitions: Reset returns to stage A. Run TBA Matching creates proposals (the other dancer's side is auto-accepted by the demo so Maya sees "ACCEPTED" and an Accept button). Start Next Heat moves to stage B and logs end of the previous heat and start of the next. Add 12-min Delay raises the ring delay and fires notifications per `core.delay`. Post Callbacks and Post Finals move to stage C and write round results, callback marks, and final marks. Send Announcement creates a notification. "Results posted late" logs a `results_late` event (Likely tier).

### Consistency rules (the mockups contradict each other)
1. Cha Cha results exist only in stage C. Do not show a result for a heat that has not been danced.
2. A pending TBA entry cannot have results. The Bronze Smooth Waltz match must be accepted before its heat; the stage C quarterfinal result belongs to a confirmed event.
3. Comp status is upcoming, live, or past. A live comp may appear as "next" on Home and in Recent Competitions on the profile.
4. TBA proposal windows are real (`expires_at`); the countdown is derived, for example 8h remaining.
5. Home counters and Profile counters come from the same queries (`core.profile_stats`), never typed.

## 6. Seed data specification

Fake names only (never real names from the BCE/O2CM screenshots). Build one **fully worked event first**, then generalize.

**Worked event: Lone Star, Silver Latin Cha Cha**
- 15 couples in the quarterfinal, 12 in the semifinal, 6 in the final, 7 judges J1 to J7 with fake full names.
- Maya and Alex R. are couple #214. Quarterfinal: 5 of 7 judges recall; semifinal: 6 of 7; final marks 3, 2, 4, 3, 2, 3, 3 and official place 3rd.
- Callback matrix: each couple has a mark per judge; non-advancers are greyed in the UI.
- Final: each of the 6 couples has 7 per-judge placements, official places 1 to 6 (use majority-of-marks logic to make the place consistent, but store the published place).

**Reference data:** the 6 styles, dances, levels, `level_map`, `style_levels`. Comps differ in which styles and levels they offer. Include at least one comp without Country Western.

**People:** about 120 dancers, about 12 schools (including UT Austin, Rice, Texas A&M, UT Dallas), `account_code`s, role preferences. Seed Alex R. (UT Austin, Lead) and Jordan Lee (Rice, Lead).

**History:** at least 3 past comps for Maya, including Hill Country Invitational, with full rounds, marks, and results, so the profile has real counts and a Silver Latin Cha Cha chart with 3 or more finals. Season counters on Home (4 comps, 18 events, 3 finals, 1 podium) must be computed, not typed.

**Other comps:** Winter Collegiate Open (Dallas) and Rocky Mountain Collegiate (Boulder, opens in the future) for the directory.

**Pool and schedule:** TBA entries with lead/follow imbalance and same-school pairs; 2 rings; a heat timing simulation with a delay of about 25 minutes available.

## 7. Data access contract (`core/db.py`)

Pages call these. Keep signatures stable. Return plain dicts or pandas DataFrames.

| Function | Purpose |
|---|---|
| `list_comps(status=None, query=None, filters=None)`, `get_comp(comp_id)`, `toggle_save_comp(profile_id, comp_id)` | Directory |
| `list_dancers()`, `get_dancer(profile_id)`, `find_partner(query)` | Profiles, partner lookup by name or account code |
| `register(profile_id, comp_id, role, age_division, levels)` | Creates a pending registration, returns registration ID |
| `list_events(comp_id, registration_id)` | Eligible events by style, level, dance, including Solo Proficiency events |
| `add_entry(registration_id, event_id, mode, partner_reg_id=None, role=None)` | Mode is partner, solo, or tba |
| `price_order(registration_id)`, `pay(registration_id)` | Totals and simulated payment with receipt (test mode) |
| `get_entries(registration_id)`, `get_proposals(profile_id)`, `respond_to_proposal(proposal_id, profile_id, accept)` | My Events and TBA |
| `run_matching(comp_id)` | Runs `core.matching` |
| `get_schedule(registration_id=None, comp_id=None)` | Heats with scheduled time, ETA, confidence |
| `get_notifications(profile_id, category=None)`, `mark_read(...)`, `mark_all_read(profile_id)` | Inbox |
| `list_results(profile_id, comp_id)`, `get_round_results(profile_id, event_id)` | Results list and Round & Final Results (rounds, per-judge marks, final marks) |
| `get_profile_stats(profile_id, season)`, `get_chart_points(profile_id, style, level, dance)`, `get_placement_table(profile_id, style, level, dance)`, `list_recent_comps(profile_id)` | Profile |
| `claim_registration(profile_id, registration_id, code)` | Claim past results (simulated verification code) |
| Wizard: `create_comp`, `save_style_level_matrix`, `save_schedule`, `save_judges_rules`, `publish_comp` | Organizer setup |
| Demo: `reset_demo`, `start_next_heat`, `add_delay`, `post_callbacks`, `post_finals`, `send_announcement`, `simulate_results_late`, `get_stage` | Demo Control |

## 8. Phases, done-when, and who does what

Two people: **A** (data and logic: `core/`, `seed/`, `tests/`) and **B** (UI: `app/`). Agree on section 7 signatures first; B codes against stub functions returning sample data until A finishes. Branch per feature, small commits, run each other's work before merging.

| Phase | A | B | Done when |
|---|---|---|---|
| 1 Foundation | `schema.sql`, `db.py` skeleton, `clock.py`, seed generator v1 (reference data, comps, people) | Theme CSS, router, bottom nav, persona picker, Home, Find Competitions | App runs; switch dancers; directory shows seeded comps |
| 2 Register and sign up | `register`, `pay`, eligibility, `add_entry`, order pricing, comp config tables | Comp Info, Register & Pay (4-step bar), Sign Up for Events (chips, fee total) | Maya registers, pays (test mode), and signs up for 20 events |
| 3 TBA and entries | `matching.py` (cross-school rule), proposals, `notify.py` | My Events (entries, proposal card, accept/decline), notifications screen, toasts | A cross-school match is proposed; both accept; both are notified |
| 4 Live comp day | `delay.py`, heat log, stage logic, schedule data | Schedule screen (live refresh), Demo Control | Start Next Heat plus 12-min delay changes ETA to 11:18 with "+12 MIN CONFIRMED" and sends an alert |
| 5 Results and profile | Round/final shaping, callback and final marks, `profile_stats.py`, claim flow | Results list, Round & Final Results (Rounds / Final Scores / About Scoring), Profile (chart, placement table) | Profile totals match a hand-counted dancer; Cha Cha final shows 3rd of 6 with J1 to J7 |
| 6 Organizer wizard and polish | Wizard persistence, auto-draft schedule, tests | Setup Wizard UI with the styles x levels x dances matrix, polish, usability tests | A published comp appears in the directory with the chosen events |
| 7 Wrap-up | Experiment results, README | Demo script, slides, rehearsal | Two clean dry runs of the demo |

## 9. Tests

- `test_matching.py`: rejects same-school pairs; pairs one lead with one follow; level rule respected; no heat conflict; decline or timeout returns both to the pool; imbalance waitlists the surplus; earliest request first.
- `test_delay.py`: ETA grows by the delay; breaks absorb delay; Confirmed vs Likely vs Scheduled tier; notify only on 10+ minute shifts or on-deck thresholds; no live claim without a signal.
- `test_profile_stats.py`: counters and the placement table equal a hand-counted fixture; chart uses finals only; non-finalists excluded from the chart but listed.
- `test_flow.py`: end-to-end on a temp database: register, pay, sign up, run matching, accept, start heats with delay, post callbacks and finals, check profile.
- Security/privacy: no real personal data in seed; no secrets in the repo.

## 10. Demo script (5 to 7 minutes)

1. Competitor window as Maya: Find Competitions, open Lone Star, Register & Pay (test mode), sign up for Silver Latin Cha Cha and Rumba with Alex R., Bronze Smooth Waltz as TBA, and one Solo Proficiency event.
2. Organizer window, Demo Control: Run TBA Matching. Maya's inbox toasts the cross-school proposal (Jordan Lee, Rice). Maya accepts; both are notified.
3. Demo Control: Start Next Heat, then Add 12-min Delay. Maya's Schedule shows the new ETA with a Confirmed label and a delay alert, then an on-deck alert.
4. Demo Control: Post Callbacks, then Post Finals. Results update with per-judge recall marks and final marks.
5. Profile: season counters, Season Progress chart for Silver Latin Cha Cha with field size on each point, and the placement-count table across comps.
6. Organizer Setup Wizard: show the styles x levels x dances matrix and publish a small comp.
7. Slide: the adapter layer and how real O2CM/BCE data would replace the mock. State plainly what is simulated.
8. Backup: a recorded run-through and Demo Control "Reset Demo Scenario".

## 11. Definition of done

- [ ] `pip install -r requirements.txt`, seed, and `streamlit run app/Home.py` work on a clean clone.
- [ ] All 12 screens exist and match the design closely (dark plum theme, mobile column, bottom nav).
- [ ] Review & Pay and Confirmation steps exist with a test-mode receipt.
- [ ] Cross-school TBA rule enforced and tested.
- [ ] Delay tiers (Confirmed, Likely, Scheduled) implemented with honest labels.
- [ ] Rounds show per-judge recall marks; finals show per-judge placement marks and the official place.
- [ ] Profile has no percentile, uses raw places with field size, and has the placement-count table.
- [ ] Setup Wizard includes the styles x levels x dances matrix.
- [ ] Demo Control can reset and run the full script.
- [ ] Tests pass. README documents how to run and demo.
- [ ] Every simulated element is labeled.
