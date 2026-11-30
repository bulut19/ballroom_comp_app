"""Organizer Setup Wizard (SPEC 3.10): basics and venue -> styles x levels x dances matrix ->
schedule and rings -> judges and rules -> preview and publish. A comp is a draft
(published = 0, status 'draft') until it is published; only published comps show in the directory.
"""
from __future__ import annotations

import json
import re
import sqlite3
from datetime import date, datetime, time, timedelta

from core import clock

SOLO_LEVELS = ("Bronze", "Silver", "Gold")
SOLO_STYLES = ("Latin", "Smooth", "Rhythm", "Standard")
CORE_STYLES = ["Latin", "Smooth", "Rhythm", "Standard"]
HERO_IMAGES = ["dancefloor.jpg", "dancers.jpg", "stage.jpg", "tower.jpg"]
DEFAULT_PLAN = {"day_start": "09:00", "lunch": "12:30", "lunch_min": 30, "heat_min": 3.0}


class WizardError(ValueError):
    pass


# ---------------------------------------------------------------------------
# Reference helpers
# ---------------------------------------------------------------------------

def reference(conn) -> dict:
    """Styles with their levels and dances (with the lowest level each dance is offered at)."""
    out = {}
    for sid, sname in conn.execute("SELECT style_id, name FROM styles ORDER BY sort_order"):
        levels = [r[0] for r in conn.execute(
            "SELECT l.name FROM style_levels sl JOIN levels l USING(level_id) WHERE sl.style_id=? ORDER BY l.level_rank", (sid,))]
        dances = [r[0] for r in conn.execute("SELECT name FROM dances WHERE style_id=? ORDER BY sort_order", (sid,))]
        out[sname] = {"style_id": sid, "levels": levels, "dances": dances}
    return out


def default_dances(conn, style: str, level: str) -> list[str]:
    """Typical dances for a level (the reference minimum level per dance, from the seed's syllabus)."""
    from seed.generate_data import STYLES  # syllabus table lives with the reference data
    rank = conn.execute("SELECT level_rank FROM levels WHERE name=?", (level,)).fetchone()[0]
    spec = dict((s[0], s[2]) for s in STYLES)[style]
    return [d for d, min_rank in spec if min_rank <= rank]


def template(conn, name: str) -> dict:
    """Matrix templates: 'collegiate4' (Latin, Smooth, Rhythm, Standard) or 'all6'."""
    ref = reference(conn)
    styles = CORE_STYLES if name == "collegiate4" else list(ref)
    return {s: {lv: default_dances(conn, s, lv) for lv in ref[s]["levels"]} for s in styles}


def matrix_of(conn, comp_id: int) -> dict:
    """Current styles x levels x dances config of a comp (also used for 'copy from a previous comp')."""
    out: dict = {}
    for s, l, d in conn.execute(
            "SELECT s.name, l.name, d.name FROM comp_dances cd JOIN styles s USING(style_id) JOIN levels l USING(level_id) "
            "JOIN dances d ON d.dance_id = cd.dance_id WHERE cd.comp_id=? ORDER BY s.sort_order, l.level_rank, d.sort_order",
            (comp_id,)):
        out.setdefault(s, {}).setdefault(l, []).append(d)
    return out


# ---------------------------------------------------------------------------
# Step 1: basics and venue
# ---------------------------------------------------------------------------

