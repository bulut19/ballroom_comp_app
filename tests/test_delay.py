"""Phase 4: schedule, delay tiers, ETAs and alerts (BUILD_PLAN section 9)."""
from datetime import timedelta

import pytest

from core import db
from seed import generate_data


@pytest.fixture
def live(temp_db):
    ids = generate_data.build()
    first = db.start_next_heat(ids["lone_star"])  # stage A -> B, heat 45 ends, 46 starts
    rid = db.get_registration_for(ids["maya"], ids["lone_star"])["registration_id"]
    return ids, rid, first


def _heats(ids, rid):
    return db.get_schedule(registration_id=rid, comp_id=ids["lone_star"])


def _alerts(pid, kind):
    return [n for n in db.get_notifications(pid) if n["type"] == kind]


def test_schedule_anchors_and_stage(live):
    ids, rid, first = live
    assert db.get_stage() == "B"
    assert first["ended"] == 45 and first["started"] == 46
    items = {i["heat_number"]: i for i in _heats(ids, rid)["items"] if i["kind"] == "heat" and i["ring"] == "Floor A"}
    assert (items[45]["label"], items[45]["scheduled"].strftime("%H:%M"), items[45]["status"]) == \
        ("Silver Latin · Rumba", "10:52", "ended")
    assert (items[47]["label"], items[47]["scheduled"].strftime("%H:%M")) == ("Silver Latin · Cha Cha", "11:06")
    assert (items[61]["label"], items[61]["scheduled"].strftime("%H:%M")) == ("Silver Smooth · Waltz", "12:10")
    breaks = [i for i in _heats(ids, rid)["items"] if i["kind"] == "break" and i["ring"] == "Floor A"]
    assert breaks[0]["scheduled"].strftime("%H:%M") == "13:35" and breaks[0]["duration_min"] == 30


def test_no_dancer_in_two_overlapping_heats(live):
    ids, rid, _ = live
    mine = [i for i in _heats(ids, rid)["items"] if i.get("mine")]
    for a in mine:
        for b in mine:
            if a is b or a["ring"] == b["ring"]:
                continue
            assert not (a["scheduled"] < b["scheduled"] + timedelta(minutes=b["duration_min"])
                        and b["scheduled"] < a["scheduled"] + timedelta(minutes=a["duration_min"]))


def test_confirmed_delay_moves_eta_to_1118(live):
    ids, rid, _ = live
    nxt = _heats(ids, rid)["next"]
    assert (nxt["heat_number"], nxt["eta"].strftime("%H:%M"), nxt["tier"]) == (47, "11:06", "confirmed")
    db.add_delay(ids["lone_star"], minutes=12)
    nxt = _heats(ids, rid)["next"]
    assert (nxt["eta"].strftime("%H:%M"), nxt["tier"], round(nxt["offset"])) == ("11:18", "confirmed", 12)
    delay_alerts = _alerts(ids["maya"], "schedule_delay")
    assert len(delay_alerts) == 1 and "11:18 AM" in delay_alerts[0]["payload"]["body"]
    assert "confirmed" in delay_alerts[0]["payload"]["body"]


def test_breaks_absorb_delay(live):
    ids, rid, _ = live
    db.add_delay(ids["lone_star"], minutes=12)
    items = [i for i in _heats(ids, rid)["items"] if i["kind"] == "heat" and i["ring"] == "Floor A"]
    before = next(i for i in items if i["heat_number"] == 61)
    after = next(i for i in items if i["scheduled"].strftime("%H:%M") >= "14:05")
    assert round(before["offset"]) == 12
    assert after["eta"] == after["scheduled"]  # 30-minute lunch absorbs a 12-minute delay


def test_small_shift_does_not_alert_but_ten_plus_does(live):
    ids, rid, _ = live
    db.add_delay(ids["lone_star"], minutes=6)
    assert not _alerts(ids["maya"], "schedule_delay")
    db.add_delay(ids["lone_star"], minutes=5)  # total 11 since last alert -> alert
    assert len(_alerts(ids["maya"], "schedule_delay")) == 1
    db.add_delay(ids["lone_star"], minutes=3)  # +3 since the last alert -> no new alert
    assert len(_alerts(ids["maya"], "schedule_delay")) == 1


def test_on_deck_alert_once_per_threshold(live):
    ids, rid, _ = live
    on_deck = _alerts(ids["maya"], "on_deck")
    assert len(on_deck) == 1 and "1 heat away" in on_deck[0]["payload"]["body"] and "Floor A" in on_deck[0]["payload"]["body"]
    db.add_delay(ids["lone_star"], minutes=2)
    assert len(_alerts(ids["maya"], "on_deck")) == 1


def test_scheduled_tier_never_claims_live(live):
    ids, rid, _ = live
    floor_b = next(r for r in db.live_summary(ids["lone_star"]) if r["ring"] == "Floor B")
    assert floor_b["tier"] == "scheduled"
    items = [i for i in _heats(ids, rid)["items"] if i["kind"] == "heat" and i["ring"] == "Floor B"]
    assert all(i["eta"] == i["scheduled"] and i["tier"] == "scheduled" for i in items)


def test_results_late_twice_makes_likely_and_direct_signal_wins(live):
    ids, rid, _ = live
    r1 = db.simulate_results_late(ids["lone_star"])
    assert r1["tier"] == "scheduled"  # one late post is not enough
    r2 = db.simulate_results_late(ids["lone_star"])
    assert r2["tier"] == "likely" and r2["offset"] == 8
    floor_b = next(r for r in db.live_summary(ids["lone_star"]) if r["ring"] == "Floor B")
    db.start_next_heat(ids["lone_star"], ring_id=floor_b["ring_id"])  # organizer tap on Floor B
    floor_b = next(r for r in db.live_summary(ids["lone_star"]) if r["ring"] == "Floor B")
    assert floor_b["tier"] == "confirmed"


def test_start_next_heat_after_delay_starts_late_and_logs_both(live):
    ids, rid, _ = live
    db.add_delay(ids["lone_star"], minutes=12)
    r = db.start_next_heat(ids["lone_star"])
    assert r["started"] == 47 and r["at"].strftime("%H:%M") == "11:18"
    conn = db.connect()
    logs = conn.execute("SELECT status FROM heat_status_log WHERE source='organizer' ORDER BY log_id").fetchall()
    conn.close()
    assert [l[0] for l in logs][-2:] == ["ended", "started"]


def test_persona_entries_created_when_demo_skips_signup(live):
    ids, rid, first = live
    assert "registration" in first["added"]
    entries = {e["label"]: e for e in db.get_entries(rid)}
    assert "Silver Latin · Cha Cha" in entries and "Silver Smooth · Foxtrot" in entries
    assert entries["Silver Smooth · Waltz"]["mode"] == "tba"
