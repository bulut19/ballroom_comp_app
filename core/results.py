"""Round and final results shaped for the UI (screens 08 and 09). BCE-style layout:
callback rounds = couple number, couple, one column per judge with a check, total;
finals = couple number, couple, each judge's placement, official place (as published).
The app never computes a place; it shows the source's published place."""
from __future__ import annotations

import sqlite3

from core import registration as reg

ROUND_ORDER = {"First Round": 0, "Quarterfinal": 1, "Semifinal": 2, "Final": 3}


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _event(conn, event_id):
    return dict(conn.execute(
        "SELECT e.*, s.name AS style, s.sort_order AS so, l.name AS level, l.level_rank AS lr, d.name AS dance, "
        "d.sort_order AS dso, c.name AS comp_name, c.start_date FROM events e JOIN styles s USING(style_id) "
        "JOIN levels l USING(level_id) JOIN dances d USING(dance_id) JOIN competitions c USING(comp_id) WHERE e.event_id=?",
        (event_id,)).fetchone())


def label(ev: dict) -> str:
    return f"{ev['level']} {ev['style']} · {ev['dance']}" + (" (Solo)" if ev["is_solo_proficiency"] else "")


def _couple_name(conn, entry) -> str:
    names = []
    for rid in (entry["lead_registration_id"], entry["follow_registration_id"]):
        if not rid:
            continue
        r = reg.get_registration(conn, rid)
        names.append(f"{r['first_name']} {r['last_name']}" if r["first_name"] else (r["dancer_name_raw"] or rid))
    return " & ".join(names)


def posted_rounds(conn, event_id: int) -> list[dict]:
    out = []
    for r in conn.execute("SELECT * FROM rounds WHERE event_id=? ORDER BY sequence", (event_id,)).fetchall():
        if r["name"] == "Final":
            ok = conn.execute("SELECT 1 FROM final_marks WHERE round_id=? LIMIT 1", (r["round_id"],)).fetchone()
        else:
            ok = conn.execute("SELECT 1 FROM round_results WHERE round_id=? LIMIT 1", (r["round_id"],)).fetchone()
        if ok:
            out.append(dict(r))
    return out


def _judges(conn, round_id) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT j.judge_id, j.label, j.full_name FROM event_judges ej JOIN judges j USING(judge_id) WHERE ej.round_id=? "
        "ORDER BY CAST(substr(j.label, 2) AS INTEGER)", (round_id,))]


def my_entry_for_event(conn, profile_id: int, event_id: int):
    return conn.execute(
        "SELECT en.* FROM entries en JOIN registrations r ON r.registration_id IN (en.lead_registration_id, en.follow_registration_id) "
        "WHERE en.event_id=? AND r.profile_id=? AND en.status NOT IN ('scratched') ORDER BY en.entry_id DESC LIMIT 1",
        (event_id, profile_id)).fetchone()


def entry_summary(conn, entry, n_judges_hint: int | None = None) -> dict:
    """Latest posted outcome for one entry: what the results card shows."""
    ev = _event(conn, entry["event_id"])
    rounds = posted_rounds(conn, entry["event_id"])
    fr = conn.execute("SELECT * FROM final_results WHERE entry_id=?", (entry["entry_id"],)).fetchone()
    out = {"event_id": entry["event_id"], "label": label(ev), "status": "pending", "text": "No results posted yet",
           "pill": ("PENDING", ""), "field_size": fr["field_size"] if fr else None, "sort": (ev["so"], ev["lr"], ev["dso"])}
    if entry["status"] == "tba":
        out.update(text="TBA partner not confirmed \u00b7 not danced", pill=("TBA", "amber"))
        return out
    mine = None
    for r in rounds:
        if r["name"] == "Final":
            marks = conn.execute("SELECT COUNT(*) FROM final_marks WHERE round_id=? AND entry_id=?",
                                 (r["round_id"], entry["entry_id"])).fetchone()[0]
            if marks:
                mine = ("final", r, marks)
        else:
            rr = conn.execute("SELECT * FROM round_results WHERE round_id=? AND entry_id=?",
                              (r["round_id"], entry["entry_id"])).fetchone()
            if rr:
                mine = ("callback", r, rr)
    if not mine:
        return out
    kind, r, data = mine
    n_judges = len(_judges(conn, r["round_id"]))
    if kind == "final":
        finalists = conn.execute("SELECT COUNT(DISTINCT entry_id) FROM final_marks WHERE round_id=?", (r["round_id"],)).fetchone()[0]
        place = fr["final_place"] if fr else None
        out.update(status="final", text=f"Final · {ordinal(place)} of {finalists} · {n_judges} judges scored",
                   pill=("FINAL", "lav"), place=place, finalists=finalists)
    elif data["advanced"]:
        out.update(status="advanced", text=f"{r['name']} · {data['total_marks']} of {n_judges} judges recalled you",
                   pill=("ADVANCED", "positive"))
    else:
        out.update(status="out", text=f"{r['name']} · {data['total_marks']} of {n_judges} judge callbacks · not recalled",
                   pill=(r["name"].upper(), "amber"))
    return out


