# Collegiate Ballroom Comp App

A competitor-facing companion app for college ballroom competitions. It works on top of
**O2CM** and **Ballroom Comp Express (BCE)**, which remain the source of truth for scoring and
running comps. Built as an MVP for OM286 by a two-person team.

**Live demo: [mbballroomcomp.streamlit.app](https://mbballroomcomp.streamlit.app/)**. Tap
**Start a private demo room** at the bottom of Home so your clicks don't affect other visitors. If
the app is asleep, click the wake-up button and wait about 30 seconds.

## Features

**For competitors**
- Find competitions and register, with school verification and level eligibility per style
- Sign up for events with a named partner, as Solo Proficiency, or as **TBA**: the app proposes a
  partner from another school, and both dancers accept
- One flat registration fee covers every event (test-mode payment and receipt)
- A live heat schedule with delay estimates labeled Confirmed, Likely or Scheduled, plus on-deck alerts
- Round-by-round results with per-judge recall marks and final scoresheets
- A profile with season counters, placement trends, level progression across seasons, and claiming
  of past results

**For organizers**
- A five-step Setup Wizard (basics, styles × levels × dances, schedule and floors, judges and rules,
  preview and publish)
- Demo Control, which simulates the live competition day (heats, delays, callbacks, finals,
  announcements)

**Built with** Python, Streamlit, SQLite, pandas and plotly, running on **fictional seeded data**.
Everything simulated is labeled in the app (TEST MODE, Mock live status, Demo source).

## Documentation

| Document | Contents |
|---|---|
| [docs/SPEC.md](docs/SPEC.md) | Product spec: users, features, metrics, data model |
| [docs/BUILD_PLAN.md](docs/BUILD_PLAN.md) | Architecture, build phases, seed data, test plan |
| [docs/DEVELOPMENT_NOTES.md](docs/DEVELOPMENT_NOTES.md) | Development timeline, changes after review, personas, evaluation survey |
| [PROJECT-NOTES.md](PROJECT-NOTES.md) | Decision log and the demo's consistency rules |
| [docs/design/](docs/design/) | Screen designs (HTML, PNG, shared CSS) |

## Install and run

Python 3.11+ (tested on 3.13).

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m seed.generate_data      # builds data/ballroom.db; every date is relative to today
streamlit run app/Home.py
```

Open **two browser windows** (they are separate sessions on one database):

| Window | URL | Who |
|---|---|---|
| Competitor | `http://localhost:8501` | Maya Chen by default; switch with **Demo · Log in as** on Home |
| Organizer | `http://localhost:8501/?view=organizer` | Organizer Console: **Live Demo** (Demo Control) and **Setup** (wizard) |

Reset at any time with **Reset Demo Scenario** in Demo Control, or by re-running the seed command.
Tests: `python -m pytest` (65 tests, under a minute).

## Demo personas

Pick them at the top of Home (**Demo · Log in as**); they are listed first and marked with a star.

| Persona | Who | What to show |
|---|---|---|
| 1 · beginner | **Ellie Navarro** (UT Dallas) | Newcomer and Bronze, 2 comps; finals and podiums in Smooth and Standard, few in Latin and Rhythm |
| 2 · intermediate | **Maya Chen** (UT Austin) | The main demo story: Bronze freshman year, Silver now, Lone Star live day, Cha Cha 3rd of 6 |
| 3 · experienced | **Camila Ortega** (Texas A&M) | 9 comps over 3 seasons: Bronze/Silver to Silver/Gold to Gold/Novice; now only Latin and Rhythm. Profile: All seasons, Level Progression |
| 4 · niche | **Jasmine Ruiz** (Houston) | Solo Proficiency (Latin, Rhythm) plus Country Western and Night Club |

The seed also has about 400 background dancers with careers over three seasons: steady partners,
full dance sets, levels from Newcomer through Gold to Novice, Pre-Champ and Championship, and comps from
small (straight finals) to big championships whose first rounds have 40+ couples.

## Deploying (Streamlit Community Cloud)

1. Go to **share.streamlit.io** and sign in with GitHub.
2. **Create app**: repository `bulut19/ballroom_comp_app`, branch `main`, main file `app/Home.py`.
   **Deploy**. The pinned requirements work on Python 3.12 and 3.13.
3. The app builds its demo data on first start (no seed command needed). If the data was seeded on an
   earlier day it is re-dated, so "registration open" and other relative dates stay correct.

**Private demo rooms.** Everyone on the plain link shares one demo, so one person's Reset or Start Next Heat
changes it for everybody. To demo without interference, tap **Start a private demo room** (Home or Demo
Control). The URL gets `?room=<code>`; use the **Open the organizer window** link it shows for the second
window. Only windows with that code share that copy, and Reset Demo Scenario resets that room only.
Room data lives on the server and disappears when the cloud app restarts.

## Demo script (5 to 7 minutes)

Start from **Reset Demo Scenario** (stage A). Competitor window as Maya; organizer window on Live Demo.

1. **Find and register (competitor).** Explore -> Find Competitions -> *Lone Star Collegiate Classic*
   -> **Register for Competition**. Step 1 shows Maya's school (verified) and levels
   (Latin Silver, Smooth Silver, Rhythm Bronze, Standard Silver); **Continue** creates a pending
   registration with an ID.
2. **Sign up (competitor).** Latin tab: search partner **AR-3307** (Alex Rivera), check **Cha Cha**
   and **Rumba**. Add **Solo\*** on Jive (a separate Solo Proficiency event). Smooth tab: pick **TBA**
   on **Waltz** and check it. **Continue to Review & Pay** -> **Pay (test mode)** -> receipt.
3. **TBA match (organizer -> competitor).** Demo Control: **Run TBA Matching**. Within ~3 seconds
   Maya's window toasts the proposal: *Jordan Lee, Rice University, ACCEPTED* (the matcher skipped
   same-school pairs). My Events -> **Accept Match**. Both dancers get a "matched" notification.
