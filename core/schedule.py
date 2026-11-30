"""Heat schedule builder (auto-draft). Runs when a comp's heat list is published, i.e. after
registration closes (Demo Control moves the live comp to stage B).

- Rounds per event from the number of couples: 25+ -> First Round, Quarterfinal, Semifinal, Final;
  13-24 -> Quarterfinal, Semifinal, Final;
  8-12 -> Semifinal, Final; up to 7 -> Final only.
- Floor A runs Latin and Smooth, Floor B runs Rhythm and Standard; Solo Proficiency events
  run on their style's floor (single-ring comps put everything on the one ring).
- Morning: every first round (straight finals included), then semifinals; lunch at 1:35 PM
  for 30 minutes; afternoon: the remaining rounds. Every event's rounds stay in order.
- Lone Star anchors (PROJECT-NOTES section 6): Floor A heat 45 = Silver Latin Rumba first round at
  10:52, heat 47 = Silver Latin Cha Cha first round at 11:06, heat 61 = Silver Smooth Waltz first
  round at 12:10. Heat durations on Floor A are spread so those times hold.
- A dancer is never in two overlapping heats (Floor B heats are swapped to clear clashes).
"""
from __future__ import annotations

import sqlite3
from datetime import date, datetime, time, timedelta

from core import clock

DAY_START = time(9, 0)
LUNCH = (time(13, 35), 30)
AFTERNOON_HEAT_MIN = 3.0
FLOOR_B_HEAT_MIN = 3.5
FLOOR_B_FIRST_NUMBER = 501
ANCHORS = {45: ("Silver", "Latin", "Rumba"), 47: ("Silver", "Latin", "Cha Cha"), 61: ("Silver", "Smooth", "Waltz")}
ANCHOR_TIMES = {45: time(10, 52), 46: time(10, 59), 47: time(11, 6), 61: time(12, 10)}
FLOOR_A_STYLES = {"Latin", "Smooth"}


def round_names(n_couples: int) -> list[str]:
    """Rounds by field size: big championship fields open with a first round (24 recalled to the quarterfinal)."""
    if n_couples >= 25:
        return ["First Round", "Quarterfinal", "Semifinal", "Final"]
    if n_couples >= 13:
        return ["Quarterfinal", "Semifinal", "Final"]
    if n_couples >= 8:
        return ["Semifinal", "Final"]
    return ["Final"]


def _events_with_couples(conn, comp_id: int) -> list[dict]:
    rows = conn.execute(
        """
        SELECT e.event_id, e.is_solo_proficiency, s.name AS style, s.sort_order AS so, l.name AS level,
               l.level_rank AS lr, d.name AS dance, d.sort_order AS dso,
               SUM(CASE WHEN en.status != 'scratched' AND (en.follow_registration_id IS NOT NULL
                        OR e.is_solo_proficiency = 1) AND en.status != 'tba' THEN 1 ELSE 0 END) AS n
        FROM events e JOIN styles s USING(style_id) JOIN levels l USING(level_id) JOIN dances d USING(dance_id)
        LEFT JOIN entries en ON en.event_id = e.event_id
        WHERE e.comp_id = ? GROUP BY e.event_id
        """, (comp_id,)).fetchall()
    return [dict(r) for r in rows if r["n"] > 0 or (r["level"], r["style"], r["dance"]) in ANCHORS.values()
            and not r["is_solo_proficiency"]]


def _at(day: date, t: time) -> datetime:
    return datetime.combine(day, t)


