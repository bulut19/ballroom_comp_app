"""Stage A state for the live comp (Lone Star): other dancers are already registered and
paid with entries; Maya is not registered yet. Uses core.registration so seeded rows
follow the same rules as the app (eligibility, numbering, pricing).

Targets (PROJECT-NOTES section 6):
- Alex Rivera (UT Austin, Lead) registered, back number 214, free for Maya's Latin/Smooth/Rhythm.
- Jordan Lee (Rice, Lead) registered, in the TBA pool for Silver Smooth Waltz.
- 14 other couples in Silver Latin Cha Cha, so the field is 15 once Maya and Alex enter.
"""
from __future__ import annotations

import json
import random

from core import registration as reg

CORE_STYLES = ["Latin", "Smooth", "Rhythm", "Standard"]
LEVEL_WEIGHTS = {"Newcomer": 18, "Bronze": 30, "Silver": 25, "Gold": 17, "Open": 10}
MAYA_LEVELS = {"Latin": "Silver", "Smooth": "Silver", "Rhythm": "Bronze", "Standard": "Silver"}
ALEX_LEVELS = {"Latin": "Silver", "Smooth": "Silver", "Rhythm": "Bronze", "Standard": "Silver"}
JORDAN_LEVELS = {"Latin": "Bronze", "Smooth": "Silver"}
SILVER_CHA_CHA_OTHERS = 14
SILVER_SMOOTH_OTHERS = 12  # Silver Smooth Foxtrot gets a quarterfinal once Maya and Alex enter
SOLO_SHARE = 0.45          # share of seeded dancers who also enter Solo Proficiency events


LEVEL_ORDER = list(LEVEL_WEIGHTS)
ALL_FOUR_SHARE = 0.75   # most collegiate dancers enter all four core styles
TWO_LEVEL_SHARE = 0.25  # some also dance one adjacent level in a style


def _random_levels(rnd: random.Random, k: int | None = None) -> dict:
    """One level per style; most dancers do all four core styles, the rest three."""
    n = k or (4 if rnd.random() < ALL_FOUR_SHARE else 3)
    styles = [s for s in CORE_STYLES if s in rnd.sample(CORE_STYLES, n)]
    return {s: rnd.choices(LEVEL_ORDER, weights=list(LEVEL_WEIGHTS.values()))[0] for s in styles}


def _add_second_level(rnd: random.Random, levels: dict, avoid: dict) -> dict:
    """Sometimes add an adjacent level in one style (never one listed in `avoid`, e.g. Latin: Silver)."""
    if rnd.random() >= TWO_LEVEL_SHARE or not levels:
        return levels
    style = rnd.choice(list(levels))
    i = LEVEL_ORDER.index(levels[style])
    options = [LEVEL_ORDER[j] for j in (i - 1, i + 1) if 0 <= j < len(LEVEL_ORDER)
               and LEVEL_ORDER[j] not in avoid.get(style, ())]
    if options:
        levels = {**levels, style: sorted([levels[style], rnd.choice(options)], key=LEVEL_ORDER.index)}
    return levels


# Extra dancers who wait in the TBA pool at Lone Star.
# (first, last, school, role, style, level, dance, requested days ago)
# Silver Smooth Waltz: Rowan (UT, lead) asks first, then the Rice follows, then Jordan (Rice, lead, 3 days ago).
#   Matching: Rowan takes Lucia (cross-school). Jordan can't take Noor (same school) and waits for a
#   cross-school follow: Maya, once she enters TBA. Noor is waitlisted (more follows than leads).
# Bronze Latin Cha Cha: one lead, two follows -> one proposal, one waitlisted.
POOL = [
    ("Rowan", "Ashby", "UT Austin", "lead", "Smooth", "Silver", "Waltz", 5),
    ("Lucia", "Brennan", "Rice University", "follow", "Smooth", "Silver", "Waltz", 4),
    ("Noor", "Whitfield", "Rice University", "follow", "Smooth", "Silver", "Waltz", 2),
    ("Declan", "Moss", "Texas A&M", "lead", "Latin", "Bronze", "Cha Cha", 3),
    ("Ivy", "Sandoval", "Baylor University", "follow", "Latin", "Bronze", "Cha Cha", 2),
    ("Maren", "Okoye", "University of Houston", "follow", "Latin", "Bronze", "Cha Cha", 1),
]


