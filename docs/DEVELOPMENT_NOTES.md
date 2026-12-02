# Development Notes

How the Collegiate Ballroom Comp App was built: the process, the timeline, the changes made after the first build, the demo personas and the seeded data. For setup and the demo script, see the [README](../README.md). The product spec is in [SPEC.md](SPEC.md), and the decision log in [PROJECT-NOTES.md](../PROJECT-NOTES.md).

---

## 1. Project summary

- **Course:** OM286, two-person team.
- **Goal:** a competitor-facing layer on top of **O2CM** and **Ballroom Comp Express (BCE)**, the systems college ballroom competitions already use. O2CM and BCE stay the source of truth for scoring and running comps.
- **For competitors:**
  - find and register for comps
  - enter events with a partner, as Solo Proficiency, or as "TBA", where the app proposes a partner from another school
  - follow a live heat schedule with delay estimates
  - review round-by-round results with judges' marks
  - track progress across seasons
- **For organizers:** a Setup Wizard to create a comp, and a Demo Control panel that simulates the live competition day.
- **Stack:** Python, Streamlit, SQLite, pandas and plotly.
- **Data:** all data is fictional and seeded. Payments run in test mode, and O2CM/BCE are represented by a mock adapter.
- **Hosting:** deployed on Streamlit Community Cloud. The app builds its demo data on first start.

## 2. Development process

- The build followed the plan in [BUILD_PLAN.md](BUILD_PLAN.md) §8: **seven phases**, each on its own branch and merged into `main` after a review checkpoint.
- Before implementation, the spec, the build plan and the screen designs were checked against each other. Each conflict was resolved and recorded in PROJECT-NOTES.md §12. Examples:
  - The TBA example event became Silver Smooth Waltz, because sign-up shows only events at the dancer's own level.
  - Season counters are computed from the data, never typed in.
  - Screens without a mockup reuse the existing design components.

| Phase | Scope | Delivered |
|---|---|---|
| 1 | Foundation | Schema, data-access layer, simulated clock, seed data, theme, navigation, Home, Find Competitions |
| 2 | Register & sign up | Competition info, registration, event sign-up, eligibility rules, test-mode payment, confirmation |
| 3 | TBA & entries | Cross-school partner matching, proposals, My Events, notification inbox and toasts |
| 4 | Live day | Heat schedule, delay engine with confidence tiers (Confirmed / Likely / Scheduled), live My Schedule, Demo Control |
| 5 | Results & profile | Mock tabulator using the Skating System, round and final results with per-judge marks, profile charts, claiming past results |
| 6 | Organizer wizard & polish | Five-step Setup Wizard, account creation, automated tests |
| 7 | Wrap-up | Documentation, demo script, real-vs-simulated table, two full dry runs from reset |

## 3. Changes after the initial build

After the first build was reviewed against how real collegiate competitions run, these changes were made, in order:

1. **Persona switching fix.** Changing the "Log in as" dancer could revert to the default dancer. The switch now happens in a change callback.
2. **Realistic entries.** Competitors typically enter every dance at their level in a style, often in all four styles, sometimes at two levels.
   - Full dance sets per level.
   - All four styles: Latin, Smooth, Rhythm, Standard.
   - An optional second, adjacent level per style (for example Silver/Gold).
   - Paso Doble from Bronze up.
3. **Scripted main story.** The main demo character's numbers stay fixed, so the presentation always matches.
4. **Shareable demo.**
   - The app seeds itself on first start.
   - **Private demo rooms**: a link with `?room=<code>` gets its own separate database, so several people can demo at once without affecting each other.
5. **Multi-season history.**
   - About 420 background dancers with three-season careers: they start at Newcomer or Bronze, move up over time, and mostly keep steady partners.
   - Open levels added: Novice, Pre-Champ and Championship.
   - Small comps (straight finals) and large championships (40+ couples with first rounds).
   - Four demo personas (below).
   - New Level Progression and Season Results views on Profile.
6. **Flat registration fee.** Collegiate comps charge one registration fee that covers any number of events. Per-event pricing was removed, and the sign-up and payment screens show events as included.

**Considered and deferred:**
- An alternative color theme.
- Organizer-defined custom events.

## 4. Demo personas

All names are fictional. The four personas appear first in the "Log in as" picker on Home.

