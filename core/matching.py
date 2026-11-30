"""TBA matching engine (SPEC 6.1).

Hard eligibility for a proposed pair:
- same event, one lead and one follow,
- DIFFERENT schools (hard rule, never relaxed),
- level-compatible: the couple dances at the higher partner's level (or one above it), nobody dances down,
- no heat conflict for either dancer (heats exist from phase 4; before that there are none),
- not a pair that already declined or let a proposal expire for this event.

Ranking: earliest request first, then fewest schedule conflicts.
Flow: greedy pairing per event -> proposal with expires_at -> both must accept -> on both
accept the two TBA entries merge into one couple entry and both are notified with the
partner's name and school. Decline or timeout returns both to the pool. Surplus dancers
are waitlisted and notified; anyone still unmatched at the TBA deadline is notified.
Matching only applies to two-person couples events; named-partner entries never enter the pool.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import timedelta

from core import clock, notify
from core import registration as reg

PROPOSAL_WINDOW = timedelta(hours=24)


# ---------------------------------------------------------------------------
# Data helpers
# ---------------------------------------------------------------------------

def _pool_rows(conn, comp_id: int, statuses=("waiting", "waitlisted")) -> list[dict]:
    q = f"""
        SELECT p.pool_id, p.entry_id, p.event_id, p.role, p.requested_at, p.status,
               COALESCE(e.lead_registration_id, e.follow_registration_id) AS registration_id,
               r.profile_id, r.school_id, r.levels_json, d.first_name, d.last_name, s.name AS school,
               ev.level_id, l.level_rank AS event_rank, st.name AS style
        FROM tba_pool p
        JOIN entries e ON e.entry_id = p.entry_id
        JOIN registrations r ON r.registration_id = COALESCE(e.lead_registration_id, e.follow_registration_id)
        JOIN dancer_profiles d ON d.profile_id = r.profile_id
        JOIN schools s ON s.school_id = r.school_id
        JOIN events ev ON ev.event_id = p.event_id
        JOIN levels l ON l.level_id = ev.level_id
        JOIN styles st ON st.style_id = ev.style_id
        WHERE ev.comp_id = ? AND e.status = 'tba' AND p.status IN ({','.join('?' * len(statuses))})
        ORDER BY p.requested_at, p.pool_id
    """
    return [dict(r) for r in conn.execute(q, (comp_id, *statuses))]


def _rank_of(conn, level_name: str | None) -> int | None:
    if not level_name:
        return None
    r = conn.execute("SELECT level_rank FROM levels WHERE name=?", (level_name,)).fetchone()
    return r[0] if r else None


def _rank_in_event(conn, row: dict) -> int | None:
    """The dancer's level for this event: the event's level if registered there, else their lowest in the style."""
    v = json.loads(row["levels_json"]).get(row["style"])
    names = [v] if isinstance(v, str) else list(v or [])
    ranks = [_rank_of(conn, n) for n in names]
    return row["event_rank"] if row["event_rank"] in ranks else (min(ranks) if ranks else None)


def level_compatible(rank_a: int | None, rank_b: int | None, event_rank: int) -> bool:
    """The couple dances at the higher partner's level or at most one level above it, and
    nobody dances below their own registered level."""
    a = rank_a if rank_a is not None else event_rank
    b = rank_b if rank_b is not None else event_rank
    return max(a, b) <= event_rank and event_rank - max(a, b) <= 1


def heat_conflicts(conn, registration_id: str, event_id: int) -> int:
    """How many of this dancer's other entries are scheduled in an overlapping heat with event_id.
    Zero until heats exist (phase 4)."""
    target = conn.execute(
        "SELECT h.scheduled_start, h.duration_min FROM heats h JOIN rounds r USING(round_id) "
        "WHERE r.event_id=? ORDER BY r.sequence LIMIT 1", (event_id,)).fetchone()
    if not target:
        return 0
    start = clock.parse(target[0])
    end = start + timedelta(minutes=target[1])
    n = 0
    for (eid,) in conn.execute(
            "SELECT event_id FROM entries WHERE status != 'scratched' AND event_id != ? "
            "AND ? IN (lead_registration_id, follow_registration_id)", (event_id, registration_id)):
        other = conn.execute(
            "SELECT h.scheduled_start, h.duration_min FROM heats h JOIN rounds r USING(round_id) "
            "WHERE r.event_id=? ORDER BY r.sequence LIMIT 1", (eid,)).fetchone()
        if other:
            o_start = clock.parse(other[0])
            if o_start < end and start < o_start + timedelta(minutes=other[1]):
                n += 1
    return n


def _previously_failed(conn, entry_lead: int, entry_follow: int) -> bool:
    return conn.execute(
        "SELECT 1 FROM tba_proposals WHERE status IN ('declined', 'expired') AND "
        "((entry_a=? AND entry_b=?) OR (entry_a=? AND entry_b=?))",
        (entry_lead, entry_follow, entry_follow, entry_lead)).fetchone() is not None


def eligible(conn, a: dict, b: dict) -> tuple[bool, str]:
    """Hard eligibility for pool rows a and b. Returns (ok, reason)."""
    if a["event_id"] != b["event_id"]:
        return False, "different events"
    if {a["role"], b["role"]} != {"lead", "follow"}:
        return False, "needs one lead and one follow"
    if a["school_id"] == b["school_id"]:
        return False, "same school (TBA is always cross-school)"
    if a["profile_id"] == b["profile_id"]:
        return False, "same dancer"
    ra, rb = _rank_in_event(conn, a), _rank_in_event(conn, b)
    if not level_compatible(ra, rb, a["event_rank"]):
        return False, "levels not compatible"
    lead, follow = (a, b) if a["role"] == "lead" else (b, a)
    if _previously_failed(conn, lead["entry_id"], follow["entry_id"]):
        return False, "this pair already declined or expired"
    if heat_conflicts(conn, a["registration_id"], a["event_id"]) or heat_conflicts(conn, b["registration_id"], b["event_id"]):
        return False, "heat conflict"
    return True, ""


# ---------------------------------------------------------------------------
# Matching
# ---------------------------------------------------------------------------

def _label(row: dict, conn) -> str:
    ev = conn.execute("SELECT l.name, s.name, d.name FROM events e JOIN levels l USING(level_id) "
                      "JOIN styles s USING(style_id) JOIN dances d USING(dance_id) WHERE e.event_id=?",
                      (row["event_id"],)).fetchone()
    return f"{ev[0]} {ev[1]} {ev[2]}"


def run_matching(conn: sqlite3.Connection, comp_id: int, auto_accept_except: set[int] | None = None) -> dict:
    """Run one matching pass for a comp. Returns a summary.

    auto_accept_except: demo option. When given, every dancer NOT in this set accepts their
    proposal immediately (so the watched persona sees 'ACCEPTED' on the other side)."""
    expire_proposals(conn, comp_id)
    if close_at_deadline(conn, comp_id):
        return {"proposals": 0, "waitlisted": 0, "closed": True}
    now = clock.get_now(conn)
    comp = dict(conn.execute("SELECT * FROM competitions WHERE comp_id=?", (comp_id,)).fetchone())
    deadline = clock.parse(comp["tba_deadline"])
    expires = now + PROPOSAL_WINDOW
    if deadline and deadline > now:
        expires = min(expires, deadline)

    rows = _pool_rows(conn, comp_id)
    taken: set[int] = set()
    created, rejected = [], []
    by_event: dict[int, list[dict]] = {}
    for r in rows:
        by_event.setdefault(r["event_id"], []).append(r)

    for event_id, pool in by_event.items():
        for dancer in pool:  # earliest request first
            if dancer["pool_id"] in taken:
                continue
            candidates = []
            for other in pool:
                if other["pool_id"] in taken or other["pool_id"] == dancer["pool_id"]:
                    continue
                if other["role"] == dancer["role"]:
                    continue
                ok, why = eligible(conn, dancer, other)
                if not ok:
                    rejected.append((dancer["pool_id"], other["pool_id"], why))
                    continue
                conflicts = heat_conflicts(conn, other["registration_id"], event_id)
                candidates.append((other["requested_at"], conflicts, other["pool_id"], other))
            if not candidates:
                continue
            candidates.sort(key=lambda c: (c[0], c[1], c[2]))
            partner = candidates[0][3]
            lead, follow = (dancer, partner) if dancer["role"] == "lead" else (partner, dancer)
            cur = conn.execute(
                "INSERT INTO tba_proposals(event_id, entry_a, entry_b, proposed_at, expires_at, status) "
                "VALUES (?,?,?,?,?, 'pending')",
                (event_id, lead["entry_id"], follow["entry_id"], clock.to_iso(now), clock.to_iso(expires)))
            pid = cur.lastrowid
            conn.execute("UPDATE tba_pool SET status='proposed' WHERE pool_id IN (?,?)",
                         (lead["pool_id"], follow["pool_id"]))
            taken.update({lead["pool_id"], follow["pool_id"]})
            label = _label(lead, conn)
            for me, them in ((lead, follow), (follow, lead)):
                notify.create(conn, me["profile_id"], "tba_proposed", "TBA match proposed",
                              f"{them['first_name']} {them['last_name']} from {them['school']} "
                              f"({them['role'].title()}) is proposed for {label}. Your response is needed.",
                              proposal_id=pid, comp_id=comp_id)
            created.append(pid)
            if auto_accept_except is not None:
                for side in (lead, follow):
                    if side["profile_id"] not in auto_accept_except:
                        respond(conn, pid, side["profile_id"], True)

    # Surplus: still waiting after the pass -> waitlisted (notify once).
    waitlisted = 0
    for r in _pool_rows(conn, comp_id, statuses=("waiting",)):
        conn.execute("UPDATE tba_pool SET status='waitlisted' WHERE pool_id=?", (r["pool_id"],))
        waitlisted += 1
        notify.create(conn, r["profile_id"], "tba_unmatched", "TBA waitlisted",
                      f"No eligible cross-school {'follow' if r['role'] == 'lead' else 'lead'} is available yet for "
                      f"{_label(r, conn)}. You stay on the waitlist and are matched if someone joins before the deadline.",
                      dedupe_key=f"waitlist:{r['pool_id']}", comp_id=comp_id)
    return {"proposals": len(created), "proposal_ids": created, "waitlisted": waitlisted,
            "rejected_pairs": rejected, "closed": False}


# ---------------------------------------------------------------------------
# Responses, expiry, deadline
# ---------------------------------------------------------------------------

def _proposal(conn, proposal_id: int) -> dict:
    return dict(conn.execute("SELECT * FROM tba_proposals WHERE proposal_id=?", (proposal_id,)).fetchone())


def _side_info(conn, entry_id: int) -> dict:
    r = conn.execute(
        "SELECT r.registration_id, r.profile_id, d.first_name, d.last_name, s.name AS school, "
        "CASE WHEN e.lead_registration_id IS NOT NULL THEN 'lead' ELSE 'follow' END AS role "
        "FROM entries e JOIN registrations r ON r.registration_id = COALESCE(e.lead_registration_id, e.follow_registration_id) "
        "JOIN dancer_profiles d ON d.profile_id = r.profile_id JOIN schools s ON s.school_id = r.school_id "
        "WHERE e.entry_id=?", (entry_id,)).fetchone()
    return dict(r)


def _return_to_pool(conn, p: dict) -> None:
    conn.execute("UPDATE tba_pool SET status='waiting' WHERE entry_id IN (?,?) AND status='proposed'",
                 (p["entry_a"], p["entry_b"]))


def respond(conn: sqlite3.Connection, proposal_id: int, profile_id: int, accept: bool) -> dict:
    """Accept or decline. Both must accept; on both accept the entries merge."""
    expire_proposals(conn)
    p = _proposal(conn, proposal_id)
    if p["status"] != "pending":
        raise reg.EntryError(f"This proposal is already {p['status']}.")
    a, b = _side_info(conn, p["entry_a"]), _side_info(conn, p["entry_b"])
    if profile_id == a["profile_id"]:
        me, them, col = a, b, "accepted_a"
    elif profile_id == b["profile_id"]:
        me, them, col = b, a, "accepted_b"
    else:
        raise reg.EntryError("This proposal is not yours.")
    label = _label({"event_id": p["event_id"]}, conn)
    comp_id = conn.execute("SELECT comp_id FROM events WHERE event_id=?", (p["event_id"],)).fetchone()[0]

    if not accept:
        conn.execute(f"UPDATE tba_proposals SET {col}=0, status='declined' WHERE proposal_id=?", (proposal_id,))
        _return_to_pool(conn, p)
        notify.create(conn, them["profile_id"], "tba_unmatched", "TBA match declined",
                      f"The proposed match for {label} was declined. You are back in the TBA pool.",
                      proposal_id=proposal_id, comp_id=comp_id)
        return _proposal(conn, proposal_id)

    conn.execute(f"UPDATE tba_proposals SET {col}=1 WHERE proposal_id=?", (proposal_id,))
    p = _proposal(conn, proposal_id)
    if p["accepted_a"] == 1 and p["accepted_b"] == 1:
        _merge(conn, p, a, b)
        for x, y in ((a, b), (b, a)):
            notify.create(conn, x["profile_id"], "tba_matched", "TBA matched",
                          f"You're matched for {label} with {y['first_name']} {y['last_name']} "
                          f"({y['school']}, {y['role'].title()}). Both of you accepted.",
                          proposal_id=proposal_id, comp_id=comp_id)
    return _proposal(conn, proposal_id)


def _merge(conn, p: dict, lead: dict, follow: dict) -> None:
    """Both accepted: entry_a (the lead's TBA entry) becomes the couple entry; entry_b is retired."""
    conn.execute("UPDATE tba_proposals SET status='accepted' WHERE proposal_id=?", (p["proposal_id"],))
    number = conn.execute("SELECT back_number FROM registrations WHERE registration_id=?",
                          (lead["registration_id"],)).fetchone()[0]
    status = reg._entry_status(conn, lead["registration_id"], follow["registration_id"], "partner")
    conn.execute("UPDATE entries SET follow_registration_id=?, couple_number=?, status=? WHERE entry_id=?",
                 (follow["registration_id"], number, status, p["entry_a"]))
    conn.execute("UPDATE entries SET status='scratched' WHERE entry_id=?", (p["entry_b"],))
    conn.execute("UPDATE tba_pool SET status='matched' WHERE entry_id IN (?,?)", (p["entry_a"], p["entry_b"]))


def expire_proposals(conn: sqlite3.Connection, comp_id: int | None = None) -> int:
    """Pending proposals past expires_at expire; both dancers return to the pool."""
    now = clock.to_iso(clock.get_now(conn))
    q = "SELECT p.* FROM tba_proposals p JOIN events e USING(event_id) WHERE p.status='pending' AND p.expires_at < ?"
    args: tuple = (now,)
    if comp_id:
        q += " AND e.comp_id=?"
        args = (now, comp_id)
    n = 0
    for p in [dict(r) for r in conn.execute(q, args)]:
        conn.execute("UPDATE tba_proposals SET status='expired' WHERE proposal_id=?", (p["proposal_id"],))
        _return_to_pool(conn, p)
        label = _label({"event_id": p["event_id"]}, conn)
        for entry in (p["entry_a"], p["entry_b"]):
            side = _side_info(conn, entry)
            notify.create(conn, side["profile_id"], "tba_unmatched", "TBA proposal expired",
                          f"The match proposal for {label} expired before both dancers accepted. "
                          "You are back in the TBA pool.", proposal_id=p["proposal_id"])
        n += 1
    return n


def close_at_deadline(conn: sqlite3.Connection, comp_id: int) -> bool:
    """After the TBA deadline, anyone still waiting is marked unmatched and notified."""
    comp = conn.execute("SELECT tba_deadline FROM competitions WHERE comp_id=?", (comp_id,)).fetchone()
    deadline = clock.parse(comp[0]) if comp and comp[0] else None
    if not deadline or clock.get_now(conn) <= deadline:
        return False
    for r in _pool_rows(conn, comp_id):
        conn.execute("UPDATE tba_pool SET status='unmatched' WHERE pool_id=?", (r["pool_id"],))
        notify.create(conn, r["profile_id"], "tba_unmatched", "TBA unmatched",
                      f"The TBA deadline passed without a cross-school partner for {_label(r, conn)}. "
                      "This entry will not be danced and is not charged at check-in.", comp_id=comp_id)
    return True


def return_partner_after_scratch(conn: sqlite3.Connection, entry_id: int, scratched_by: str) -> None:
    """Scratch after a TBA match: the other dancer gets a fresh TBA entry back in the pool."""
    p = conn.execute("SELECT * FROM tba_proposals WHERE status='accepted' AND entry_a=?", (entry_id,)).fetchone()
    if not p:
        return
    e = conn.execute("SELECT * FROM entries WHERE entry_id=?", (entry_id,)).fetchone()
    other = e["follow_registration_id"] if e["lead_registration_id"] == scratched_by else e["lead_registration_id"]
    if not other:
        return
    role = "follow" if other == e["follow_registration_id"] else "lead"
    reg.add_entry(conn, other, e["event_id"], "tba", role=role)
    oinfo = reg.get_registration(conn, other)
    notify.create(conn, oinfo["profile_id"], "tba_unmatched", "Partner scratched",
                  f"Your TBA partner scratched {_label({'event_id': e['event_id']}, conn)}. "
                  "You are back in the TBA pool.", comp_id=oinfo["comp_id"])
