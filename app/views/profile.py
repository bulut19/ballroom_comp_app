"""Screen 10: My Profile. Phase 1 shows the identity card and season counters; the chart,
placement table and recent competitions arrive in phase 5."""
from __future__ import annotations

import streamlit as st

from app import router
from app.ui import components as ui
from app.ui.icons import icon
from core import db

ROLE = {"lead": "Lead", "follow": "Follow", "both": "Lead & Follow"}


def render() -> None:
    me = db.get_dancer(st.session_state.profile_id)
    organizer = router.is_organizer_view()
    ui.html(ui.pagehead("Organizer Profile" if organizer else "My Profile"))
    initials = (me["first_name"][0] + me["last_name"][0]).upper()
    role = "Organizer" if me["is_organizer"] else ROLE[me["role_pref"]]
    ui.html(f'<div class="profile-card"><div class="avatar photo">{initials}</div><div class="profiledata">'
            f'<b>{ui.e(me["first_name"])} {ui.e(me["last_name"])}</b>'
            f'<small>{ui.e(me["school"])} · {role}</small>'
            f'<span>Account code {ui.e(me["account_code"])}</span></div>{icon("chevron")}</div>')
    if organizer:
        return
    stats = db.get_profile_stats(me["profile_id"])
    ui.html(ui.section_title(f"Season {stats['season']}"))
    ui.html(ui.stats_grid([("trophy", stats["comps"], "Comps"), ("calendar", stats["events"], "Events"),
                           ("star", stats["finals"], "Finals")]))
    ui.html(ui.placeholder("Season Progress", "Finishing-place chart, placement table and recent competitions arrive in phase 5."))
