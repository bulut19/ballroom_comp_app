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
from app.views import (comp_info, confirm, create_account, demo_control, find, home, my_events, notifications,  # noqa: E402
                       placeholder, profile, register, results, review_pay, round_detail, schedule, signup,
                       wizard)
from core import db  # noqa: E402

st.set_page_config(page_title="Collegiate Ballroom", page_icon=":material/music_note:",
                   layout="centered", initial_sidebar_state="collapsed")
theme.inject()

if not db.db_path().exists():
    st.error("No database yet. Run `python -m seed.generate_data` first, then reload.")
    st.stop()

organizer = router.is_organizer_view()
router.init("demo_control" if organizer else "home")

# Logged-in persona (demo "log in as"; no real auth). After Reset Demo Scenario the database is rebuilt,
# so a persona created during the demo may no longer exist: fall back to the default persona.
if "profile_id" in st.session_state and not db.get_dancer(st.session_state.profile_id):
    del st.session_state["profile_id"]
    router.nav_to("demo_control" if organizer else "home")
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
    "my_events": my_events.render,
    "notifications": notifications.render,
    "demo_control": demo_control.render,
    "schedule": schedule.render,
    "results": results.render,
    "round_detail": round_detail.render,
    "wizard": wizard.render,
    "create_account": create_account.render,
}
# Toasts queued by the notification watcher (below) show on the next full run.
for title, body in st.session_state.pop("pending_toasts", []):
    st.toast(f"**{title}** \u00b7 {body}", icon=":material/notifications:")

# A page opened before Reset Demo Scenario may point at a comp or event that no longer exists.
if (router.param("comp_id") and not db.get_comp(router.param("comp_id"))) or \
        (router.param("event_id") and not db.event_exists(router.param("event_id"))):
    router.nav_to("demo_control" if organizer else "home")

page = st.session_state.page
if page in PAGES:
    PAGES[page]()
else:
    placeholder.render("Not found", "Unknown page.")

ui.bottom_nav(router.ORGANIZER_NAV if organizer else router.COMPETITOR_NAV, router.active_tab(), router.nav_to)


@st.fragment(run_every="3s")
def notification_watcher() -> None:
    """Polls the shared database for new notifications for the logged-in dancer. On a new one it
    queues a toast and reruns the whole app so badges, proposal cards and lists refresh."""
    pid = st.session_state.profile_id
    seen = st.session_state.setdefault("notif_seen", {})
    if pid not in seen:
        seen[pid] = db.latest_notification_id(pid)
        return
    new = db.notifications_after(pid, seen[pid])
    if new:
        seen[pid] = max(n["notification_id"] for n in new)
        st.session_state.pending_toasts = [(n["payload"].get("title", ""), n["payload"].get("body", ""))
                                           for n in reversed(new[:3])]
        st.rerun()


if not organizer:
    notification_watcher()
