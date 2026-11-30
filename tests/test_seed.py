"""Phase 1: seed data is relative to today, coherent, and the directory derives status."""
from datetime import date, timedelta

from core import clock, db
from seed import generate_data


def test_dates_follow_today(temp_db):
    ids = generate_data.build(today=clock.real_now().date())
    comps = {c["comp_id"]: c for c in db.list_comps()}
    today = clock.real_now().date()
    assert comps[ids["lone_star"]]["start_date"] == (today + timedelta(days=2)).isoformat()
    assert comps[ids["lone_star"]]["status"] == "upcoming"
    assert comps[ids["lone_star"]]["badge"] == "Registration Open"
    assert comps[ids["hill_country"]]["status"] == "past"
    assert comps[ids["rocky"]]["badge"].startswith("Opens ")


def test_past_comps_stay_in_current_season(temp_db):
    # Early in a season there is little room before Aug 1; offsets are compressed.
    early = date(2026, 8, 20)
    generate_data.build(today=early)
    season_start, _, _ = clock.season_of(early)
    conn = db.connect()
    try:
        names = ("Hill Country Invitational", "Autumn DanceSport Classic", "Gulf Coast Kickoff")
        rows = conn.execute(
            f"SELECT start_date FROM competitions WHERE name IN ({','.join('?' * len(names))})", names).fetchall()
    finally:
        conn.close()
    assert len(rows) == 3
    assert all(season_start.isoformat() <= r[0] < early.isoformat() for r in rows)


def test_reference_and_people(temp_db):
    ids = generate_data.build()
    lone_star = db.get_comp(ids["lone_star"])
    assert lone_star["styles"] == ["Latin", "Smooth", "Rhythm", "Standard"]  # no Country Western
    assert [r["name"] for r in lone_star["rings"]] == ["Floor A", "Floor B"]
    maya = db.get_dancer(ids["maya"])
    assert (maya["first_name"], maya["school"], maya["role_pref"]) == ("Maya", "UT Austin", "follow")
    assert db.find_partner("jl-5190")[0]["profile_id"] == ids["jordan"]
    assert len(db.list_dancers()) >= 115
    codes = [d["account_code"] for d in db.list_dancers(include_organizers=True)]
    assert len(codes) == len(set(codes))
    conn = db.connect()
    try:
        solo = conn.execute(
            "SELECT role_restriction FROM events WHERE comp_id=? AND is_solo_proficiency=1 AND name LIKE '%Silver Latin Cha Cha%'",
            (ids["lone_star"],)).fetchall()
    finally:
        conn.close()
    assert sorted(r[0] for r in solo) == ["follower", "leader"]  # Solo Proficiency is its own event


def test_save_toggle_and_filters(temp_db):
    ids = generate_data.build()
    assert db.toggle_save_comp(ids["maya"], ids["winter_open"]) is True
    saved = db.list_comps(filters={"saved_only": True}, profile_id=ids["maya"])
    assert [c["comp_id"] for c in saved] == [ids["winter_open"]]
    assert db.toggle_save_comp(ids["maya"], ids["winter_open"]) is False
    cw = db.list_comps(status="upcoming", filters={"style": "Country Western"})
    assert ids["lone_star"] not in [c["comp_id"] for c in cw]
    assert [c["name"] for c in db.list_comps(query="boulder")] == ["Rocky Mountain Collegiate"]


def test_seeded_couples_enter_every_dance_at_their_levels(temp_db):
    """Collegiate norm: a couple dancing a style at a level enters all dances offered at that level;
    most dance all four core styles, and some also dance a second, adjacent level."""
    import json

    ids = generate_data.build()
    conn = db.connect()
    try:
        regs = conn.execute(
            "SELECT r.registration_id, r.levels_json FROM registrations r WHERE r.comp_id=? AND r.role='lead' "
            "AND r.profile_id NOT IN (?, ?) AND EXISTS (SELECT 1 FROM entries e WHERE e.lead_registration_id = r.registration_id "
            "AND e.follow_registration_id IS NOT NULL)", (ids["lone_star"], ids["alex"], ids["jordan"])).fetchall()
        assert len(regs) > 40
        two_level = 0
        four_styles = 0
        for rid, levels_json in regs:
            levels = json.loads(levels_json)
            four_styles += len(levels) == 4
            for style, lv in levels.items():
                names = [lv] if isinstance(lv, str) else lv
                two_level += len(names) == 2
                for name in names:
                    offered, entered = conn.execute(
                        "SELECT COUNT(*), SUM(EXISTS (SELECT 1 FROM entries e WHERE e.event_id = ev.event_id "
                        "AND e.lead_registration_id = ? AND e.status != 'scratched')) FROM events ev "
                        "JOIN styles s USING(style_id) JOIN levels l USING(level_id) WHERE ev.comp_id=? "
                        "AND s.name=? AND l.name=? AND ev.is_solo_proficiency=0", (rid, ids["lone_star"], style, name)).fetchone()
                    assert offered == entered, (rid, style, name)
        assert four_styles / len(regs) > 0.5 and two_level > 0
    finally:
        conn.close()
