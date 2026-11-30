"""Build data/ballroom.db from scratch with fake, internally consistent data.

    python -m seed.generate_data

Reference data, schools, dancers, competitions with per-comp config, rings, events,
info pages, judges, Lone Star stage-A registrations and entries, demo state.
Every date is computed from today. Later phases add schedule and results.
"""
from __future__ import annotations

import hashlib
import json
import random
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta
from pathlib import Path

from core import clock, db
from seed import history as history_seed
from seed.careers import Career, build_careers, pair_seasons
from seed import lone_star as lone_star_seed
from seed.personas import PERSONAS
from seed.names import FIRST_NAMES, JUDGE_NAMES, LAST_NAMES, SCHOOLS

RNG_SEED = 286
BACKGROUND_DANCERS = 420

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

# Normalized collegiate levels: syllabus (Newcomer to Gold) and the open tiers (Novice, Pre-Champ, Championship).
LEVELS = [("Newcomer", 1), ("Bronze", 2), ("Silver", 3), ("Gold", 4), ("Novice", 5), ("Pre-Champ", 6),
          ("Championship", 7)]
SOCIAL_LEVELS = ["Newcomer", "Bronze", "Silver", "Gold"]  # Country Western / Night Club offer fewer tiers
SOLO_LEVELS = ["Bronze", "Silver", "Gold"]                # Solo Proficiency is syllabus-only

