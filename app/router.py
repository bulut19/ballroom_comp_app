"""Session-state router. One entry file (app/Home.py) renders the page named in
st.session_state.page; ?view=organizer selects the organizer console window."""
from __future__ import annotations

import streamlit as st

# Competitor nav: Explore / My Events / Schedule / Results / Profile
COMPETITOR_NAV = [
    ("home", "Explore", "home"),
    ("my_events", "My Events", "calendar_month"),
    ("schedule", "Schedule", "layers"),
    ("results", "Results", "bar_chart"),
    ("profile", "Profile", "person"),
]
# Organizer nav: Directory / Setup / Live Demo / Results / Profile
ORGANIZER_NAV = [
    ("find", "Directory", "home"),
    ("wizard", "Setup", "settings"),
    ("demo_control", "Live Demo", "play_arrow"),
    ("results", "Results", "bar_chart"),
    ("profile", "Profile", "person"),
]

# Pages that live under a nav tab (for the highlighted tab).
NAV_PARENT = {
    "home": "home", "find": "home", "comp_info": "home", "notifications": "home", "create_account": "home",
    "register": "my_events", "signup": "my_events", "review_pay": "my_events", "confirm": "my_events",
    "my_events": "my_events",
    "schedule": "schedule",
    "results": "results", "round_detail": "results",
    "profile": "profile",
    "wizard": "wizard", "demo_control": "demo_control",
}
ORGANIZER_PARENT = {"find": "find", "comp_info": "find", "home": "find"}


def is_organizer_view() -> bool:
    return st.query_params.get("view") == "organizer"


def init(default_page: str) -> None:
    st.session_state.setdefault("page", default_page)
    st.session_state.setdefault("params", {})
    st.session_state.setdefault("history", [])


def go(page: str, **params) -> None:
    """Navigate (use as an on_click callback; Streamlit reruns afterwards)."""
    st.session_state.history.append((st.session_state.page, dict(st.session_state.params)))
    st.session_state.history = st.session_state.history[-20:]
    st.session_state.page = page
    st.session_state.params = params


def nav_to(page: str) -> None:
    """Bottom-nav tap: switch tab and clear the back stack."""
    st.session_state.page = page
    st.session_state.params = {}
    st.session_state.history = []


def back() -> None:
    if st.session_state.history:
        st.session_state.page, st.session_state.params = st.session_state.history.pop()
    else:
        st.session_state.page = "find" if is_organizer_view() else "home"
        st.session_state.params = {}


def param(name: str, default=None):
    return st.session_state.params.get(name, default)


def active_tab() -> str:
    page = st.session_state.page
    if is_organizer_view():
        return ORGANIZER_PARENT.get(page, NAV_PARENT.get(page, page))
    return NAV_PARENT.get(page, "home")
