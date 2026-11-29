# Claude Code Prompts

Put this file in `docs/` and paste the prompts below into Claude Code, in order. Start every new session with "Read PROJECT-NOTES.md first."

## Before you start (one-time setup)

1. In your connected GitHub repo, add:
   - `PROJECT-NOTES.md` (repo root)
   - `docs/SPEC.md`, `docs/BUILD_PLAN.md`, `docs/CLAUDE_CODE_PROMPTS.md`
   - `docs/design/` containing all 12 `NN_*.html` and `NN_*.png`, `00_all_12_screens_contact_sheet.png`, `style.css`, `manifest.json`, `README_HANDOFF.md`, and `assets/` (`dancefloor.jpg`, `dancers.jpg`, `stage.jpg`, `tower.jpg`).
   - The old PDF spec is not needed. Skip it.
2. Open the repo in Claude Code. Use plan mode for Prompt 1.

---

## Prompt 1: Kickoff (paste this first)

```
Read these files in order before doing anything else:
1. PROJECT-NOTES.md
2. docs/SPEC.md
3. docs/BUILD_PLAN.md
4. docs/design/README_HANDOFF.md
Then look at docs/design/00_all_12_screens_contact_sheet.png, each of the 12 PNGs, and read docs/design/style.css and the 12 HTML files so you understand the visual design.

We are building a college ballroom competition app as a class project. It is a competitor-facing layer on top of O2CM and Ballroom Comp Express, demoed on a laptop with Python + Streamlit + SQLite and seeded fake data. Follow the decisions in PROJECT-NOTES.md exactly (for example: no percentile on the profile, BCE-style results only, Solo Proficiency as a separate event, TBA always cross-school, all dates relative to today).

First, do NOT write code yet. Reply with:
- a short plan for how you will implement the phases in docs/BUILD_PLAN.md section 8,
- any conflicts or ambiguities you found between the docs and the design files (the PROJECT-NOTES.md "consistency rules" already list known ones),
- at most 3 blocking questions, only if you truly cannot proceed.

Wait for my approval before building.
```

---

## Prompt 2: Build the whole MVP (use after approving the plan)

Use this if one session builds everything. Phases run in order with a checkpoint after each.

```
Approved. Build the MVP described in docs/SPEC.md and docs/BUILD_PLAN.md, one phase at a time, in the order of BUILD_PLAN.md section 8. After each phase:
- run the app and the tests, fix problems,
- commit to Git with a clear message (one commit per working step, on a branch named phase-N-<topic>),
- give me a 5-line summary: what works, what is stubbed, how to see it, what is next.
Stop after each phase and wait for me to say "continue".

Hard requirements:
- Python 3.11+, Streamlit, SQLite (sqlite3, WAL mode, no ORM), pandas, plotly, pytest. Pin versions in requirements.txt.
- Pages call functions in core/db.py only. Adapters are the only code aware of O2CM/BCE formats. Build a MockAdapter that reads a mock O2CM-style export in a mock_source schema and maps it into the canonical tables.
- Match the design: dark plum theme from docs/design/style.css, a centered mobile-width column, fixed bottom navigation (Explore / My Events / Schedule / Results / Profile) built with st.container(key="bottomnav") and CSS. A close approximation is fine.
- All 12 screens must exist, plus Review & Pay and Confirmation steps with a TEST MODE receipt, and the Setup Wizard tab with the styles x levels x dances matrix. Screens that have no design file must be built in the same visual style, reusing the existing components and tokens from docs/design/style.css and the HTML. Use the HTML (not the PNG) for screens 09 and 10.
- Implement the demo stages A/B/C and a simulated clock (core/clock.py) so the screens never contradict each other. Demo Control has: Reset Demo Scenario, Run TBA Matching, Start Next Heat, Add 12-min Delay, Post Callbacks, Post Finals, Send Announcement, Simulate Results Posted Late.
- Live pages refresh with st.fragment(run_every="3s"); new notifications use st.toast.
- The competitor and the organizer windows are separate browser sessions on one SQLite file. Organizer view opens with ?view=organizer.
- Seed data is fake only. Never reuse real dancer or judge names. Build one fully worked event first (Silver Latin Cha Cha: 15 couples in the quarterfinal, 12 in the semifinal, 6 in the final, 7 judges, couple #214 final marks 3,2,4,3,2,3,3, official place 3rd), then generalize. Include at least 3 past comps for Maya so the profile has real data. All dates relative to today.
- Label every simulated thing ("TEST MODE", "Mock live status", "Demo source"). Never claim live data when it is simulated.
- Do not invent features beyond the spec. If something is unclear, make the simplest choice that matches the design, note it in PROJECT-NOTES.md under "Decisions made while building", and continue.
- Do not compute official placements by averaging marks. Store and show published places.
- No percentile anywhere. Profile chart uses raw finishing place (1st at top) with field size ("3rd of 15"); finals only; plus a placement-count table.
- README.md must explain: install, seed, run, the two windows, the demo script from BUILD_PLAN.md section 10, and a real-vs-simulated table.

Start with Phase 1.
```

