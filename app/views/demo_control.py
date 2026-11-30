"""Screen 12, Demo Control tab. Simulated actions that move the shared database through the
demo. Everything here is TEST MODE and never touches O2CM/BCE.

Actions: Run TBA Matching, Start Next Heat, Add 12-min Delay, Post Callbacks, Post Finals,
Send Announcement, Simulate results posted late, Reset Demo Scenario.
"""
from __future__ import annotations

import streamlit as st

from app import router
from app.ui import components as ui
from app.ui.icons import icon
from app.views import rooms
from core import db


def _comp_header(comp: dict) -> None:
    ui.html(f'<div class="admin-comp"><span class="admin-overline">MANAGING COMPETITION</span>'
            f'<b>{ui.e(comp["name"])}</b><span>{ui.e(ui.fmt_range(comp["start_date"], comp["end_date"]))} '
            f'· Test environment · {ui.e(comp["status"].title())}</span></div>')


def _setup_status(comp_id: int) -> None:
    comp = db.get_comp(comp_id)
    checks = [("Basics & venue", bool(comp["venue"])), ("Styles × levels × dances", bool(comp["styles"])),
              ("Schedule & rings", bool(comp["rings"])), ("Judges & rules", bool(comp["info_sections"])),
              ("Preview & publish", bool(comp["published"]))]
    rows = "".join(f'<div>{icon("check" if ok else "minus")} {ui.e(label)}</div>' for label, ok in checks)
    ui.html(ui.section_title("Competition Setup", "Edit in Setup Wizard"))
    ui.html(f'<div class="setup-status">{rows}</div>')


def _run_matching(comp_id: int, watched: int | None) -> None:
    result = db.run_matching(comp_id, auto_accept_except={watched} if watched else None)
    rejected = len({(a, b) for a, b, _ in result["rejected_pairs"]})
    st.session_state.dc_flash = (
        f"TBA matching: {result['proposals']} proposal(s) created, {result['waitlisted']} waitlisted, "
        f"{rejected} pair check(s) rejected (same school, level, conflict or earlier decline)."
        if not result["closed"] else "TBA deadline has passed: remaining requests were marked unmatched.")


def _act(fn, *args, **kwargs):
    try:
        st.session_state.dc_flash = fn(*args, **kwargs)
    except db.EntryError as err:
        st.session_state.dc_error = str(err)


def _start_next(comp_id: int) -> str:
    r = db.start_next_heat(comp_id)
    if r.get("done"):
        return r["message"]
    parts = []
    if r.get("added") is not None:
        parts.append("Comp day started: heat list published (stage B, simulated clock).")
        if r["added"]:
            parts.append("Added the demo persona's canonical entries: " + ", ".join(r["added"]) + ".")
    ended = f"Heat {r['ended']} ended, " if r.get("ended") else ""
    parts.append(f"{ended}Heat {r['started']} started at {r['at'].strftime('%-I:%M %p')} (organizer tap). "
                 f"{r['alerts']} alert(s) sent.")
    return " ".join(parts)


def _delay(comp_id: int) -> str:
    r = db.add_delay(comp_id, minutes=12)
    return f"Floor A reported +{r['minutes']} min (Confirmed). {r['alerts']} delay/on-deck alert(s) sent."


def _late(comp_id: int) -> str:
    r = db.simulate_results_late(comp_id)
    tier = "Likely" if r["tier"] == "likely" else "still Scheduled (Likely needs two late posts in a row)"
    return f"Floor B results posted ~8 min late. Floor B is now {tier}. {r['alerts']} alert(s) sent."


def _callbacks(comp_id: int) -> str:
    r = db.post_callbacks(comp_id)
    return (f"Floor A ran to the finals block ({r['heats_run']} heats, now {r['at'].strftime('%-I:%M %p')}). "
            f"{r['imported']} callback round(s) posted by the mock tabulator and imported through the adapter. Stage C.")


def _finals(comp_id: int) -> str:
    r = db.post_finals(comp_id)
    return (f"Floor A ran through the Silver Latin Cha Cha final (now {r['at'].strftime('%-I:%M %p')}). "
            f"{r['imported']} more round(s) posted, finals included. Rounds not yet danced stay unposted.")


