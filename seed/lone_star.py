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
LEVEL_WEIGHTS = {"Newcomer": 18, "Bronze": 30, "Silver": 25, "Gold": 15, "Novice": 6, "Pre-Champ": 4, "Championship": 2}
MAYA_LEVELS = {"Latin": "Silver", "Smooth": "Silver", "Rhythm": "Bronze", "Standard": "Silver"}
ALEX_LEVELS = {"Latin": "Silver", "Smooth": "Silver", "Rhythm": "Bronze", "Standard": "Silver"}
JORDAN_LEVELS = {"Latin": "Bronze", "Smooth": "Silver"}
SILVER_CHA_CHA_OTHERS = 14
SILVER_SMOOTH_OTHERS = 12  # Silver Smooth Foxtrot gets a quarterfinal once Maya and Alex enter
SOLO_SHARE = 0.45          # share of seeded dancers who also enter Solo Proficiency events


LEVEL_ORDER = list(LEVEL_WEIGHTS)
ALL_FOUR_SHARE = 0.75   # most collegiate dancers enter all four core styles


def _random_levels(rnd: random.Random, k: int | None = None) -> dict:
    """One level per style; most dancers do all four core styles, the rest three."""
    n = k or (4 if rnd.random() < ALL_FOUR_SHARE else 3)
    styles = [s for s in CORE_STYLES if s in rnd.sample(CORE_STYLES, n)]
    return {s: rnd.choices(LEVEL_ORDER, weights=list(LEVEL_WEIGHTS.values()))[0] for s in styles}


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


def set_default_levels(conn, rnd: random.Random, ids: dict, couples_now=None, careers=None) -> None:
    """Every dancer gets default levels (Register step 1 prefill): this season's couple levels when they
    have a partner, else their career level, else random."""
    from seed.careers import LEVELS as CAREER_LEVELS
    from seed.personas import PERSONAS

    now = {}
    for c in couples_now or []:
        lv = {s: v for s, v in c.levels.items()}
        now[c.lead], now[c.follow] = lv, lv
    for k, p in PERSONAS.items():
        now[ids[k]] = now[ids[f"{k}_partner"]] = p["seasons"].get(0, p["lone_star"])
    for (pid,) in conn.execute("SELECT profile_id FROM dancer_profiles WHERE is_organizer=0").fetchall():
        levels = {ids["maya"]: MAYA_LEVELS, ids["alex"]: ALEX_LEVELS, ids["jordan"]: JORDAN_LEVELS}.get(pid) or now.get(pid)
        if levels is None and careers and pid in careers:
            c = careers[pid]
            levels = {s: CAREER_LEVELS[c.rank(s, 0) - 1] for s in c.styles if c.rank(s, 0)}
        conn.execute("UPDATE dancer_profiles SET default_levels_json=? WHERE profile_id=?",
                     (json.dumps(levels or _random_levels(rnd)), pid))


def _register_paid(conn, pid: int, comp_id: int, role: str, levels: dict) -> str:
    rid = reg.register(conn, pid, comp_id, role, "Collegiate", levels, check_open=False)
    conn.execute("UPDATE dancer_profiles SET default_levels_json=? WHERE profile_id=?", (json.dumps(levels), pid))
    return rid


