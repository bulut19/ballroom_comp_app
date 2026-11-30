"""Create account (not in the 12 designed screens; built from the same components).
School is verified by the school email domain. No phone or full birthdate."""
from __future__ import annotations

import streamlit as st

from app import router
from app.ui import components as ui
from core import db

ROLES = {"Lead": "lead", "Follow": "follow", "Both": "both"}
LEVELS = ["Not dancing", "Newcomer", "Bronze", "Silver", "Gold", "Novice", "Pre-Champ", "Championship"]
STYLES = ["Latin", "Smooth", "Rhythm", "Standard"]


def render() -> None:
    ui.back_header("Create Account", router.back, "ca")
    ui.html(ui.note("Demo: school emails use the reserved .example domain, e.g. you@utexas.example (UT Austin), "
                    "you@rice.example (Rice). The domain verifies your school."))
    with st.form("create_account"):
        c1, c2 = st.columns(2)
        first = c1.text_input("First name")
        last = c2.text_input("Last name")
        email = st.text_input("School email")
        role = st.radio("Role preference", list(ROLES), horizontal=True, index=1)
        ui.html('<div class="formlabel">Levels (used to prefill registration)</div>')
        cols = st.columns(4)
        levels = {s: cols[i].selectbox(s, LEVELS, index=0, key=f"ca_lvl_{s}") for i, s in enumerate(STYLES)}
        c1, c2 = st.columns([2, 1])
        city = c1.text_input("City (optional)")
        state = c2.text_input("State (optional)", max_chars=2)
        submitted = st.form_submit_button("Create account", type="primary", width="stretch")
    if submitted:
        try:
            acct = db.create_account(first, last, email, ROLES[role],
                                     {s: l for s, l in levels.items() if l != "Not dancing"}, city, state)
        except db.AccountError as err:
            st.error(str(err))
            return
        st.session_state.profile_id = acct["profile_id"]
        st.session_state.pending_toasts = [("Account created",
                                            f"{acct['school']} verified. Your account code is {acct['account_code']}; "
                                            "share it with partners for exact lookup.")]
        router.nav_to("home")
        st.rerun()
