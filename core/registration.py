"""Registration, eligibility, entries, pricing and simulated payment (SPEC 3.3, 3.4).

Rules:
- Step 1 creates a *pending* registration with a registration ID (unique per comp).
- Each dancer pays for their own registration and their own share of each entry.
- Eligible events = the dancer's registered level in each style (strict). Solo Proficiency
  is a separate, role-specific event, never a solo entry in a couples event.
- Named partner: both have accounts, FYI notification, no acceptance step. If the partner
  is not registered yet, a pending registration is created for them (registered_by = me)
  and they are notified; they still pay for themselves.
- TBA: entry with one side empty plus a tba_pool row; matching happens in phase 3.
- Payments are simulated and always test mode.
"""
from __future__ import annotations

import json
import sqlite3

from core import clock, notify

MAX_ENTRIES = 30
OPPOSITE = {"lead": "follow", "follow": "lead"}


class EntryError(ValueError):
    """User-facing validation error (shown in the UI)."""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def comp_prefix(name: str) -> str:
    return "".join(w[0] for w in name.split()[:3]).upper()


def _comp(conn, comp_id):
    return dict(conn.execute("SELECT * FROM competitions WHERE comp_id=?", (comp_id,)).fetchone())


def get_registration(conn, registration_id: str) -> dict | None:
    r = conn.execute(
        "SELECT r.*, d.first_name, d.last_name, d.account_code, s.name AS school, s.abbreviation AS school_abbr "
        "FROM registrations r LEFT JOIN dancer_profiles d ON d.profile_id = r.profile_id "
        "LEFT JOIN schools s ON s.school_id = r.school_id WHERE r.registration_id=?",
        (registration_id,)).fetchone()
    if not r:
        return None
    r = dict(r)
    r["levels"] = json.loads(r["levels_json"] or "{}")
    return r


def registration_for(conn, profile_id: int, comp_id: int) -> dict | None:
    r = conn.execute("SELECT registration_id FROM registrations WHERE profile_id=? AND comp_id=?",
                     (profile_id, comp_id)).fetchone()
    return get_registration(conn, r[0]) if r else None


def _new_registration_id(conn, comp_id: int) -> str:
    prefix = comp_prefix(_comp(conn, comp_id)["name"])
    n = conn.execute("SELECT COUNT(*) FROM registrations WHERE comp_id=?", (comp_id,)).fetchone()[0] + 1
    while True:
        rid = f"{prefix}-{n:04d}"
        if not conn.execute("SELECT 1 FROM registrations WHERE registration_id=?", (rid,)).fetchone():
            return rid
        n += 1


def _next_back_number(conn, comp_id: int) -> int:
    used = {r[0] for r in conn.execute(
        "SELECT back_number FROM registrations WHERE comp_id=? AND back_number IS NOT NULL", (comp_id,))}
    n = 101
    while n in used:
        n += 1
    return n


def _name(reg: dict) -> str:
    return f"{reg['first_name']} {reg['last_name']}"


def short_name(first: str, last: str) -> str:
    """'Alex R.' style used on entry rows."""
    return f"{first} {last[0]}."


# ---------------------------------------------------------------------------
# Step 1: register (pending)
# ---------------------------------------------------------------------------

