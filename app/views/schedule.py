"""Screen 07: My Schedule. My Events / Full Schedule, ring status banners, Up Next card with
a confidence-labeled ETA, timeline rows. Refreshes every 3 seconds (mock live status)."""
from __future__ import annotations

from datetime import datetime

import streamlit as st

from app import router
from app.ui import components as ui
from core import db


def _comp_and_reg(pid: int):
    regs = [r for r in db.my_registrations(pid) if r["status"] == "paid"]
    live_id = db.get_live_comp_id()
    reg = next((r for r in regs if r["comp_id"] == live_id), regs[0] if regs else None)
    comp_id = reg["comp_id"] if reg else live_id
    return db.get_comp(comp_id), (reg["registration_id"] if reg else None)


@st.fragment(run_every="3s")
def _live(comp: dict, rid: str | None) -> None:
    data = db.get_schedule(registration_id=rid, comp_id=comp["comp_id"])
    tab = ui.segmented("sch_tab", ["My Events", "Full Schedule"] if rid else ["Full Schedule"])

    if not data["published"]:
        ui.html(ui.placeholder("Heat list not published yet",
                               "Heat times appear after registration closes. Until there is a live floor signal, "
                               "times are labeled Scheduled · not live."))
        ui.html(ui.note("Time updates are simulated. Confidence is shown as confirmed, likely, or scheduled."))
        return

    items = data["items"]
    day = datetime.strptime(comp["start_date"], "%Y-%m-%d")
    if tab == "My Events":
        mine = [i for i in items if i.get("mine")]
        my_rings = {i["ring_id"] for i in mine}
        for ring in data["rings"]:
            if ring["ring_id"] in my_rings:
                ui.html(ui.livebar(ring, db.get_stage()))
        if data["next"]:
            ui.html(ui.next_heat_card(data["next"]))
        elif mine:
            ui.html(ui.placeholder("No more heats today", "All of your scheduled heats are done."))
        rings_label = " & ".join(sorted({i["ring"] for i in mine})) or "No heats"
        ui.html(ui.section_title(f"{day.strftime('%A')} · {day.strftime('%b')} {day.day}",
                                 f"{rings_label} · Mock live status"))
        if not mine:
            ui.html(ui.placeholder("No heats for you", "You have no entries in this competition's heat list."))
        rows = mine + [i for i in items if i["kind"] == "break" and i["ring_id"] in my_rings]
        rows.sort(key=lambda x: (x["scheduled"], x.get("heat_number", 0)))
        nxt = data["next"]["heat_id"] if data["next"] else None
        for i in rows:
            ui.html(ui.schedule_row(i, selected=i.get("heat_id") == nxt))
    else:
        names = [r["ring"] for r in data["rings"]]
        ring_name = ui.segmented("sch_ring", names) if len(names) > 1 else names[0]
        ring = next(r for r in data["rings"] if r["ring"] == ring_name)
        ui.html(ui.livebar(ring, db.get_stage()))
        ring_items = [i for i in items if i["ring"] == ring_name]
        show_all = st.toggle("Show earlier heats", key="sch_all", value=False)
        if not show_all:
            done = [i for i in ring_items if i["status"] == "ended" or i.get("presumed_done")]
            keep_from = max(len(done) - 3, 0)
            ring_items = done[keep_from:] + [i for i in ring_items if i not in done]
        ui.html(ui.section_title(f"{day.strftime('%A')} · {day.strftime('%b')} {day.day}",
                                 f"{ring_name} · {len([i for i in items if i['ring'] == ring_name and i['kind'] == 'heat'])} heats"))
        for i in ring_items:
            ui.html(ui.schedule_row(i, selected=i.get("status") == "started", show_mine=True))
    ui.html(ui.note("Time updates are simulated (mock live status). Confidence is shown as confirmed (floor signal), "
                    "likely (results posting late), or scheduled (not live). Later rounds apply only if you are recalled."))


def render() -> None:
    pid = st.session_state.profile_id
    organizer = router.is_organizer_view()
    if organizer:
        ui.html(ui.pagehead("Live Schedule"))
    else:
        ui.header_with_bell("My Schedule", db.get_unread_count(pid) > 0, lambda: router.go("notifications"), "sch")
    comp, rid = _comp_and_reg(pid) if not organizer else (db.get_comp(db.get_live_comp_id()), None)
    ui.tap(f"sch_mini_{comp['comp_id']}", ui.compmini(comp), router.go, ("comp_info",), label="Competition info",
           kwargs={"comp_id": comp["comp_id"]})
    _live(comp, rid)
