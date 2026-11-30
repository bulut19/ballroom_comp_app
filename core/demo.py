"""Demo stages and Demo Control actions (BUILD_PLAN section 5). Everything is TEST MODE.

Stages: A pre-comp (real clock) -> B comp day live (simulated clock) -> C results posted.
- Start Next Heat from stage A publishes the heat list (auto-draft schedule), moves the
  simulated clock to comp day and puts Heat 45 on Floor A at 10:52; every press then
  ends the heat on the floor and starts the next one (both logged as organizer taps).
- Add 12-min Delay is an organizer report: Floor A is 12 minutes behind (Confirmed).
- Simulate results posted late logs indirect evidence on Floor B (two in a row -> Likely).
- Send Announcement notifies every registered dancer.
Consistency (PROJECT-NOTES section 6): before going live, the demo persona (Maya) is made to
hold the canonical entries so later screens agree, even if the operator skipped sign-up.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, time, timedelta

from core import clock, delay, notify, schedule
from core import registration as reg
from core.adapters import mock

PERSONA_CODE = "MC-4821"
PARTNER_CODE = "AR-3307"
PERSONA_LEVELS = {"Latin": "Silver", "Smooth": "Silver", "Rhythm": "Bronze", "Standard": "Silver"}
PERSONA_PARTNER_DANCES = [("Latin", "Cha Cha"), ("Latin", "Rumba"), ("Smooth", "Foxtrot")]
PERSONA_TBA_DANCE = ("Smooth", "Waltz")
FIRST_LIVE_HEAT = 45
PERSONA_COUPLE = 214
_T, _F = True, False
# Scripted outcomes for couple #214 at the live comp (PROJECT-NOTES section 6). Everyone else is simulated.
PERSONA_SCRIPTS = {
    ("Collegiate Silver Latin Cha Cha", "Quarterfinal", PERSONA_COUPLE): [_T, _T, _F, _T, _T, _F, _T],   # 5 of 7
    ("Collegiate Silver Latin Cha Cha", "Semifinal", PERSONA_COUPLE): [_T, _T, _F, _T, _T, _T, _T],      # 6 of 7
    ("Collegiate Silver Latin Cha Cha", "Final", PERSONA_COUPLE): [3, 2, 4, 3, 2, 3, 3],
    ("Collegiate Silver Latin Cha Cha", "place", PERSONA_COUPLE): 3,                                    # 3rd of 6
    ("Collegiate Silver Latin Rumba", "Quarterfinal", PERSONA_COUPLE): [_T, _T, _T, _T, _F, _T, _T],
    ("Collegiate Silver Latin Rumba", "Semifinal", PERSONA_COUPLE): [_T, _T, _T, _F, _T, _T, _T],        # 6 of 7
    ("Collegiate Silver Smooth Foxtrot", "Quarterfinal", PERSONA_COUPLE): [_T, _F, _T, _T, _F, _T, _F],  # 4 of 7
    ("Collegiate Silver Smooth Foxtrot", "Semifinal", PERSONA_COUPLE): [_F, _T, _F, _F, _F, _F, _F],
}
CHA_CHA_FINAL = "Collegiate Silver Latin Cha Cha"


def _state(conn) -> dict:
    return dict(conn.execute("SELECT key, value FROM demo_state").fetchall())


def _set(conn, key: str, value: str) -> None:
    conn.execute("INSERT INTO demo_state(key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                 (key, value))


def stage(conn) -> str:
    return _state(conn).get("stage", "A")


def live_comp_id(conn) -> int:
    return int(_state(conn)["live_comp_id"])


def rings(conn, comp_id: int) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM rings WHERE comp_id=? ORDER BY ring_id", (comp_id,))]


def _profile(conn, code: str) -> int | None:
    r = conn.execute("SELECT profile_id FROM dancer_profiles WHERE account_code=?", (code,)).fetchone()
    return r[0] if r else None


def ensure_persona_entries(conn, comp_id: int) -> list[str]:
    """Give Maya the canonical Lone Star entries if the demo skipped them. Returns what was added."""
    maya, alex = _profile(conn, PERSONA_CODE), _profile(conn, PARTNER_CODE)
    if not maya:
        return []
    added = []
    r = reg.registration_for(conn, maya, comp_id)
    if not r:
        rid = reg.register(conn, maya, comp_id, "follow", "Collegiate", PERSONA_LEVELS, check_open=False)
        added.append("registration")
    else:
        rid = r["registration_id"]
    groups = {g["style"]: g for g in reg.list_events(conn, comp_id, rid)}
    current = reg.entries_by_dance(conn, rid)
    for style, dance in PERSONA_PARTNER_DANCES:
        row = next((x for x in groups.get(style, {}).get("rows", []) if x["dance"] == dance), None)
        if row and not (current.get(row["event_id"]) or {}).get("couple"):
            try:
                reg.set_dance(conn, rid, row["event_id"], "partner", partner_profile_id=alex)
                added.append(f"{style} {dance} with Alex")
            except reg.EntryError:
                pass
    style, dance = PERSONA_TBA_DANCE
    row = next((x for x in groups.get(style, {}).get("rows", []) if x["dance"] == dance), None)
    if row and not (current.get(row["event_id"]) or {}).get("couple"):
        reg.set_dance(conn, rid, row["event_id"], "tba")
        added.append(f"{style} {dance} TBA")
    if reg.get_registration(conn, rid)["status"] != "paid":
        reg.pay(conn, rid)
        added.append("test-mode payment")
    return added


def go_live(conn: sqlite3.Connection, comp_id: int) -> dict:
    """Stage A -> B: publish the heat list and put Heat 45 on Floor A at 10:52 (simulated)."""
    added = ensure_persona_entries(conn, comp_id)
    built = schedule.build_schedule(conn, comp_id)
    comp = dict(conn.execute("SELECT * FROM competitions WHERE comp_id=?", (comp_id,)).fetchone())
    floor_a = rings(conn, comp_id)[0]
    heats = conn.execute("SELECT heat_id, heat_number, scheduled_start FROM heats WHERE ring_id=? "
                         "ORDER BY scheduled_start, heat_number", (floor_a["ring_id"],)).fetchall()
    first = next((h for h in heats if h["heat_number"] == FIRST_LIVE_HEAT), heats[0])
    start = clock.parse(first["scheduled_start"])
    # Heats before the first live one are history: danced earlier this morning (no live signals).
    conn.execute("UPDATE heats SET status='ended' WHERE ring_id=? AND scheduled_start < ?",
                 (floor_a["ring_id"], first["scheduled_start"]))
    conn.execute("UPDATE heats SET status='started' WHERE heat_id=?", (first["heat_id"],))
    conn.execute("INSERT INTO heat_status_log(heat_id, ring_id, status, ts, source, detail) VALUES (?,?, 'started', ?, 'organizer', NULL)",
                 (first["heat_id"], floor_a["ring_id"], clock.to_iso(start)))
    _set(conn, "stage", "B")
    _set(conn, "sim_clock", clock.to_iso(start))
    return {"added": added, "schedule": built, "comp": comp["name"]}


def start_next_heat(conn: sqlite3.Connection, comp_id: int, ring_id: int | None = None) -> dict:
    """End the heat on the floor and start the next one (organizer tap, Confirmed)."""
    info: dict = {}
    if stage(conn) == "A":
        info = go_live(conn, comp_id)
    ring_id = ring_id or rings(conn, comp_id)[0]["ring_id"]
    rs = delay.ring_status(conn, ring_id)
    heats = rs["heats"]
    cur = rs["current"]
    cur_idx = next((i for i, h in enumerate(heats) if cur and h["heat_id"] == cur["heat_id"]), -1)
    nxt = next((h for h in heats[cur_idx + 1:] if h["status"] == "scheduled"), None)
    if not nxt:
        return {**info, "done": True, "message": "No more heats on this ring."}
    now = clock.get_now(conn)
    eta = delay.eta_for(conn, nxt["heat_id"])["eta"]
    begin = max(now, eta)
    if cur:
        conn.execute("UPDATE heats SET status='ended' WHERE heat_id=?", (cur["heat_id"],))
        conn.execute("INSERT INTO heat_status_log(heat_id, ring_id, status, ts, source) VALUES (?,?, 'ended', ?, 'organizer')",
                     (cur["heat_id"], ring_id, clock.to_iso(begin)))
    conn.execute("UPDATE heats SET status='started' WHERE heat_id=?", (nxt["heat_id"],))
    conn.execute("INSERT INTO heat_status_log(heat_id, ring_id, status, ts, source) VALUES (?,?, 'started', ?, 'organizer')",
                 (nxt["heat_id"], ring_id, clock.to_iso(begin)))
    _set(conn, "sim_clock", clock.to_iso(begin))
    sent = delay.check_alerts(conn, comp_id)
    return {**info, "ended": cur["heat_number"] if cur else None, "started": nxt["heat_number"],
            "at": begin, "alerts": sent}


def add_delay(conn: sqlite3.Connection, comp_id: int, minutes: int = 12, ring_id: int | None = None) -> dict:
    if stage(conn) == "A":
        raise reg.EntryError("Start the comp day first (Start Next Heat).")
    ring_id = ring_id or rings(conn, comp_id)[0]["ring_id"]
    conn.execute("INSERT INTO heat_status_log(heat_id, ring_id, status, ts, source, detail) "
                 "VALUES (NULL, ?, 'delay', ?, 'organizer', ?)", (ring_id, clock.to_iso(clock.get_now(conn)), str(minutes)))
    return {"minutes": minutes, "alerts": delay.check_alerts(conn, comp_id)}


def simulate_results_late(conn: sqlite3.Connection, comp_id: int, minutes: int = 8, ring_id: int | None = None) -> dict:
    """Indirect evidence: a round's results posted `minutes` later than expected on a ring."""
    if stage(conn) == "A":
        raise reg.EntryError("Start the comp day first (Start Next Heat).")
    rs_ = rings(conn, comp_id)
    ring_id = ring_id or rs_[-1]["ring_id"]
    conn.execute("INSERT INTO heat_status_log(heat_id, ring_id, status, ts, source, detail) "
                 "VALUES (NULL, ?, 'results_late', ?, 'results_late', ?)",
                 (ring_id, clock.to_iso(clock.get_now(conn)), str(minutes)))
    status = delay.ring_status(conn, ring_id)
    return {"tier": status["tier"], "offset": status["offset"], "alerts": delay.check_alerts(conn, comp_id)}


