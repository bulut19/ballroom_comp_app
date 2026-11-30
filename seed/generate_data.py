"""Build data/ballroom.db from scratch with fake, internally consistent data.

    python -m seed.generate_data

Reference data, schools, dancers, competitions with per-comp config, rings, events,
info pages, judges, Lone Star stage-A registrations and entries, demo state.
Every date is computed from today. Later phases add schedule and results.
"""
from __future__ import annotations

import random
from datetime import date, datetime, time, timedelta

from core import clock, db
from seed import history as history_seed
from seed import lone_star as lone_star_seed
from seed.names import FIRST_NAMES, JUDGE_NAMES, LAST_NAMES, SCHOOLS

RNG_SEED = 286

# ---------------------------------------------------------------------------
# Reference data (SPEC 3.11). Dance tuples: (name, minimum level rank).
# ---------------------------------------------------------------------------
# Collegiate norm: from Bronze up a level offers the style's full dance set (a dancer at Bronze Latin
# usually enters Cha Cha, Rumba, Samba, Jive and Paso Doble); Newcomer offers a shorter set.
STYLES = [
    # name, family, dances
    ("Latin", "international", [("Cha Cha", 1), ("Rumba", 1), ("Samba", 2), ("Jive", 2), ("Paso Doble", 2)]),
    ("Smooth", "american", [("Waltz", 1), ("Tango", 1), ("Foxtrot", 2), ("Viennese Waltz", 2)]),
    ("Rhythm", "american", [("Cha Cha", 1), ("Rumba", 1), ("Swing", 1), ("Bolero", 2), ("Mambo", 2)]),
    ("Standard", "international", [("Waltz", 1), ("Quickstep", 1), ("Tango", 2), ("Foxtrot", 2), ("Viennese Waltz", 2)]),
    ("Country Western", "social", [("Two Step", 1), ("Cha Cha", 1), ("Polka", 1), ("Waltz", 2),
                                   ("East Coast Swing", 2), ("Triple Two", 2)]),
    ("Night Club", "social", [("Nightclub Two-Step", 1), ("Salsa", 1), ("Bachata", 1), ("Merengue", 1),
                              ("Hustle", 2), ("West Coast Swing", 2)]),
]

# Normalized levels. Open stands for the open/championship tiers (Novice, Pre-Champ, Champ).
LEVELS = [("Newcomer", 1), ("Bronze", 2), ("Silver", 3), ("Gold", 4), ("Open", 5)]
SOCIAL_LEVELS = ["Newcomer", "Bronze", "Silver", "Open"]  # CW / Night Club offer fewer tiers
SOLO_LEVELS = ["Bronze", "Silver", "Gold"]                 # Solo Proficiency is syllabus-only

# Raw platform names -> normalized rank (SPEC open question: Intermediate/Advanced >= Silver).
LEVEL_MAP = [
    ("bce", "any", "Newcomer", 1), ("bce", "any", "Bronze", 2), ("bce", "any", "Silver", 3),
    ("bce", "any", "Gold", 4), ("bce", "any", "Novice", 5), ("bce", "any", "Pre-Champ", 5),
    ("bce", "any", "Championship", 5), ("bce", "any", "Open", 5),
    ("o2cm", "any", "Newcomer", 1), ("o2cm", "any", "Beginner", 1), ("o2cm", "any", "Bronze", 2),
    ("o2cm", "any", "Intermediate", 3), ("o2cm", "any", "Silver", 3), ("o2cm", "any", "Advanced", 4),
    ("o2cm", "any", "Gold", 4), ("o2cm", "any", "Novice", 5), ("o2cm", "any", "Pre-Championship", 5),
    ("o2cm", "any", "Championship", 5),
    ("mock", "any", "Newcomer", 1), ("mock", "any", "Bronze", 2), ("mock", "any", "Silver", 3),
    ("mock", "any", "Gold", 4), ("mock", "any", "Open", 5),
]

STANDARD_FOUR = ["Latin", "Smooth", "Rhythm", "Standard"]