def _announce(comp_id: int) -> str:
    n = db.send_announcement(comp_id, st.session_state.get("dc_announce_text", ""))
    st.session_state.dc_announce_text = ""
    return f"Announcement sent to {n} registered dancers."


def _reset() -> None:
    db.reset_demo()
    st.session_state.dc_flash = "Demo scenario reset to stage A (pre-comp). Competitor windows refresh on their next action."


def render() -> None:
    ui.html(ui.pagehead("Organizer Console"))
    tab = ui.segmented("oc_tab", ["Setup Wizard", "Demo Control"], default="Demo Control")
    if tab == "Setup Wizard":
        st.session_state["seg_value_oc_tab"] = "Demo Control"
        router.nav_to("wizard")
        st.rerun()

    comp_id = db.get_live_comp_id()
    comp = next(c for c in db.list_comps() if c["comp_id"] == comp_id)
    _comp_header(comp)
    _setup_status(comp_id)

    ui.html(ui.section_title("Demo Control", f"Simulated actions · stage {db.get_stage()}"))
    if st.session_state.get("dc_flash"):
        st.success(st.session_state.pop("dc_flash"))
    if st.session_state.get("dc_error"):
        st.error(st.session_state.pop("dc_error"))

    maya = db.find_partner("MC-4821")
    watched = maya[0]["profile_id"] if maya else None
    auto = st.toggle("Other dancers auto-accept proposals (Maya answers herself)", value=True, key="dc_auto")

    stage = db.get_stage()
    live = stage != "A"
    with st.container(key="demogrid"):
        r1 = st.columns(3)
        r1[0].button("Run TBA Matching", icon=":material/group:", key="dc_match", width="stretch",
                     on_click=_run_matching, args=(comp_id, watched if auto else None))
        r1[1].button("Start Next Heat", icon=":material/play_arrow:", key="dc_heat", width="stretch",
                     on_click=_act, args=(_start_next, comp_id))
        r1[2].button("Add 12-min Delay", icon=":material/schedule:", key="dc_delay", width="stretch",
                     on_click=_act, args=(_delay, comp_id), disabled=not live)
        r2 = st.columns(3)
        r2[0].button("Post Callbacks", icon=":material/send:", key="dc_callbacks", width="stretch",
                     on_click=_act, args=(_callbacks, comp_id))
        r2[1].button("Post Finals", icon=":material/emoji_events:", key="dc_finals", width="stretch",
                     on_click=_act, args=(_finals, comp_id))
        with r2[2].popover("Send Announcement", icon=":material/notifications:", width="stretch", disabled=not live):
            st.text_area("Announcement", key="dc_announce_text", placeholder="e.g. Floor B awards moved to 3 PM",
                         label_visibility="collapsed")
            st.button("Send to all registered dancers", type="primary", key="dc_announce_send", width="stretch",
                      on_click=_act, args=(_announce, comp_id))
    st.button("Simulate results posted late (Floor B)", key="dc_late", width="stretch", icon=":material/hourglass_bottom:",
              on_click=_act, args=(_late, comp_id), disabled=not live)

    ui.html(ui.section_title("Live Status", "Mock live status"))
    for ring in db.live_summary(comp_id):
        if ring["has_heats"]:
            ui.html(ui.livebar(ring, stage))
            ui.html(ui.note(f"{ring['ring']}: {ring['reason']}."))
    if not live:
        ui.html(ui.note("Stage A: the heat list is not published yet. Start Next Heat publishes it and starts the "
                        "comp day on a simulated clock."))
    if not auto:
        ui.html(ui.note("Auto-accept is off: every dancer must accept in their own window (switch persona to test)."))

    ui.html(ui.section_title("Share this demo", "Private rooms"))
    rooms.share_panel(organizer=True)
    ui.html(ui.warning_bar("TEST MODE: actions affect seeded data only, never O2CM/BCE."))
    with st.popover("Reset Demo Scenario", width="stretch"):
        st.caption("Rebuilds the seeded database (stage A). Registrations made during the demo are removed.")
        st.button("Confirm reset", type="primary", key="dc_reset", on_click=_reset, width="stretch")
