"""Phase 3: TBA matching (BUILD_PLAN section 9)."""
from datetime import timedelta

import pytest

from core import clock, db, matching
from seed import generate_data

MAYA_LEVELS = {"Latin": "Silver", "Smooth": "Silver", "Rhythm": "Bronze", "Standard": "Silver"}


@pytest.fixture
def world(temp_db):
    ids = generate_data.build()
    rid = db.register(ids["maya"], ids["lone_star"], "follow", "Collegiate", MAYA_LEVELS)
    db.set_dance(rid, ids["silver_smooth_waltz"], "tba")
    db.pay(rid)
    return ids, rid


def _names(proposal_ids):
    conn = db.connect()
    out = []
    for pid in proposal_ids:
        p = conn.execute("SELECT * FROM tba_proposals WHERE proposal_id=?", (pid,)).fetchone()
        a, b = matching._side_info(conn, p["entry_a"]), matching._side_info(conn, p["entry_b"])
        out.append((a["first_name"], b["first_name"], a["role"], b["role"], a["school"] != b["school"]))
    conn.close()
    return out


def test_pairs_cross_school_lead_with_follow_earliest_first(world):
    ids, _ = world
    result = db.run_matching(ids["lone_star"])
    pairs = _names(result["proposal_ids"])
    # Rowan (UT, earliest) takes Lucia (Rice); Jordan (Rice) skips Noor (Rice) and gets Maya (UT).
    assert ("Rowan", "Lucia", "lead", "follow", True) in pairs
    assert ("Jordan", "Maya", "lead", "follow", True) in pairs
    assert ("Declan", "Ivy", "lead", "follow", True) in pairs
    assert all(cross for *_, cross in pairs)  # never same school
    assert all(a == "lead" and b == "follow" for _, _, a, b, _ in pairs)
    assert any("same school" in why for _, _, why in result["rejected_pairs"])


def test_imbalance_waitlists_surplus(world):
    ids, _ = world
    result = db.run_matching(ids["lone_star"])
    assert result["waitlisted"] == 2  # Noor (Rice, Silver Smooth Waltz) and Maren (Bronze Latin Cha Cha)
    conn = db.connect()
    rows = conn.execute(
        "SELECT d.first_name FROM tba_pool p JOIN entries e USING(entry_id) JOIN registrations r ON "
        "r.registration_id = COALESCE(e.lead_registration_id, e.follow_registration_id) JOIN dancer_profiles d "
        "ON d.profile_id = r.profile_id WHERE p.status='waitlisted' ORDER BY d.first_name").fetchall()
    conn.close()
    assert [r[0] for r in rows] == ["Maren", "Noor"]


def test_never_pairs_same_school_even_if_only_option(world):
    ids, rid = world
    db.set_dance(rid, ids["silver_smooth_waltz"], None)  # Maya leaves; Jordan's only option is Noor (Rice)
    result = db.run_matching(ids["lone_star"])
    pairs = _names(result["proposal_ids"])
    assert not any(a == "Jordan" for a, *_ in pairs)


def test_both_accept_merges_entries_and_notifies(world):
    ids, rid = world
    db.run_matching(ids["lone_star"])
    p = next(p for p in db.get_proposals(ids["maya"]) if p["status"] == "pending")
    assert p["them_name"] == "Jordan Lee" and p["cross_school"]
    db.respond_to_proposal(p["proposal_id"], ids["jordan"], True)
    assert next(x for x in db.get_proposals(ids["maya"]) if x["proposal_id"] == p["proposal_id"])["status"] == "pending"
    db.respond_to_proposal(p["proposal_id"], ids["maya"], True)
    entries = [e for e in db.get_entries(rid) if e["event_id"] == ids["silver_smooth_waltz"]]
    assert len(entries) == 1 and entries[0]["mode"] == "partner" and "Jordan L." in entries[0]["detail"]
    assert entries[0]["couple_number"] is not None
    for who, partner in ((ids["maya"], "Jordan Lee (Rice University"), (ids["jordan"], "Maya Chen (UT Austin")):
        matched = [n for n in db.get_notifications(who) if n["type"] == "tba_matched"]
        assert matched and partner in matched[0]["payload"]["body"]