# Raw platform names -> normalized rank (SPEC open question: Intermediate/Advanced map to Silver/Gold).
LEVEL_MAP = [
    ("bce", "any", "Newcomer", 1), ("bce", "any", "Bronze", 2), ("bce", "any", "Silver", 3),
    ("bce", "any", "Gold", 4), ("bce", "any", "Novice", 5), ("bce", "any", "Pre-Champ", 6),
    ("bce", "any", "Championship", 7), ("bce", "any", "Open", 7),
    ("o2cm", "any", "Newcomer", 1), ("o2cm", "any", "Beginner", 1), ("o2cm", "any", "Bronze", 2),
    ("o2cm", "any", "Intermediate", 3), ("o2cm", "any", "Silver", 3), ("o2cm", "any", "Advanced", 4),
    ("o2cm", "any", "Gold", 4), ("o2cm", "any", "Novice", 5), ("o2cm", "any", "Pre-Championship", 6),
    ("o2cm", "any", "Championship", 7),
    ("mock", "any", "Newcomer", 1), ("mock", "any", "Bronze", 2), ("mock", "any", "Silver", 3),
    ("mock", "any", "Gold", 4), ("mock", "any", "Novice", 5), ("mock", "any", "Pre-Champ", 6),
    ("mock", "any", "Championship", 7),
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
    this_season = clock.season_of(today)[0]

    def season(ago: int, offset: int) -> date:
        """A date `offset` days into the season `ago` seasons before this one (seasons start Aug 1)."""
        return date(this_season.year - ago, 8, 1) + timedelta(days=offset)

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
        dict(key="hill_country", ago=0, size="medium", name="Hill Country Invitational", host="Texas State",
             venue="Strahan Arena Ballroom", city="San Marcos", state="TX", start=d(-hc), days=1,
             reg_open=d(-hc - 40), reg_close=d(-hc - 2), hero="stage.jpg", platform="bce",
             styles=STANDARD_FOUR, rings=["Floor A", "Floor B"], fees=(20, 10, 10),
             about="Fall invitational in the Texas Hill Country.",
             special="Alumni showcase — informational only."),
        dict(key="autumn", ago=0, size="medium", name="Autumn DanceSport Classic", host="Texas A&M",
             venue="Rudder Exhibit Hall", city="College Station", state="TX", start=d(-au), days=1,
             reg_open=d(-au - 40), reg_close=d(-au - 2), hero="dancefloor.jpg", platform="o2cm",
             styles=["Latin", "Smooth", "Rhythm", "Standard", "Country Western"], rings=["Floor A", "Floor B"],
             fees=(20, 10, 10), about="Season opener with a Country Western division.",
             special="Fun round: mixed-team jack and jill — informational only."),
        dict(key="gulf_coast", ago=0, size="medium", name="Gulf Coast Kickoff", host="Rice University",
             venue="Tudor Fieldhouse", city="Houston", state="TX", start=d(-gc), days=1,
             reg_open=d(-gc - 40), reg_close=d(-gc - 2), hero="tower.jpg", platform="bce",
             styles=["Latin", "Smooth", "Rhythm"], rings=["Main Floor"], fees=(15, 8, 8),
             about="Early-season comp, popular with newer dancers.",
             special="Newcomer social — informational only."),
        # ---- last season (1 ago) ----
        dict(key="prairie", name="Prairie Fall Classic", host="University of Oklahoma", ago=1, size="small",
             venue="Sooner Union Ballroom", city="Norman", state="OK", start=season(1, 50), days=1,
             reg_open=season(1, 10), reg_close=season(1, 48), hero="dancefloor.jpg", platform="bce",
             styles=STANDARD_FOUR, rings=["Main Floor"], fees=(15, 8, 8),
             about="A small fall comp: most events go straight to the final.", special="Social dance after awards."),
        dict(key="big_bend", name="Big Bend Collegiate", host="Texas Tech", ago=1, size="medium",
             venue="Red Raider Union", city="Lubbock", state="TX", start=season(1, 78), days=1,
             reg_open=season(1, 38), reg_close=season(1, 76), hero="stage.jpg", platform="o2cm",
             styles=STANDARD_FOUR + ["Country Western"], rings=["Floor A", "Floor B"], fees=(20, 10, 10),
             about="West Texas comp with a Country Western division.", special="Line-dance social, informational only."),
        dict(key="gulf_states", name="Gulf States Collegiate Championships", host="University of Houston", ago=1,
             size="large", venue="Cougar Fieldhouse", city="Houston", state="TX", start=season(1, 106), days=2,
             reg_open=season(1, 60), reg_close=season(1, 100), hero="dancers.jpg", platform="o2cm",
             styles=STANDARD_FOUR + ["Night Club"], rings=["Floor A", "Floor B"], fees=(35, 12, 15),
             about="The region's biggest championship: popular events open with 40+ couples in a first round.",
             special="Team match on Saturday night, informational only."),
        dict(key="ozark", name="Ozark Winter Formal", host="University of Oklahoma", ago=1, size="medium",
             venue="Sooner Union Ballroom", city="Norman", state="OK", start=season(1, 204), days=1,
             reg_open=season(1, 164), reg_close=season(1, 202), hero="tower.jpg", platform="bce",
             styles=STANDARD_FOUR + ["Country Western", "Night Club"], rings=["Floor A", "Floor B"], fees=(20, 10, 10),
             about="Winter comp with Country Western and Night Club divisions.", special="Formal showcase, informational only."),
        dict(key="bluebonnet", name="Spring Bluebonnet Classic", host="Baylor University", ago=1, size="medium",
             venue="McLane Student Life Center", city="Waco", state="TX", start=season(1, 256), days=1,
             reg_open=season(1, 216), reg_close=season(1, 254), hero="stage.jpg", platform="bce",
             styles=STANDARD_FOUR, rings=["Floor A", "Floor B"], fees=(20, 10, 10),
             about="Last season's spring comp.", special="Team match \u2014 informational only."),
        # ---- two seasons ago ----
        dict(key="riverwalk", name="Riverwalk Fall Open", host="Texas State", ago=2, size="medium",
             venue="Riverwalk Convention Hall", city="San Antonio", state="TX", start=season(2, 71), days=1,
             reg_open=season(2, 31), reg_close=season(2, 69), hero="tower.jpg", platform="bce",
             styles=STANDARD_FOUR, rings=["Floor A", "Floor B"], fees=(20, 10, 10),
             about="Fall open in San Antonio.", special="Alumni exhibition, informational only."),
        dict(key="rio_grande", name="Rio Grande Championships", host="UT Austin", ago=2, size="large",
             venue="Frank Erwin Center Annex", city="Austin", state="TX", start=season(2, 99), days=2,
             reg_open=season(2, 55), reg_close=season(2, 95), hero="dancers.jpg", platform="o2cm",
             styles=STANDARD_FOUR, rings=["Floor A", "Floor B"], fees=(35, 12, 15),
             about="Large two-day championship with first rounds of 40+ couples.", special="Team match, informational only."),
        dict(key="piney", name="Piney Woods Spring Classic", host="Baylor University", ago=2, size="small",
             venue="Baylor Ballroom", city="Waco", state="TX", start=season(2, 218), days=1,
             reg_open=season(2, 178), reg_close=season(2, 216), hero="dancefloor.jpg", platform="bce",
             styles=STANDARD_FOUR + ["Country Western", "Night Club"], rings=["Main Floor"], fees=(15, 8, 8),
             about="Small spring comp with social divisions; most events are straight finals.",
             special="Swing social, informational only."),
    ]


def _ts(d: date, hh: int = 0, mm: int = 0, ss: int = 0) -> str:
    return clock.to_iso(datetime.combine(d, time(hh, mm, ss)))


CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "cache"


def _fingerprint() -> str:
    """Changes whenever seed or core code changes, so a cached snapshot is never stale."""
    root = Path(__file__).resolve().parent.parent
    h = hashlib.sha1()
    for f in sorted([*root.glob("seed/*.py"), *root.glob("core/*.py"), *root.glob("core/adapters/*.py"),
                     root / "core" / "schema.sql"]):
        h.update(f.read_bytes())
    return h.hexdigest()[:12]


