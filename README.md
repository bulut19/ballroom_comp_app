# Collegiate Ballroom Comp App (OM286 MVP)

A competitor-facing layer on top of O2CM and Ballroom Comp Express for college ballroom
competitions. Python + Streamlit + SQLite with seeded **fake** data. Payments, live heat
timing and source data are simulated and labeled as such.

Read `PROJECT-NOTES.md` first. Product spec: `docs/SPEC.md`. Build plan: `docs/BUILD_PLAN.md`.
Visual design: `docs/design/`.

## Run

```bash
pip install -r requirements.txt
python -m seed.generate_data      # builds data/ballroom.db (all dates relative to today)
streamlit run app/Home.py         # competitor window: http://localhost:8501
```

Open a second window at `http://localhost:8501/?view=organizer` for the Organizer Console.

Re-run the seed command any time to reset the database. Tests: `python -m pytest`.

## Layout

- `core/`: schema, data-access contract (`db.py`), simulated clock, registration, TBA matching, schedule,
  delay engine, demo stages, results shaping, profile stats, claims, `adapters/`
- `seed/`: fake data generator
- `app/`: Streamlit entry (`Home.py`), router, theme and components (`ui/`), one module per screen (`views/`)
- `tests/`: pytest

## Status

- Phase 1 (foundation): theme, router, bottom nav, persona picker, Home, Find Competitions.
- Phase 2 (register and sign up): Competition Info, Register & Pay four-step flow (Registration,
  Events, Review & Pay, Confirm with a test-mode receipt), partner lookup by account code,
  TBA pool entries, Solo Proficiency as separate events.
- Phase 3 (TBA and entries): cross-school TBA matching with proposals, accept/decline, expiry,
  waitlist; My Events (entries, TBA Matching, Requests); Notifications inbox with preferences;
  live toasts; Demo Control with Run TBA Matching and Reset Demo Scenario.
- Phase 4 (live comp day): auto-drafted heat schedule (2 floors, lunch, no dancer clashes),
  delay engine with Confirmed / Likely / Scheduled tiers, ETAs where breaks absorb delay,
  on-deck and 10+ minute delay alerts, My Schedule with live refresh, Demo Control actions
  (Start Next Heat, Add 12-min Delay, Send Announcement, Simulate results posted late).
- Phase 5 (results and profile): mock tabulator + adapter, Results list, Round & Final Results
  (per-judge recalls, BCE callback sheets, final scoresheet, About Scoring), My Profile with
  finishing-place chart (no percentile), placement table, recent competitions, claim past results.
- Phase 6 (organizer wizard and polish): Setup Wizard (basics, styles x levels x dances matrix with
  templates and copy-from-comp, rings and day plan with auto-draft, judges and rules, preview and
  publish to the directory), create account with school verified by email domain, end-to-end test.

## Demo stages

- **A, pre-comp** (real clock): registration open, heat list not published.
- **B, comp day** (simulated clock): first *Start Next Heat* publishes the heat list and starts the
  day at Heat 45 (10:52, Floor A); each press ends the heat on the floor and starts the next.
- Demo school emails use the reserved `.example` domain (e.g. `you@utexas.example`).
- **C, results posted**: *Post Callbacks* runs Floor A to the afternoon finals and posts every danced
  callback round; *Post Finals* runs through the Silver Latin Cha Cha final and posts everything
  danced so far (rounds not yet danced stay unposted).

## Data source (adapter boundary)

Results enter through `core/adapters/mock.py`. A mock tabulator writes an O2CM-style export into
`mock_source_*` tables; `MockAdapter` maps it into the canonical tables by comp code, event title,
round title, couple number and judge number (never by name). Pages only read canonical data via
`core/db.py`. A real O2CM/BCE adapter would replace the mock half only.
Later phases are listed in `docs/BUILD_PLAN.md` section 8.