def register(conn, profile_id: int, comp_id: int, role: str, age_division: str, levels: dict,
             registered_by: int | None = None, notify_registered: bool = True, check_open: bool = True) -> str:
    """Create (or update) a pending registration. Returns the registration ID."""
    if role not in ("lead", "follow", "both"):
        raise EntryError("Pick a dancer role.")
    levels = {s: l for s, l in levels.items() if l}
    if not levels:
        raise EntryError("Choose a level in at least one style.")
    comp = _comp(conn, comp_id)
    existing = registration_for(conn, profile_id, comp_id)
    if existing:
        changed = [s for s, l in existing["levels"].items() if levels.get(s) != l]
        if changed:
            in_use = conn.execute(
                f"SELECT DISTINCT s.name FROM entries e JOIN events ev USING(event_id) JOIN styles s USING(style_id) "
                f"WHERE e.status != 'scratched' AND ? IN (e.lead_registration_id, e.follow_registration_id) "
                f"AND s.name IN ({','.join('?' * len(changed))})",
                (existing["registration_id"], *changed)).fetchall()
            if in_use:
                names = ", ".join(r[0] for r in in_use)
                raise EntryError(f"Remove your {names} entries before changing level in that style.")
        conn.execute("UPDATE registrations SET role=?, age_division=?, levels_json=? WHERE registration_id=?",
                     (role, age_division, json.dumps(levels), existing["registration_id"]))
        return existing["registration_id"]
    if check_open and (registered_by is None or registered_by == profile_id):
        now = clock.get_now(conn)
        opens, closes = clock.parse(comp["registration_open"]), clock.parse(comp["registration_close"])
        if (opens and now < opens) or (closes and now > closes):
            raise EntryError("Registration is not open for this competition.")
    school_id = conn.execute("SELECT school_id FROM dancer_profiles WHERE profile_id=?", (profile_id,)).fetchone()[0]
    rid = _new_registration_id(conn, comp_id)
    conn.execute(
        "INSERT INTO registrations(registration_id, comp_id, profile_id, registered_by, role, status, levels_json,"
        " age_division, school_id, back_number, created_at) VALUES (?,?,?,?,?,'pending',?,?,?,?,?)",
        (rid, comp_id, profile_id, registered_by or profile_id, role, json.dumps(levels), age_division,
         school_id, _next_back_number(conn, comp_id), clock.to_iso(clock.get_now(conn))))
    if registered_by and registered_by != profile_id and notify_registered:
        by = conn.execute("SELECT first_name, last_name FROM dancer_profiles WHERE profile_id=?",
                          (registered_by,)).fetchone()
        notify.create(conn, profile_id, "registered_by_other",
                      f"{by[0]} {by[1]} registered you",
                      f"{by[0]} {by[1]} registered you for {comp['name']} (registration {rid}). "
                      "Review your levels and pay for your own registration to confirm your entries.",
                      comp_id=comp_id, registration_id=rid)
    return rid


# ---------------------------------------------------------------------------
# Eligibility
# ---------------------------------------------------------------------------

def list_events(conn, comp_id: int, registration_id: str) -> list[dict]:
    """Eligible events grouped by style, in comp style order:
    [{style, style_id, level, level_id, rows: [{dance, dance_id, event_id, event_name, fee,
      solo_event_id}]}]. Only the registered level per style is offered (strict)."""
    reg = get_registration(conn, registration_id)
    solo_roles = {"lead": ["leader"], "follow": ["follower"], "both": ["leader", "follower"]}[reg["role"]]
    out = []
    styles = conn.execute(
        "SELECT s.style_id, s.name FROM comp_styles cs JOIN styles s USING(style_id) WHERE cs.comp_id=? "
        "ORDER BY s.sort_order", (comp_id,)).fetchall()
    for style_id, style in styles:
        level = reg["levels"].get(style)
        if not level:
            continue
        lvl = conn.execute("SELECT level_id FROM levels WHERE name=?", (level,)).fetchone()
        if not lvl:
            continue
        rows = []
        for ev in conn.execute(
                "SELECT e.event_id, e.name, e.fee, e.dance_id, d.name AS dance FROM events e "
                "JOIN dances d USING(dance_id) WHERE e.comp_id=? AND e.style_id=? AND e.level_id=? "
                "AND e.is_solo_proficiency=0 ORDER BY d.sort_order", (comp_id, style_id, lvl[0])):
            solos = dict(conn.execute(
                f"SELECT role_restriction, event_id FROM events WHERE comp_id=? AND style_id=? AND level_id=? "
                f"AND dance_id=? AND is_solo_proficiency=1 AND role_restriction IN ({','.join('?' * len(solo_roles))})",
                (comp_id, style_id, lvl[0], ev["dance_id"], *solo_roles)).fetchall())
            single = solos.get(solo_roles[0]) if len(solo_roles) == 1 else None
            rows.append({"dance": ev["dance"], "dance_id": ev["dance_id"], "event_id": ev["event_id"],
                         "event_name": ev["name"], "fee": ev["fee"], "solo_event_id": single,
                         "solo_events": solos})
        out.append({"style": style, "style_id": style_id, "level": level, "level_id": lvl[0], "rows": rows})
    return out


# ---------------------------------------------------------------------------
# Entries
# ---------------------------------------------------------------------------

