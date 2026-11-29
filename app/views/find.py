"""Screen 02: Find Competitions. Search, Upcoming/Live/Past/All, filter chips, image cards, save heart."""
from __future__ import annotations

import streamlit as st

from app import router
from app.ui import components as ui
from core import db

TABS = {"Upcoming": "upcoming", "Live": "live", "Past": "past", "All": None}
DATE_OPTIONS = {"Any date": None, "Next 30 days": "30d", "Next 90 days": "90d", "This season": "season"}


def _filter_chip(col, name: str, label: str, options: list[str], any_label: str):
    """A design .chip that opens a popover with a select. Returns the chosen value or None."""
    key = f"flt_{name}"
    current = st.session_state.get(key, any_label)
    active = current != any_label
    with col:
        with st.container(key=f"chipon_{name}" if active else f"chip_{name}"):
            with st.popover(current if active else label, width="stretch"):
                st.radio(label, [any_label] + options, key=key, label_visibility="collapsed")
    return None if not active else current


def render() -> None:
    pid = st.session_state.profile_id
    organizer = router.is_organizer_view()
    ui.html(ui.pagehead("Competition Directory" if organizer else "Find Competitions"))

    query = st.text_input("Search", placeholder="Search competitions, schools, or cities",
                          key="find_query", label_visibility="collapsed", icon=":material/search:")
    tab = ui.segmented("find_tab", list(TABS), default="Upcoming")

    opts = db.comp_filter_options()
    with st.container(key="chips_row"):
        c1, c2, c3, c4 = st.columns(4)
        state = _filter_chip(c1, "state", "Location", opts["state"], "Any location")
        style = _filter_chip(c2, "style", "Style", opts["style"], "Any style")
        level = _filter_chip(c3, "level", "Level", opts["level"], "Any level")
        date_label = _filter_chip(c4, "date", "Date", list(DATE_OPTIONS)[1:], "Any date")

    saved_only = False if organizer else st.toggle("Saved only", key="find_saved_only")
    comps = db.list_comps(
        status=TABS[tab], query=query,
        filters={"state": state, "style": style, "level": level,
                 "date": DATE_OPTIONS.get(date_label) if date_label else None, "saved_only": saved_only},
        profile_id=pid,
    )

    if not comps:
        ui.html(ui.placeholder("No competitions match", "Try another tab, clear a filter, or change the search."))
    for c in comps:
        cid = c["comp_id"]

        def heart(cid=cid):
            st.button("Save", key=f"fav_{cid}", on_click=db.toggle_save_comp, args=(pid, cid))

        ui.tap(f"comp_{cid}", ui.comp_card(c, show_heart=not organizer), router.go, ("comp_info",),
               label=f"Open {c['name']}", extra=None if organizer else heart, kwargs={"comp_id": cid})

    ui.html(ui.note("Directory covers collegiate comps only. Demo source: seeded fake competitions."))
