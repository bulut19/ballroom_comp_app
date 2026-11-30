"""End-to-end on a temp database (BUILD_PLAN section 9): register, pay, sign up, run matching,
accept, start heats with a delay, post callbacks and finals, check the profile. This is the
demo script (section 10) without the UI."""
from core import db
from seed import generate_data

LEVELS = {"Latin": "Silver", "Smooth": "Silver", "Rhythm": "Bronze", "Standard": "Silver"}


def test_full_demo_flow(temp_db):
    ids = generate_data.build()
    cid, maya, alex, jordan = ids["lone_star"], ids["maya"], ids["alex"], ids["jordan"]

    # 1. Register (pending) and sign up: Cha Cha + Rumba + Foxtrot with Alex, Waltz TBA, one Solo Proficiency.
    rid = db.register(maya, cid, "follow", "Collegiate", LEVELS)
    assert db.get_registration(rid)["status"] == "pending"
    rows = {(g["style"], r["dance"]): r for g in db.list_events(cid, rid) for r in g["rows"]}
    for dance in (("Latin", "Cha Cha"), ("Latin", "Rumba"), ("Smooth", "Foxtrot")):
        db.set_dance(rid, rows[dance]["event_id"], "partner", partner_profile_id=alex)
    db.set_dance(rid, rows[("Smooth", "Waltz")]["event_id"], "tba")
    db.set_solo(rid, rows[("Latin", "Jive")]["event_id"], rows[("Latin", "Jive")]["solo_event_id"])
    price = db.price_order(rid)
    assert price["due"] == 25 and len(price["lines"]) == 5  # one flat fee, all events included

    # 2. Pay (test mode).
    order = db.pay(rid)
    assert order["test_mode"] == 1 and db.get_registration(rid)["status"] == "paid"

    # 3. Cross-school TBA match: Jordan (Rice) auto-accepts, Maya accepts, both notified.
    db.run_matching(cid, auto_accept_except={maya})
    prop = next(p for p in db.get_proposals(maya) if p["status"] == "pending")
    assert (prop["them_name"], prop["them_school"], prop["them_accepted"]) == ("Jordan Lee", "Rice University", 1)
    db.respond_to_proposal(prop["proposal_id"], maya, True)
    assert any(n["type"] == "tba_matched" for n in db.get_notifications(jordan))
    waltz = next(e for e in db.get_entries(rid) if e["label"] == "Silver Smooth · Waltz")
    assert waltz["mode"] == "partner" and waltz["chip"] == "confirmed"

    # 4. Comp day: start heats, add a 12-minute delay; ETA 11:18 Confirmed and an alert.
    db.start_next_heat(cid)
    db.add_delay(cid, minutes=12)
    nxt = db.get_schedule(registration_id=rid)["next"]
    assert (nxt["heat_number"], nxt["eta"].strftime("%H:%M"), nxt["tier"]) == (47, "11:18", "confirmed")
    assert any("11:18 AM" in n["payload"]["body"] for n in db.get_notifications(maya, "heats"))

    # 5. Results: callbacks then finals.
    db.post_callbacks(cid)
    db.post_finals(cid)
    cards = {r["label"]: r for r in db.list_results(maya, cid)}
    assert cards["Silver Latin · Cha Cha"]["text"] == "Final · 3rd of 6 · 7 judges scored"
    assert any("3rd of 6" in n["payload"]["body"] for n in db.get_notifications(maya, "results"))

    # 6. Profile: counters from data. Lone Star entries: 4 couples + 1 solo = 5 (14 earlier this season).
    # The Jive Solo Proficiency is a straight final danced in the morning, so it adds a final too.
    solo = cards["Silver Latin · Jive (Solo)"]
    assert solo["status"] == "final"
    stats = db.get_profile_stats(maya)
    assert (stats["comps"], stats["events"]) == (4, 19)
    assert stats["finals"] == 3 + 1
    assert stats["podiums"] == 1 + (1 if solo["place"] <= 3 else 0)
    assert [p["label"] for p in db.get_chart_points(maya, "Latin", "Silver", "Cha Cha")] == ["5th of 9", "4th of 11", "3rd of 15"]
