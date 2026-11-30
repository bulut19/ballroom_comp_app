"""Read models for My Events (screen 06) and the inbox (screen 11)."""
from __future__ import annotations

import json
import sqlite3

from core import clock, matching
from core import registration as reg

ROLE_TITLE = {"lead": "Lead", "follow": "Follow"}


def _event(conn, event_id: int) -> dict:
    return dict(conn.execute(
        "SELECT e.*, s.name AS style, s.sort_order AS style_order, l.name AS level, l.level_rank, "
        "d.name AS dance, d.sort_order AS dance_order FROM events e JOIN styles s USING(style_id) "
        "JOIN levels l USING(level_id) JOIN dances d USING(dance_id) WHERE e.event_id=?", (event_id,)).fetchone())


def my_registrations(conn, profile_id: int) -> list[dict]:
    """Comps this dancer is registered for, upcoming/live first, then past (newest first)."""
    now = clock.get_now(conn).date().isoformat()
    rows = [dict(r) for r in conn.execute(
        "SELECT r.registration_id, r.status, c.comp_id, c.name, c.start_date, c.end_date FROM registrations r "
        "JOIN competitions c USING(comp_id) WHERE r.profile_id=?", (profile_id,))]
    active = sorted([r for r in rows if r["end_date"] >= now], key=lambda r: r["start_date"])
    past = sorted([r for r in rows if r["end_date"] < now], key=lambda r: r["start_date"], reverse=True)
    return active + past


def get_entries(conn, registration_id: str) -> list[dict]:
    """My Entries list: one row per active entry, with a status chip key."""
    me = reg.get_registration(conn, registration_id)
    i_paid = me["status"] == "paid"
    out = []
    for e in conn.execute(
            "SELECT * FROM entries WHERE status != 'scratched' AND ? IN (lead_registration_id, follow_registration_id)",
            (registration_id,)).fetchall():
        ev = _event(conn, e["event_id"])
        mode = reg.entry_mode(conn, e)
        row = {"entry_id": e["entry_id"], "event_id": e["event_id"], "mode": mode,
               "label": f"{ev['level']} {ev['style']} · {ev['dance']}",
               "sort": (ev["style_order"], ev["level_rank"], ev["dance_order"], ev["is_solo_proficiency"]),
               "couple_number": e["couple_number"]}
        if mode == "partner":
            other = e["follow_registration_id"] if e["lead_registration_id"] == registration_id else e["lead_registration_id"]
            p = reg.get_registration(conn, other)
            other_role = "lead" if other == e["lead_registration_id"] else "follow"
            via_tba = conn.execute("SELECT 1 FROM tba_proposals WHERE status='accepted' AND entry_a=?",
                                   (e["entry_id"],)).fetchone()
            row["detail"] = (f"With {reg.short_name(p['first_name'], p['last_name'])} · {ROLE_TITLE[other_role]}"
                             + (f" · {p['school']} (TBA match)" if via_tba else ""))
            row["chip"] = ("confirmed" if e["status"] == "confirmed" else "unpaid" if not i_paid else "partner_unpaid")
        elif mode == "solo":
            row["detail"] = f"Solo Proficiency · {ev['role_restriction'].title()}s"
            row["chip"] = "confirmed" if i_paid else "unpaid"
        else:
            pool = conn.execute("SELECT status FROM tba_pool WHERE entry_id=? ORDER BY pool_id DESC LIMIT 1",
                                (e["entry_id"],)).fetchone()
            state = pool[0] if pool else "waiting"
            row["detail"] = {"waiting": "TBA · in the pool, waiting for matching",
                             "proposed": "TBA · match proposal pending",
                             "waitlisted": "TBA · waitlisted (no cross-school partner yet)",
                             "unmatched": "TBA · unmatched at the deadline"}.get(state, f"TBA · {state}")
            row["chip"] = "pending"
        out.append(row)
    out.sort(key=lambda r: r["sort"])
    return out


