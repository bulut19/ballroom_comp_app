"""Phase 5: profile totals vs a hand-counted dancer (BUILD_PLAN section 9).

Hand count for Maya Chen, season of the live comp (from seed/history.py PAST and the canonical
Lone Star entries in core/demo.py):

    comp            events  finals (place/field)        podium
    Gulf Coast      4       -                           -
    Autumn          5       Silver Latin Cha Cha 5/9    -
    Hill Country    5       Silver Latin Cha Cha 4/11   -
    Lone Star       4       Silver Latin Cha Cha 3/15   yes
    ------------------------------------------------------------
    total           18      3                           1
"""
import pytest

from core import db
from seed import generate_data


@pytest.fixture
def ids(temp_db):
    return generate_data.build()


def _run_comp_day(ids):
    cid = ids["lone_star"]
    db.start_next_heat(cid)
    db.add_delay(cid)
    db.post_callbacks(cid)
    db.post_finals(cid)


def test_counters_before_live_results(ids):
    stats = db.get_profile_stats(ids["maya"])
    assert (stats["comps"], stats["events"], stats["finals"], stats["podiums"]) == (3, 14, 2, 0)


def test_counters_after_finals_match_hand_count(ids):
    _run_comp_day(ids)
    stats = db.get_profile_stats(ids["maya"])
    assert (stats["comps"], stats["events"], stats["finals"], stats["podiums"]) == (4, 18, 3, 1)


def test_chart_uses_finals_only_with_field_size(ids):
    _run_comp_day(ids)
    pts = db.get_chart_points(ids["maya"], "Latin", "Silver", "Cha Cha")
    assert [(p["comp"], p["place"], p["field_size"], p["label"]) for p in pts] == [
        ("Autumn DanceSport Classic", 5, 9, "5th of 9"),
        ("Hill Country Invitational", 4, 11, "4th of 11"),
        ("Lone Star Collegiate Classic", 3, 15, "3rd of 15"),
    ]
    # Gulf Coast was a semifinal: no chart point, but it is listed in the table.
    assert "Gulf Coast Kickoff" not in [p["comp"] for p in pts]


def test_placement_table(ids):
    _run_comp_day(ids)
    t = db.get_placement_table(ids["maya"], "Latin", "Silver", "Cha Cha")
    rows = {r["comp"]: r for r in t["rows"]}
    assert rows["Gulf Coast Kickoff"]["semifinal"] == 1
    assert rows["Autumn DanceSport Classic"]["final"] == 1
    assert rows["Hill Country Invitational"]["final"] == 1
    assert rows["Lone Star Collegiate Classic"]["3rd"] == 1
    assert t["total"] == {"1st": 0, "2nd": 0, "3rd": 1, "final": 2, "semifinal": 1, "quarterfinal": 0}


def test_non_finalists_listed_with_round_reached(ids):
    results = db.list_results(ids["maya"], ids["hill_country"])
    foxtrot = next(r for r in results if r["label"] == "Silver Smooth · Foxtrot")
    assert foxtrot["status"] == "out" and foxtrot["text"].startswith("Quarterfinal")


def test_recent_comps_no_overall_badge_and_season_filter(ids):
    this_season = db.get_seasons(ids["maya"])[0]
    comps = db.list_recent_comps(ids["maya"], this_season)
    assert [c["name"] for c in comps] == ["Hill Country Invitational", "Autumn DanceSport Classic", "Gulf Coast Kickoff"]
    assert set(comps[0]) == {"comp_id", "name", "start_date", "end_date", "events"}  # no placement field
    # Last season (her freshman year, Bronze) is there too when no season is given.
    everything = [c["name"] for c in db.list_recent_comps(ids["maya"])]
    assert {"Prairie Fall Classic", "Big Bend Collegiate", "Ozark Winter Formal"} <= set(everything)


def test_claim_past_results_by_id_and_code(ids):
    rid = ids["claimable_rid"]
    last = db.get_seasons(ids["maya"])[1]          # her freshman season (Bronze)
    before = db.get_profile_stats(ids["maya"], last)
    info = db.lookup_claim(rid)
    assert info["name_on_source"] == "Maya Chen" and info["events"] == 3
    with pytest.raises(db.ClaimError):
        db.claim_registration(ids["maya"], rid, "000000")
    db.claim_registration(ids["maya"], rid, db.claim_code_for_demo(rid))
    after = db.get_profile_stats(ids["maya"], last)
    # Spring Bluebonnet adds 1 comp, 3 events, 2 finals (Cha Cha 2nd, Waltz 4th) and 1 podium.
    assert (after["comps"] - before["comps"], after["events"] - before["events"],
            after["finals"] - before["finals"], after["podiums"] - before["podiums"]) == (1, 3, 2, 1)
    with pytest.raises(db.ClaimError):  # already linked
        db.lookup_claim(rid)
