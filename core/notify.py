"""Creates in-app notifications (inbox + toast). No native push in the MVP.

Categories match the inbox tabs: heats, partners, results, registration.
"""
from __future__ import annotations

import json
import sqlite3

from core import clock

# type -> category
TYPES = {
    "on_deck": "heats",
    "schedule_delay": "heats",
    "announcement": "heats",
    "round_posted": "results",
    "tba_proposed": "partners",
    "tba_matched": "partners",
    "tba_unmatched": "partners",
    "partner_fyi": "partners",
    "registered_by_other": "registration",
    "registration_confirmed": "registration",
}


def enabled(conn: sqlite3.Connection, profile_id: int, ntype: str) -> bool:
    r = conn.execute("SELECT enabled FROM notification_prefs WHERE profile_id=? AND type=?",
                     (profile_id, ntype)).fetchone()
    return True if r is None else bool(r[0])


def create(conn: sqlite3.Connection, profile_id: int, ntype: str, title: str, body: str,
           dedupe_key: str | None = None, **extra) -> int | None:
    """Insert a notification unless the person opted out of this type.

    dedupe_key: if an unread notification with the same key exists, it is updated in place
    (e.g. one 'Alex entered you in 12 events' instead of 12 separate alerts)."""
    if not enabled(conn, profile_id, ntype):
        return None
    now = clock.to_iso(clock.get_now(conn))
    payload = {"title": title, "body": body, "key": dedupe_key, **extra}
    if dedupe_key:
        row = conn.execute(
            "SELECT notification_id FROM notifications WHERE profile_id=? AND read_at IS NULL "
            "AND json_extract(payload_json, '$.key')=?", (profile_id, dedupe_key)).fetchone()
        if row:
            conn.execute("UPDATE notifications SET payload_json=?, created_at=? WHERE notification_id=?",
                         (json.dumps(payload), now, row[0]))
            return row[0]
    cur = conn.execute(
        "INSERT INTO notifications(profile_id, category, type, payload_json, created_at) VALUES (?,?,?,?,?)",
        (profile_id, TYPES[ntype], ntype, json.dumps(payload), now))
    return cur.lastrowid