4. **Live day (organizer -> competitor).** **Start Next Heat** (publishes the heat list, comp day
   starts on a simulated clock, Heat 46 on Floor A), then **Add 12-min Delay**. Maya's Schedule:
   *11:18 AM estimated, Heat 47 Silver Latin Cha Cha, Originally 11:06, +12 MIN CONFIRMED*, plus
   the delay and on-deck alerts. Optional: **Simulate results posted late** twice to show Floor B
   move from *Scheduled, not live* to *Likely*.
5. **Results (organizer -> competitor).** **Post Callbacks**, then **Post Finals**. Results tab:
   Cha Cha *Final, 3rd of 6*; tap it: quarterfinal 5 of 7 recalls, semifinal 6 of 7, final marks
   J1-J7 = 3, 2, 4, 3, 2, 3, 3; tap a round for the BCE callback sheet; Final Scores tab.
6. **Profile (competitor).** Season counters, **Season Progress** for Latin / Silver / Cha Cha
   (*5th of 9, 4th of 11, 3rd of 15*, 1st at top, no percentile), the **Placements by Competition**
   table, recent competitions. Optional: **Claim Past Results** with the last-season registration
   ID `SBC-0001` (the TEST MODE code is shown on screen).
7. **Setup Wizard (organizer).** Setup -> **+ New competition**: basics -> styles x levels x dances
   matrix (template, toggle Night Club, adjust chips) -> rings and day plan -> judges and rules ->
   **Publish to directory**. The comp appears in Find Competitions.
8. **Slide:** the adapter layer (below) and how real O2CM/BCE data would replace the mock.

Notes for the presenter:
- If Maya skips sign-up, **Start Next Heat** gives her the canonical entries (Cha Cha, Rumba and
  Foxtrot with Alex, Waltz TBA, test-mode payment) and says so, so later screens still agree.
