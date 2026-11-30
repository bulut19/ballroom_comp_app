"""Screen 08: Results. Per-competition results list (My Results / All Results), round status,
tap an event for Round & Final Results (screen 09). Demo source: mock adapter."""
from __future__ import annotations

import streamlit as st

from app import router
from app.ui import components as ui
from core import db


def _pick_comp(pid: int) -> int | None:
    if router.param("comp_id"):
        return router.param("comp_id")
    comps = db.results_comps(pid)
    if not comps:
        return None
    names = {c["comp_id"]: f'{c["name"]} · {ui.fmt_date(c["start_date"])}' for c in comps}
    if len(comps) == 1:
        return comps[0]["comp_id"]
    return st.selectbox("Competition", list(names), format_func=names.get, key="res_comp", label_visibility="collapsed")


def render() -> None:
    pid = st.session_state.profile_id
    organizer = router.is_organizer_view()
    if router.param("comp_id"):
        ui.back_header("Results", router.back, "res")
    elif organizer:
        ui.html(ui.pagehead("Results"))
    else:
        ui.header_with_bell("Results", db.get_unread_count(pid) > 0, lambda: router.go("notifications"), "res")

    comp_id = db.get_live_comp_id() if organizer and not router.param("comp_id") else _pick_comp(pid)
    if not comp_id:
        ui.html(ui.placeholder("No results yet", "Results appear here once rounds post for competitions you entered."))
        return
    comp = db.get_comp(comp_id)
    ui.tap(f"res_mini_{comp_id}", ui.compmini(comp), router.go, ("comp_info",), label="Competition info",
           kwargs={"comp_id": comp_id})
    tab = "All Results" if organizer else ui.segmented("res_tab", ["My Results", "All Results"])

    with st.popover("Filter: " + " · ".join(
            [st.session_state.get("res_style") or "All styles", st.session_state.get("res_level") or "All levels"]),
            icon=":material/filter_list:", width="stretch"):
        st.selectbox("Style", [None] + comp["styles"], key="res_style", format_func=lambda x: x or "All styles")
        st.selectbox("Level", [None] + comp["levels"], key="res_level", format_func=lambda x: x or "All levels")
    style, level = st.session_state.get("res_style"), st.session_state.get("res_level")

    all_rows = db.list_all_results(comp_id, style, level)
    if all_rows:
        ui.html(f'<div class="livebar soft">{ui.icon("check")} <b>Round results posted</b><span>Demo source</span></div>')
    else:
        ui.html(f'<div class="livebar soft">{ui.icon("clock")} <b>No rounds posted yet</b><span>Demo source</span></div>')

    if tab == "My Results":
        rows = db.list_results(pid, comp_id)
        rows = [r for r in rows if (not style or f" {style} " in f" {r['label']} ") and (not level or r["label"].startswith(level))]
        ui.html(ui.section_title("My Competition Results"))
        if not rows:
            ui.html(ui.placeholder("No entries here", "You have no entries at this competition (or none match the filter)."))
        for r in rows:
            ui.tap(f"res_{r['event_id']}", ui.result_row(r), router.go, ("round_detail",), label=r["label"],
                   kwargs={"event_id": r["event_id"]})
    else:
        ui.html(ui.section_title("All Results", f"{len(all_rows)} events posted"))
        if not all_rows:
            ui.html(ui.placeholder("Nothing posted", "Results appear here as each round is posted."))
        for r in all_rows:
            ui.tap(f"resall_{r['event_id']}", ui.result_row(r), router.go, ("round_detail",), label=r["label"],
                   kwargs={"event_id": r["event_id"]})
    ui.html(ui.section_title("View full scores"))
    ui.html('<p class="body-copy">Tap a dance to see round progression, judge votes, and final ranking marks. '
            'O2CM/BCE remain the source of truth.</p>')