def _choose_couples(rnd: random.Random, couples, exclude: set[int], total: int = 56) -> list[tuple[int, int, dict]]:
    """This season's couples who attend Lone Star, at their career levels (core styles only), with the
    worked fields fixed: exactly 14 other couples in Silver Latin, at least 12 in Silver Smooth."""
    def core(levels):
        return {s: v for s, v in levels.items() if s in CORE_STYLES}

    cands = [(c.lead, c.follow, core(c.levels)) for c in couples if not ({c.lead, c.follow} & exclude) and core(c.levels)]
    rnd.shuffle(cands)
    silver = [c for c in cands if "Silver" in reg.level_list(c[2], "Latin")]
    others = [c for c in cands if "Silver" not in reg.level_list(c[2], "Latin")]
    while len(silver) < SILVER_CHA_CHA_OTHERS and others:  # move up a Bronze/Gold Latin couple if needed
        lead, follow, lv = others.pop()
        silver.append((lead, follow, {**lv, "Latin": "Silver"}))
    chosen = [(l, f, {**lv, "Latin": "Silver"}) for l, f, lv in silver[:SILVER_CHA_CHA_OTHERS]]
    smooth = [c for c in others if "Silver" in reg.level_list(c[2], "Smooth")]
    rest = [c for c in others if c not in smooth]
    while len(smooth) < SILVER_SMOOTH_OTHERS and rest:
        lead, follow, lv = rest.pop()
        smooth.append((lead, follow, {**lv, "Smooth": "Silver"}))
    chosen += smooth[:SILVER_SMOOTH_OTHERS]
    chosen += rest[: max(0, total - len(chosen))]
    return chosen


def seed_lone_star(conn, rnd: random.Random, ids: dict, couples_now=None) -> dict:
    from seed.personas import PERSONAS

    comp_id = ids["lone_star"]
    out = {}
    personas = {ids[k] for k in PERSONAS} | {ids[f"{k}_partner"] for k in PERSONAS}

    # Alex first so he can take back number 214.
    alex_rid = _register_paid(conn, ids["alex"], comp_id, "lead", ALEX_LEVELS)
    conn.execute("UPDATE registrations SET back_number=214 WHERE registration_id=?", (alex_rid,))
    jordan_rid = _register_paid(conn, ids["jordan"], comp_id, "lead", JORDAN_LEVELS)
    out.update(alex_rid=alex_rid, jordan_rid=jordan_rid)

    picked = _choose_couples(rnd, couples_now or [], exclude={ids["maya"], ids["alex"], ids["jordan"]} | personas)
    regs: dict[int, str] = {}
    for lead, follow, levels in picked:
        lrid = _register_paid(conn, lead, comp_id, "lead", levels)
        frid = _register_paid(conn, follow, comp_id, "follow", levels)
        regs[lead], regs[follow] = lrid, frid
        # Collegiate norm: a couple dancing a style at a level enters every dance offered at that level.
        for group in reg.list_events(conn, comp_id, lrid):
            for row in group["rows"]:
                reg.add_entry(conn, lrid, row["event_id"], "partner", frid, role="lead", notify_partner=False)

    # Demo personas 1, 3 and 4 are registered too (persona 4 only for Solo Proficiency: no CW/NC here).
    for key, p in PERSONAS.items():
        me, partner = ids[key], ids[f"{key}_partner"]
        solo_only = set(p.get("solo_only", []))
        couple_levels = {s: v for s, v in p["lone_star"].items() if s not in solo_only}
        solo_levels = {s: v for s, v in p["lone_star"].items() if s in solo_only}
        if couple_levels:
            lead, follow = (partner, me) if p["role"] == "follow" else (me, partner)
            lrid = _register_paid(conn, lead, comp_id, "lead", couple_levels)
            frid = _register_paid(conn, follow, comp_id, "follow", couple_levels)
            regs[lead], regs[follow] = lrid, frid
            for group in reg.list_events(conn, comp_id, lrid):
                for row in group["rows"]:
                    reg.add_entry(conn, lrid, row["event_id"], "partner", frid, role="lead", notify_partner=False)
        if solo_levels:
            rid = _register_paid(conn, me, comp_id, p["role"], solo_levels)
            for group in reg.list_events(conn, comp_id, rid):
                for row in group["rows"][:2]:
                    if row["solo_event_id"]:
                        reg.add_entry(conn, rid, row["solo_event_id"], "solo")
            regs[me] = rid

    # Some dancers also enter Solo Proficiency events (separate, role-specific events).
    for pid, rid in regs.items():
        if pid in personas or rnd.random() >= SOLO_SHARE:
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
