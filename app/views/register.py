"""Screen 04: Register & Pay, step 1 (Registration). Creates a pending registration."""
from __future__ import annotations

import json

import streamlit as st

from app import router
from app.ui import components as ui
from core import db

ROLES = {"Lead": "lead", "Follow": "follow", "Both": "both"}
ROLE_LABEL = {v: k for k, v in ROLES.items()}
NOT_DANCING = "Not dancing"


def compmini_link(comp: dict) -> None:
    ui.tap(f"mini_{comp['comp_id']}", ui.compmini(comp), router.go, ("comp_info",),
           label="Competition info", kwargs={"comp_id": comp["comp_id"]})


def render() -> None:
    pid = st.session_state.profile_id
    cid = router.param("comp_id")
    comp = db.get_comp(cid)
    me = db.get_dancer(pid)
    reg = db.get_registration_for(pid, cid)

    ui.back_header("Register & Pay", router.back, "reg")
    compmini_link(comp)
    ui.html(ui.step_bar(1))

    prefill_levels = reg["levels"] if reg else json.loads(me["default_levels_json"] or "{}")
    prefill_role = reg["role"] if reg else me["role_pref"]

    ui.html(ui.section_title("Your Registration"))
    with st.container(key="panel_reg"):
        c1, c2 = st.columns([1, 1.4])
        c1.markdown('<span class="formlabel">School / Team</span>', unsafe_allow_html=True)
        c2.markdown(f'<div class="formvalue">{ui.e(me["school"])} <span class="ok">✓ verified</span></div>',
                    unsafe_allow_html=True)
        c1, c2 = st.columns([1, 1.4])
        c1.markdown('<span class="formlabel">Dancer Role</span>', unsafe_allow_html=True)
        with c2:
            role_label = ui.segmented(f"role_{cid}_{pid}", list(ROLES), default=ROLE_LABEL[prefill_role])
        c1, c2 = st.columns([1, 1.4])
        c1.markdown('<span class="formlabel">Age Division</span>', unsafe_allow_html=True)
        with c2:
            age = st.selectbox("Age division", ["Collegiate"], key=f"age_{cid}_{pid}", label_visibility="collapsed",
                               help="Eligible divisions for your account. Collegiate is the only one at this comp.")

    ui.html(ui.section_title("Level by Style", "Optional second level"))
    levels = {}
    with st.container(key="panel_levels"):
        for style in comp["styles"]:
            offered = db.comp_levels_for(cid, style)
            options = [NOT_DANCING] + offered
            pre = db.level_list(prefill_levels, style)
            c1, c2, c3 = st.columns([0.9, 1.1, 1.1])
            c1.markdown(f'<span class="formlabel">{ui.e(style)}</span>', unsafe_allow_html=True)
            with c2:
                choice = st.selectbox(style, options, index=options.index(pre[0]) if pre and pre[0] in options else 0,
                                      key=f"lvl_{cid}_{pid}_{style}", label_visibility="collapsed")
            if choice == NOT_DANCING:
                continue
            # A second level must be next to the first (one up or one down).
            i = offered.index(choice)
            adjacent = [offered[j] for j in (i - 1, i + 1) if 0 <= j < len(offered)]
            second_opts = ["+ level"] + adjacent
            pre2 = pre[1] if len(pre) > 1 and pre[0] == choice else (pre[0] if len(pre) > 1 else None)
            with c3:
                second = st.selectbox(f"{style} second level", second_opts,
                                      index=second_opts.index(pre2) if pre2 in second_opts else 0,
                                      key=f"lvl2_{cid}_{pid}_{style}", label_visibility="collapsed",
                                      help="Many dancers also enter one adjacent level in a style.")
            levels[style] = [choice, second] if second in adjacent else choice

    ui.html(ui.fee_line("Registration fee", ui.money(comp["registration_fee"])))

    def submit():
        try:
            db.register(pid, cid, ROLES[role_label], age, levels)
        except db.EntryError as err:
            st.session_state.reg_error = str(err)
            return
        st.session_state.pop("reg_error", None)
        router.go("signup", comp_id=cid)

    if st.session_state.get("reg_error"):
        st.error(st.session_state.reg_error)
    st.button("Continue to Event Sign-Up", type="primary", width="stretch", key="reg_continue", on_click=submit)
    ui.html(ui.note("Continue saves a pending registration with a registration ID. Events are selected next; "
                    "review and simulated payment come afterward."))