def _active_entries_for(conn, registration_id: str):
    return conn.execute(
        "SELECT * FROM entries WHERE status != 'scratched' AND ? IN (lead_registration_id, follow_registration_id)",
        (registration_id,)).fetchall()


def _entry_status(conn, lead_rid, follow_rid, mode) -> str:
    if mode == "tba":
        return "tba"
    if mode == "solo":
        return "confirmed"
    paid = [conn.execute("SELECT status FROM registrations WHERE registration_id=?", (r,)).fetchone()[0]
            for r in (lead_rid, follow_rid)]
    return "confirmed" if all(p == "paid" for p in paid) else "pending_partner"


def entry_mode(conn, entry) -> str:
    ev = conn.execute("SELECT is_solo_proficiency FROM events WHERE event_id=?", (entry["event_id"],)).fetchone()
    if ev[0]:
        return "solo"
    if entry["status"] == "tba" or not (entry["lead_registration_id"] and entry["follow_registration_id"]):
        return "tba"
    return "partner"


def resolve_partner(conn, my_reg: dict, partner_profile_id: int, my_role: str, style: str) -> dict:
    """Partner's registration at this comp; creates a pending one (registered_by = me) if needed."""
    if partner_profile_id == my_reg["profile_id"]:
        raise EntryError("You can't be your own partner.")
    partner_reg = registration_for(conn, partner_profile_id, my_reg["comp_id"])
    if partner_reg:
        # A pending registration I created for them picks up the style level too.
        if (style not in partner_reg["levels"] and partner_reg["status"] == "pending"
                and partner_reg["registered_by"] == my_reg["profile_id"]):
            partner_reg["levels"][style] = my_reg["levels"][style]
            conn.execute("UPDATE registrations SET levels_json=? WHERE registration_id=?",
                         (json.dumps(partner_reg["levels"]), partner_reg["registration_id"]))
        return partner_reg
    partner = conn.execute("SELECT role_pref FROM dancer_profiles WHERE profile_id=? AND is_organizer=0",
                           (partner_profile_id,)).fetchone()
    if not partner:
        raise EntryError("That account was not found.")
    role = OPPOSITE[my_role]
    rid = register(conn, partner_profile_id, my_reg["comp_id"], role, my_reg["age_division"],
                   {style: my_reg["levels"][style]}, registered_by=my_reg["profile_id"])
    return get_registration(conn, rid)