def _season_safe_offsets(today: date, wanted: list[int]) -> list[int]:
    """Days-ago offsets for this season's past comps. Kept inside the current season
    (Aug 1 start) so the profile's season counters work whenever the demo is run."""
    season_start, _, _ = clock.season_of(today)
    room = (today - season_start).days - 2
    if room >= max(wanted):
        return wanted
    scale = max(room, len(wanted)) / max(wanted)
    out, used = [], set()
    for w in wanted:
        o = max(1, round(w * scale))
        while o in used:
            o += 1
        used.add(o)
        out.append(o)
    return out


def comp_specs(today: date) -> list[dict]:
    """Competitions, all dated relative to today."""
    hc, au, gc = _season_safe_offsets(today, [36, 64, 85])
    d = lambda n: today + timedelta(days=n)  # noqa: E731
    return [
        dict(key="lone_star", name="Lone Star Collegiate Classic", host="UT Austin",
             venue="Gregory Gymnasium", city="Austin", state="TX", start=d(2), days=1,
             reg_open=d(-30), reg_close=d(1), hero="dancers.jpg", platform="bce",
             styles=STANDARD_FOUR, rings=["Floor A", "Floor B"], fees=(25, 10, 10),
             about="Collegiate ballroom competition for university dancers, featuring Standard, Latin, Smooth and Rhythm.",
             special="Team match and showcase — informational only. These are not sign-up or scored events in the app."),
        dict(key="winter_open", name="Winter Collegiate Open", host="SMU",
             venue="Hilltop Student Center Ballroom", city="Dallas", state="TX", start=d(13), days=2,
             reg_open=d(-20), reg_close=d(10), hero="tower.jpg", platform="o2cm",
             styles=STANDARD_FOUR + ["Country Western", "Night Club"], rings=["Floor A", "Floor B"], fees=(30, 12, 15),
             about="Two-day collegiate comp with all six styles, including Country Western and Night Club.",
             special="Friday social dance and a three-person waltz exhibition — informational only."),
        dict(key="rocky", name="Rocky Mountain Collegiate", host="CU Boulder",
             venue="Flatirons Recreation Center", city="Boulder", state="CO", start=d(56), days=1,
             reg_open=d(2), reg_close=d(50), hero="dancefloor.jpg", platform="bce",
             styles=STANDARD_FOUR + ["Country Western"], rings=["Main Floor"], fees=(25, 10, 10),
             about="Mountain-region collegiate comp with a Country Western division.",
             special="Team match on Saturday evening — informational only."),
        dict(key="hill_country", name="Hill Country Invitational", host="Texas State",
             venue="Strahan Arena Ballroom", city="San Marcos", state="TX", start=d(-hc), days=1,
             reg_open=d(-hc - 40), reg_close=d(-hc - 2), hero="stage.jpg", platform="bce",
             styles=STANDARD_FOUR, rings=["Floor A", "Floor B"], fees=(20, 10, 10),
             about="Fall invitational in the Texas Hill Country.",
             special="Alumni showcase — informational only."),
        dict(key="autumn", name="Autumn DanceSport Classic", host="Texas A&M",
             venue="Rudder Exhibit Hall", city="College Station", state="TX", start=d(-au), days=1,
             reg_open=d(-au - 40), reg_close=d(-au - 2), hero="dancefloor.jpg", platform="o2cm",
             styles=["Latin", "Smooth", "Rhythm", "Standard", "Country Western"], rings=["Floor A", "Floor B"],
             fees=(20, 10, 10), about="Season opener with a Country Western division.",
             special="Fun round: mixed-team jack and jill — informational only."),
        dict(key="gulf_coast", name="Gulf Coast Kickoff", host="Rice University",
             venue="Tudor Fieldhouse", city="Houston", state="TX", start=d(-gc), days=1,
             reg_open=d(-gc - 40), reg_close=d(-gc - 2), hero="tower.jpg", platform="bce",
             styles=["Latin", "Smooth", "Rhythm"], rings=["Main Floor"], fees=(15, 8, 8),
             about="Small early-season comp for newer dancers.",
             special="Newcomer social — informational only."),
        dict(key="bluebonnet", name="Spring Bluebonnet Classic", host="Baylor University",
             venue="McLane Student Life Center", city="Waco", state="TX", start=d(-230), days=1,
             reg_open=d(-270), reg_close=d(-232), hero="stage.jpg", platform="bce",
             styles=STANDARD_FOUR, rings=["Floor A", "Floor B"], fees=(20, 10, 10),
             about="Last season's spring comp.", special="Team match — informational only."),
    ]


