"""Screen 06: My Events. My Entries / TBA Matching / Requests tabs, TBA proposal card with
Accept / Decline, registered entries with status chips."""
from __future__ import annotations

import streamlit as st

from app import router
from app.ui import components as ui
from core import db

TBA_STATES = {
    "waiting": ("In the pool", "amber", "Waiting for the next matching run. TBA partners are always from another school."),
    "proposed": ("Proposal", "lav", "A cross-school match is proposed. Both dancers must accept."),
    "matched": ("Matched", "positive", "Both accepted. The entry is now a normal couple entry."),
    "waitlisted": ("Waitlisted", "amber", "No eligible cross-school partner yet (more {other}s needed). "
                                          "You stay on the list until the TBA deadline."),
    "unmatched": ("Unmatched", "", "The TBA deadline passed without a cross-school partner."),
    "withdrawn": ("Withdrawn", "", "You removed this TBA request."),
}


def _respond(proposal_id: int, profile_id: int, accept: bool) -> None:
    try:
        db.respond_to_proposal(proposal_id, profile_id, accept)
        st.session_state.me_flash = "Match accepted." if accept else "Match declined. You're back in the TBA pool."
    except db.EntryError as err:
        st.session_state.me_flash = str(err)


def proposal_card(p: dict, profile_id: int) -> None:
    active = p["status"] == "pending"
    with st.container(key=f"{'prop' if active else 'propdone'}_{p['proposal_id']}"):
        ui.html(ui.proposal_body(p))
        if active and p["me_accepted"] is None:
            c1, c2 = st.columns(2)
            c1.button("Decline", key=f"decl_{p['proposal_id']}", width="stretch",
                      on_click=_respond, args=(p["proposal_id"], profile_id, False))
            c2.button("Accept Match", key=f"acc_{p['proposal_id']}", type="primary", width="stretch",
                      icon=":material/check:", on_click=_respond, args=(p["proposal_id"], profile_id, True))


def _my_entries(reg: dict, proposals: list[dict], pid: int) -> None:
    pending = [p for p in proposals if p["status"] == "pending"]
    if pending:
        needs = any(p["me_accepted"] is None for p in pending)
        ui.html(f'<div class="section-title"><h2>TBA Match Proposal</h2><span>'
                f'{ui.pill("ACTION NEEDED", "lav") if needs else ""}</span></div>')
        for p in pending:
            proposal_card(p, pid)
    entries = db.get_entries(reg["registration_id"])
    ui.html(ui.section_title("Your Registered Entries", f"{len(entries)} entr{'ies' if len(entries) != 1 else 'y'}"))
    if not entries:
        ui.html(ui.placeholder("No entries yet", "Add events from the competition page."))
    for en in entries:
        ui.html(ui.entry_row(en))
    status = "Paid (test mode)" if reg["status"] == "paid" else "Pending payment"
    ui.html(ui.note(f"Registration {reg['registration_id']} · {status}. Entries are matched by registration ID, "
                    "never by name."))
    if reg["status"] != "paid":
        st.button("Review & Pay", type="primary", width="stretch", key="me_pay",
                  on_click=router.go, args=("review_pay",), kwargs={"comp_id": reg["comp_id"]})


def _tba_tab(reg: dict, proposals: list[dict], pid: int) -> None:
    rows = db.get_tba_overview(reg["registration_id"])
    ui.html(ui.section_title("TBA Requests", "Cross-school only"))
    if not rows:
        ui.html(ui.placeholder("No TBA requests", "Pick TBA on a dance in Sign Up for Events and the matcher finds "
                                                  "a partner from another school."))
    for r in rows:
        label, cls, text = TBA_STATES.get(r["status"], (r["status"], "", ""))
        text = text.format(other="follow" if r["role"] == "lead" else "lead")
        counts = f"Pool now: {r['leads_waiting']} lead(s), {r['follows_waiting']} follow(s) waiting."
        ui.html(f'<div class="tba-state">{ui.pill(label, cls)}<b>{ui.e(r["label"])}</b>'
                f'<small>You: {ui.e(r["role"].title())} · {ui.e(text)}</small><small>{ui.e(counts)}</small></div>')
    history = [p for p in proposals if p["status"] != "pending"]
    if history:
        ui.html(ui.section_title("Proposal History"))
        for p in history:
            proposal_card(p, pid)
    ui.html(ui.note("Rules: same event, one lead and one follow, different schools, compatible levels, no heat "
                    "conflict. Both must accept; a decline or timeout returns both to the pool."))


def _requests_tab(pid: int) -> None:
    rows = db.get_requests(pid)
    ui.html(ui.section_title("Partner Requests & FYIs"))
    if not rows:
        ui.html(ui.placeholder("Nothing here", "When someone enters you as their partner or registers you, "
                                               "it shows up here. Named-partner entries need no acceptance."))
    for n in rows:
        ui.html(ui.listrow(n["payload"].get("title", ""), n["payload"].get("body", ""),
                           right=ui.pill(db.time_ago(n["created_at"]))))


def render() -> None:
    pid = st.session_state.profile_id
    ui.header_with_bell("My Events", db.get_unread_count(pid) > 0, lambda: router.go("notifications"), "me")
    tab = ui.segmented("me_tab", ["My Entries", "TBA Matching", "Requests"])

    if tab == "Requests":
        _requests_tab(pid)
        return
    regs = db.my_registrations(pid)
    if not regs:
        ui.html(ui.placeholder("No registrations yet", "Find a competition and register to see your entries here."))
        st.button("Find Competitions", type="primary", width="stretch", key="me_find",
                  on_click=router.go, args=("find",))
        return
    if len(regs) > 1:
        names = {r["registration_id"]: r["name"] for r in regs}
        rid = st.selectbox("Competition", list(names), format_func=names.get, key="me_comp",
                           label_visibility="collapsed")
    else:
        rid = regs[0]["registration_id"]
    reg = db.get_registration(rid)
    comp = db.get_comp(reg["comp_id"])
    ui.tap(f"me_mini_{comp['comp_id']}", ui.compmini(comp), router.go, ("comp_info",), label="Competition info",
           kwargs={"comp_id": comp["comp_id"]})

    if st.session_state.get("me_flash"):
        st.toast(st.session_state.pop("me_flash"), icon=":material/check_circle:")
    proposals = db.get_proposals(pid, comp["comp_id"])
    (_my_entries if tab == "My Entries" else _tba_tab)(reg, proposals, pid)