def add_entry(conn, registration_id: str, event_id: int, mode: str, partner_reg_id: str | None = None,
              role: str | None = None, notify_partner: bool = True) -> int:
    """Add one entry. mode: partner / solo / tba. Returns entry_id. Raises EntryError."""
    reg = get_registration(conn, registration_id)
    ev = dict(conn.execute(
        "SELECT e.*, s.name AS style, l.name AS level, l.level_rank, d.name AS dance FROM events e "
        "JOIN styles s USING(style_id) JOIN levels l USING(level_id) JOIN dances d USING(dance_id) "
        "WHERE e.event_id=?", (event_id,)).fetchone())
    if ev["comp_id"] != reg["comp_id"]:
        raise EntryError("That event belongs to a different competition.")
    if reg["levels"].get(ev["style"]) != ev["level"]:
        raise EntryError(f"You are registered at {reg['levels'].get(ev['style'], 'no level')} {ev['style']}, "
                         f"not {ev['level']}.")
    my_role = role or (reg["role"] if reg["role"] != "both" else "lead")
    active = _active_entries_for(conn, registration_id)
    if len(active) >= MAX_ENTRIES:
        raise EntryError(f"Entry limit reached ({MAX_ENTRIES} events per competition).")
    if any(e["event_id"] == event_id for e in active):
        raise EntryError("You are already entered in this event.")
    now = clock.to_iso(clock.get_now(conn))
    label = f"{ev['level']} {ev['style']} {ev['dance']}"

    if mode == "solo":
        if not ev["is_solo_proficiency"]:
            raise EntryError("Solo entries go in the Solo Proficiency event, not the couples event.")
        want = {"lead": "leader", "follow": "follower"}[my_role]
        if ev["role_restriction"] not in (want, "none"):
            raise EntryError(f"This Solo Proficiency event is for {ev['role_restriction']}s.")
        cur = conn.execute(
            "INSERT INTO entries(event_id, lead_registration_id, follow_registration_id, couple_number, status, created_at)"
            " VALUES (?,?,NULL,?, 'confirmed', ?)", (event_id, registration_id, reg["back_number"], now))
        return cur.lastrowid

    if ev["is_solo_proficiency"]:
        raise EntryError("Pick the couples event for partner or TBA entries.")

    if mode == "tba":
        lead, follow = (registration_id, None) if my_role == "lead" else (None, registration_id)
        cur = conn.execute(
            "INSERT INTO entries(event_id, lead_registration_id, follow_registration_id, status, created_at)"
            " VALUES (?,?,?, 'tba', ?)", (event_id, lead, follow, now))
        conn.execute("INSERT INTO tba_pool(entry_id, event_id, role, requested_at, status) VALUES (?,?,?,?, 'waiting')",
                     (cur.lastrowid, event_id, my_role, now))
        return cur.lastrowid

    if mode != "partner":
        raise EntryError("Unknown entry mode.")
    if not partner_reg_id:
        raise EntryError("Pick a partner first (account code or name).")
    partner = get_registration(conn, partner_reg_id)
    if partner["comp_id"] != reg["comp_id"]:
        raise EntryError("Partner registration is for a different competition.")
    p_level = partner["levels"].get(ev["style"])
    if p_level:
        p_rank = conn.execute("SELECT level_rank FROM levels WHERE name=?", (p_level,)).fetchone()[0]
        if p_rank > ev["level_rank"]:
            raise EntryError(f"{_name(partner)} is registered at {p_level} {ev['style']}, "
                             f"so the couple can't dance {ev['level']}.")
    if any(e["event_id"] == event_id for e in _active_entries_for(conn, partner_reg_id)):
        raise EntryError(f"{_name(partner)} is already entered in {label} with someone else.")
    lead, follow = (registration_id, partner_reg_id) if my_role == "lead" else (partner_reg_id, registration_id)
    lead_number = conn.execute("SELECT back_number FROM registrations WHERE registration_id=?", (lead,)).fetchone()[0]
    status = _entry_status(conn, lead, follow, "partner")
    cur = conn.execute(
        "INSERT INTO entries(event_id, lead_registration_id, follow_registration_id, couple_number, status, created_at)"
        " VALUES (?,?,?,?,?,?)", (event_id, lead, follow, lead_number, status, now))
    if notify_partner:
        n = conn.execute(
            "SELECT COUNT(*) FROM entries WHERE status!='scratched' AND lead_registration_id IN (?,?) "
            "AND follow_registration_id IN (?,?)", (lead, follow, lead, follow)).fetchone()[0]
        comp_name = _comp(conn, reg["comp_id"])["name"]
        notify.create(conn, partner["profile_id"], "partner_fyi",
                      f"{reg['first_name']} {reg['last_name']} entered you",
                      f"{reg['first_name']} {reg['last_name']} ({reg['school']}) entered you as partners in "
                      f"{n} event{'s' if n != 1 else ''} at {comp_name}, most recently {label}. "
                      "No action needed.",
                      dedupe_key=f"fyi:{registration_id}:{partner_reg_id}", comp_id=reg["comp_id"])
    return cur.lastrowid


def scratch_entry(conn, entry_id: int, by_registration_id: str) -> None:
    e = conn.execute("SELECT * FROM entries WHERE entry_id=?", (entry_id,)).fetchone()
    if not e or by_registration_id not in (e["lead_registration_id"], e["follow_registration_id"]):
        raise EntryError("Entry not found.")
    conn.execute("UPDATE entries SET status='scratched' WHERE entry_id=?", (entry_id,))
    conn.execute("UPDATE tba_pool SET status='withdrawn' WHERE entry_id=? AND status IN ('waiting','waitlisted')",
                 (entry_id,))
    # A pending proposal involving this entry is withdrawn; the other dancer goes back to the pool.
    for p in conn.execute("SELECT * FROM tba_proposals WHERE status='pending' AND ? IN (entry_a, entry_b)",
                          (entry_id,)).fetchall():
        conn.execute("UPDATE tba_proposals SET status='declined' WHERE proposal_id=?", (p["proposal_id"],))
        other = p["entry_b"] if p["entry_a"] == entry_id else p["entry_a"]
        conn.execute("UPDATE tba_pool SET status='waiting' WHERE entry_id=? AND status='proposed'", (other,))
        conn.execute("UPDATE tba_pool SET status='withdrawn' WHERE entry_id=?", (entry_id,))
    from core import matching  # local import: matching depends on this module
    matching.return_partner_after_scratch(conn, entry_id, by_registration_id)