def test_decline_returns_both_to_pool_and_not_reproposed(world):
    ids, _ = world
    db.run_matching(ids["lone_star"])
    p = next(p for p in db.get_proposals(ids["maya"]) if p["status"] == "pending")
    db.respond_to_proposal(p["proposal_id"], ids["maya"], False)
    conn = db.connect()
    statuses = conn.execute(
        "SELECT status FROM tba_pool WHERE entry_id IN (SELECT entry_a FROM tba_proposals WHERE proposal_id=? "
        "UNION SELECT entry_b FROM tba_proposals WHERE proposal_id=?)", (p["proposal_id"], p["proposal_id"])).fetchall()
    conn.close()
    assert {s[0] for s in statuses} == {"waiting"}
    again = db.run_matching(ids["lone_star"])
    assert not any(a == "Jordan" and b == "Maya" for a, b, *_ in _names(again["proposal_ids"]))
    assert any("declined" in why for _, _, why in again["rejected_pairs"])


def test_timeout_returns_both_to_pool(world):
    ids, _ = world
    db.run_matching(ids["lone_star"])
    with db.tx() as conn:  # move every pending proposal's deadline into the past
        conn.execute("UPDATE tba_proposals SET expires_at=?",
                     (clock.to_iso(clock.get_now(conn) - timedelta(minutes=1)),))
    props = db.get_proposals(ids["maya"])  # reading triggers expiry
    assert props[0]["status"] == "expired"
    assert any(n["payload"]["title"] == "TBA proposal expired" for n in db.get_notifications(ids["maya"]))


def test_level_rule():
    assert matching.level_compatible(3, 3, 3)
    assert matching.level_compatible(2, 3, 3)       # higher partner's level
    assert not matching.level_compatible(1, 2, 4)   # neither at event level and not within one of it
    assert matching.level_compatible(4, 3, 4)
    assert not matching.level_compatible(4, 3, 3)   # nobody dances below their level


def test_heat_conflict_blocks_pairing(world):
    ids, rid = world
    with db.tx() as conn:
        ring = conn.execute("SELECT ring_id FROM rings WHERE comp_id=? LIMIT 1", (ids["lone_star"],)).fetchone()[0]
        start = clock.to_iso(clock.get_now(conn) + timedelta(days=2))
        # Put Silver Smooth Waltz and one of Maya's other events in the same heat time.
        other = conn.execute(
            "SELECT event_id FROM events WHERE comp_id=? AND name='Collegiate Silver Latin Cha Cha'",
            (ids["lone_star"],)).fetchone()[0]
        for ev in (ids["silver_smooth_waltz"], other):
            rnd = conn.execute("INSERT INTO rounds(event_id, name, sequence) VALUES (?, 'Final', 1)", (ev,)).lastrowid
            conn.execute("INSERT INTO heats(round_id, ring_id, heat_number, scheduled_start, duration_min) "
                         "VALUES (?,?,?,?,3)", (rnd, ring, 1, start))
    db.set_dance(rid, other, "partner", partner_profile_id=ids["alex"])
    result = db.run_matching(ids["lone_star"])
    assert not any(b == "Maya" for _, b, *_ in _names(result["proposal_ids"]))
    assert any("heat conflict" in why for _, _, why in result["rejected_pairs"])


def test_scratch_after_match_returns_partner_to_pool(world):
    ids, rid = world
    db.run_matching(ids["lone_star"], auto_accept_except={ids["maya"]})
    p = next(p for p in db.get_proposals(ids["maya"]) if p["status"] == "pending")
    db.respond_to_proposal(p["proposal_id"], ids["maya"], True)
    db.set_dance(rid, ids["silver_smooth_waltz"], None)  # Maya scratches the matched entry
    jordan = db.get_registration_for(ids["jordan"], ids["lone_star"])
    tba = [e for e in db.get_entries(jordan["registration_id"]) if e["event_id"] == ids["silver_smooth_waltz"]]
    assert len(tba) == 1 and tba[0]["mode"] == "tba"