- Counters on Home and Profile are computed. With the canonical entries the season ends at
  4 comps, 18 events, 3 finals, 1 podium. Each extra entry from step 2 (like the Jive solo) adds an
  event; the solo is a morning straight final, so it also adds a final once results post.
- If the TBA match is not accepted, Heat 61 shows *Pending partner* and the Waltz has no result.

## Real vs simulated

| Area | In this demo | In a real build |
|---|---|---|
| Competitions, dancers, judges | Fake seeded data (fictional names, `.example` email domains) | O2CM/BCE export or partnership feed, plus the app's own accounts |
| Login | "Log in as" persona picker; create account verifies school by email domain | Real authentication and email verification |
| Payment | **TEST MODE**: no card collected, simulated receipt | Payment provider |
| Heat timing | **Mock live status** on a simulated clock driven by Demo Control | Organizer/volunteer taps, later platform live data |
| Delay confidence | Real logic: Confirmed (floor signal), Likely (results late twice), Scheduled (not live) | Same logic on real signals |
| TBA matching | Real logic (cross-school hard rule, both accept, decline/timeout back to pool); demo auto-accepts for everyone except Maya | Same, without auto-accept |
| Results | **Demo source**: mock tabulator writes an O2CM-style export; MockAdapter imports it | Real O2CM/BCE adapter, same canonical tables |
| Official places | Published by the (mock) tabulator; the app never averages marks | Published by the platform |
| Notifications | In-app inbox and toasts | Native push (future app) |
| Claim past results | Registration ID + simulated one-time code shown on screen | Code sent by email |

## Data source (adapter boundary)

Pages read only through `core/db.py`, which reads canonical tables. Results enter through
`core/adapters/mock.py`: a mock tabulator writes an O2CM-style export into `mock_source_*` tables,
and `MockAdapter` maps it into canonical rounds, judges, callback marks, final marks and results by
comp code, event title, round title, couple number and judge number (never by name). A real O2CM/BCE
adapter replaces only the mock half (`core/adapters/base.py` defines the interface and capability flags).

## Demo stages

- **A, pre-comp** (real clock): registration open, heat list not published.
- **B, comp day** (simulated clock): the first **Start Next Heat** publishes the heat list and starts at
  Heat 45 (10:52, Floor A); each press ends the heat on the floor and starts the next (organizer taps).
- **C, results posted**: **Post Callbacks** runs Floor A to the afternoon finals and posts every danced
  callback round; **Post Finals** runs through the Silver Latin Cha Cha final and posts everything danced
  so far. Rounds not yet danced stay unposted.

## Project layout

```
app/        Streamlit entry (Home.py), router, ui/ (theme, components, icons, design.css), views/ (one per screen)
core/       schema.sql, db.py (the contract pages call), clock, registration, matching, schedule, delay,
            demo (stages + Demo Control), results, profile_stats, claims, wizard, accounts, notify, adapters/
seed/       generate_data.py (reference data, comps, people), lone_star.py (live comp), history.py (past results), names.py
tests/      pytest: seed, registration, matching, delay, results, profile stats, wizard, end-to-end flow
docs/       SPEC.md, BUILD_PLAN.md, DEVELOPMENT_NOTES.md, CLAUDE_CODE_PROMPTS.md, design/ (12 screens, style.css, assets)
```

## Screens

01 Home, 02 Find Competitions, 03 Competition Info, 04 Register & Pay, 05 Sign Up for Events,
Review & Pay, Confirm, 06 My Events & TBA, 07 My Schedule, 08 Results, 09 Round & Final Results,
10 My Profile, 11 Notifications, 12 Organizer Console (Demo Control and Setup Wizard), plus
Create Account. Screens without a mockup reuse the design's components and tokens.

## Out of scope for the MVP

- Real O2CM/BCE adapters, real authentication and real payments
- Native push notifications (the MVP uses an in-app inbox and toasts)
- Official tabulation inside the app (places come from the scoring platform)
- Team and captain features, organizer-defined custom events, and non-official events
  (shown as information only)
- A/B experiments and an O2CM-style results layout
