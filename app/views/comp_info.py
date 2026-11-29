"""Screen 03: Competition Info. Hero, Overview / Events / Schedule / Results tabs,
details, about, rules & information (informational text only), Register CTA."""
from __future__ import annotations

import streamlit as st

from app import router
from app.ui import components as ui
from app.ui.icons import icon
from app.ui.theme import img_var
from core import clock, db


def _hero(comp: dict, pid: int, organizer: bool) -> None:
    saved = " saved" if comp.get("saved") else ""
    heart = "" if organizer else f'<span class="favorite{saved}" style="position:static;background:none;padding:0">{icon("heart")}</span>'
    bg = f"background-image:linear-gradient(180deg,#1b0d1d22 4%,#180d20f8 100%),{img_var(comp['hero_image'])}"
    with st.container(key=f"photo_{comp['comp_id']}"):
        ui.html(f'<div class="detail-photo" style="{bg}"><div class="top-actions">{icon("back")}'
                f'<span style="margin-left:auto">{heart}</span></div><div class="detail-photo-copy">'
                f'{ui.pill(comp["badge"].upper(), "lav")}<h1>{ui.e(comp["name"])}</h1>'
                f'<p>{ui.date_place(comp)}</p></div></div>')
        st.button("Back", key=f"bk_{comp['comp_id']}", on_click=router.back)
        if not organizer:
            st.button("Save", key=f"fav_photo_{comp['comp_id']}", on_click=db.toggle_save_comp,
                      args=(pid, comp["comp_id"]))


def _cta(comp: dict, reg: dict | None, organizer: bool) -> None:
    cid = comp["comp_id"]
    if organizer:
        return
    if comp["status"] == "past":
        st.button("View results", type="primary", width="stretch", key="cta",
                  on_click=router.nav_to, args=("results",))
        return
    if comp["status"] == "live":
        st.button("View my schedule" if reg else "View live schedule", type="primary", width="stretch",
                  key="cta", on_click=router.nav_to, args=("schedule",))
        return
    state = comp["registration_state"]
    if reg and reg["status"] == "paid":
        st.button("Add or change events", type="primary", width="stretch", key="cta",
                  on_click=router.go, args=("signup",), kwargs={"comp_id": cid}, disabled=state != "open")
        st.button("View my entries", width="stretch", key="cta2", on_click=router.nav_to, args=("my_events",))
    elif reg:
        st.button("Continue registration", type="primary", width="stretch", key="cta",
                  on_click=router.go, args=("signup",), kwargs={"comp_id": cid}, disabled=state != "open")
    elif state == "open":
        st.button("Register for Competition", type="primary", width="stretch", key="cta",
                  on_click=router.go, args=("register",), kwargs={"comp_id": cid})
    elif state == "not_open":
        opens = clock.parse(comp["registration_open"])
        st.button(f"Registration opens {ui.fmt_date(opens.date())}", type="primary", width="stretch",
                  key="cta", disabled=True)
    else:
        st.button("Registration closed", type="primary", width="stretch", key="cta", disabled=True)


def _overview(comp: dict) -> None:
    ui.html(ui.section_title("Competition Details"))
    ui.html(f'<div class="triptych"><div class="ministat">{icon("school")}<b>{ui.e(comp["host_school"])}</b><span>Host</span></div>'
            f'<div class="ministat">{icon("users")}<b>{ui.e(comp["comp_type"])}</b><span>Type</span></div>'
            f'<div class="ministat">{icon("layers")}<b>{len(comp["styles"])} styles</b><span>Offered</span></div></div>')
    ui.html(ui.section_title("About"))
    ui.html(f'<p class="body-copy">{ui.e(comp["about"])}</p>')
    ui.html(ui.section_title("Rules & Information"))
    for sec in comp["info_sections"]:
        summary, _, body = sec["body"].partition("\n\n")
        key = f"info_open_{sec['section_id']}"
        is_open = st.session_state.get(key, False)

        def toggle(k=key):
            st.session_state[k] = not st.session_state.get(k, False)

        chevron = icon("chevrondown" if is_open else "chevron")
        ui.tap(f"info_{sec['section_id']}",
               f'<div class="listrow"><div class="rowmain"><b>{ui.e(sec["title"])}</b><small>{ui.e(summary)}</small></div>{chevron}</div>',
               toggle, label=sec["title"])
        if is_open:
            ui.html(f'<p class="body-copy" style="margin:0 4px 6px">{ui.e(body)}</p>')
    fees = (f"Registration {ui.money(comp['registration_fee'])} · {ui.money(comp['event_fee'])} per event per dancer"
            f" · each dancer pays for themselves")
    ui.html(ui.note(fees))


def _events(comp: dict) -> None:
    rows = db.list_comp_events(comp["comp_id"])
    styles = [s for s in comp["styles"]]
    if not styles:
        ui.html(ui.placeholder("No events yet", "The organizer has not published events."))
        return
    style = ui.segmented(f"ci_style_{comp['comp_id']}", styles)
    ui.html(ui.section_title(f"{style} events", "Official events only"))
    for r in [r for r in rows if r["style"] == style]:
        ui.html(ui.listrow(f"{r['level']} {style}", f"{r['n']} dances · {r['dances']}"))
    ui.html(ui.note("Solo Proficiency events (leaders' and followers') are offered for Bronze to Gold in "
                    "Latin, Smooth, Rhythm and Standard. Special events are informational only."))


def _schedule(comp: dict) -> None:
    ui.html(ui.section_title("Rings"))
    for r in comp["rings"]:
        ui.html(ui.listrow(r["name"], ui.fmt_range(comp["start_date"], comp["end_date"])))
    ui.html(ui.placeholder("Heat schedule", "The heat list posts closer to the comp. Live times will be labeled "
                                            "Mock live status with a confidence level."))


def _results(comp: dict) -> None:
    if comp["status"] == "upcoming":
        ui.html(ui.placeholder("No results yet", "Round and final results appear here after each round posts."))
    else:
        ui.html(ui.placeholder("Results", "Open the Results tab for round and final results (demo source)."))


def render() -> None:
    pid = st.session_state.profile_id
    organizer = router.is_organizer_view()
    cid = router.param("comp_id")
    comp = next((c for c in db.list_comps(profile_id=pid) if c["comp_id"] == cid), None)
    if not comp:
        ui.back_header("Competition", router.back, "ci")
        ui.html(ui.placeholder("Competition not found", "Go back to the directory."))
        return
    full = db.get_comp(cid)
    comp.update(info_sections=full["info_sections"], rings=full["rings"])
    reg = None if organizer else db.get_registration_for(pid, cid)

    _hero(comp, pid, organizer)
    tab = ui.segmented(f"ci_tab_{cid}", ["Overview", "Events", "Schedule", "Results"])
    _cta(comp, reg, organizer)
    if reg:
        state = "paid" if reg["status"] == "paid" else "pending payment"
        ui.html(ui.note(f"You're registered · {reg['registration_id']} · {state}"))
    {"Overview": _overview, "Events": _events, "Schedule": _schedule, "Results": _results}[tab](comp)