def _seed_pool(conn, comp_id: int) -> list[str]:
    rids = []
    for first, last, school, role, style, level, dance, days in POOL:
        sid, domain, city, state = conn.execute(
            "SELECT school_id, email_domain, city, state FROM schools WHERE name=?", (school,)).fetchone()
        code = f"{first[0]}{last[0]}-{7000 + len(rids)}"
        pid = conn.execute(
            "INSERT INTO dancer_profiles(account_code, first_name, last_name, email, school_id, role_pref, city, state,"
            " default_levels_json, source_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (code, first, last, f"{first}.{last}@{domain}".lower(), sid, role, city, state,
             json.dumps({style: level}), code)).lastrowid
        rid = reg.register(conn, pid, comp_id, role, "Collegiate", {style: level}, check_open=False)
        event_id = next(r["event_id"] for g in reg.list_events(conn, comp_id, rid) if g["style"] == style
                        for r in g["rows"] if r["dance"] == dance)
        entry_id = reg.add_entry(conn, rid, event_id, "tba", role=role)
        conn.execute("UPDATE tba_pool SET requested_at=strftime('%Y-%m-%dT%H:%M:%S', requested_at, ?) WHERE entry_id=?",
                     (f"-{days} days", entry_id))
        rids.append(rid)
    return rids


def set_default_levels(conn, rnd: random.Random, ids: dict) -> None:
    """Every dancer gets default levels (Register step 1 prefill)."""
    for (pid,) in conn.execute("SELECT profile_id FROM dancer_profiles WHERE is_organizer=0").fetchall():
        levels = {ids["maya"]: MAYA_LEVELS, ids["alex"]: ALEX_LEVELS, ids["jordan"]: JORDAN_LEVELS}.get(pid)
        conn.execute("UPDATE dancer_profiles SET default_levels_json=? WHERE profile_id=?",
                     (json.dumps(levels or _random_levels(rnd)), pid))


def _pair_couples(conn, rnd: random.Random, exclude: set[int]) -> list[tuple[int, int]]:
    """(lead, follow) couples, mostly same school, from dancers not in `exclude`."""
    rows = conn.execute(
        "SELECT profile_id, school_id, role_pref FROM dancer_profiles WHERE is_organizer=0 ORDER BY profile_id"
    ).fetchall()
    by_school: dict[int, dict[str, list[int]]] = {}
    for pid, school, role in rows:
        if pid in exclude:
            continue
        by_school.setdefault(school, {"lead": [], "follow": [], "both": []})[role].append(pid)
    couples, spare_leads, spare_follows = [], [], []
    for pools in by_school.values():
        leads, follows, both = pools["lead"][:], pools["follow"][:], pools["both"][:]
        rnd.shuffle(leads), rnd.shuffle(follows)
        while both:  # 'both' dancers fill the short side
            (leads if len(leads) < len(follows) else follows).append(both.pop())
        while leads and follows:
            couples.append((leads.pop(), follows.pop()))
        spare_leads += leads
        spare_follows += follows
    rnd.shuffle(spare_leads), rnd.shuffle(spare_follows)
    while spare_leads and spare_follows:  # a few cross-school couples
        couples.append((spare_leads.pop(), spare_follows.pop()))
    return couples


def _register_paid(conn, pid: int, comp_id: int, role: str, levels: dict) -> str:
    rid = reg.register(conn, pid, comp_id, role, "Collegiate", levels, check_open=False)
    conn.execute("UPDATE dancer_profiles SET default_levels_json=? WHERE profile_id=?", (json.dumps(levels), pid))
    return rid


