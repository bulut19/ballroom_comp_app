# Ballroom Comp App: Handoff Notes for a New Chat

*Written 2026-12-01 at the end of a long Claude Code build session. It covers the history, decisions and context that are **not** written down in the GitHub repo. For code, specs and the demo script, see the repo itself: README.md, PROJECT-NOTES.md, docs/SPEC.md, docs/BUILD_PLAN.md, docs/design/.*

---

## 1. What this is

- **Class project** for OM286, made by a two-person team. The teammate is a GitHub collaborator but hasn't reviewed anything yet.
- **The app:** a competitor-facing layer on top of **O2CM** and **Ballroom Comp Express (BCE)**, the two systems college ballroom comps already use. It lets dancers:
  - find comps and register
  - sign up for events, with or without a partner ("TBA" means the app finds a partner from another school)
  - follow a live heat schedule with delay estimates
  - see round-by-round results with judges' marks
  - track their progress over seasons on a profile
- There's also an **organizer side**: a Setup Wizard to create a comp, and a Demo Control panel for running the live-day story.
- **Stack:** Python, Streamlit 1.61, SQLite, pandas and plotly. **All data is fake and seeded**, payments are simulated ("TEST MODE"), and O2CM/BCE are stood in for by a mock adapter.
- **Repo:** public on GitHub, on the `main` branch. It stays public on purpose, because the free Streamlit Community Cloud deploy needs that.
- **Live demo:** deployed on Streamlit Community Cloud. Deploy was clicked without opening advanced settings, which turned out fine because the requirements are pinned and it runs Python 3.12. The app auto-seeds its data on first start.

## 2. How the build was run

- The plan followed BUILD_PLAN §8: **7 phases, one git branch per phase**. Each phase was merged into `main` only after the student reviewed it and said "continue".
- Before any code was written, about 10 conflicts between the docs and the designs were listed. The student resolved them:
  - The TBA example event became **Silver Smooth Waltz**, not Bronze, because Maya is Silver in Smooth and sign-up only shows events at your level.
  - The finals count is computed from the data, so it differs by demo stage.
  - A Silver Smooth Foxtrot was added as Maya's "advanced from the quarterfinal" result.
  - Organizer Results and Profile pages were built without a design.
- Phases:

| # | Phase | What it delivered |
|---|---|---|
| 1 | Foundation | Schema, database layer, simulated clock, seed v1, theme, router, bottom nav, Home, Find |
| 2 | Register & sign up | Comp Info, Register, Sign Up, Review & Pay, Confirm; eligibility checks, test-mode pay |
| 3 | TBA & entries | Cross-school partner matching, proposals, My Events, Notifications, toasts |
| 4 | Live day | Heat schedule, delay engine (Confirmed / Likely / Scheduled), My Schedule with live refresh, Demo Control |
| 5 | Results & profile | Mock tabulator (Skating System), round and final results with judges' marks, Profile charts, claiming old results |
| 6 | Wizard & polish | Organizer Setup Wizard, create account, tests |
| 7 | Wrap-up | README demo script, real-vs-simulated table, two full dry runs from reset |

## 3. Changes after the 7 phases (in order, and why)

1. **Persona picker bug:** switching dancers kept jumping back to Maya. Fixed by doing the switch in an `on_change` callback.
2. **Realistic entries.** The student pointed out that real dancers do *every* dance at their level in a style, and often all four styles (Latin, Smooth, Rhythm, Standard), sometimes at two levels. Changes:
   - full dance sets per level
   - all four styles
   - an optional second level in a style (must be next to the first, e.g. Silver/Gold)
   - Paso Doble added from Bronze up
3. **Maya stays scripted.** Her numbers and story are hand-set for the demo and must not change.
4. **Shareable demo:**
   - the app auto-seeds on first start
   - **private demo rooms**: a link with `?room=<code>` gets its own separate database, so testers don't mess up each other's demo
5. **Three seasons of history:**
   - 420 background dancers with realistic careers: they start at Newcomer or Bronze, move up over time, keep steady partners, and some switch partners
   - three new open levels: **Novice, Pre-Champ, Championship**
   - small comps (straight finals) vs large championships (40+ couples, first rounds)
   - **4 personas** (below)
   - Level Progression and Season Results sections on Profile
6. **Flat registration fee.** The student flagged that per-event pricing is wrong: in real comps **one flat fee covers as many events as you want**. Per-event fees are now 0 everywhere, and the screens say "Included" or "flat, all events included".