def send_announcement(conn: sqlite3.Connection, comp_id: int, text: str) -> int:
    text = (text or "").strip()
    if not text:
        raise reg.EntryError("Write an announcement first.")
    name = conn.execute("SELECT name FROM competitions WHERE comp_id=?", (comp_id,)).fetchone()[0]
    n = 0
    for (pid,) in conn.execute("SELECT DISTINCT profile_id FROM registrations WHERE comp_id=? AND profile_id IS NOT NULL",
                               (comp_id,)).fetchall():
        notify.create(conn, pid, "announcement", f"Announcement · {name}", text, comp_id=comp_id)
        n += 1
    return n


def live_summary(conn: sqlite3.Connection, comp_id: int) -> list[dict]:
    """Per-ring line for Demo Control and the schedule banner."""
    out = []
    for r in rings(conn, comp_id):
        rs = delay.ring_status(conn, r["ring_id"])
        out.append({"ring": r["name"], "ring_id": r["ring_id"], "tier": rs["tier"], "offset": rs["offset"],
                    "reason": rs["reason"], "current": rs["current"]["heat_number"] if rs["current"] else None,
                    "has_heats": bool(rs["heats"])})
    return out


# ---------------------------------------------------------------------------
# Results posting (stage C)
# ---------------------------------------------------------------------------