def seed_lone_star(conn, rnd: random.Random, ids: dict) -> dict:
    comp_id = ids["lone_star"]
    out = {}

    # Alex first so he can take back number 214.
    alex_rid = _register_paid(conn, ids["alex"], comp_id, "lead", ALEX_LEVELS)
    conn.execute("UPDATE registrations SET back_number=214 WHERE registration_id=?", (alex_rid,))
    jordan_rid = _register_paid(conn, ids["jordan"], comp_id, "lead", JORDAN_LEVELS)
    out.update(alex_rid=alex_rid, jordan_rid=jordan_rid)

    couples = _pair_couples(conn, rnd, exclude={ids["maya"], ids["alex"], ids["jordan"]})
    couples = couples[:56]
    regs: dict[int, str] = {}
    for i, (lead, follow) in enumerate(couples):
        levels = _random_levels(rnd)
        if i < SILVER_CHA_CHA_OTHERS:
            levels["Latin"] = "Silver"
        elif levels.get("Latin") == "Silver":
            levels["Latin"] = rnd.choice(["Bronze", "Gold"])
        silver_smooth = SILVER_CHA_CHA_OTHERS <= i < SILVER_CHA_CHA_OTHERS + SILVER_SMOOTH_OTHERS
        if silver_smooth:
            levels["Smooth"] = "Silver"
        # Keep the worked Silver Latin field exact: only the first 14 couples dance Silver Latin.
        levels = _add_second_level(rnd, levels, avoid={"Latin": ("Silver",)} if i >= SILVER_CHA_CHA_OTHERS else
                                   {"Latin": LEVEL_ORDER})
        lrid = _register_paid(conn, lead, comp_id, "lead", levels)
        frid = _register_paid(conn, follow, comp_id, "follow", levels)
        regs[lead], regs[follow] = lrid, frid
        # Collegiate norm: a couple dancing a style at a level enters every dance offered at that level.
        for group in reg.list_events(conn, comp_id, lrid):
            for row in group["rows"]:
                reg.add_entry(conn, lrid, row["event_id"], "partner", frid, role="lead", notify_partner=False)

    # Some dancers also enter Solo Proficiency events (separate, role-specific events).
    for pid, rid in regs.items():
        if rnd.random() >= SOLO_SHARE:
            continue
        solos = [r["solo_event_id"] for g in reg.list_events(conn, comp_id, rid) for r in g["rows"] if r["solo_event_id"]]
        for ev in rnd.sample(solos, min(len(solos), rnd.randint(1, 3))):
            reg.add_entry(conn, rid, ev, "solo")

    # Alex dances some Silver Standard with a UT Austin follow; Latin/Smooth/Rhythm stay open for Maya.
    ut_follow = conn.execute(
        "SELECT r.registration_id FROM registrations r JOIN dancer_profiles d USING(profile_id) "
        "JOIN schools s ON s.school_id = d.school_id WHERE r.comp_id=? AND r.role='follow' AND s.name='UT Austin' "
        "AND d.profile_id != ? ORDER BY d.profile_id LIMIT 1", (comp_id, ids["maya"])).fetchone()
    if ut_follow:
        conn.execute("UPDATE registrations SET levels_json=json_set(levels_json, '$.Standard', 'Silver') "
                     "WHERE registration_id=?", (ut_follow[0],))
        for group in reg.list_events(conn, comp_id, alex_rid):
            if group["style"] == "Standard":
                for row in group["rows"][:2]:
                    try:
                        reg.add_entry(conn, alex_rid, row["event_id"], "partner", ut_follow[0], role="lead",
                                      notify_partner=False)
                    except reg.EntryError:
                        pass

    # Jordan Lee waits in the TBA pool for Silver Smooth Waltz (matched in phase 3).
    for group in reg.list_events(conn, comp_id, jordan_rid):
        if group["style"] == "Smooth":
            waltz = next(r for r in group["rows"] if r["dance"] == "Waltz")
            out["silver_smooth_waltz"] = waltz["event_id"]
            reg.add_entry(conn, jordan_rid, waltz["event_id"], "tba", role="lead")

    # The rest of the TBA pool (see POOL): same-school traps and a lead/follow imbalance.
    pool_regs = _seed_pool(conn, comp_id)
    conn.execute("UPDATE tba_pool SET requested_at=strftime('%Y-%m-%dT%H:%M:%S', requested_at, '-3 days') WHERE entry_id IN "
                 "(SELECT entry_id FROM entries WHERE lead_registration_id=?)", (jordan_rid,))

    # Everyone seeded here has paid (test mode).
    for rid in [alex_rid, jordan_rid, *regs.values(), *pool_regs]:
        reg.pay(conn, rid)
    # Seeded confirmations are background noise; keep them read so the inbox demo stays clean.
    conn.execute("UPDATE notifications SET read_at=created_at")
    out["registered"] = len(regs) + 2
    return out