**Ideas dropped or deferred (don't bring them back unless asked):**
- **Color scheme change** (black and gold instead of purple): dropped. Keep the current purple design.
- **Custom events made by organizers:** ignored for now.

## 4. The four demo personas

They're all fictional and appear first in the "Log in as" picker on Home, marked with ★.

| Persona | Name | Code | Who she is |
|---|---|---|---|
| 1 · Beginner | **Ellie Navarro**, UT Dallas, follow; partner Owen Hartley (OH-2208) | EN-2207 | This is her first season with 2 comps, Gulf Coast and Hill Country. She's Newcomer/Bronze in Smooth and Standard and Newcomer in Latin and Rhythm. She's clearly stronger in Smooth and Standard (more finals there). |
| 2 · Intermediate | **Maya Chen** (main demo character, **scripted**), partner Alex R. | MC-4821 | Silver, mainly Latin. She danced Bronze as a freshman last season and Silver now. This season, before Lone Star, she has 3 comps, 14 events, 2 finals (Cha Cha 5th of 9, 4th of 11) and 0 podiums. After Lone Star's results post (stage C) it's 4 comps, 18 events, 3 finals and 1 podium (3rd). One of last season's results is unlinked so the "claim a result" flow can be shown. |
| 3 · Experienced | **Camila Ortega**, Texas A&M, follow; partner Ethan Brooks (EB-3142) | CO-3141 | She has 9 comps over 3 seasons. Her Latin went Bronze/Silver, then Silver/Gold, then Gold/Novice. She danced all four styles at first and now does only Latin and Rhythm. She's the persona for showing the progression chart. |
| 4 · Niche | **Jasmine Ruiz**, Univ. of Houston, follow; partner Tyler Grant (TG-4405) | JR-4404 | She does Country Western and Night Club (Newcomer, then Bronze). In Latin and Rhythm she dances **only Solo Proficiency**, never as a couple. She's at 3 past comps. Lone Star has no Country Western or Night Club, so she enters solos there. |

Other recurring names:
- **Alex Rivera** (UT Austin): Maya's partner.
- **Jordan Lee** (Rice, JL-5190): the TBA partner match proposed for Maya's Silver Smooth Waltz.
- **Bianca Varga:** a random background dancer. She came up when the student asked whether dancers who don't make the final can still see results. They can, for every round they danced.

## 5. The fake world

- **Levels, in order:** Newcomer, Bronze, Silver, Gold, Novice, Pre-Champ, Championship. Country Western and Night Club stop at Gold.
- **Main demo comp:** the *Lone Star* comp, always dated 2 days from today. It runs in three demo stages:
  - **A:** registration is open
  - **B:** comp day, live schedule
  - **C:** results posted
- **Seasons** start Aug 1. There are 14 comps in total:
  - **Upcoming:** Lone Star, Winter Collegiate Open (all 6 styles), Rocky Mountain Collegiate
  - **This season, past:** Gulf Coast Kickoff, Autumn DanceSport Classic, Hill Country Invitational
  - **Last season:** Prairie Fall Classic (small), Big Bend, Gulf States Championships (large, up to 54 couples), Ozark Winter Formal, Spring Bluebonnet
  - **Two seasons ago:** Riverwalk Fall Open, Rio Grande Championships (large), Piney Woods (small)
- **Attendance by comp size:** small comps get about 5% of couples, medium about 40%, large about 95%. Large comps add First Round, Quarterfinal and Semifinal rounds.
- The data is cached per day, so restarts are quick.

## 6. Sharing and demoing

- Send people the Streamlit Cloud link. Tell them to tap **"Start a private demo room"** at the bottom of Home first.
- "Open the organizer window" leads to the organizer view (`?view=organizer`) with Demo Control. That's where you step the live-day story forward.
- Locally: `streamlit run app/Home.py`. The `.claude/launch.json` config has ports 8501 and 8502 for two windows.

## 7. Feedback survey (Google Forms, final minimal version)

The student wanted it **very short and easy**: no task checklist, no device question, and no pressure to try everything.

- **Title:** "Ballroom Comp App: Quick Feedback (1 min)"
- **Description:** the link; **START A PRIVATE DEMO ROOM** in bold caps; "just look around, no need to do everything"; answer 6 questions.
- **Questions:**
  1. Do you compete in collegiate ballroom? (Yes / I used to / No)
  2. "This app is easy to use." (1–5)
  3. "This app has the features I'd want as a competitor." (1–5)
  4. Would you use this at a competition? (Yes / Maybe / No)
  5. Did anything not work or confuse you? (optional)
  6. What's one thing you'd add or change? (optional)
- **Settings:** no email collection.
- **Scoring:** Q2 and Q3 together are **UMUX-Lite**: (Q2 + Q3 − 2) ÷ 8 × 100, which gives a 0–100 score comparable to the SPEC's SUS target of 75. Q4's "Yes" share checks the goal that 80% would use it at a comp.

## 8. Where things stand

- All 7 phases plus the changes in section 3 are done and on `main`. The last commit is `e34cf80` (the flat fee change). Check that it has been pushed so Streamlit Cloud has it.
- There are 65 tests and they pass (`pytest`).
- **Open / optional:**
  - Add a "Give feedback" button on Home and Demo Control once the Google Form link exists.
  - Have the teammate review the code at some point.
- **Not planned:** color change, custom events.

## 9. Things a new helper should know

- **Explain plainly and step by step.** The student is not a developer. Earlier they needed help with where to type commands, the Streamlit email prompt, and opening the browser.
- **They know ballroom well,** and their domain corrections (full dance sets, flat fee, levels) were right every time. Trust them on how real comps work.
- **They like short and simple:** a minimal survey, few questions.
- Claude Code here can't push to GitHub, so **the student pushes themselves.**
- Streamlit lessons that cost time:
  - Clickable cards need an invisible full-size button laid over them.
  - Widget changes need `on_change` callbacks, or the value snaps back.
  - Streamlit forgets the state of widgets it doesn't draw, so keep that state in `st.session_state` dicts.
  - Selectboxes need custom CSS selectors.
  - CSS changes only show after restarting the app.
