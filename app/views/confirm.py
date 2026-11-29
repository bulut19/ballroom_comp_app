"""Step 4: Confirmation with a TEST MODE order receipt."""
from __future__ import annotations

from datetime import datetime

import streamlit as st

from app import router
from app.ui import components as ui
from app.ui.icons import icon
from app.views.register import compmini_link
from core import db


def render() -> None:
    pid = st.session_state.profile_id
    cid = router.param("comp_id")
    comp = db.get_comp(cid)
    reg = db.get_registration_for(pid, cid)
    order = db.get_order(router.param("order_id")) if router.param("order_id") else None

    ui.back_header("Confirmation", lambda: router.nav_to("home"), "cf")
    compmini_link(comp)
    ui.html(ui.step_bar(5))  # all four steps complete

    if not reg or not order:
        ui.html(ui.placeholder("No receipt", "Finish Review & Pay first."))
        return
    price = db.price_order(reg["registration_id"])
    paid_at = datetime.strptime(order["date"][:19], "%Y-%m-%dT%H:%M:%S")
    ui.html(f'<div class="okcard">{ui.pill("TEST MODE", "amber")}<h2>{icon("check", size=20)} You’re registered</h2>'
            f'<p>{ui.e(comp["name"])} · registration {ui.e(reg["registration_id"])} · '
            f'competitor #{ui.e(reg["back_number"])}</p></div>')

    rows = [("Order number", order["order_no"]), ("Receipt", order["receipt_no"]),
            ("Date", f"{ui.fmt_date(paid_at.date())} · {paid_at.strftime('%-I:%M %p')}"),
            ("Paid by", f"{reg['first_name']} {reg['last_name']} (for themselves only)"),
            ("Payment", "Simulated test card · no real charge"),
            ("Events entered", str(len(price["lines"])))]
    receipt = "".join(f'<div class="rrow"><span>{ui.e(a)}</span><b>{ui.e(b)}</b></div>' for a, b in rows)
    receipt += f'<div class="rrow rtotal"><span>Amount</span><b>{ui.money(order["amount"])}</b></div>'
    ui.html(ui.section_title("Order Receipt", "Test mode"))
    ui.html(f'<div class="receipt">{receipt}</div>')

    pending = [l for l in price["lines"] if l["mode"] == "partner" and l["status"] != "confirmed"]
    tba = [l for l in price["lines"] if l["mode"] == "tba"]
    if pending:
        ui.html(ui.note(f"{len(pending)} partner entr{'ies' if len(pending) != 1 else 'y'} confirm once your partner "
                        "pays for their own registration."))
    if tba:
        ui.html(ui.note(f"{len(tba)} TBA entr{'ies' if len(tba) != 1 else 'y'} wait for a cross-school match; "
                        "you'll get a notification to accept."))
    st.button("View My Entries", type="primary", width="stretch", key="cf_entries",
              on_click=router.nav_to, args=("my_events",))
    st.button("Back to competition", width="stretch", key="cf_comp", on_click=router.go, args=("comp_info",),
              kwargs={"comp_id": cid})
