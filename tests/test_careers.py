"""Multi-season history: personas, careers, comp sizes, the open levels."""
import json

import pytest

from core import db
from seed import generate_data


@pytest.fixture(scope="module")
def ids(tmp_path_factory):
    import os
    path = tmp_path_factory.mktemp("careers") / "c.db"
    os.environ["BALLROOM_DB"] = str(path)
    built = generate_data.build()
    yield built
    del os.environ["BALLROOM_DB"]


def _pid(code):
    return db.find_partner(code)[0]["profile_id"]


def _past_comps(pid):
    return {h["comp"] for h in db.get_level_history(pid)}


def test_levels_include_open_tiers(ids):
    conn = db.connect()
    names = [r[0] for r in conn.execute("SELECT name FROM levels ORDER BY level_rank")]
    conn.close()
    assert names == ["Newcomer", "Bronze", "Silver", "Gold", "Novice", "Pre-Champ", "Championship"]


def test_beginner_persona(ids):
    pid = _pid("EN-2207")
    assert len(_past_comps(pid)) == 2
    table = db.get_levels_by_season(pid)
    assert len(table["rows"]) == 1
    row = table["rows"][0]
    assert row["Smooth"] == "Newcomer/Bronze" and row["Latin"] == "Newcomer"
    # Strongest in Smooth and Standard: more finals there than in Latin and Rhythm combined.
    groups = db.get_season_results(pid, table["rows"][0]["season"])
    by_style = {}
    for g in groups:
        for r in g["rows"]:
            style = r["label"].split(" ")[1]
            by_style.setdefault(style, []).append(r["status"] == "final")
    strong = sum(by_style.get("Smooth", []) + by_style.get("Standard", []))
    weak = sum(by_style.get("Latin", []) + by_style.get("Rhythm", []))
    assert strong > weak


def test_experienced_persona_moves_up_over_three_seasons(ids):
    pid = _pid("CO-3141")
    assert len(_past_comps(pid)) >= 7
    rows = {r["season"]: r for r in db.get_levels_by_season(pid)["rows"]}
    assert len(rows) == 3
    oldest, middle, now = sorted(rows)
    assert rows[oldest]["Latin"] == "Bronze/Silver" and rows[middle]["Latin"] == "Silver/Gold"
    assert rows[now]["Latin"] == "Gold/Novice" and rows[now]["Smooth"] == ""  # now only Latin and Rhythm
    ranks = [p["rank"] for p in db.get_progression_points(pid, "Latin")]
    assert ranks == sorted(ranks)


def test_niche_persona(ids):
    pid = _pid("JR-4404")
    styles = set()
    for h in db.get_level_history(pid):
        styles |= set(h["levels"])
    assert {"Country Western", "Night Club"} <= styles
    conn = db.connect()
    couples_latin = conn.execute(
        "SELECT COUNT(*) FROM entries e JOIN events ev USING(event_id) JOIN styles s USING(style_id) "
        "JOIN registrations r ON r.registration_id IN (e.lead_registration_id, e.follow_registration_id) "
        "WHERE r.profile_id=? AND s.name IN ('Latin','Rhythm') AND ev.is_solo_proficiency=0", (pid,)).fetchone()[0]
    solos = conn.execute(
        "SELECT COUNT(*) FROM entries e JOIN events ev USING(event_id) JOIN registrations r "
        "ON r.registration_id = e.lead_registration_id WHERE r.profile_id=? AND ev.is_solo_proficiency=1", (pid,)).fetchone()[0]
    conn.close()
    assert couples_latin == 0 and solos > 0  # Latin and Rhythm only as Solo Proficiency


def test_comp_sizes(ids):
    conn = db.connect()
    sizes = dict(conn.execute(
        "SELECT c.name, MAX(n) FROM (SELECT ev.comp_id, COUNT(*) n FROM entries e JOIN events ev USING(event_id) "
        "WHERE ev.is_solo_proficiency=0 GROUP BY ev.event_id) x JOIN competitions c USING(comp_id) GROUP BY c.name").fetchall())
    first_rounds = conn.execute("SELECT COUNT(*) FROM rounds WHERE name='First Round'").fetchone()[0]
    conn.close()
    assert sizes["Gulf States Collegiate Championships"] >= 40   # big championship
    assert sizes["Prairie Fall Classic"] <= 7                       # small comp: straight finals
    assert first_rounds > 10


def test_background_dancers_have_multi_season_careers(ids):
    conn = db.connect()
    rows = conn.execute(
        "SELECT r.profile_id, COUNT(DISTINCT r.comp_id), MIN(c.start_date), MAX(c.start_date) FROM registrations r "
        "JOIN competitions c USING(comp_id) WHERE c.start_date < date('now') AND r.profile_id IS NOT NULL "
        "GROUP BY r.profile_id").fetchall()
    conn.close()
    veterans = [r for r in rows if r[1] >= 5 and (int(r[3][:4]) - int(r[2][:4])) >= 2]
    assert len(veterans) >= 10


def test_maya_story_unchanged(ids):
    stats = db.get_profile_stats(ids["maya"])
    assert (stats["comps"], stats["events"], stats["finals"], stats["podiums"]) == (3, 14, 2, 0)
    seasons = db.get_levels_by_season(ids["maya"])["rows"]
    assert [r["Latin"] for r in seasons] == ["Silver", "Bronze"]  # Bronze freshman year, Silver now
