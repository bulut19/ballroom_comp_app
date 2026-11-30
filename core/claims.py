"""Claim past results (SPEC 3.8, 6.4). A dancer links an earlier registration by its
registration ID plus verification (simulated one-time code in the demo). Never by name: the
source's printed name is shown only so the dancer can confirm it is them."""
from __future__ import annotations

import sqlite3

from core import clock
from core import registration as reg


class ClaimError(ValueError):
    pass


def claim_code(registration_id: str) -> str:
    """Simulated one-time verification code (TEST MODE shows it; a real build emails it)."""
    return f"{sum((i + 1) * ord(ch) for i, ch in enumerate(registration_id)) * 7919 % 1_000_000:06d}"


def lookup(conn: sqlite3.Connection, registration_id: str) -> dict:
    rid = (registration_id or "").strip().upper()
    r = conn.execute(
        "SELECT r.*, c.name AS comp_name, c.start_date, s.name AS school FROM registrations r JOIN competitions c USING(comp_id) "
        "LEFT JOIN schools s ON s.school_id = r.school_id WHERE r.registration_id=?", (rid,)).fetchone()
    if not r:
        raise ClaimError("No registration with that ID.")
    if r["profile_id"] is not None:
        raise ClaimError("That registration is already linked to an account.")
    events = conn.execute("SELECT COUNT(*) FROM entries WHERE status != 'scratched' AND ? IN "
                          "(lead_registration_id, follow_registration_id)", (rid,)).fetchone()[0]
    return {"registration_id": rid, "comp_name": r["comp_name"], "date": r["start_date"],
            "name_on_source": r["dancer_name_raw"], "school": r["school"], "events": events}


def claim(conn: sqlite3.Connection, profile_id: int, registration_id: str, code: str) -> dict:
    info = lookup(conn, registration_id)
    if (code or "").strip() != claim_code(info["registration_id"]):
        raise ClaimError("That verification code is not right.")
    comp_id = conn.execute("SELECT comp_id FROM registrations WHERE registration_id=?", (info["registration_id"],)).fetchone()[0]
    if reg.registration_for(conn, profile_id, comp_id):
        raise ClaimError("You already have a registration at that competition.")
    conn.execute("UPDATE registrations SET profile_id=? WHERE registration_id=?", (profile_id, info["registration_id"]))
    conn.execute("INSERT INTO registration_claims(profile_id, registration_id, method, verified_at) VALUES (?,?, 'code', ?)",
                 (profile_id, info["registration_id"], clock.to_iso(clock.get_now(conn))))
    return info