def entries_by_dance(conn, registration_id: str) -> dict:
    """Sign-up screen view of my entries, one key per dance row (the couples event id):
    {couples_event_id: {"couple": info | None, "solo": info | None}}.
    A row can hold one couples entry (partner or TBA) and, separately, the Solo Proficiency entry."""
    out: dict = {}
    for e in _active_entries_for(conn, registration_id):
        ev = conn.execute("SELECT * FROM events WHERE event_id=?", (e["event_id"],)).fetchone()
        mode = entry_mode(conn, e)
        key = e["event_id"]
        if ev["is_solo_proficiency"]:
            base = conn.execute(
                "SELECT event_id FROM events WHERE comp_id=? AND style_id=? AND level_id=? AND dance_id=? "
                "AND is_solo_proficiency=0", (ev["comp_id"], ev["style_id"], ev["level_id"], ev["dance_id"])).fetchone()
            key = base[0] if base else key
        info = {"entry_id": e["entry_id"], "event_id": e["event_id"], "mode": mode, "status": e["status"],
                "my_role": "lead" if e["lead_registration_id"] == registration_id else "follow", "partner_name": None,
                "partner_school": None, "partner_profile_id": None}
        if mode == "partner":
            other = e["follow_registration_id"] if e["lead_registration_id"] == registration_id else e["lead_registration_id"]
            p = get_registration(conn, other)
            info.update(partner_name=short_name(p["first_name"], p["last_name"]), partner_school=p["school"],
                        partner_profile_id=p["profile_id"])
        if ev["is_solo_proficiency"]:  # solo entries keep the dancer in the lead slot; role comes from the event
            info["my_role"] = "lead" if ev["role_restriction"] == "leader" else "follow"
        out.setdefault(key, {"couple": None, "solo": None})["solo" if mode == "solo" else "couple"] = info
    return out


def set_dance(conn, registration_id: str, couples_event_id: int, mode: str | None,
              partner_profile_id: int | None = None, role: str | None = None) -> None:
    """Couples part of a sign-up row: partner / tba, or None to remove. Replaces any existing couples entry."""
    current = (entries_by_dance(conn, registration_id).get(couples_event_id) or {}).get("couple")
    if current:
        if current["mode"] == mode and (mode != "partner" or current["partner_profile_id"] == partner_profile_id):
            return
        scratch_entry(conn, current["entry_id"], registration_id)
    if mode is None:
        return
    if mode == "tba":
        add_entry(conn, registration_id, couples_event_id, "tba", role=role)
        return
    if mode != "partner":
        raise EntryError("Unknown entry mode.")
    if not partner_profile_id:
        raise EntryError("Pick a partner for this style first.")
    reg = get_registration(conn, registration_id)
    style = conn.execute("SELECT s.name FROM events e JOIN styles s USING(style_id) WHERE e.event_id=?",
                         (couples_event_id,)).fetchone()[0]
    my_role = role or (reg["role"] if reg["role"] != "both" else "lead")
    partner = resolve_partner(conn, reg, partner_profile_id, my_role, style)
    add_entry(conn, registration_id, couples_event_id, "partner", partner["registration_id"], role=my_role)


def set_solo(conn, registration_id: str, couples_event_id: int, solo_event_id: int | None,
             role: str | None = None) -> None:
    """Solo Proficiency part of a sign-up row: enter solo_event_id, or remove with None."""
    current = (entries_by_dance(conn, registration_id).get(couples_event_id) or {}).get("solo")
    if current:
        if current["event_id"] == solo_event_id:
            return
        scratch_entry(conn, current["entry_id"], registration_id)
    if solo_event_id:
        add_entry(conn, registration_id, solo_event_id, "solo", role=role)


# ---------------------------------------------------------------------------
# Pricing and simulated payment
# ---------------------------------------------------------------------------

