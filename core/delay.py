"""Delay engine and ETA estimates (SPEC 6.2, PROJECT-NOTES section 9).

Confidence tiers, per ring:
- Confirmed: a direct floor signal exists (organizer/volunteer tap: heat started, delay reported).
- Likely: no direct signal, but results posted late on two consecutive events.
- Scheduled: no live evidence. Scheduled times are shown and labeled "not live".
A direct signal always wins over indirect evidence (reconcile).

ETA for an upcoming heat H on a ring:
    eta(H) = scheduled(H) + max(0, offset - breaks between now and H) + drift x heats_before(H)
where offset is the ring's current delay (measured lateness of the heat on the floor, or the
latest reported delay, whichever is larger), breaks absorb delay, and drift is how much recent
heats ran over their scheduled length (rolling average, excluding reported delays).

Alerts fire only when the projected start of a dancer's next heat moves 10+ minutes since the
last alert, or when they cross the on-deck thresholds (5 and 2 heats away). Never on the
Scheduled tier: no live claim without a live signal.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta

from core import clock, notify

SHIFT_ALERT_MIN = 10
ON_DECK_LEVELS = (5, 2)
DIRECT = ("organizer", "volunteer")
DRIFT_WINDOW = 5


def _heats(conn, ring_id: int) -> list[dict]:
    rows = conn.execute(
        """
        SELECT h.*, r.name AS round_name, r.event_id, e.name AS event_name, e.is_solo_proficiency,
               l.name AS level, s.name AS style, d.name AS dance
        FROM heats h JOIN rounds r USING(round_id) JOIN events e USING(event_id)
        JOIN levels l USING(level_id) JOIN styles s USING(style_id) JOIN dances d USING(dance_id)
        WHERE h.ring_id = ? ORDER BY h.scheduled_start, h.heat_number
        """, (ring_id,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["sched"] = clock.parse(d["scheduled_start"])
        out.append(d)
    return out


def _logs(conn, ring_id: int) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT l.* FROM heat_status_log l LEFT JOIN heats h ON h.heat_id = l.heat_id "
        "WHERE COALESCE(l.ring_id, h.ring_id) = ? ORDER BY l.ts, l.log_id", (ring_id,))]


def _breaks(conn, ring_id: int) -> list[tuple[datetime, float]]:
    return [(clock.parse(r[0]), r[1]) for r in conn.execute(
        "SELECT start, duration_min FROM schedule_items WHERE ring_id=? AND type='break'", (ring_id,))]


def ring_status(conn: sqlite3.Connection, ring_id: int) -> dict:
    """Live state of one ring: tier, offset (minutes), heat on the floor, signals."""
    heats = _heats(conn, ring_id)
    logs = _logs(conn, ring_id)
    started = {l["heat_id"]: clock.parse(l["ts"]) for l in logs if l["status"] == "started"}
    ended = {l["heat_id"]: clock.parse(l["ts"]) for l in logs if l["status"] == "ended"}
    current = next((h for h in reversed(heats) if h["status"] == "started"), None)
    direct = [l for l in logs if l["source"] in DIRECT]

    tier, offset, reason = "scheduled", 0.0, "No live signal"
    if direct:
        tier = "confirmed"
        measured = 0.0
        if current and current["heat_id"] in started:
            measured = (started[current["heat_id"]] - current["sched"]).total_seconds() / 60
        reported = sum(float(l["detail"] or 0) for l in direct if l["status"] == "delay")
        offset = max(measured, reported, 0.0)
        reason = "Direct floor signal"
    else:
        late = [l for l in logs if l["status"] == "results_late"]
        if len(late) >= 2:
            tier = "likely"
            offset = sum(float(l["detail"] or 0) for l in late[-2:]) / 2
            reason = "Results posted late twice in a row"
        elif late:
            reason = "One late results signal (Likely needs two in a row)"

    # Drift: recent heats that ran longer than scheduled (reported delays excluded).
    drift = 0.0
    done = [h for h in heats if h["heat_id"] in started and h["heat_id"] in ended][-DRIFT_WINDOW:]
    if done:
        over = []
        for h in done:
            actual = (ended[h["heat_id"]] - started[h["heat_id"]]).total_seconds() / 60
            reported = sum(float(l["detail"] or 0) for l in direct if l["status"] == "delay"
                           and started[h["heat_id"]] <= clock.parse(l["ts"]) <= ended[h["heat_id"]])
            over.append(actual - h["duration_min"] - reported)
        drift = max(0.0, sum(over) / len(over))
    return {"ring_id": ring_id, "tier": tier, "offset": round(offset, 1), "drift": round(drift, 2),
            "reason": reason, "current": current, "heats": heats, "started": started, "ended": ended,
            "live": bool(direct) or tier == "likely"}


def eta_for(conn, heat_id: int, status_cache: dict | None = None) -> dict:
    """ETA and labels for one heat."""
    ring_id = conn.execute("SELECT ring_id FROM heats WHERE heat_id=?", (heat_id,)).fetchone()[0]
    cache = status_cache if status_cache is not None else {}
    if ring_id not in cache:
        cache[ring_id] = ring_status(conn, ring_id)
    rs = cache[ring_id]
    heats = rs["heats"]
    idx = next(i for i, h in enumerate(heats) if h["heat_id"] == heat_id)
    h = heats[idx]
    out = {"heat_id": heat_id, "heat_number": h["heat_number"], "ring_id": ring_id, "scheduled": h["sched"],
           "status": h["status"], "tier": rs["tier"], "heats_away": None, "offset": 0.0}
    if h["heat_id"] in rs["started"]:
        out["eta"] = rs["started"][h["heat_id"]]
        out["offset"] = round((out["eta"] - h["sched"]).total_seconds() / 60, 1)
        return out
    if h["status"] != "scheduled":  # danced before live signals began: show the scheduled time
        out["eta"] = h["sched"]
        return out
    cur_idx = next((i for i, x in enumerate(heats) if rs["current"] and x["heat_id"] == rs["current"]["heat_id"]), None)
    if cur_idx is not None and idx > cur_idx:
        out["heats_away"] = idx - cur_idx
    if rs["tier"] == "scheduled":
        out["eta"] = h["sched"]
        return out
    ref = rs["current"]["sched"] if rs["current"] else clock.get_now(conn)
    absorbed = sum(dur for start, dur in _breaks(conn, ring_id) if ref <= start < h["sched"])
    between = (idx - cur_idx - 1) if cur_idx is not None and idx > cur_idx else 0
    eff = max(0.0, rs["offset"] - absorbed) + rs["drift"] * max(between, 0)
    out["eta"] = h["sched"] + timedelta(minutes=eff)
    out["offset"] = round(eff, 1)
    return out


# ---------------------------------------------------------------------------
# Alerts
# ---------------------------------------------------------------------------

def _fmt(t: datetime) -> str:
    return t.strftime("%-I:%M %p")


def upcoming_heats(conn, registration_id: str, cache: dict | None = None) -> list[dict]:
    """The dancer's first-round heats that have not started, soonest first, each with its ETA.
    On a ring with no live signal, a heat whose scheduled end has passed is presumed danced."""
    cache = cache if cache is not None else {}
    now = clock.get_now(conn)
    out = []
    for (hid,) in conn.execute(
            """
            SELECT h.heat_id FROM heats h JOIN rounds ro USING(round_id) JOIN entries en ON en.event_id = ro.event_id
            WHERE en.status != 'scratched' AND ? IN (en.lead_registration_id, en.follow_registration_id)
              AND h.status = 'scheduled' AND ro.sequence = 1
            ORDER BY h.scheduled_start
            """, (registration_id,)).fetchall():
        e = eta_for(conn, hid, cache)
        dur = conn.execute("SELECT duration_min FROM heats WHERE heat_id=?", (hid,)).fetchone()[0]
        if e["tier"] == "scheduled" and e["scheduled"] + timedelta(minutes=dur) <= now:
            continue
        out.append(e)
    out.sort(key=lambda x: x["eta"])
    return out


def next_heat_for(conn, registration_id: str, cache: dict | None = None) -> dict | None:
    up = upcoming_heats(conn, registration_id, cache)
    return up[0] if up else None


def check_alerts(conn: sqlite3.Connection, comp_id: int) -> int:
    """Send on-deck and delay alerts that are due. Returns how many were sent."""
    sent = 0
    cache: dict = {}
    rings = {r[0]: r[1] for r in conn.execute("SELECT ring_id, name FROM rings WHERE comp_id=?", (comp_id,))}
    regs = conn.execute("SELECT registration_id, profile_id FROM registrations WHERE comp_id=? AND status='paid' "
                        "AND profile_id IS NOT NULL", (comp_id,)).fetchall()
    for rid, pid in regs:
        e = next_heat_for(conn, rid, cache)
        if not e:
            continue
        if e["tier"] == "scheduled":
            continue  # never claim live timing without a live signal
        heat = next(h for h in cache[e["ring_id"]]["heats"] if h["heat_id"] == e["heat_id"])
        label = f"{heat['level']} {heat['style']} {heat['dance']}"
        ring = rings[e["ring_id"]]
        row = conn.execute("SELECT last_eta, on_deck_min FROM eta_alerts WHERE profile_id=? AND heat_id=?",
                           (pid, e["heat_id"])).fetchone()
        last_eta = clock.parse(row[0]) if row and row[0] else e["scheduled"]
        on_deck_min = row[1] if row else None

        if e["heats_away"] is not None:
            level = next((lv for lv in sorted(ON_DECK_LEVELS) if e["heats_away"] <= lv), None)
            if level and (on_deck_min is None or level < on_deck_min):
                n = e["heats_away"]
                if level == 2:
                    body = f"{label} is {n} heat{'s' if n != 1 else ''} away. Head to {ring}."
                else:
                    body = f"{label} is {n} heats away on {ring}. Time to warm up."
                notify.create(conn, pid, "on_deck", "On-deck alert", body, heat_id=e["heat_id"], comp_id=comp_id)
                on_deck_min = level
                sent += 1

        shift = (e["eta"] - last_eta).total_seconds() / 60
        if abs(shift) >= SHIFT_ALERT_MIN:
            tier = "confirmed" if e["tier"] == "confirmed" else "likely, from results posting late"
            behind = round(e["offset"])
            body = (f"{ring} is running approximately {behind} minutes behind ({tier}). "
                    f"Updated ETA for {label}: {_fmt(e['eta'])}.")
            notify.create(conn, pid, "schedule_delay", "Schedule delay", body, heat_id=e["heat_id"], comp_id=comp_id)
            last_eta = e["eta"]
            sent += 1
        conn.execute("INSERT INTO eta_alerts(profile_id, heat_id, last_eta, on_deck_min) VALUES (?,?,?,?) "
                     "ON CONFLICT(profile_id, heat_id) DO UPDATE SET last_eta=excluded.last_eta, "
                     "on_deck_min=excluded.on_deck_min", (pid, e["heat_id"], clock.to_iso(last_eta), on_deck_min))
    return sent