@contextmanager
def _process_lock():
    """Cross-process lock on the snapshot cache (the app, the tests and the seed command may run at
    the same time from one folder). Threads are already serialized by db.build_lock."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    with open(CACHE_DIR / ".lock", "w") as fh:
        try:
            import fcntl
            fcntl.flock(fh, fcntl.LOCK_EX)
        except ImportError:  # Windows: best effort without a file lock
            pass
        yield


def _copy_db(src: Path, dst: Path) -> None:
    """Copy a SQLite database with the backup API (safe with WAL), replacing dst."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    for suffix in ("", "-wal", "-shm"):
        f = Path(str(dst) + suffix)
        if f.exists():
            f.unlink()
    with sqlite3.connect(str(src)) as s_conn, sqlite3.connect(str(dst)) as d_conn:
        s_conn.backup(d_conn)


def build(path=None, today: date | None = None) -> dict:
    """Create the demo database at `path` (default: the current db path). Returns key ids.

    The full build takes a few seconds, so the result is cached per day and per code version in
    data/cache/ and copied: Reset Demo Scenario, new private rooms and the tests are then near-instant."""
    today = today or clock.real_now().date()
    target = Path(path or db.db_path())
    cache = CACHE_DIR / f"base-{today.isoformat()}-{_fingerprint()}.db"
    with db.build_lock(cache), _process_lock():
        if not cache.exists():
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            for old in CACHE_DIR.glob("base-*.db*"):  # keep only the current snapshot
                old.unlink()
            tmp = cache.with_suffix(".building")
            _build_fresh(tmp, today)
            with sqlite3.connect(str(tmp)) as conn:
                conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                conn.execute("PRAGMA journal_mode=DELETE")
            for suffix in ("-wal", "-shm"):
                f = Path(str(tmp) + suffix)
                if f.exists():
                    f.unlink()
            tmp.rename(cache)
        _copy_db(cache, target)
    conn = db.connect(target)
    try:
        return json.loads(conn.execute("SELECT value FROM demo_state WHERE key='seed_ids'").fetchone()[0])
    finally:
        conn.close()


def _build_fresh(path, today: date) -> dict:
    """The actual build (see module docstring)."""
    rnd = random.Random(RNG_SEED)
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
        used_names = {("Maya", "Chen"), ("Alex", "Rivera"), ("Jordan", "Lee"), ("Sam", "Patel")}
        for key, p in PERSONAS.items():  # demo personas 1, 3 and 4 and their partners
            ids[key] = add_person(p["first"], p["last"], p["school"], p["role"], code=p["code"])
            q = p["partner"]
            ids[f"{key}_partner"] = add_person(q["first"], q["last"], p["school"], q["role"], code=q["code"])
            used_names.update({(p["first"], p["last"]), (q["first"], q["last"])})

        # Background dancers (follows slightly outnumber leads, a realistic imbalance for TBA).
        school_names = [s[0] for s in SCHOOLS]
        background: list[tuple[int, str, int]] = []
        weights = [16, 12, 12, 10, 9, 8, 8, 8, 7, 9, 7, 6]  # UT Austin and Rice biggest
        for _ in range(BACKGROUND_DANCERS):
            while True:
                first, last = rnd.choice(FIRST_NAMES), rnd.choice(LAST_NAMES)
                if (first, last) not in used_names:
                    used_names.add((first, last))
                    break
            school = rnd.choices(school_names, weights=weights)[0]
            role = rnd.choices(["follow", "lead", "both"], weights=[50, 42, 8])[0]
            pid = add_person(first, last, school, role)
            background.append((pid, role, school_ids[school]))

        # ---- competitions ----
        judge_pool = JUDGE_NAMES[:]
        rnd.shuffle(judge_pool)
        specs = comp_specs(today)
        for spec in specs:
            start = spec["start"]
            end = start + timedelta(days=spec["days"] - 1)
            reg_fee, _per_event, late_fee = spec["fees"]
            ev_fee = 0  # flat registration fee covers every event (collegiate norm)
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
        # ---- careers: who dances what, with whom, each season (seed/careers.py) ----
        careers = build_careers(background, rnd)
        careers[ids["jordan"]] = Career(ids["jordan"], "lead", school_ids["Rice University"], 1, ["Latin", "Smooth"], {}, 0,
                                        fixed={1: {"Latin": "Newcomer", "Smooth": "Bronze"},
                                               0: lone_star_seed.JORDAN_LEVELS})
        seasons = pair_seasons(careers, rnd)
        lone_star_seed.set_default_levels(conn, rnd, ids, seasons[0], careers)
        ids.update(lone_star_seed.seed_lone_star(conn, rnd, ids, seasons[0]))

        # ---- past results over three seasons (careers, personas, Maya's scripted events) ----
        hist = history_seed.seed_history(conn, rnd, ids, seasons, specs)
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
        conn.execute("INSERT INTO demo_state VALUES ('seed_ids', ?)", (json.dumps(ids),))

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
