"""Phase 2: register (pending), eligibility, sign-up modes, pricing, simulated payment."""
import json

import pytest

from core import db
from seed import generate_data

MAYA_LEVELS = {"Latin": "Silver", "Smooth": "Silver", "Rhythm": "Bronze", "Standard": "Silver"}


@pytest.fixture
def world(temp_db):
    ids = generate_data.build()
    rid = db.register(ids["maya"], ids["lone_star"], "follow", "Collegiate", MAYA_LEVELS)
    groups = {g["style"]: g for g in db.list_events(ids["lone_star"], rid)}
    return ids, rid, groups


def row(groups, style, dance):
    return next(r for r in groups[style]["rows"] if r["dance"] == dance)


def test_register_creates_pending_registration_with_id(world):
    ids, rid, _ = world
    reg = db.get_registration(rid)
    assert rid.startswith("LSC-")
    assert reg["status"] == "pending" and reg["levels"] == MAYA_LEVELS
    # Registering again updates the same registration instead of creating a second one.
    assert db.register(ids["maya"], ids["lone_star"], "follow", "Collegiate", MAYA_LEVELS) == rid


def test_eligibility_is_registered_level_only(world):
    ids, rid, groups = world
    assert [g for g in groups] == ["Latin", "Smooth", "Rhythm", "Standard"]
    assert groups["Rhythm"]["level"] == "Bronze"
    assert [r["dance"] for r in groups["Latin"]["rows"]] == ["Cha Cha", "Rumba", "Samba", "Jive", "Paso Doble"]
    conn = db.connect()
    bronze_latin = conn.execute(
        "SELECT event_id FROM events WHERE comp_id=? AND name='Collegiate Bronze Latin Cha Cha'",
        (ids["lone_star"],)).fetchone()[0]
    conn.close()
    with pytest.raises(db.EntryError):
        db.add_entry(rid, bronze_latin, "tba")


def test_solo_is_separate_role_specific_event(world):
    ids, rid, groups = world
    jive = row(groups, "Latin", "Jive")
    assert set(jive["solo_events"]) == {"follower"}  # a Follow only sees the followers' event
    db.set_solo(rid, jive["event_id"], jive["solo_event_id"])
    entry = db.entries_by_dance(rid)[jive["event_id"]]
    assert entry["solo"]["my_role"] == "follow" and entry["couple"] is None
    with pytest.raises(db.EntryError):  # solo cannot go into the couples event
        db.add_entry(rid, jive["event_id"], "solo")


def test_partner_entry_fyi_and_status(world):
    ids, rid, groups = world
    for dance in ("Cha Cha", "Rumba"):
        db.set_dance(rid, row(groups, "Latin", dance)["event_id"], "partner", partner_profile_id=ids["alex"])
    entries = db.entries_by_dance(rid)
    cha = entries[row(groups, "Latin", "Cha Cha")["event_id"]]["couple"]
    assert cha["partner_name"] == "Alex R." and cha["status"] == "pending_partner"  # Maya has not paid yet
    conn = db.connect()
    fyi = conn.execute("SELECT payload_json FROM notifications WHERE profile_id=? AND type='partner_fyi' "
                       "AND read_at IS NULL", (ids["alex"],)).fetchall()
    number = conn.execute("SELECT couple_number FROM entries WHERE entry_id=?", (cha["entry_id"],)).fetchone()[0]
    conn.close()
    assert len(fyi) == 1 and "2 events" in json.loads(fyi[0][0])["body"]  # one combined FYI, no acceptance step
    assert number == 214  # couple number = the lead's back number
    db.pay(rid)
    cha = db.entries_by_dance(rid)[row(groups, "Latin", "Cha Cha")["event_id"]]["couple"]
    assert cha["status"] == "confirmed"


def test_partner_rules(world):
    ids, rid, groups = world
    cha = row(groups, "Latin", "Cha Cha")["event_id"]
    with pytest.raises(db.EntryError):
        db.set_dance(rid, cha, "partner", partner_profile_id=None)
    with pytest.raises(db.EntryError):
        db.set_dance(rid, cha, "partner", partner_profile_id=ids["maya"])
    # A couple already entered in Silver Latin Cha Cha: their lead can't also dance it with Maya.
    conn = db.connect()
    taken_lead = conn.execute(
        "SELECT r.profile_id FROM entries e JOIN registrations r ON r.registration_id = e.lead_registration_id "
        "WHERE e.event_id=? AND e.status != 'scratched' AND e.follow_registration_id IS NOT NULL LIMIT 1",
        (cha,)).fetchone()[0]
    conn.close()
    with pytest.raises(db.EntryError, match="already entered"):
        db.set_dance(rid, cha, "partner", partner_profile_id=taken_lead)