| Persona | Dancer | Account | Profile |
|---|---|---|---|
| 1 · Beginner | Ellie Navarro, UT Dallas (partner Owen Hartley) | EN-2207 | First season, 2 comps. Newcomer/Bronze in Smooth and Standard, Newcomer in Latin and Rhythm, and stronger in Smooth and Standard. |
| 2 · Intermediate | Maya Chen, UT Austin (partner Alex Rivera) | MC-4821 | The main demo story. Bronze as a freshman, Silver now. Before Lone Star results: 3 comps, 14 events, 2 finals. After: 4 comps, 18 events, 3 finals, 1 podium (Silver Latin Cha Cha, 3rd of 6). One past result is left unlinked to show the claim flow. |
| 3 · Experienced | Camila Ortega, Texas A&M (partner Ethan Brooks) | CO-3141 | 9 comps over 3 seasons. Latin went Bronze/Silver, then Silver/Gold, then Gold/Novice. She started with all four styles and now dances only Latin and Rhythm. |
| 4 · Niche | Jasmine Ruiz, University of Houston (partner Tyler Grant) | JR-4404 | Country Western and Night Club (Newcomer, then Bronze). In Latin and Rhythm she dances only Solo Proficiency. |

**Supporting characters:**
- **Jordan Lee** (Rice University, JL-5190): proposed as Maya's TBA partner for Silver Smooth Waltz. The matcher skips same-school pairs.
- Every competitor can see results for each round they danced, even if they didn't reach the final.

## 5. Seeded data

- **Levels:** Newcomer, Bronze, Silver, Gold, Novice, Pre-Champ, Championship. Country Western and Night Club stop at Gold.
- **Seasons:** each starts on August 1. Dates are relative to the current day, so the demo always looks current.
- **Featured comp:** Lone Star Collegiate Classic, dated two days ahead. It runs in three stages:
  - **A:** registration open
  - **B:** competition day
  - **C:** results posted
- **14 competitions:**
  - **Upcoming:** Lone Star Collegiate Classic, Winter Collegiate Open, Rocky Mountain Collegiate
  - **This season:** Gulf Coast Kickoff, Autumn DanceSport Classic, Hill Country Invitational
  - **Last season:** Prairie Fall Classic (small), Big Bend Collegiate, Gulf States Collegiate Championships (large, up to 54 couples per event), Ozark Winter Formal, Spring Bluebonnet Classic
  - **Two seasons ago:** Riverwalk Fall Open, Rio Grande Championships (large), Piney Woods Spring Classic (small)
- **Attendance by comp size:** about 5% of couples at small comps, 40% at medium and 95% at large. Large events add first-round, quarterfinal and semifinal rounds.
- **Results:** all past results go through the mock tabulator and adapter, so every profile statistic is computed from the stored results.

## 6. User evaluation

The live demo was shared with a short, anonymous Google Forms survey (about one minute). Respondents were asked to start a private demo room and explore freely.

| # | Question | Format |
|---|---|---|
| 1 | Do you compete in collegiate ballroom? | Yes / I used to / No |
| 2 | This app is easy to use. | 1–5 agreement |
| 3 | This app has the features I'd want as a competitor. | 1–5 agreement |
| 4 | Would you use this at a competition? | Yes / Maybe / No |
| 5 | Did anything not work or confuse you? | Open, optional |
| 6 | What's one thing you'd add or change? | Open, optional |

**Scoring:**
- Questions 2 and 3 form the **UMUX-Lite** usability score: (Q2 + Q3 − 2) ÷ 8 × 100, which gives 0–100 and is comparable to the spec's SUS target of 75.
- The share of "Yes" answers to question 4 measures the spec's goal that 80% of competitors would use the app.

## 7. Status and future work

**Status:**
- All seven phases and the changes in section 3 are complete.
- The test suite has 65 tests (`python -m pytest`).

**Future work:**
- Real O2CM/BCE adapters
- Real authentication and payments
- Native push notifications
- Organizer-defined custom events
- A "Give feedback" link in the app

**Implementation notes for contributors:**
- Clickable cards use an invisible full-size button over the card.
- Widget changes are applied in `on_change` callbacks so selections don't revert.
- State for widgets that aren't drawn on every run is kept in `st.session_state`.
- CSS changes take effect after restarting the app.
