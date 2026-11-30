"""Past results for the profile (PROJECT-NOTES sections 5 and 6).

This season: Gulf Coast Kickoff, Autumn DanceSport Classic, Hill Country Invitational, with
Maya and Alex Rivera as a couple. Results go through the same mock scorer + MockAdapter as the
live comp, so every number on the profile is computed from canonical rows.

Hand count for Maya, this season (the profile test checks exactly this):
- before Lone Star results: 3 comps, 14 events, 2 finals (Silver Latin Cha Cha 5th of 9 at
  Autumn, 4th of 11 at Hill Country), 0 podiums;
- after Lone Star finals post (stage C, canonical entries): 4 comps, 18 events, 3 finals, 1 podium.

Last season: Spring Bluebonnet Classic. Maya's registration there is NOT linked to her profile
(profile_id is NULL); she claims it by registration ID plus a verification code.
"""
from __future__ import annotations

import json
import random
from datetime import date, datetime, time, timedelta

from core import clock, schedule
from core import registration as reg
from core.adapters import mock
from core.claims import claim_code  # noqa: F401  (re-exported for tests)

# (style, level, dance, couples entered, Maya's outcome)
#   outcome: ("out", round name) or ("place", official place)
PAST = {
    "gulf_coast": [
        ("Latin", "Silver", "Cha Cha", 14, ("out", "Semifinal")),
        ("Latin", "Silver", "Rumba", 13, ("out", "Quarterfinal")),
        ("Smooth", "Silver", "Waltz", 10, ("out", "Semifinal")),
        ("Rhythm", "Bronze", "Swing", 9, ("out", "Semifinal")),
    ],
    "autumn": [
        ("Latin", "Silver", "Cha Cha", 9, ("place", 5)),
        ("Latin", "Silver", "Rumba", 12, ("out", "Semifinal")),
        ("Smooth", "Silver", "Tango", 10, ("out", "Semifinal")),
        ("Standard", "Silver", "Waltz", 13, ("out", "Quarterfinal")),
        ("Rhythm", "Bronze", "Cha Cha", 8, ("out", "Semifinal")),
    ],
    "hill_country": [
        ("Latin", "Silver", "Cha Cha", 11, ("place", 4)),
        ("Latin", "Silver", "Samba", 10, ("out", "Semifinal")),
        ("Smooth", "Silver", "Foxtrot", 13, ("out", "Quarterfinal")),
        ("Standard", "Silver", "Quickstep", 9, ("out", "Semifinal")),
        ("Rhythm", "Bronze", "Rumba", 8, ("out", "Semifinal")),
    ],
}
LAST_SEASON = {
    "bluebonnet": [
        ("Latin", "Bronze", "Cha Cha", 10, ("place", 2)),
        ("Latin", "Bronze", "Rumba", 9, ("out", "Semifinal")),
        ("Smooth", "Bronze", "Waltz", 7, ("place", 4)),
    ],
}
PAST_JUDGES = 5
MAYA_LEVELS = {"Latin": "Silver", "Smooth": "Silver", "Rhythm": "Bronze", "Standard": "Silver"}


def outcome_scripts(title: str, couple_no: int, rounds: list[str], outcome: tuple, n_judges: int) -> dict:
    """Per-judge scripts that produce the outcome for one couple."""
    scripts = {}
    advance = [True] * (n_judges - 1) + [False]
    out = [j == 0 for j in range(n_judges)]  # 1 judge recalls: clearly below the cut
    for name in rounds:
        if name == "Final":
            scripts[(title, "place", couple_no)] = outcome[1]
        elif outcome[0] == "out" and name == outcome[1]:
            scripts[(title, name, couple_no)] = out
            break
        else:
            scripts[(title, name, couple_no)] = advance
    return scripts


def _register(conn, pid: int, comp_id: int, role: str, levels: dict) -> str:
    existing = reg.registration_for(conn, pid, comp_id)
    if existing:
        merged = {**existing["levels"], **levels}
        conn.execute("UPDATE registrations SET levels_json=? WHERE registration_id=?",
                     (json.dumps(merged), existing["registration_id"]))
        return existing["registration_id"]
    return reg.register(conn, pid, comp_id, role, "Collegiate", levels, check_open=False)


def _set_times(conn, rid: str, when: datetime) -> None:
    conn.execute("UPDATE registrations SET created_at=? WHERE registration_id=?", (clock.to_iso(when), rid))