def test_unregistered_partner_gets_pending_registration(world):
    ids, rid, groups = world
    conn = db.connect()
    newbie = conn.execute(
        "SELECT profile_id FROM dancer_profiles WHERE is_organizer=0 AND profile_id != ? AND profile_id NOT IN "
        "(SELECT profile_id FROM registrations WHERE comp_id=? AND profile_id IS NOT NULL) LIMIT 1",
        (ids["maya"], ids["lone_star"])).fetchone()[0]
    conn.close()
    db.set_dance(rid, row(groups, "Smooth", "Tango")["event_id"], "partner", partner_profile_id=newbie)
    preg = db.get_registration_for(newbie, ids["lone_star"])
    assert preg["status"] == "pending" and preg["registered_by"] == ids["maya"]
    assert preg["levels"] == {"Smooth": "Silver"}
    conn = db.connect()
    types = [r[0] for r in conn.execute("SELECT type FROM notifications WHERE profile_id=?", (newbie,))]
    conn.close()
    assert "registered_by_other" in types and "partner_fyi" in types
    # Maya pays only for herself; the entry waits on the partner's own payment.
    db.pay(rid)
    tango = db.entries_by_dance(rid)[row(groups, "Smooth", "Tango")["event_id"]]["couple"]
    assert tango["status"] == "pending_partner"
    db.pay(preg["registration_id"])
    tango = db.entries_by_dance(rid)[row(groups, "Smooth", "Tango")["event_id"]]["couple"]
    assert tango["status"] == "confirmed"


def test_tba_goes_to_pool(world):
    ids, rid, groups = world
    waltz = row(groups, "Smooth", "Waltz")["event_id"]
    db.set_dance(rid, waltz, "tba")
    conn = db.connect()
    mine = conn.execute(
        "SELECT p.role, p.status FROM tba_pool p JOIN entries e USING(entry_id) WHERE p.event_id=? "
        "AND e.follow_registration_id=?", (waltz, rid)).fetchall()
    conn.close()
    assert [tuple(p) for p in mine] == [("follow", "waiting")]
    db.set_dance(rid, waltz, None)  # removing withdraws from the pool
    conn = db.connect()
    assert conn.execute("SELECT p.status FROM tba_pool p JOIN entries e USING(entry_id) WHERE p.event_id=? "
                        "AND e.follow_registration_id=?", (waltz, rid)).fetchone()[0] == "withdrawn"
    conn.close()


def test_twenty_events_flat_fee_and_pay(world):
    ids, rid, groups = world
    for style, g in groups.items():
        for r in g["rows"]:
            if style == "Smooth" and r["dance"] == "Waltz":
                db.set_dance(rid, r["event_id"], "tba")
            elif style != "Standard":
                db.set_dance(rid, r["event_id"], "partner", partner_profile_id=ids["alex"])
            if r["solo_event_id"] and style == "Latin" or (style == "Rhythm" and r["dance"] == "Swing"):
                db.set_solo(rid, r["event_id"], r["solo_event_id"])
    price = db.price_order(rid)
    assert len(price["lines"]) == 20
    # One flat registration fee covers every event.
    assert price["total"] == 25 and price["events_total"] == 0 and price["due"] == 25
    order = db.pay(rid)
    assert order["test_mode"] == 1 and order["amount"] == 25 and order["receipt_no"].startswith("TEST-RCPT-")
    assert db.get_registration(rid)["status"] == "paid"
    assert db.price_order(rid)["due"] == 0
    # Adding events after paying costs nothing more, and they confirm right away.
    db.set_solo(rid, row(groups, "Standard", "Waltz")["event_id"], row(groups, "Standard", "Waltz")["solo_event_id"])
    after = db.price_order(rid)
    assert after["due"] == 0 and len(after["lines"]) == 21


def test_level_change_blocked_while_entries_exist(world):
    ids, rid, groups = world
    db.set_dance(rid, row(groups, "Latin", "Cha Cha")["event_id"], "partner", partner_profile_id=ids["alex"])
    with pytest.raises(db.EntryError, match="Latin"):
        db.register(ids["maya"], ids["lone_star"], "follow", "Collegiate", {**MAYA_LEVELS, "Latin": "Gold"})
    db.register(ids["maya"], ids["lone_star"], "follow", "Collegiate", {**MAYA_LEVELS, "Rhythm": "Silver"})
    assert db.get_registration(rid)["levels"]["Rhythm"] == "Silver"


def test_two_adjacent_levels_in_a_style(world):
    ids, rid, _ = world
    db.register(ids["maya"], ids["lone_star"], "follow", "Collegiate", {**MAYA_LEVELS, "Latin": ["Silver", "Gold"]})
    groups = db.list_events(ids["lone_star"], rid)
    latin = [g for g in groups if g["style"] == "Latin"]
    assert [(g["level"], g["label"]) for g in latin] == [("Silver", "Silver Latin"), ("Gold", "Gold Latin")]
    assert [g["label"] for g in groups if g["style"] == "Smooth"] == ["Smooth"]
    gold_cha = next(r for r in latin[1]["rows"] if r["dance"] == "Cha Cha")["event_id"]
    db.set_dance(rid, gold_cha, "tba")  # Gold Latin is now eligible
    assert db.get_registration(rid)["levels"]["Latin"] == ["Silver", "Gold"]
    # Levels must be adjacent, and a level with entries can't be dropped.
    with pytest.raises(db.EntryError, match="next to"):
        db.register(ids["maya"], ids["lone_star"], "follow", "Collegiate", {**MAYA_LEVELS, "Latin": ["Bronze", "Gold"]})
    with pytest.raises(db.EntryError, match="Gold Latin"):
        db.register(ids["maya"], ids["lone_star"], "follow", "Collegiate", MAYA_LEVELS)