def _remaining(expires_at: str, now) -> str:
    secs = (clock.parse(expires_at) - now).total_seconds()
    if secs <= 0:
        return "expired"
    h, m = int(secs // 3600), int(secs % 3600 // 60)
    return f"{h}h remaining" if h else f"{m}m remaining"


def get_proposals(conn, profile_id: int, comp_id: int | None = None) -> list[dict]:
    """TBA proposals involving this dancer (pending first), shaped for the proposal card."""
    matching.expire_proposals(conn, comp_id)
    now = clock.get_now(conn)
    out = []
    for p in conn.execute("SELECT * FROM tba_proposals ORDER BY proposal_id DESC").fetchall():
        a, b = matching._side_info(conn, p["entry_a"]), matching._side_info(conn, p["entry_b"])
        if profile_id not in (a["profile_id"], b["profile_id"]):
            continue
        ev = _event(conn, p["event_id"])
        if comp_id and ev["comp_id"] != comp_id:
            continue
        me_a = a["profile_id"] == profile_id
        me, them = (a, b) if me_a else (b, a)
        out.append({
            "proposal_id": p["proposal_id"], "status": p["status"], "event_id": p["event_id"],
            "label": f"{ev['level']} {ev['style']} · {ev['dance']}",
            "my_role": me["role"], "me_accepted": p["accepted_a" if me_a else "accepted_b"],
            "them_accepted": p["accepted_b" if me_a else "accepted_a"],
            "them_name": f"{them['first_name']} {them['last_name']}", "them_school": them["school"],
            "them_role": them["role"], "them_initials": (them["first_name"][0] + them["last_name"][0]).upper(),
            "cross_school": me["school"] != them["school"],
            "expires_at": p["expires_at"], "remaining": _remaining(p["expires_at"], now),
        })
    out.sort(key=lambda x: (x["status"] != "pending", -x["proposal_id"]))
    return out


def tba_overview(conn, registration_id: str) -> list[dict]:
    """TBA Matching tab: every TBA request of mine (including ones already matched)."""
    out = []
    for r in conn.execute(
            "SELECT p.*, e.status AS entry_status FROM tba_pool p JOIN entries e USING(entry_id) "
            "WHERE (p.role='lead' AND e.lead_registration_id=?) OR (p.role='follow' AND e.follow_registration_id=?) "
            "ORDER BY p.pool_id DESC", (registration_id, registration_id)).fetchall():
        ev = _event(conn, r["event_id"])
        counts = dict(conn.execute(
            "SELECT role, COUNT(*) FROM tba_pool WHERE event_id=? AND status IN ('waiting','waitlisted') GROUP BY role",
            (r["event_id"],)).fetchall())
        out.append({"pool_id": r["pool_id"], "event_id": r["event_id"], "status": r["status"], "role": r["role"],
                    "label": f"{ev['level']} {ev['style']} · {ev['dance']}", "requested_at": r["requested_at"],
                    "leads_waiting": counts.get("lead", 0), "follows_waiting": counts.get("follow", 0)})
    return out


def requests(conn, profile_id: int) -> list[dict]:
    """Requests tab: partner FYIs and registrations made for me by someone else."""
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM notifications WHERE profile_id=? AND type IN ('partner_fyi','registered_by_other') "
        "ORDER BY created_at DESC", (profile_id,))]
    for r in rows:
        r["payload"] = json.loads(r["payload_json"])
    return rows


# ---------------------------------------------------------------------------
# Inbox
# ---------------------------------------------------------------------------

def get_notifications(conn, profile_id: int, category: str | None = None) -> list[dict]:
    q = "SELECT * FROM notifications WHERE profile_id=?"
    args: list = [profile_id]
    if category:
        q += " AND category=?"
        args.append(category)
    rows = [dict(r) for r in conn.execute(q + " ORDER BY created_at DESC, notification_id DESC", args)]
    for r in rows:
        r["payload"] = json.loads(r["payload_json"])
    return rows


def time_ago(ts: str, now) -> str:
    t = clock.parse(ts)
    secs = (now - t).total_seconds()
    if secs < 60:
        return "Now"
    if secs < 3600:
        return f"{int(secs // 60)} min ago"
    if t.date() == now.date():
        return f"{int(secs // 3600)} h ago"
    if (now.date() - t.date()).days == 1:
        return "Yesterday"
    return f"{t.strftime('%b')} {t.day}, {t.year}"