def _ts(d: date, hh: int = 0, mm: int = 0, ss: int = 0) -> str:
    return clock.to_iso(datetime.combine(d, time(hh, mm, ss)))


def build(path=None, today: date | None = None) -> dict:
    """Create the database. Returns a dict of key ids (used by tests)."""
    rnd = random.Random(RNG_SEED)
    today = today or clock.real_now().date()
    db.init_db(path, fresh=True)
    ids: dict = {}

    with db.tx(path) as conn:
        # ---- styles, dances, levels ----
        style_ids, dance_ids, dance_min_rank = {}, {}, {}
        for i, (sname, family, dances) in enumerate(STYLES, 1):
            cur = conn.execute("INSERT INTO styles(name, family, sort_order) VALUES (?,?,?)", (sname, family, i))
            style_ids[sname] = cur.lastrowid
            for j, (dname, min_rank) in enumerate(dances, 1):
                cur = conn.execute("INSERT INTO dances(style_id, name, sort_order) VALUES (?,?,?)",
                                   (style_ids[sname], dname, j))
                dance_ids[(sname, dname)] = cur.lastrowid
                dance_min_rank[(sname, dname)] = min_rank
        level_ids, level_rank = {}, {}
        for lname, rank in LEVELS:
            cur = conn.execute("INSERT INTO levels(name, level_rank) VALUES (?,?)", (lname, rank))
            level_ids[lname] = cur.lastrowid
            level_rank[lname] = rank

        def levels_for(sname: str) -> list[str]:
            return SOCIAL_LEVELS if sname in ("Country Western", "Night Club") else [l for l, _ in LEVELS]

        for sname in style_ids:
            for lname in levels_for(sname):
                conn.execute("INSERT INTO style_levels VALUES (?,?)", (style_ids[sname], level_ids[lname]))
        conn.executemany("INSERT INTO level_map VALUES (?,?,?,?)", LEVEL_MAP)

        # ---- schools ----
        school_ids = {}
        for name, abbr, domain, city, state in SCHOOLS:
            cur = conn.execute(
                "INSERT INTO schools(name, abbreviation, email_domain, city, state, source_id) VALUES (?,?,?,?,?,?)",
                (name, abbr, domain, city, state, f"SCH-{abbr}"))
            school_ids[name] = cur.lastrowid
        domain_of = {s[0]: s[2] for s in SCHOOLS}
        city_of = {s[0]: (s[3], s[4]) for s in SCHOOLS}

        # ---- people ----
        used_codes, used_emails = set(), set()

        def add_person(first, last, school, role, code=None, organizer=False):
            initials = (first[0] + last[0]).upper()
            if code is None:
                while True:
                    code = f"{initials}-{rnd.randint(1000, 9999)}"
                    if code not in used_codes:
                        break
            used_codes.add(code)
            base = f"{first}.{last}".lower().replace(" ", "")
            email, n = f"{base}@{domain_of[school]}", 2
            while email in used_emails:
                email, n = f"{base}{n}@{domain_of[school]}", n + 1
            used_emails.add(email)
            city, state = city_of[school]
            cur = conn.execute(
                "INSERT INTO dancer_profiles(account_code, first_name, last_name, email, school_id, role_pref,"
                " city, state, is_organizer, source_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (code, first, last, email, school_ids[school], role, city, state, int(organizer), code))
            return cur.lastrowid

        ids["maya"] = add_person("Maya", "Chen", "UT Austin", "follow", code="MC-4821")
        ids["alex"] = add_person("Alex", "Rivera", "UT Austin", "lead", code="AR-3307")
        ids["jordan"] = add_person("Jordan", "Lee", "Rice University", "lead", code="JL-5190")
        ids["sam"] = add_person("Sam", "Patel", "UT Austin", "both", code="SP-1001", organizer=True)

        # ~116 more dancers, follows outnumber leads (realistic imbalance for TBA).
        used_names = {("Maya", "Chen"), ("Alex", "Rivera"), ("Jordan", "Lee"), ("Sam", "Patel")}
        school_names = [s[0] for s in SCHOOLS]
        weights = [16, 12, 12, 10, 9, 8, 8, 8, 7, 9, 7, 6]  # UT Austin and Rice biggest
        for _ in range(116):
            while True:
                first, last = rnd.choice(FIRST_NAMES), rnd.choice(LAST_NAMES)
                if (first, last) not in used_names:
                    used_names.add((first, last))
                    break
            school = rnd.choices(school_names, weights=weights)[0]
            role = rnd.choices(["follow", "lead", "both"], weights=[55, 37, 8])[0]
            add_person(first, last, school, role)

        # ---- competitions ----
        judge_pool = JUDGE_NAMES[:]
        rnd.shuffle(judge_pool)
        for spec in comp_specs(today):
            start = spec["start"]
            end = start + timedelta(days=spec["days"] - 1)
            reg_fee, ev_fee, late_fee = spec["fees"]
            cur = conn.execute(
                "INSERT INTO competitions(name, host_school_id, venue, city, state, start_date, end_date,"
                " registration_open, registration_close, tba_deadline, status, hero_image, platform,"
                " website_url, about, registration_fee, event_fee, late_fee, source_id)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (spec["name"], school_ids[spec["host"]], spec["venue"], spec["city"], spec["state"],
                 start.isoformat(), end.isoformat(),
                 _ts(spec["reg_open"], 9), _ts(spec["reg_close"], 23, 59, 59),
                 _ts(start - timedelta(days=1), 18),
                 "upcoming",  # display status is always derived from the clock (db.comp_status)
                 spec["hero"], spec["platform"], None, spec["about"], reg_fee, ev_fee, late_fee,
                 f"MOCK-{spec['key'].upper()}"))
            comp_id = cur.lastrowid
            ids[spec["key"]] = comp_id

            for ring in spec["rings"]:
                conn.execute("INSERT INTO rings(comp_id, name) VALUES (?,?)", (comp_id, ring))

            # Styles x levels x dances config, then events from the config.
            for sname in spec["styles"]:
                sid = style_ids[sname]
                conn.execute("INSERT INTO comp_styles VALUES (?,?)", (comp_id, sid))
                for lname in levels_for(sname):
                    lid = level_ids[lname]
                    conn.execute("INSERT INTO comp_levels VALUES (?,?,?)", (comp_id, sid, lid))
                    for dname, _min in [d for d in STYLES_BY_NAME[sname]]:
                        if dance_min_rank[(sname, dname)] > level_rank[lname]:
                            continue
                        did = dance_ids[(sname, dname)]
                        conn.execute("INSERT INTO comp_dances VALUES (?,?,?,?)", (comp_id, sid, lid, did))
                        conn.execute(
                            "INSERT INTO events(comp_id, style_id, level_id, dance_id, name, fee, source_id)"
                            " VALUES (?,?,?,?,?,?,?)",
                            (comp_id, sid, lid, did, f"Collegiate {lname} {sname} {dname}", ev_fee,
                             f"{spec['key']}-{lname}-{sname}-{dname}"))
                        if lname in SOLO_LEVELS and sname in STANDARD_FOUR:
                            for restriction, label in (("leader", "Leaders"), ("follower", "Followers")):
                                conn.execute(
                                    "INSERT INTO events(comp_id, style_id, level_id, dance_id, name,"
                                    " role_restriction, is_solo_proficiency, fee, source_id)"
                                    " VALUES (?,?,?,?,?,?,1,?,?)",
                                    (comp_id, sid, lid, did,
                                     f"Solo Proficiency Collegiate {lname} {sname} {dname} ({label})",
                                     restriction, ev_fee, f"{spec['key']}-solo-{restriction}-{lname}-{sname}-{dname}"))

            # Comp info pages (informational text only).
            deadline = clock.parse(_ts(spec["reg_close"], 23, 59))
            sections = [
                ("venue", "Venue & Directions", f"{spec['venue']} · {spec['city']}, {spec['state']}",
                 f"{spec['venue']}, {spec['city']}, {spec['state']}. Parking in the visitor garage; doors open "
                 "one hour before the first heat. Check-in at the registration table with your registration ID."),
                ("rules", "Rules & Dress Code", "Eligibility, attire, and event policies",
                 "Open to currently enrolled college students and recent alumni per the collegiate rules. "
                 "Dance at your registered level in each style. Syllabus figures apply at Newcomer to Gold. "
                 "Practice wear or standard collegiate attire is fine through Silver; no rhinestones at Newcomer and Bronze."),
                ("special", "Special Events", spec["special"], spec["special"]),
                ("faq", "Registration Deadline",
                 f"{deadline.strftime('%b')} {deadline.day}, {deadline.year} · 11:59 PM CT",
                 "Registration and event changes close at the deadline. TBA requests close at 6 PM the day before."),
            ]
            for k, (stype, title, summary, body) in enumerate(sections):
                conn.execute(
                    "INSERT INTO comp_info_sections(comp_id, section_type, title, body, sort_order) VALUES (?,?,?,?,?)",
                    (comp_id, stype, title, f"{summary}\n\n{body}", k))

            # Seven judges per comp (labels J1..J7, fake full names).
            for j in range(7):
                name = judge_pool[(comp_id * 3 + j) % len(judge_pool)]
                conn.execute("INSERT INTO judges(comp_id, label, full_name, source_id) VALUES (?,?,?,?)",
                             (comp_id, f"J{j + 1}", name, f"JDG-{comp_id}-{j + 1}"))

        # ---- stage A for the live comp: other dancers registered, Maya not yet ----
        lone_star_seed.set_default_levels(conn, rnd, ids)
        ids.update(lone_star_seed.seed_lone_star(conn, rnd, ids))

        # ---- past results (this season + one unclaimed registration last season) ----
        hist = history_seed.seed_history(conn, rnd, ids)
        ids["claimable_rid"] = hist["claimable_rid"]
        conn.execute("UPDATE notifications SET read_at=created_at")  # seeded history is old news

        # ---- demo state ----
        lone_star = ids["lone_star"]
        ls_start = conn.execute("SELECT start_date FROM competitions WHERE comp_id=?", (lone_star,)).fetchone()[0]
        conn.executemany("INSERT INTO demo_state VALUES (?,?)", [
            ("stage", "A"),
            ("live_comp_id", str(lone_star)),
            # Comp-day clock used once Demo Control moves to stage B.
            ("sim_clock", f"{ls_start}T10:55:00"),
            ("seeded_on", today.isoformat()),
        ])

    return ids


STYLES_BY_NAME = {s[0]: s[2] for s in STYLES}


def main():
    ids = build()
    conn = db.connect()
    try:
        counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                  for t in ("schools", "dancer_profiles", "competitions", "events", "judges",
                            "registrations", "entries", "tba_pool", "orders", "final_results",
                            "callback_marks", "final_marks")}
    finally:
        conn.close()
    print(f"Built {db.db_path()}")
    for t, n in counts.items():
        print(f"  {t:16s} {n}")
    print(f"  Maya Chen profile_id={ids['maya']}, Lone Star comp_id={ids['lone_star']}")


if __name__ == "__main__":
    main()