def build_schedule(conn: sqlite3.Connection, comp_id: int) -> dict:
    """(Re)build rounds, heats and schedule items for a comp. Returns counts."""
    if conn.execute("SELECT 1 FROM heats h JOIN rounds r USING(round_id) JOIN events e USING(event_id) "
                    "WHERE e.comp_id=? LIMIT 1", (comp_id,)).fetchone():
        return {"built": False}
    from core import wizard  # wizard-made comps carry their own plan (rings per style, times)
    plan = wizard.get_plan(conn, comp_id)
    if plan:
        return _build_from_plan(conn, comp_id, plan)
    comp = dict(conn.execute("SELECT * FROM competitions WHERE comp_id=?", (comp_id,)).fetchone())
    day = date.fromisoformat(comp["start_date"])
    rings = [dict(r) for r in conn.execute("SELECT * FROM rings WHERE comp_id=? ORDER BY ring_id", (comp_id,))]
    ring_a = rings[0]
    ring_b = rings[1] if len(rings) > 1 else rings[0]

    # Rounds per event.
    events = _events_with_couples(conn, comp_id)
    rounds_by_event: dict[int, list[tuple[int, str]]] = {}
    for ev in events:
        names = round_names(max(ev["n"], 1))
        rounds_by_event[ev["event_id"]] = []
        for seq, name in enumerate(names, 1):
            rid = conn.execute("INSERT INTO rounds(event_id, name, sequence) VALUES (?,?,?)",
                               (ev["event_id"], name, seq)).lastrowid
            rounds_by_event[ev["event_id"]].append((rid, name))

    def key(ev):
        return (ev["so"], ev["lr"], ev["is_solo_proficiency"], ev["dso"])

    on_a = [ev for ev in events if ev["style"] in FLOOR_A_STYLES]
    on_b = [ev for ev in events if ev not in on_a]
    if ring_a is ring_b:
        on_a, on_b = events, []

    # ---------------- Floor A order ----------------
    anchor_ids = {}
    for num, (lvl, sty, dan) in ANCHORS.items():
        ev = next((e for e in on_a if (e["level"], e["style"], e["dance"]) == (lvl, sty, dan)), None)
        if ev:
            anchor_ids[num] = ev["event_id"]
    anchored = set(anchor_ids.values())

    # Morning: every event's first round (straight finals included), then semifinals of 3-round events.
    # Afternoon: the anchors' later rounds, then the remaining semifinals and finals, in event order.
    first_rounds = [rounds_by_event[e["event_id"]][0][0] for e in sorted(on_a, key=key) if e["event_id"] not in anchored]
    semis = [rounds_by_event[e["event_id"]][1][0] for e in sorted(on_a, key=key)
             if e["event_id"] not in anchored and len(rounds_by_event[e["event_id"]]) == 3]
    morning = first_rounds + semis
    for num in sorted(anchor_ids):
        morning.insert(min(num - 1, len(morning)), rounds_by_event[anchor_ids[num]][0][0])
    seen, afternoon_unique = set(morning), []
    # Semifinals first (anchors first among them), then every final, so callbacks can post in between.
    later = [r for e in sorted(on_a, key=key) if e["event_id"] in anchored
             for r, name in rounds_by_event[e["event_id"]][1:] if name != "Final"]
    later += [r for e in sorted(on_a, key=key) for r, name in rounds_by_event[e["event_id"]][1:] if name != "Final"]
    later += [r for e in sorted(on_a, key=key) for r, name in rounds_by_event[e["event_id"]][1:] if name == "Final"]
    for r in later:
        if r not in seen:
            afternoon_unique.append(r)
            seen.add(r)

    # Floor A timing: piecewise so the anchors land on their times.
    starts_a = []
    n_morning = len(morning)
    lunch_at = _at(day, LUNCH[0])

    def span(i0, i1, t0, t1):
        n = max(i1 - i0, 1)
        step = (t1 - t0) / n
        return [t0 + step * k for k in range(n)], step

    segments = [(0, 44, _at(day, DAY_START), _at(day, ANCHOR_TIMES[45])),
                (44, 46, _at(day, ANCHOR_TIMES[45]), _at(day, ANCHOR_TIMES[47])),
                (46, 60, _at(day, ANCHOR_TIMES[47]), _at(day, ANCHOR_TIMES[61])),
                (60, n_morning, _at(day, ANCHOR_TIMES[61]), lunch_at)]
    durations_a = []
    for i0, i1, t0, t1 in segments:
        i1 = min(i1, n_morning)
        if i0 >= i1:
            continue
        times, step = span(i0, i1, t0, t1)
        starts_a += times
        durations_a += [step.total_seconds() / 60] * len(times)
    t = lunch_at + timedelta(minutes=LUNCH[1])
    for _ in afternoon_unique:
        starts_a.append(t)
        durations_a.append(AFTERNOON_HEAT_MIN)
        t += timedelta(minutes=AFTERNOON_HEAT_MIN)

    heat_rows = []  # (round_id, ring_id, number, start, duration)
    for i, rid in enumerate(morning + afternoon_unique):
        heat_rows.append([rid, ring_a["ring_id"], i + 1, starts_a[i], durations_a[i]])

    # ---------------- Floor B ----------------
    if on_b:
        b_first = [rounds_by_event[e["event_id"]][0][0] for e in sorted(on_b, key=key)]
        b_semis = [rounds_by_event[e["event_id"]][1][0] for e in sorted(on_b, key=key)
                   if len(rounds_by_event[e["event_id"]]) == 3]
        b_finals = [rounds_by_event[e["event_id"]][-1][0] for e in sorted(on_b, key=key)
                    if len(rounds_by_event[e["event_id"]]) > 1]
        t = _at(day, DAY_START)
        number = FLOOR_B_FIRST_NUMBER
        lunch_done = False
        for rid in b_first + b_semis + b_finals:
            if not lunch_done and t + timedelta(minutes=FLOOR_B_HEAT_MIN) > lunch_at:
                t = lunch_at + timedelta(minutes=LUNCH[1])
                lunch_done = True
            heat_rows.append([rid, ring_b["ring_id"], number, t, FLOOR_B_HEAT_MIN])
            number += 1
            t += timedelta(minutes=FLOOR_B_HEAT_MIN)

    _resolve_clashes(conn, heat_rows, ring_b["ring_id"])

    for rid, ring_id, number, start, dur in heat_rows:
        hid = conn.execute(
            "INSERT INTO heats(round_id, ring_id, heat_number, scheduled_start, duration_min) VALUES (?,?,?,?,?)",
            (rid, ring_id, number, clock.to_iso(start), round(dur, 3))).lastrowid
        conn.execute("INSERT INTO schedule_items(comp_id, ring_id, type, heat_id, start, duration_min) "
                     "VALUES (?,?, 'heat', ?,?,?)", (comp_id, ring_id, hid, clock.to_iso(start), round(dur, 3)))
    for ring in {ring_a["ring_id"], ring_b["ring_id"]}:
        conn.execute("INSERT INTO schedule_items(comp_id, ring_id, type, label, start, duration_min) "
                     "VALUES (?,?, 'break', 'Lunch / Break', ?, ?)", (comp_id, ring, clock.to_iso(lunch_at), LUNCH[1]))
    return {"built": True, "heats": len(heat_rows), "rounds": sum(len(v) for v in rounds_by_event.values())}