def price_order(conn, registration_id: str) -> dict:
    """Itemized total for this dancer only (registration fee + their share of each entry)."""
    reg = get_registration(conn, registration_id)
    comp = _comp(conn, reg["comp_id"])
    lines = []
    for e in _active_entries_for(conn, registration_id):
        ev = conn.execute(
            "SELECT e.fee, e.is_solo_proficiency, e.role_restriction, s.name AS style, l.name AS level, d.name AS dance "
            "FROM events e JOIN styles s USING(style_id) JOIN levels l USING(level_id) JOIN dances d USING(dance_id) "
            "WHERE e.event_id=?", (e["event_id"],)).fetchone()
        mode = entry_mode(conn, e)
        if mode == "partner":
            other = e["follow_registration_id"] if e["lead_registration_id"] == registration_id else e["lead_registration_id"]
            p = get_registration(conn, other)
            detail = f"With {short_name(p['first_name'], p['last_name'])} · {p['school']}"
        elif mode == "tba":
            detail = "TBA · partner assigned by matching"
        else:
            detail = f"Solo Proficiency · {ev['role_restriction'].title()}s"
        lines.append({"entry_id": e["entry_id"], "label": f"{ev['level']} {ev['style']} · {ev['dance']}",
                      "detail": detail, "mode": mode, "status": e["status"], "fee": ev["fee"]})
    events_total = sum(l["fee"] for l in lines)
    total = comp["registration_fee"] + events_total
    paid = conn.execute(
        "SELECT COALESCE(SUM(amount),0) FROM orders WHERE registration_id=? AND status='paid'",
        (registration_id,)).fetchone()[0]
    return {"registration_id": registration_id, "registration_fee": comp["registration_fee"],
            "lines": lines, "events_total": events_total, "total": total, "paid": paid,
            "due": round(max(total - paid, 0), 2), "status": reg["status"]}


def pay(conn, registration_id: str) -> dict:
    """Simulated TEST MODE payment of the amount due. Marks the registration paid and
    re-checks partner entry statuses. Returns the order."""
    price = price_order(conn, registration_id)
    reg = get_registration(conn, registration_id)
    now = clock.to_iso(clock.get_now(conn))
    if price["due"] <= 0 and reg["status"] == "paid":
        last = conn.execute("SELECT * FROM orders WHERE registration_id=? ORDER BY order_id DESC LIMIT 1",
                            (registration_id,)).fetchone()
        return dict(last) if last else {}
    cur = conn.execute(
        "INSERT INTO orders(order_no, registration_id, date, amount, status, test_mode) VALUES (?,?,?,?, 'paid', 1)",
        (f"TMP-{registration_id}-{now}", registration_id, now, price["due"]))
    oid = cur.lastrowid
    order_no = f"ORD-{100000 + oid}"
    receipt = f"TEST-RCPT-{registration_id}-{oid:03d}"
    conn.execute("UPDATE orders SET order_no=?, receipt_no=? WHERE order_id=?", (order_no, receipt, oid))
    conn.execute("INSERT INTO payments(order_id, amount, method, paid_at, test_mode) VALUES (?,?, 'test_card', ?, 1)",
                 (oid, price["due"], now))
    conn.execute("UPDATE registrations SET status='paid', order_id=? WHERE registration_id=?", (oid, registration_id))
    for e in _active_entries_for(conn, registration_id):
        if entry_mode(conn, e) == "partner":
            conn.execute("UPDATE entries SET status=? WHERE entry_id=?",
                         (_entry_status(conn, e["lead_registration_id"], e["follow_registration_id"], "partner"),
                          e["entry_id"]))
    comp = _comp(conn, reg["comp_id"])
    notify.create(conn, reg["profile_id"], "registration_confirmed", "Registration confirmed",
                  f"Your registration ({registration_id}) and test-mode payment of ${price['due']:.2f} for "
                  f"{comp['name']} were recorded. Order {order_no}.", comp_id=reg["comp_id"], order_id=oid)
    return dict(conn.execute("SELECT * FROM orders WHERE order_id=?", (oid,)).fetchone())


def get_order(conn, order_id: int) -> dict | None:
    r = conn.execute("SELECT * FROM orders WHERE order_id=?", (order_id,)).fetchone()
    return dict(r) if r else None