def seed_comp(conn, rnd: random.Random, comp_id: int, events: list, maya: int, alex: int,
              claimed: bool = True) -> dict:
    comp = dict(conn.execute("SELECT * FROM competitions WHERE comp_id=?", (comp_id,)).fetchone())
    day = date.fromisoformat(comp["start_date"])
    levels = {s: l for s, l, *_ in events}
    maya_rid = _register(conn, maya, comp_id, "follow", levels)
    alex_rid = _register(conn, alex, comp_id, "lead", levels)
    for r in (maya_rid, alex_rid):
        _set_times(conn, r, datetime.combine(day - timedelta(days=10), time(20)))

    # Other dancers available as couples at this comp.
    others = [dict(r) for r in conn.execute(
        "SELECT profile_id, role_pref FROM dancer_profiles WHERE is_organizer=0 AND profile_id NOT IN (?,?)", (maya, alex))]
    leads = [o["profile_id"] for o in others if o["role_pref"] in ("lead", "both")]
    follows = [o["profile_id"] for o in others if o["role_pref"] in ("follow", "both")]

    scorer_scripts, plan = {}, []
    for style, level, dance, n, outcome in events:
        event = conn.execute(
            "SELECT e.event_id, e.name FROM events e JOIN styles s USING(style_id) JOIN levels l USING(level_id) "
            "JOIN dances d USING(dance_id) WHERE e.comp_id=? AND s.name=? AND l.name=? AND d.name=? AND e.is_solo_proficiency=0",
            (comp_id, style, level, dance)).fetchone()
        reg.add_entry(conn, maya_rid, event["event_id"], "partner", alex_rid, role="follow", notify_partner=False)
        ls, fs = rnd.sample(leads, n - 1), [f for f in rnd.sample(follows, min(len(follows), n + 5))]
        used = set(ls)
        fs = [f for f in fs if f not in used][: n - 1]
        for lead, follow in zip(ls, fs):
            lrid = _register(conn, lead, comp_id, "lead", {style: level})
            frid = _register(conn, follow, comp_id, "follow", {style: level})
            try:
                reg.add_entry(conn, lrid, event["event_id"], "partner", frid, role="lead", notify_partner=False)
            except reg.EntryError:
                pass
        rounds = schedule.round_names(n)
        couple_no = conn.execute("SELECT back_number FROM registrations WHERE registration_id=?", (alex_rid,)).fetchone()[0]
        scorer_scripts.update(outcome_scripts(event["name"], couple_no, rounds, outcome, PAST_JUDGES))
        plan.append((event["event_id"], rounds))

    for rid in [r[0] for r in conn.execute("SELECT registration_id FROM registrations WHERE comp_id=?", (comp_id,))]:
        if reg.get_registration(conn, rid)["status"] != "paid":
            reg.pay(conn, rid)

    # Rounds, then the simulated tabulator posts each round, then the adapter imports it.
    mock.write_judges(conn, comp_id)
    scorer = mock.MockScorer(scorer_scripts, seed=comp_id)
    t = datetime.combine(day, time(10, 0))
    for event_id, rounds in plan:
        rids = []
        for seq, name in enumerate(rounds, 1):
            rids.append(conn.execute("INSERT INTO rounds(event_id, name, sequence) VALUES (?,?,?)",
                                     (event_id, name, seq)).lastrowid)
        for rid in rids:
            scorer.post_round(conn, rid, clock.to_iso(t), n_judges=PAST_JUDGES)
            t += timedelta(minutes=17)
    mock.MockAdapter().import_results(conn, comp_id, notify_dancers=False)

    if not claimed:
        conn.execute("UPDATE registrations SET dancer_name_raw='Maya Chen', profile_id=NULL WHERE registration_id=?",
                     (maya_rid,))
    return {"maya_rid": maya_rid, "alex_rid": alex_rid}


def seed_history(conn, rnd: random.Random, ids: dict) -> dict:
    out = {}
    for key, events in PAST.items():
        out[key] = seed_comp(conn, rnd, ids[key], events, ids["maya"], ids["alex"])
    for key, events in LAST_SEASON.items():
        out[key] = seed_comp(conn, rnd, ids[key], events, ids["maya"], ids["alex"], claimed=False)
    out["claimable_rid"] = out["bluebonnet"]["maya_rid"]
    return out