def _build_from_plan(conn: sqlite3.Connection, comp_id: int, plan: dict) -> dict:
    """Heat list for a comp set up in the wizard: each style runs on its assigned ring; morning =
    first rounds then semifinals, lunch at the planned time, then finals; fixed heat length."""
    comp = dict(conn.execute("SELECT * FROM competitions WHERE comp_id=?", (comp_id,)).fetchone())
    day = date.fromisoformat(comp["start_date"])
    rings = {r["name"]: r["ring_id"] for r in conn.execute("SELECT * FROM rings WHERE comp_id=? ORDER BY ring_id", (comp_id,))}
    day_start = _at(day, time.fromisoformat(plan["day_start"]))
    lunch_at = _at(day, time.fromisoformat(plan["lunch"]))
    lunch_min, heat_min = int(plan["lunch_min"]), float(plan["heat_min"])
    events = _events_with_couples(conn, comp_id)
    rounds_by_event = {}
    for ev in events:
        rounds_by_event[ev["event_id"]] = []
        for seq, name in enumerate(round_names(max(ev["n"], 1)), 1):
            rid = conn.execute("INSERT INTO rounds(event_id, name, sequence) VALUES (?,?,?)",
                               (ev["event_id"], name, seq)).lastrowid
            rounds_by_event[ev["event_id"]].append((rid, name))
    key = lambda ev: (ev["so"], ev["lr"], ev["is_solo_proficiency"], ev["dso"])  # noqa: E731
    heat_rows = []
    for ring_name, ring_id in rings.items():
        evs = sorted([e for e in events if plan["style_rings"].get(e["style"]) == ring_name], key=key)
        order = [rounds_by_event[e["event_id"]][0][0] for e in evs]
        order += [rounds_by_event[e["event_id"]][1][0] for e in evs if len(rounds_by_event[e["event_id"]]) == 3]
        order += [rounds_by_event[e["event_id"]][-1][0] for e in evs if len(rounds_by_event[e["event_id"]]) > 1]
        t, lunch_done = day_start, False
        for rid in order:
            if not lunch_done and t + timedelta(minutes=heat_min) > lunch_at:
                t = max(t, lunch_at) + timedelta(minutes=lunch_min)
                lunch_done = True
            heat_rows.append([rid, ring_id, 0, t, heat_min])
            t += timedelta(minutes=heat_min)
        conn.execute("INSERT INTO schedule_items(comp_id, ring_id, type, label, start, duration_min) "
                     "VALUES (?,?, 'break', 'Lunch / Break', ?, ?)", (comp_id, ring_id, clock.to_iso(lunch_at), lunch_min))
    for n, h in enumerate(sorted(heat_rows, key=lambda r: (r[3], r[1])), 1):
        h[2] = n
    for rid, ring_id, number, start, dur in heat_rows:
        hid = conn.execute("INSERT INTO heats(round_id, ring_id, heat_number, scheduled_start, duration_min) VALUES (?,?,?,?,?)",
                           (rid, ring_id, number, clock.to_iso(start), dur)).lastrowid
        conn.execute("INSERT INTO schedule_items(comp_id, ring_id, type, heat_id, start, duration_min) VALUES (?,?, 'heat', ?,?,?)",
                     (comp_id, ring_id, hid, clock.to_iso(start), dur))
    return {"built": True, "heats": len(heat_rows), "rounds": sum(len(v) for v in rounds_by_event.values())}


