"""Private demo rooms. Everyone on the plain link shares one demo database; a room (?room=<code>)
gives one presenter their own copy, shared only by their competitor and organizer windows."""
from __future__ import annotations

import streamlit as st

from app.ui import components as ui
from core import db


def _start_room() -> None:
    st.query_params["room"] = db.new_room_code()


def _leave_room() -> None:
    if "room" in st.query_params:
        del st.query_params["room"]


def _link(label: str, query: str) -> str:
    return (f'<a href="{query}" target="_blank" style="color:#e2a9fb;font-weight:700;text-decoration:none">'
            f'{ui.e(label)} ↗</a>')


def share_panel(organizer: bool) -> None:
    """Room status, links for both windows, and start/leave buttons."""
    room = st.session_state.get("room")
    with st.container(key="roombox"):
        if room:
            other = (_link("Open the competitor window", f"?room={room}") if organizer else
                     _link("Open the organizer window", f"?view=organizer&room={room}"))
            ui.html(f'<div class="room-line">{ui.pill("PRIVATE ROOM", "lav")} <b>{ui.e(room)}</b> &nbsp;{other}</div>')
            ui.html(ui.note("Only windows with this room code share this demo. Reset Demo Scenario resets this room only. "
                            "Send someone a fresh room by having them tap Start a private demo room."))
            st.button("Leave room (back to the shared demo)", key="room_leave", on_click=_leave_room, width="stretch")
        else:
            ui.html(f'<div class="room-line">{ui.pill("SHARED DEMO")} <span>Anyone on this link sees the same data.</span></div>')
            st.button("Start a private demo room", key="room_start", on_click=_start_room, width="stretch",
                      icon=":material/meeting_room:")
