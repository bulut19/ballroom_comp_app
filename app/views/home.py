"""Screen 01: Home. Greeting, next competition, season counters, quick actions, bell."""
from __future__ import annotations

import streamlit as st

from app import router
from app.ui import components as ui
from app.views import rooms
from core import db
from seed.personas import PICKER_ORDER, PICKER_TAGS


def persona_picker() -> None:
    """Demo 'Log in as' picker (replaces real authentication)."""
    dancers = db.list_dancers()
    # Demo personas first (beginner, intermediate, experienced, niche), then everyone else.
    rank = {code: i for i, code in enumerate(PICKER_ORDER)}
    dancers.sort(key=lambda d: (rank.get(d["account_code"], len(rank)), d["profile_id"]))
    ids = [d["profile_id"] for d in dancers]
    labels = {d["profile_id"]: (f'\u2605 {PICKER_TAGS[d["account_code"]]}: ' if d["account_code"] in PICKER_TAGS else "")
              + f'{d["first_name"]} {d["last_name"]} · {d["school_abbr"]} · {d["account_code"]}' for d in dancers}
    def switch() -> None:
        # Runs before the rerun, so profile_id already holds the new persona when the page draws.
        st.session_state.profile_id = st.session_state.persona_select

    # Keep the widget in step with the session (e.g. after creating an account). Because the change is
    # applied in the callback above, this never overwrites a choice the user just made.
    if st.session_state.profile_id in ids:
        st.session_state["persona_select"] = st.session_state.profile_id
    with st.container(key="persona_box"):
        st.selectbox("Demo · Log in as", ids, format_func=labels.get, key="persona_select", on_change=switch)
        with st.container(key="link_newacct"):
            st.button("New dancer? Create an account", key="new_account", on_click=router.go, args=("create_account",))


def render() -> None:
    persona_picker()
    pid = st.session_state.profile_id
    me = db.get_dancer(pid)

    # Greeting + bell
    left, right = st.columns([5, 1], vertical_alignment="center")
    with left:
        ui.html(f'<header class="greet"><div><h1>Hi, {ui.e(me["first_name"])} <span class="hi">✳</span></h1>'
                f'<p>Collegiate Ballroom · {ui.e(me["school"])}</p></div></header>')
    with right:
        ui.tap("bell", ui.roundicon("bell", dot=db.get_unread_count(pid) > 0),
               router.go, ("notifications",), label="Notifications")

    # Next competition hero
    comp = db.next_comp_for(pid)
    if comp:
        ui.tap(f"hero_{comp['comp_id']}", ui.hero_card(comp, comp["hero_label"]),
               router.go, ("comp_info",), label="Open competition", kwargs={"comp_id": comp["comp_id"]})
    else:
        ui.html(ui.placeholder("No upcoming competitions", "Check Find Competitions for new comps."))

    # Season counters: same query as the profile (core.profile_stats), never typed in.
    stats = db.get_profile_stats(pid)
    ui.html(ui.section_title("This Season at a Glance", f"Season {stats['season']}"))
    ui.html(ui.stats_grid([("trophy", stats["comps"], "Comps"), ("calendar", stats["events"], "Events"),
                           ("star", stats["finals"], "Finals"), ("trophy", stats["podiums"], "Podium")]))

    # Quick actions
    ui.html(ui.section_title("Quick Actions"))
    tiles = [
        ("find", "Find Competitions", "Explore collegiate comps", "search", "violet"),
        ("schedule", "My Schedule", "Your upcoming heats", "calendar", "rose"),
        ("results", "Results", "Rounds & finals", "chart", "blue"),
        ("profile", "My Profile", "History & progress", "user", "berry"),
    ]
    for row in (tiles[:2], tiles[2:]):
        cols = st.columns(2)
        for col, (target, title, sub, ico, tone) in zip(cols, row):
            with col:
                nav = router.go if target == "find" else router.nav_to
                ui.tap(f"qa_{target}", ui.action_tile(title, sub, ico, tone), nav, (target,), label=title)

    ui.html(ui.note("Demo data: season counters are computed from seeded fake records, "
                    "not imported from O2CM or BCE."))
    ui.html(ui.section_title("Demo room", "For presenters"))
    rooms.share_panel(organizer=False)