def _dancers_by_round(conn, round_ids) -> dict[int, set[str]]:
    out = {}
    for rid in round_ids:
        ev = conn.execute("SELECT event_id FROM rounds WHERE round_id=?", (rid,)).fetchone()[0]
        regs = set()
        for e in conn.execute("SELECT lead_registration_id, follow_registration_id FROM entries "
                              "WHERE event_id=? AND status != 'scratched'", (ev,)):
            regs.update(x for x in e if x)
        out[rid] = regs
    return out


def _resolve_clashes(conn, heat_rows: list[list], ring_b_id: int, passes: int = 4) -> None:
    """Swap Floor B heat times until no dancer is in two overlapping heats (best effort)."""
    who = _dancers_by_round(conn, [h[0] for h in heat_rows])

    def overlap(h1, h2):
        e1 = h1[3] + timedelta(minutes=h1[4])
        e2 = h2[3] + timedelta(minutes=h2[4])
        return h1[3] < e2 and h2[3] < e1

    def clashes(h):
        return [o for o in heat_rows if o is not h and o[1] != h[1] and overlap(h, o) and who[h[0]] & who[o[0]]]

    b_rows = [h for h in heat_rows if h[1] == ring_b_id]
    for _ in range(passes):
        changed = False
        for h in b_rows:
            if not clashes(h):
                continue
            for other in b_rows:
                if other is h:
                    continue
                h[3], other[3] = other[3], h[3]
                if not clashes(h) and not clashes(other):
                    changed = True
                    break
                h[3], other[3] = other[3], h[3]
        if not changed:
            break
    # Keep Floor B numbering in time order after swaps.
    for n, h in enumerate(sorted(b_rows, key=lambda r: r[3])):
        h[2] = FLOOR_B_FIRST_NUMBER + n
