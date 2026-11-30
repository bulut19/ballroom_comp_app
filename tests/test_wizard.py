"""Phase 6: Setup Wizard persistence and publishing; create account."""
from datetime import date, timedelta

import pytest

from core import db
from seed import generate_data


@pytest.fixture
def ids(temp_db):
    return generate_data.build()


def _basics(**over):
    t = date.today()
    b = dict(name="Bayou Spring Collegiate", host_school_id=1, venue="Union Ballroom", city="Baton Rouge", state="la",
             start_date=t + timedelta(days=40), days=1, registration_open=t, registration_close=t + timedelta(days=35),
             tba_deadline=t + timedelta(days=38), registration_fee=20, event_fee=9, late_fee=5, hero_image="stage.jpg",
             rings=["Main Floor", "Side Floor"])
    b.update(over)
    return b


def _full(cid):
    matrix = {"Latin": {"Bronze": ["Cha Cha", "Rumba"], "Silver": ["Cha Cha", "Rumba", "Samba", "Jive"]},
              "Smooth": {"Silver": ["Waltz", "Tango"]}, "Night Club": {"Bronze": ["Salsa", "Bachata"]}}
    db.save_style_level_matrix(cid, matrix)
    db.save_schedule(cid, {"day_start": "09:00", "lunch": "12:30", "lunch_min": 30, "heat_min": 3.0,
                           "style_rings": db.wizard_suggest_rings(cid)})
    db.save_judges_rules(cid, ["Ada One", "Ben Two", "Cy Three"], {"venue": "Lot B.", "rules": "Collegiate rules."})
    return matrix


def test_draft_hidden_until_published(ids):
    cid = db.create_comp(_basics())
    assert cid not in [c["comp_id"] for c in db.list_comps()]
    _full(cid)
    db.publish_comp(cid)
    comp = next(c for c in db.list_comps(status="upcoming") if c["comp_id"] == cid)
    assert comp["styles"] == ["Latin", "Smooth", "Night Club"] and comp["badge"] == "Registration Open"
    assert comp["state"] == "LA"


def test_matrix_creates_chosen_events_and_solos(ids):
    cid = db.create_comp(_basics())
    r = db.save_style_level_matrix(cid, {"Latin": {"Silver": ["Cha Cha", "Rumba"]}, "Country Western": {"Bronze": ["Two Step"]}})
    assert r == {"styles": 2, "couples_events": 3, "solo_events": 4}  # solos only for core styles, both roles
    events = {e["level"] + " " + e["style"]: e for e in db.list_comp_events(cid)}
    assert events["Silver Latin"]["dances"] == "Cha Cha, Rumba"
    assert "Bronze Country Western" in events
    # Re-saving removes what was dropped.
    db.save_style_level_matrix(cid, {"Latin": {"Silver": ["Cha Cha"]}}, solo=False)
    assert [(e["style"], e["n"]) for e in db.list_comp_events(cid)] == [("Latin", 1)]


def test_matrix_validation_and_templates(ids):
    cid = db.create_comp(_basics())
    with pytest.raises(db.WizardError):
        db.save_style_level_matrix(cid, {})
    with pytest.raises(db.WizardError):
        db.save_style_level_matrix(cid, {"Latin": {"Silver": ["Waltz"]}})
    t4 = db.wizard_template("collegiate4")
    assert list(t4) == ["Latin", "Smooth", "Rhythm", "Standard"]
    assert t4["Latin"]["Silver"] == ["Cha Cha", "Rumba", "Samba", "Jive", "Paso Doble"]
    assert t4["Latin"]["Newcomer"] == ["Cha Cha", "Rumba"]
    copied = db.wizard_matrix(ids["lone_star"])
    assert "Country Western" not in copied and copied["Latin"]["Bronze"] == ["Cha Cha", "Rumba", "Samba", "Jive", "Paso Doble"]


def test_publish_requires_all_steps(ids):
    cid = db.create_comp(_basics())
    with pytest.raises(db.WizardError, match="Styles"):
        db.publish_comp(cid)
    db.save_style_level_matrix(cid, {"Latin": {"Silver": ["Cha Cha"]}})
    with pytest.raises(db.WizardError, match="Schedule"):
        db.publish_comp(cid)


def test_basics_validation(ids):
    t = date.today()
    with pytest.raises(db.WizardError):
        db.create_comp(_basics(registration_close=t + timedelta(days=50)))  # closes after the comp starts
    with pytest.raises(db.WizardError):
        db.create_comp(_basics(rings=[]))
    with pytest.raises(db.WizardError):
        db.save_judges_rules(db.create_comp(_basics()), ["Only One", "Two"], {"venue": "x", "rules": "y"})


def test_dancers_can_register_and_heat_list_follows_plan(ids):
    cid = db.create_comp(_basics())
    _full(cid)
    db.publish_comp(cid)
    rid = db.register(ids["maya"], cid, "follow", "Collegiate", {"Latin": "Silver", "Night Club": "Bronze"})
    groups = {g["style"]: [r["dance"] for r in g["rows"]] for g in db.list_events(cid, rid)}
    assert groups == {"Latin": ["Cha Cha", "Rumba", "Samba", "Jive"], "Night Club": ["Salsa", "Bachata"]}
    db.set_dance(rid, db.list_events(cid, rid)[0]["rows"][0]["event_id"], "partner", partner_profile_id=ids["alex"])
    with db.tx() as conn:
        from core import schedule
        built = schedule.build_schedule(conn, cid)
    assert built["built"] and built["heats"] >= 1
    plan = db.wizard_plan(cid)
    sched = db.get_schedule(comp_id=cid)
    heat = next(i for i in sched["items"] if i["kind"] == "heat")
    assert heat["ring"] == plan["style_rings"]["Latin"] and heat["scheduled"].strftime("%H:%M") == "09:00"


def test_create_account_verifies_school_by_email(ids):
    acct = db.create_account("Riley", "Moreno", "riley.moreno@rice.example", "lead", {"Latin": "Bronze"})
    me = db.get_dancer(acct["profile_id"])
    assert me["school"] == "Rice University" and me["account_code"] == acct["account_code"]
    assert db.find_partner(acct["account_code"])[0]["profile_id"] == acct["profile_id"]
    with pytest.raises(db.AccountError):
        db.create_account("A", "B", "someone@gmail.com", "lead")
    with pytest.raises(db.AccountError):
        db.create_account("Riley", "Moreno", "riley.moreno@rice.example", "lead")