def _advance_ring(conn, comp_id: int, ring_id: int, stop) -> int:
    """Start heats on a ring until stop(next_heat) is true. Organizer taps, no alerts. Returns heats started."""
    n = 0
    while True:
        rs = delay.ring_status(conn, ring_id)
        cur = rs["current"]
        cur_idx = next((i for i, h in enumerate(rs["heats"]) if cur and h["heat_id"] == cur["heat_id"]), -1)
        nxt = next((h for h in rs["heats"][cur_idx + 1:] if h["status"] == "scheduled"), None)
        if not nxt or stop(nxt):
            return n
        begin = max(clock.get_now(conn), delay.eta_for(conn, nxt["heat_id"])["eta"])
        if cur:
            conn.execute("UPDATE heats SET status='ended' WHERE heat_id=?", (cur["heat_id"],))
            conn.execute("INSERT INTO heat_status_log(heat_id, ring_id, status, ts, source) VALUES (?,?, 'ended', ?, 'organizer')",
                         (cur["heat_id"], ring_id, clock.to_iso(begin)))
        conn.execute("UPDATE heats SET status='started' WHERE heat_id=?", (nxt["heat_id"],))
        conn.execute("INSERT INTO heat_status_log(heat_id, ring_id, status, ts, source) VALUES (?,?, 'started', ?, 'organizer')",
                     (nxt["heat_id"], ring_id, clock.to_iso(begin)))
        _set(conn, "sim_clock", clock.to_iso(begin))
        n += 1