def _slug(name: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", name.upper()).strip("_")[:24]


def create_comp(conn: sqlite3.Connection, basics: dict) -> int:
    """Create or update a draft. basics: name, host_school_id, venue, city, state, start_date (date),
    days, registration_open (date), registration_close (date), tba_deadline (date), registration_fee,
    event_fee, late_fee, hero_image, about, rings (list of names), comp_id (to update)."""
    name = (basics.get("name") or "").strip()
    if len(name) < 4:
        raise WizardError("Give the competition a name.")
    start = basics["start_date"]
    days = int(basics.get("days") or 1)
    end = start + timedelta(days=days - 1)
    reg_open, reg_close, tba = basics["registration_open"], basics["registration_close"], basics["tba_deadline"]
    if not reg_open < reg_close <= start:
        raise WizardError("Registration must open before it closes, and close by the first day of the comp.")
    if not reg_open <= tba <= start:
        raise WizardError("The TBA deadline must fall between registration opening and the comp.")
    rings = [r.strip() for r in basics.get("rings", []) if r and r.strip()]
    if not rings:
        raise WizardError("Add at least one ring (floor).")
    if len(set(rings)) != len(rings):
        raise WizardError("Ring names must be different.")
    values = (name, basics["host_school_id"], basics.get("venue", "").strip(), basics.get("city", "").strip(),
              basics.get("state", "").strip().upper(), start.isoformat(), end.isoformat(),
              clock.to_iso(datetime.combine(reg_open, time(9))), clock.to_iso(datetime.combine(reg_close, time(23, 59, 59))),
              clock.to_iso(datetime.combine(tba, time(18))), basics.get("hero_image") or HERO_IMAGES[0],
              basics.get("about", "").strip(), float(basics.get("registration_fee", 0)), 0.0,  # flat registration fee: events are included
              float(basics.get("late_fee", 0)))
    if not values[2] or not values[3] or len(values[4]) != 2:
        raise WizardError("Venue, city and a two-letter state are required.")
    comp_id = basics.get("comp_id")
    if comp_id:
        conn.execute(
            "UPDATE competitions SET name=?, host_school_id=?, venue=?, city=?, state=?, start_date=?, end_date=?, "
            "registration_open=?, registration_close=?, tba_deadline=?, hero_image=?, about=?, registration_fee=?, "
            "event_fee=?, late_fee=? WHERE comp_id=?", (*values, comp_id))
        conn.execute("UPDATE events SET fee=? WHERE comp_id=?", (values[13], comp_id))
    else:
        comp_id = conn.execute(
            "INSERT INTO competitions(name, host_school_id, venue, city, state, start_date, end_date, registration_open, "
            "registration_close, tba_deadline, hero_image, about, registration_fee, event_fee, late_fee, status, published, "
            "platform, source_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'draft', 0, 'bce', ?)",
            (*values, f"MOCK-{_slug(name)}-{int(datetime.now().timestamp()) % 100000}")).lastrowid
    existing = [r[0] for r in conn.execute("SELECT name FROM rings WHERE comp_id=? ORDER BY ring_id", (comp_id,))]
    if existing != rings:
        if conn.execute("SELECT 1 FROM heats h JOIN rings r USING(ring_id) WHERE r.comp_id=? LIMIT 1", (comp_id,)).fetchone():
            raise WizardError("Rings can't change after the heat list is published.")
        conn.execute("DELETE FROM rings WHERE comp_id=?", (comp_id,))
        for r in rings:
            conn.execute("INSERT INTO rings(comp_id, name) VALUES (?,?)", (comp_id, r))
        conn.execute("DELETE FROM comp_schedule_config WHERE comp_id=?", (comp_id,))
    return comp_id


# ---------------------------------------------------------------------------
# Step 2: styles x levels x dances
# ---------------------------------------------------------------------------

def save_style_level_matrix(conn: sqlite3.Connection, comp_id: int, matrix: dict, solo: bool = True) -> dict:
    """matrix: {style: {level: [dance, ...]}}. Rewrites the comp config and its events.
    Events that already have entries can't be removed."""
    ref = reference(conn)
    clean = {}
    for style, levels in matrix.items():
        if style not in ref:
            raise WizardError(f"Unknown style {style}.")
        for level, dances in levels.items():
            if level not in ref[style]["levels"]:
                raise WizardError(f"{level} is not a level in {style}.")
            bad = [d for d in dances if d not in ref[style]["dances"]]
            if bad:
                raise WizardError(f"{', '.join(bad)} is not a {style} dance.")
            if dances:
                clean.setdefault(style, {})[level] = list(dict.fromkeys(dances))
    if not clean:
        raise WizardError("Turn on at least one style with at least one dance.")
    fee = conn.execute("SELECT event_fee FROM competitions WHERE comp_id=?", (comp_id,)).fetchone()[0]

    wanted = set()
    for style, levels in clean.items():
        for level, dances in levels.items():
            for d in dances:
                wanted.add((style, level, d, "none"))
                if solo and level in SOLO_LEVELS and style in SOLO_STYLES:
                    wanted.update({(style, level, d, "leader"), (style, level, d, "follower")})
    current = {}
    for r in conn.execute(
            "SELECT e.event_id, s.name, l.name, d.name, e.role_restriction, "
            "(SELECT COUNT(*) FROM entries en WHERE en.event_id = e.event_id AND en.status != 'scratched') AS n "
            "FROM events e JOIN styles s USING(style_id) JOIN levels l USING(level_id) JOIN dances d USING(dance_id) "
            "WHERE e.comp_id=?", (comp_id,)):
        current[(r[1], r[2], r[3], r[4])] = (r[0], r[5])
    blocked = [k for k, (_, n) in current.items() if k not in wanted and n]
    if blocked:
        s, l, d, _ = blocked[0]
        raise WizardError(f"{l} {s} {d} already has entries and can't be removed.")
    for k, (eid, _) in current.items():
        if k not in wanted:
            conn.execute("DELETE FROM events WHERE event_id=?", (eid,))
    for table in ("comp_dances", "comp_levels", "comp_styles"):
        conn.execute(f"DELETE FROM {table} WHERE comp_id=?", (comp_id,))
    ids = lambda t, col, name, extra="": conn.execute(  # noqa: E731
        f"SELECT {col} FROM {t} WHERE name=?{extra}", (name,)).fetchone()[0]
    for style, levels in clean.items():
        sid = ref[style]["style_id"]
        conn.execute("INSERT INTO comp_styles VALUES (?,?)", (comp_id, sid))
        for level, dances in levels.items():
            lid = ids("levels", "level_id", level)
            conn.execute("INSERT INTO comp_levels VALUES (?,?,?)", (comp_id, sid, lid))
            for d in dances:
                did = conn.execute("SELECT dance_id FROM dances WHERE style_id=? AND name=?", (sid, d)).fetchone()[0]
                conn.execute("INSERT INTO comp_dances VALUES (?,?,?,?)", (comp_id, sid, lid, did))
                for role in ("none", "leader", "follower"):
                    if (style, level, d, role) not in wanted or (style, level, d, role) in current:
                        continue
                    if role == "none":
                        name = f"Collegiate {level} {style} {d}"
                    else:
                        name = f"Solo Proficiency Collegiate {level} {style} {d} ({'Leaders' if role == 'leader' else 'Followers'})"
                    conn.execute(
                        "INSERT INTO events(comp_id, style_id, level_id, dance_id, name, role_restriction, is_solo_proficiency, fee) "
                        "VALUES (?,?,?,?,?,?,?,?)", (comp_id, sid, lid, did, name, role, int(role != "none"), fee))
    couples = sum(len(ds) for lv in clean.values() for ds in lv.values())
    solos = conn.execute("SELECT COUNT(*) FROM events WHERE comp_id=? AND is_solo_proficiency=1", (comp_id,)).fetchone()[0]
    return {"styles": len(clean), "couples_events": couples, "solo_events": solos}


# ---------------------------------------------------------------------------
# Step 3: schedule and rings
# ---------------------------------------------------------------------------

def get_plan(conn, comp_id: int) -> dict:
    row = conn.execute("SELECT config_json FROM comp_schedule_config WHERE comp_id=?", (comp_id,)).fetchone()
    return json.loads(row[0]) if row else {}


def suggest_style_rings(conn, comp_id: int) -> dict:
    """Spread styles over rings, balancing the number of events."""
    rings = [r[0] for r in conn.execute("SELECT name FROM rings WHERE comp_id=? ORDER BY ring_id", (comp_id,))]
    counts = {s: n for s, n in conn.execute(
        "SELECT s.name, COUNT(*) FROM events e JOIN styles s USING(style_id) WHERE e.comp_id=? GROUP BY s.name "
        "ORDER BY MIN(s.sort_order)", (comp_id,))}
    load = {r: 0 for r in rings}
    out = {}
    for s, n in sorted(counts.items(), key=lambda x: -x[1]):
        ring = min(load, key=load.get)
        out[s] = ring
        load[ring] += n
    return out


def draft_schedule(conn, comp_id: int, plan: dict) -> list[dict]:
    """Auto-draft preview: one block per style per ring, assuming one heat per event (the real
    heat list is drafted from entries after registration closes, with rounds by field size)."""
    comp = conn.execute("SELECT start_date FROM competitions WHERE comp_id=?", (comp_id,)).fetchone()
    day = date.fromisoformat(comp[0])
    start = datetime.combine(day, time.fromisoformat(plan["day_start"]))
    lunch = datetime.combine(day, time.fromisoformat(plan["lunch"]))
    counts = dict(conn.execute("SELECT s.name, COUNT(*) FROM events e JOIN styles s USING(style_id) WHERE e.comp_id=? "
                               "GROUP BY s.name", (comp_id,)).fetchall())
    order = [r[0] for r in conn.execute("SELECT s.name FROM comp_styles cs JOIN styles s USING(style_id) WHERE cs.comp_id=? "
                                        "ORDER BY s.sort_order", (comp_id,))]
    blocks = []
    for ring in [r[0] for r in conn.execute("SELECT name FROM rings WHERE comp_id=? ORDER BY ring_id", (comp_id,))]:
        t, lunch_done = start, False
        brk = timedelta(minutes=int(plan["lunch_min"]))
        for style in [s for s in order if plan["style_rings"].get(s) == ring]:
            n = counts.get(style, 0)
            minutes = timedelta(minutes=n * float(plan["heat_min"]))
            label = f"{style} ({n} events)"
            if not lunch_done and t + minutes > lunch:
                if t < lunch:  # run up to lunch, then continue the same block after it
                    blocks.append({"ring": ring, "label": label, "start": t, "end": lunch})
                    minutes -= lunch - t
                    label = f"{style} (continued)"
                blocks.append({"ring": ring, "label": "Lunch / Break", "start": lunch, "end": lunch + brk})
                t = max(t, lunch + brk)
                lunch_done = True
            blocks.append({"ring": ring, "label": label, "start": t, "end": t + minutes})
            t += minutes
        if not lunch_done:
            blocks.append({"ring": ring, "label": "Lunch / Break", "start": max(t, lunch), "end": max(t, lunch) + brk})
    return blocks


def save_schedule(conn: sqlite3.Connection, comp_id: int, plan: dict) -> dict:
    rings = {r[0] for r in conn.execute("SELECT name FROM rings WHERE comp_id=?", (comp_id,))}
    styles = {r[0] for r in conn.execute("SELECT s.name FROM comp_styles cs JOIN styles s USING(style_id) WHERE cs.comp_id=?", (comp_id,))}
    if not styles:
        raise WizardError("Set up styles first (step 2).")
    missing = [s for s in styles if plan.get("style_rings", {}).get(s) not in rings]
    if missing:
        raise WizardError(f"Assign a ring to {', '.join(sorted(missing))}.")
    try:
        if time.fromisoformat(plan["lunch"]) <= time.fromisoformat(plan["day_start"]):
            raise WizardError("Lunch must come after the first heat.")
    except ValueError as err:
        raise WizardError("Times must look like 09:00.") from err
    if not 1.0 <= float(plan["heat_min"]) <= 10.0 or not 0 <= int(plan["lunch_min"]) <= 90:
        raise WizardError("Heat length must be 1 to 10 minutes and lunch at most 90 minutes.")
    clean = {k: plan[k] for k in ("day_start", "lunch", "lunch_min", "heat_min", "style_rings")}
    conn.execute("INSERT INTO comp_schedule_config VALUES (?,?) ON CONFLICT(comp_id) DO UPDATE SET config_json=excluded.config_json",
                 (comp_id, json.dumps(clean)))
    return clean


# ---------------------------------------------------------------------------
# Step 4: judges and rules
# ---------------------------------------------------------------------------

def save_judges_rules(conn: sqlite3.Connection, comp_id: int, judges: list[str], sections: dict) -> dict:
    names = [j.strip() for j in judges if j and j.strip()]
    if not 3 <= len(names) <= 7:
        raise WizardError("Add 3 to 7 judges.")
    if conn.execute("SELECT 1 FROM event_judges ej JOIN judges j USING(judge_id) WHERE j.comp_id=? LIMIT 1", (comp_id,)).fetchone():
        raise WizardError("Judges can't change after results are posted.")
    conn.execute("DELETE FROM judges WHERE comp_id=?", (comp_id,))
    for i, n in enumerate(names, 1):
        conn.execute("INSERT INTO judges(comp_id, label, full_name) VALUES (?,?,?)", (comp_id, f"J{i}", n))
    comp = dict(conn.execute("SELECT * FROM competitions WHERE comp_id=?", (comp_id,)).fetchone())
    close = clock.parse(comp["registration_close"])
    defaults = {
        "venue": ("Venue & Directions", f"{comp['venue']} · {comp['city']}, {comp['state']}"),
        "rules": ("Rules & Dress Code", "Eligibility, attire, and event policies"),
        "special": ("Special Events", "Informational only"),
    }
    conn.execute("DELETE FROM comp_info_sections WHERE comp_id=?", (comp_id,))
    order = 0
    for key, (title, summary) in defaults.items():
        body = (sections.get(key) or "").strip()
        if key in ("venue", "rules") and not body:
            raise WizardError(f"Write the {title} text.")
        if key == "special" and not body:
            continue
        if key == "special":
            summary = body.split(".")[0][:60] + " — informational only"
        conn.execute("INSERT INTO comp_info_sections(comp_id, section_type, title, body, sort_order) VALUES (?,?,?,?,?)",
                     (comp_id, key, title, f"{summary}\n\n{body}", order))
        order += 1
    conn.execute("INSERT INTO comp_info_sections(comp_id, section_type, title, body, sort_order) VALUES (?, 'faq', ?, ?, ?)",
                 (comp_id, "Registration Deadline", f"{close.strftime('%b')} {close.day}, {close.year} · 11:59 PM\n\n"
                  "Registration and event changes close at the deadline. TBA requests close at 6 PM the day before.", order))
    return {"judges": len(names)}


# ---------------------------------------------------------------------------
# Step 5: preview and publish
# ---------------------------------------------------------------------------

def checklist(conn, comp_id: int) -> list[tuple[str, bool, str]]:
    c = dict(conn.execute("SELECT * FROM competitions WHERE comp_id=?", (comp_id,)).fetchone())
    rings = conn.execute("SELECT COUNT(*) FROM rings WHERE comp_id=?", (comp_id,)).fetchone()[0]
    events = conn.execute("SELECT COUNT(*) FROM events WHERE comp_id=? AND is_solo_proficiency=0", (comp_id,)).fetchone()[0]
    styles = conn.execute("SELECT COUNT(*) FROM comp_styles WHERE comp_id=?", (comp_id,)).fetchone()[0]
    plan = get_plan(conn, comp_id)
    judges = conn.execute("SELECT COUNT(*) FROM judges WHERE comp_id=?", (comp_id,)).fetchone()[0]
    sections = conn.execute("SELECT COUNT(*) FROM comp_info_sections WHERE comp_id=? AND section_type IN ('venue','rules')",
                            (comp_id,)).fetchone()[0]
    return [
        ("Basics & venue", bool(c["name"] and c["venue"] and rings), f"{rings} ring(s), {c['city']}, {c['state']}"),
        ("Styles × levels × dances", events > 0, f"{styles} styles, {events} couples events"),
        ("Schedule & rings", bool(plan), "rings assigned per style" if plan else "not saved"),
        ("Judges & rules", judges >= 3 and sections == 2, f"{judges} judges"),
        ("Preview & publish", bool(c["published"]), "published" if c["published"] else "draft"),
    ]


def publish_comp(conn: sqlite3.Connection, comp_id: int) -> dict:
    missing = [name for name, ok, _ in checklist(conn, comp_id)[:4] if not ok]
    if missing:
        raise WizardError("Finish these steps first: " + ", ".join(missing) + ".")
    conn.execute("UPDATE competitions SET published=1, status='upcoming' WHERE comp_id=?", (comp_id,))
    return dict(conn.execute("SELECT comp_id, name FROM competitions WHERE comp_id=?", (comp_id,)).fetchone())


def drafts(conn) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT comp_id, name, start_date, published FROM competitions WHERE status='draft' OR published=0 ORDER BY comp_id DESC")]


def basics_of(conn, comp_id: int) -> dict:
    c = dict(conn.execute("SELECT * FROM competitions WHERE comp_id=?", (comp_id,)).fetchone())
    c["rings"] = [r[0] for r in conn.execute("SELECT name FROM rings WHERE comp_id=? ORDER BY ring_id", (comp_id,))]
    c["judges"] = [r[0] for r in conn.execute("SELECT full_name FROM judges WHERE comp_id=? ORDER BY judge_id", (comp_id,))]
    c["sections"] = {r[0]: r[1].partition("\n\n")[2] for r in conn.execute(
        "SELECT section_type, body FROM comp_info_sections WHERE comp_id=?", (comp_id,))}
    return c
