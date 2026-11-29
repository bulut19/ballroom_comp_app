"""Step 3: Review & Pay. Itemized total for this dancer and a simulated TEST MODE payment.
Not one of the 12 designed screens; built from the same components (step bar, panels,
list rows, fee line, warning bar, primary button)."""
from __future__ import annotations

import streamlit as st

from app import router
from app.ui import components as ui
from app.views.register import compmini_link
from core import db


def render() -> None:
    pid = st.session_state.profile_id
    cid = router.param("comp_id")
    comp = db.get_comp(cid)
    reg = db.get_registration_for(pid, cid)
    if not reg:
        router.go("register", comp_id=cid)
        st.rerun()
    price = db.price_order(reg["registration_id"])

    ui.back_header("Review & Pay", router.back, "rp")
    compmini_link(comp)
    ui.html(ui.step_bar(3))

    ui.html(ui.section_title("Your Registration", reg["registration_id"]))
    levels = " · ".join(f"{s} {l}" for s, l in reg["levels"].items())
    ui.html(ui.listrow(f"{reg['first_name']} {reg['last_name']} · {reg['role'].title()}",
                       f"{reg['school']} · {reg['age_division']} · {levels}",
                       right=ui.pill(ui.money(price["registration_fee"]))))

    ui.html(ui.section_title("Events", f"{len(price['lines'])} entries"))
    paid_reg = reg["status"] == "paid"
    for line in price["lines"]:
        chip = ui.status_pill(line["status"], paid=paid_reg) if line["mode"] == "partner" else ""
        ui.html(ui.listrow(line["label"], line["detail"],
                           right=f'{chip}&nbsp;{ui.pill(ui.money(line["fee"]).replace(".00", ""))}'))
    if not price["lines"]:
        ui.html(ui.placeholder("No events yet", "Go back to step 2 to add events."))

    rows = [("Registration fee", ui.money(price["registration_fee"])),
            (f"Events ({len(price['lines'])} × your share)", ui.money(price["events_total"])),
            ("Total", ui.money(price["total"]))]
    if price["paid"]:
        rows.append(("Already paid", f"−{ui.money(price['paid'])}"))
    receipt = "".join(f'<div class="rrow"><span>{ui.e(a)}</span><b>{ui.e(b)}</b></div>' for a, b in rows)
    receipt += f'<div class="rrow rtotal"><span>Amount due</span><b>{ui.money(price["due"])}</b></div>'
    ui.html(ui.section_title("Order Summary", "Each dancer pays for themselves"))
    ui.html(f'<div class="receipt">{receipt}</div>')
    ui.html(ui.warning_bar("TEST MODE: payment is simulated. No card is collected and nothing is charged."))

    def do_pay():
        order = db.pay(reg["registration_id"])
        router.go("confirm", comp_id=cid, order_id=order.get("order_id"))

    if price["due"] > 0:
        st.button(f"Pay {ui.money(price['due'])} (test mode)", type="primary", width="stretch", key="rp_pay",
                  on_click=do_pay, icon=":material/lock:")
    else:
        st.button("Nothing due · Done", type="primary", width="stretch", key="rp_done",
                  on_click=router.go, args=("comp_info",), kwargs={"comp_id": cid})
    st.button("Back to events", width="stretch", key="rp_back", on_click=router.go, args=("signup",),
              kwargs={"comp_id": cid})