---

## Prompt 3: If two people build in parallel (split)

Each person runs their own Claude Code session on their own branch.

**Person A (data and logic): `core/`, `seed/`, `tests/`**
```
Read PROJECT-NOTES.md, docs/SPEC.md and docs/BUILD_PLAN.md. You own core/, seed/ and tests/. Do not edit app/.
First, write core/schema.sql, core/db.py with every function signature from BUILD_PLAN.md section 7 (stubs returning realistic sample data), core/clock.py, and the seed generator v1. Commit and push to branch a/foundation so the UI person can code against the stubs. Then implement the real logic phase by phase: registration and pay, matching (cross-school rule), delay engine, results and profile stats, claim flow, wizard persistence. Write the pytest tests listed in BUILD_PLAN.md section 9. Commit after each working step. Tell me when each phase is merged.
```

**Person B (UI): `app/`**
```
Read PROJECT-NOTES.md, docs/SPEC.md, docs/BUILD_PLAN.md and docs/design/. You own app/. Do not edit core/ or seed/; call the functions in core/db.py (stubs first, real logic when Person A merges).
Build the Streamlit UI to match the 12 screens: theme CSS from docs/design/style.css, the router, the fixed bottom nav, and one module per screen in app/views/. Include Review & Pay and Confirmation steps and the Organizer Setup Wizard with the styles x levels x dances matrix. Use st.fragment(run_every="3s") on the schedule, notifications and TBA proposal card. Commit after each screen on branch b/ui-<screen>.
```

---

## Prompt 4: Fix and polish pass

```
Run the full demo script in docs/BUILD_PLAN.md section 10 end to end in the running app. List every place the app contradicts the design or the consistency rules in PROJECT-NOTES.md, every unlabeled simulated element, and every screen that does not match the design closely. Fix them, run the tests, commit, and give me a checklist of what is verified.
```

---

## Prompt 5: Pre-demo check

```
Do a clean-clone test: create a fresh virtual environment, install requirements, seed, and start the app. Confirm Reset Demo Scenario returns the database to stage A and the full demo script works twice in a row. Update README.md with exact commands and a real-vs-simulated table. Report anything that fails.
```

---

## Tips

- If Claude Code asks about the design, point it to the HTML and PNG in `docs/design/` and to the decisions in `PROJECT-NOTES.md`.
- If the bottom navigation or styling is hard in Streamlit, accept a close approximation and keep moving. Functionality and honest labeling matter more than pixel perfection.
- Whenever you change a decision, update `PROJECT-NOTES.md` first, then tell Claude Code to re-read it.
- Screens without a design (Setup Wizard, Review & Pay, Confirmation, claim past results, Final Scores, About Scoring, delay and TBA state variants) are built by Claude Code in the same visual style as the existing screens. If you later get designs for any of them, add them to `docs/design/` and tell Claude Code to look at them before the phase that uses them.
- Use the HTML for screens 09 and 10, not their PNGs. The PNGs predate the percentile removal and the per-judge recall marks.
