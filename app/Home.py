"""Entry point: streamlit run app/Home.py

Competitor window: http://localhost:8501
Organizer window:  http://localhost:8501/?view=organizer
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from app import router  # noqa: E402
from app.ui import components as ui  # noqa: E402
from app.ui import theme  # noqa: E402
from app.views import comp_info, confirm, find, home, placeholder, profile, register, review_pay, signup  # noqa: E402
from core import db  # noqa: E402

st.set_page_config(page_title="Collegiate Ballroom", page_icon=":material/music_note:",
                   layout="centered", initial_sidebar_state="collapsed")
theme.inject()

if not db.db_path().exists():
    st.error("No database yet. Run `python -m seed.generate_data` first, then reload.")
    st.stop()

organizer = router.is_organizer_view()
router.init("demo_control" if organizer else "home")

# Logged-in persona (demo "log in as"; no real auth).
if "profile_id" not in st.session_state:
    if organizer:
        st.session_state.profile_id = db.get_organizer()["profile_id"]
    else:
        maya = db.find_partner("MC-4821")
        st.session_state.profile_id = maya[0]["profile_id"] if maya else db.list_dancers()[0]["profile_id"]

PAGES = {
    "home": home.render,
    "find": find.render,
    "comp_info": comp_info.render,
    "profile": profile.render,
    "register": register.render,
    "signup": signup.render,
    "review_pay": review_pay.render,
    "confirm": confirm.render,
}
PLACEHOLDERS = {
    "my_events": ("My Events", "Entries, TBA matching and requests arrive in phase 3."),
    "schedule": ("My Schedule", "Live schedule with confidence-labeled ETAs arrives in phase 4."),
    "results": ("Results", "Round and final results (BCE style) arrive in phase 5."),
    "notifications": ("Notifications", "The in-app inbox arrives in phase 3."),
    "wizard": ("Organizer Console · Setup Wizard", "The styles × levels × dances wizard arrives in phase 6."),
    "demo_control": ("Organizer Console · Demo Control", "Simulated comp-day actions arrive in phase 4."),
}

page = st.session_state.page
if page in PAGES:
    PAGES[page]()
else:
    title, body = PLACEHOLDERS.get(page, ("Not found", "Unknown page."))
    placeholder.render(title, body)

ui.bottom_nav(router.ORGANIZER_NAV if organizer else router.COMPETITOR_NAV, router.active_tab(), router.nav_to)