def my_results(conn, profile_id: int, comp_id: int) -> list[dict]:
    """Screen 08 'My Results': one card per entry of mine at this comp."""
    entries = conn.execute(
        "SELECT DISTINCT en.* FROM entries en JOIN events e USING(event_id) JOIN registrations r ON r.registration_id IN "
        "(en.lead_registration_id, en.follow_registration_id) WHERE e.comp_id=? AND r.profile_id=? AND en.status != 'scratched'",
        (comp_id, profile_id)).fetchall()
    rows = [entry_summary(conn, e) for e in entries]
    rows.sort(key=lambda r: (r["status"] == "pending", r["sort"]))
    return rows


def all_results(conn, comp_id: int, style: str | None = None, level: str | None = None) -> list[dict]:
    """Screen 08 'All Results': every event at the comp with at least one posted round."""
    out = []
    for e in conn.execute("SELECT DISTINCT ro.event_id FROM rounds ro JOIN events e USING(event_id) WHERE e.comp_id=?", (comp_id,)):
        rounds = posted_rounds(conn, e[0])
        if not rounds:
            continue
        ev = _event(conn, e[0])
        if (style and ev["style"] != style) or (level and ev["level"] != level):
            continue
        last = rounds[-1]
        out.append({"event_id": e[0], "label": label(ev), "text": f"{last['name']} posted · {len(rounds)} round(s)",
                    "pill": ("FINAL", "lav") if last["name"] == "Final" else (last["name"].upper(), ""),
                    "sort": (ev["so"], ev["lr"], ev["is_solo_proficiency"], ev["dso"])})
    out.sort(key=lambda r: r["sort"])
    return out


def round_detail(conn, event_id: int, profile_id: int | None = None) -> dict:
    """Screen 09 data: header, my per-round recall marks, BCE callback matrices, final scoresheet."""
    ev = _event(conn, event_id)
    me = my_entry_for_event(conn, profile_id, event_id) if profile_id else None
    rounds_all = [dict(r) for r in conn.execute("SELECT * FROM rounds WHERE event_id=? ORDER BY sequence", (event_id,))]
    posted = {r["round_id"] for r in posted_rounds(conn, event_id)}
    field = None
    out_rounds = []
    for r in rounds_all:
        judges = _judges(conn, r["round_id"])
        info = {"round_id": r["round_id"], "name": r["name"], "posted": r["round_id"] in posted, "judges": judges,
                "rows": [], "mine": None}
        if not info["posted"]:
            out_rounds.append(info)
            continue
        if r["name"] == "Final":
            places = {x["entry_id"]: x["final_place"] for x in conn.execute(
                "SELECT entry_id, final_place FROM final_results WHERE event_id=? AND final_place IS NOT NULL", (event_id,))}
            for (eid,) in conn.execute("SELECT DISTINCT entry_id FROM final_marks WHERE round_id=?", (r["round_id"],)).fetchall():
                entry = conn.execute("SELECT * FROM entries WHERE entry_id=?", (eid,)).fetchone()
                marks = {m["judge_id"]: m["placement_given"] for m in conn.execute(
                    "SELECT judge_id, placement_given FROM final_marks WHERE round_id=? AND entry_id=?", (r["round_id"], eid))}
                row = {"entry_id": eid, "number": entry["couple_number"], "couple": _couple_name(conn, entry),
                       "marks": [marks.get(j["judge_id"]) for j in judges], "place": places.get(eid),
                       "mine": bool(me and me["entry_id"] == eid)}
                info["rows"].append(row)
                if row["mine"]:
                    info["mine"] = row
            info["rows"].sort(key=lambda x: x["place"] or 99)
        else:
            for rr in conn.execute("SELECT * FROM round_results WHERE round_id=?", (r["round_id"],)).fetchall():
                entry = conn.execute("SELECT * FROM entries WHERE entry_id=?", (rr["entry_id"],)).fetchone()
                marks = {m["judge_id"]: m["marked"] for m in conn.execute(
                    "SELECT judge_id, marked FROM callback_marks WHERE round_id=? AND entry_id=?", (r["round_id"], rr["entry_id"]))}
                row = {"entry_id": rr["entry_id"], "number": entry["couple_number"], "couple": _couple_name(conn, entry),
                       "marks": [bool(marks.get(j["judge_id"])) for j in judges], "total": rr["total_marks"],
                       "advanced": bool(rr["advanced"]), "mine": bool(me and me["entry_id"] == rr["entry_id"])}
                info["rows"].append(row)
                if row["mine"]:
                    info["mine"] = row
            info["rows"].sort(key=lambda x: (-x["total"], x["number"] or 0))
        if field is None:
            field = len(info["rows"])
        out_rounds.append(info)
    fr = conn.execute("SELECT * FROM final_results WHERE entry_id=?", (me["entry_id"],)).fetchone() if me else None
    if fr:
        field = fr["field_size"]
    final = next((r for r in out_rounds if r["name"] == "Final" and r["posted"]), None)
    headline = None
    if me:
        mine_rounds = [r for r in out_rounds if r["mine"]]
        if final and final["mine"]:
            headline = f"Final: {ordinal(final['mine']['place'])} of {len(final['rows'])}"
        elif mine_rounds:
            last = mine_rounds[-1]
            headline = (f"{last['name']}: advanced" if last["mine"].get("advanced") else f"Reached {last['name']}")
        else:
            headline = "No results posted yet"
    return {"event_id": event_id, "label": label(ev), "comp_name": ev["comp_name"], "comp_id": ev["comp_id"],
            "couple_number": me["couple_number"] if me else None, "field_size": field, "rounds": out_rounds,
            "headline": headline, "is_mine": bool(me)}
