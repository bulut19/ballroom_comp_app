"""Screen 11: Notifications. All / Heats / Partners / Results tabs, unread dots, mark all
as read, per-type preferences. In-app inbox + toasts only (no native push)."""
from __future__ import annotations

import streamlit as st

from app import router
from app.ui import components as ui
from core import db

TABS = {"All": None, "Heats": "heats", "Partners": "partners", "Results": "results"}
TARGET = {"heats": "schedule", "results": "results", "partners": "my_events", "registration": "my_events"}
PREF_LABELS = {
    "on_deck": "On-deck alerts", "schedule_delay": "Schedule delays", "announcement": "Organizer announcements",
    "round_posted": "Round results posted", "tba_proposed": "TBA match proposed", "tba_matched": "TBA matched",
    "tba_unmatched": "TBA waitlist, decline, expiry", "partner_fyi": "Partner entered you (FYI)",
    "registered_by_other": "Someone registered you", "registration_confirmed": "Registration confirmed",
}


def _open(n: dict) -> None:
    db.mark_read(n["notification_id"])
    router.go(TARGET.get(n["category"], "home"))


def render() -> None:
    pid = st.session_state.profile_id
    ui.back_header("Notifications", router.back, "nt")
    tab = ui.segmented("nt_tab", list(TABS))
    items = db.get_notifications(pid, TABS[tab])

    c1, c2 = st.columns([3, 2], vertical_alignment="center")
    unread = sum(1 for n in items if n["read_at"] is None)
    c1.markdown(f'<div class="filterline" style="margin:0">Inbox · {unread} unread</div>', unsafe_allow_html=True)
    with c2, st.container(key="link_markall"):
        st.button("Mark all as read", key="nt_markall", on_click=db.mark_all_read, args=(pid,), disabled=unread == 0)

    if not items:
        ui.html(ui.placeholder("No notifications", "Heat alerts, partner updates and results appear here."))
    for n in items[:40]:
        ui.tap(f"notif_{n['notification_id']}", ui.notification_card(n, db.time_ago(n["created_at"])),
               _open, (n,), label=n["payload"].get("title", "Open"))

    ui.html(ui.section_title("Preferences", "Per notification type"))
    if st.toggle("Edit notification preferences", key="nt_prefs_open"):
        prefs = db.get_notification_prefs(pid)
        for ntype, label in PREF_LABELS.items():
            st.toggle(label, value=prefs.get(ntype, True), key=f"pref_{pid}_{ntype}",
                      on_change=lambda t=ntype: db.set_notification_pref(pid, t, st.session_state[f"pref_{pid}_{t}"]))
    ui.html(ui.note("Demo notifications appear in-app and as toasts. True device push notifications belong to a "
                    "future native app."))