def _post_danced(conn, comp_id: int, finals: bool) -> dict:
    """Simulated tabulator posts every danced round (callbacks, and finals if asked) in heat order,
    then the MockAdapter imports them. A round counts as danced when its heat has ended on a live ring,
    or its scheduled end has passed on a ring without live signals."""
    now = clock.get_now(conn)
    mock.write_judges(conn, comp_id)
    scorer = mock.MockScorer(PERSONA_SCRIPTS, seed=comp_id)
    cache: dict = {}
    posted = 0
    for h in conn.execute(
            "SELECT h.*, ro.name AS round_name FROM heats h JOIN rounds ro USING(round_id) JOIN rings r ON r.ring_id = h.ring_id "
            "WHERE r.comp_id=? ORDER BY h.scheduled_start, h.heat_number", (comp_id,)).fetchall():
        if h["round_name"] == "Final" and not finals:
            continue
        e = delay.eta_for(conn, h["heat_id"], cache)
        if e["tier"] == "scheduled":
            danced = e["scheduled"] + timedelta(minutes=h["duration_min"]) <= now
            end = e["scheduled"] + timedelta(minutes=h["duration_min"])
        else:
            danced = h["status"] == "ended"
            end = e["eta"] + timedelta(minutes=h["duration_min"])
        if not danced:
            continue
        posted += 1 if scorer.post_round(conn, h["round_id"], clock.to_iso(min(end + timedelta(minutes=4), now))) else 0
    imported = mock.MockAdapter().import_results(conn, comp_id)
    return {"rounds_posted": posted, "imported": imported["rounds"]}


def post_callbacks(conn: sqlite3.Connection, comp_id: int) -> dict:
    """Run Floor A up to the afternoon finals block and post every danced callback round (stage C)."""
    info = go_live(conn, comp_id) if stage(conn) == "A" else {}
    floor_a = rings(conn, comp_id)[0]["ring_id"]
    lunch_end = conn.execute("SELECT start, duration_min FROM schedule_items WHERE ring_id=? AND type='break'",
                             (floor_a,)).fetchone()
    after = clock.parse(lunch_end[0]) + timedelta(minutes=lunch_end[1]) if lunch_end else None
    started = _advance_ring(conn, comp_id, floor_a,
                            lambda h: h["round_name"] == "Final" and (after is None or h["sched"] >= after))
    out = _post_danced(conn, comp_id, finals=False)
    _set(conn, "stage", "C")
    return {**info, **out, "heats_run": started, "at": clock.get_now(conn)}


def post_finals(conn: sqlite3.Connection, comp_id: int) -> dict:
    """Run Floor A through the Silver Latin Cha Cha final and post every danced round, finals included."""
    if stage(conn) != "C":
        post_callbacks(conn, comp_id)
    floor_a = rings(conn, comp_id)[0]["ring_id"]
    target = conn.execute(
        "SELECT h.heat_id, h.scheduled_start FROM heats h JOIN rounds ro USING(round_id) JOIN events e USING(event_id) "
        "WHERE h.ring_id=? AND e.name=? AND ro.name='Final'", (floor_a, CHA_CHA_FINAL)).fetchone()
    started = 0
    if target:
        # keep starting heats until the one after the Cha Cha final is on the floor (so the final has ended)
        started = _advance_ring(conn, comp_id, floor_a, lambda h: h["sched"] > clock.parse(target["scheduled_start"])
                                and conn.execute("SELECT status FROM heats WHERE heat_id=?", (target["heat_id"],)).fetchone()[0] == "ended")
    out = _post_danced(conn, comp_id, finals=True)
    _set(conn, "stage", "C")
    return {**out, "heats_run": started, "at": clock.get_now(conn)}
