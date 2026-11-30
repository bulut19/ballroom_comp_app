"""Screen 05: Sign Up for Events (step 2). Style tabs, one row per eligible dance with a
checkbox and With Partner / TBA / Solo* chips, running fee total.

Every change writes through to the database (core.registration.set_dance), so the fee
total and My Events always reflect the saved state. The partner is picked once per style
(account code or name) and applied to that style's With Partner rows, which keeps entering
~20 events fast.
"""
from __future__ import annotations

import streamlit as st

from app import router
from app.ui import components as ui
from app.ui.icons import icon
from app.views.register import compmini_link
from core import db

MODES = {"With Partner": "partner", "TBA": "tba", "Solo*": "solo"}
MODE_LABEL = {v: k for k, v in MODES.items()}


# ---------------------------------------------------------------------------
# state helpers
# ---------------------------------------------------------------------------

def _partner_key(rid, style):
    return f"partner_{rid}_{style}"


def _role_key(rid, style):
    return f"asrole_{rid}_{style}"


def _my_role(reg, style) -> str:
    if reg["role"] != "both":
        return reg["role"]
    return st.session_state.get(f"seg_value_{_role_key(reg['registration_id'], style)}", "Lead").lower()


def _solo_id(row, role) -> int | None:
    return row["solo_events"].get({"lead": "leader", "follow": "follower"}[role])


def _normalize(selection: list[str] | None, previous: list[str]) -> list[str]:
    """With Partner and TBA are exclusive (one couples entry); Solo* is an add-on."""
    sel = list(selection or [])
    if "With Partner" in sel and "TBA" in sel:
        drop = "With Partner" if "With Partner" in previous else "TBA"
        sel.remove(drop)
    return sel


def _labels(row_entries: dict | None) -> list[str]:
    if not row_entries:
        return []
    out = []
    if row_entries.get("couple"):
        out.append(MODE_LABEL[row_entries["couple"]["mode"]])
    if row_entries.get("solo"):
        out.append("Solo*")
    return out


def _apply(reg, style, row, selection: list[str]) -> bool:
    """Write one row's selection to the database. Returns False on a validation error."""
    rid = reg["registration_id"]
    role = _my_role(reg, style)
    couples = "partner" if "With Partner" in selection else "tba" if "TBA" in selection else None
    try:
        db.set_dance(rid, row["event_id"], couples, partner_profile_id=st.session_state.get(_partner_key(rid, style)),
                     role=role)
        db.set_solo(rid, row["event_id"], _solo_id(row, role) if "Solo*" in selection else None, role=role)
    except db.EntryError as err:
        st.session_state.su_error = f"{style} {row['dance']}: {err}"
        return False
    st.session_state.pop("su_error", None)
    return True


def _on_check(reg, style, row):
    rid, eid = reg["registration_id"], row["event_id"]
    if st.session_state[f"chk_{rid}_{eid}"]:
        _apply(reg, style, row, st.session_state.get(f"mode_{rid}_{eid}") or ["With Partner"])
    else:
        _apply(reg, style, row, [])


def _on_mode(reg, style, row, entered: bool, previous: list[str]):
    rid, eid = reg["registration_id"], row["event_id"]
    key = f"mode_{rid}_{eid}"
    st.session_state[key] = _normalize(st.session_state.get(key), previous)
    if entered:
        _apply(reg, style, row, st.session_state[key])


def _set_partner(reg, style, group, profile_id, entries):
    rid = reg["registration_id"]
    st.session_state[_partner_key(rid, style)] = profile_id
    st.session_state[f"pedit_{rid}_{style}"] = False
    # Re-point this style's existing partner entries at the new partner.
    for row in group["rows"]:
        cur = (entries.get(row["event_id"]) or {}).get("couple")
        if cur and cur["mode"] == "partner" and cur["partner_profile_id"] != profile_id:
            _apply(reg, style, row, _labels(entries[row["event_id"]]))


def _select_all(reg, style, group, entries):
    """Bulk: enter every dance at this level with the style partner (keeps any solo entries)."""
    for row in group["rows"]:
        current = _labels(entries.get(row["event_id"]))
        if not any(m in current for m in ("With Partner", "TBA")):
            if not _apply(reg, style, row, ["With Partner"] + [m for m in current if m == "Solo*"]):
                break


# ---------------------------------------------------------------------------
# UI pieces
# ---------------------------------------------------------------------------

def _partner_picker(reg, style, group, entries) -> None:
    rid, cid, pid = reg["registration_id"], reg["comp_id"], reg["profile_id"]
    pkey = _partner_key(rid, style)
    if pkey not in st.session_state:  # default: partner already used in this style
        st.session_state[pkey] = next((entries[r["event_id"]]["couple"]["partner_profile_id"] for r in group["rows"]
                                       if ((entries.get(r["event_id"]) or {}).get("couple") or {}).get("mode") == "partner"),
                                      None)
    partner_id = st.session_state[pkey]
    editing = st.session_state.get(f"pedit_{rid}_{style}", False) or not partner_id

    with st.container(key=f"partnerpick_{style.replace(' ', '')}"):
        ui.html(f'<div class="pick-title">Partner for {ui.e(style)}</div>')
        if reg["role"] == "both":
            ui.segmented(_role_key(rid, style), ["Lead", "Follow"])
        if partner_id and not editing:
            p = db.get_dancer(partner_id)
            preg = db.get_registration_for(partner_id, cid)
            note = ("Registered" if preg and preg["status"] == "paid" else
                    "Registration pending payment" if preg else
                    "Not registered yet · a pending registration is created and they are notified")
            ui.html(f'<div class="partnerbox"><div class="avatar">{ui.e(p["first_name"][0] + p["last_name"][0])}</div>'
                    f'<div><b>{ui.e(p["first_name"])} {ui.e(p["last_name"])}</b>'
                    f'<small>{ui.e(p["school"])} · {ui.e(p["account_code"])}</small>'
                    f'<small>{ui.e(note)}</small></div></div>')
            c1, c2 = st.columns(2)
            with c1, st.container(key=f"link_chg_{style.replace(' ', '')}"):
                st.button("Change partner", key=f"pchg_{rid}_{style}",
                          on_click=lambda: st.session_state.__setitem__(f"pedit_{rid}_{style}", True))
            with c2, st.container(key=f"link_all_{style.replace(' ', '')}"):
                st.button(f"Enter all {group['level']} {group['style']}", key=f"pall_{rid}_{style}",
                          on_click=_select_all, args=(reg, style, group, entries))
            return
        q = st.text_input("Partner", key=f"pq_{rid}_{style}", label_visibility="collapsed",
                          placeholder="Account code (e.g. AR-3307) or name", icon=":material/person_search:")
        if q:
            results = db.find_partner(q, exclude_profile_id=pid)
            if not results:
                ui.html(ui.note("No account found. Both partners need an account; ask your partner for their code."))
            for d in results[:5]:
                st.button(f'{d["first_name"]} {d["last_name"]} · {d["school_abbr"]} · {d["account_code"]}',
                          key=f"pick_{rid}_{style}_{d['profile_id']}", width="stretch",
                          on_click=_set_partner, args=(reg, style, group, d["profile_id"], entries))
        else:
            ui.html(ui.note("Search by account code for an exact match; name search is a convenience."))


def _row_lines(row_entries, selection, partner_id, role, i_paid: bool) -> str:
    """Status lines under a dance row (couples part, then solo part)."""
    lines = []
    couple = (row_entries or {}).get("couple")
    solo = (row_entries or {}).get("solo")
    if couple and couple["mode"] == "partner":
        chip = (ui.pill("Confirmed", "positive") if couple["status"] == "confirmed" else
                ui.pill("Pay to confirm", "amber") if not i_paid else ui.pill("Partner unpaid", "amber"))
        lines.append(f'{icon("user")} {ui.e(couple["partner_name"])} \u00b7 {ui.e(couple["partner_school"])} &nbsp;{chip}')
    elif couple:
        lines.append(f'{icon("users")} In the TBA pool \u00b7 cross-school matching assigns a partner')
    elif "TBA" in selection:
        lines.append(f'{icon("users")} Partner not assigned \u00b7 cross-school TBA')
    elif "With Partner" in selection:
        if partner_id:
            p = db.get_dancer(partner_id)
            lines.append(f'{icon("user")} With {ui.e(p["first_name"])} {ui.e(p["last_name"][0])}. \u00b7 {ui.e(p["school"])}')
        else:
            lines.append(f'{icon("user")} Pick a partner above')
    if solo or "Solo*" in selection:
        who = "Leaders" if (solo["my_role"] if solo else role) == "lead" else "Followers"
        state = ui.pill("Entered", "positive") if solo else ""
        lines.append(f'{icon("star")} Solo Proficiency \u00b7 {who}\u2019 event (separate entry) &nbsp;{state}')
    return "".join(f'<small class="partnerline">{l}</small>' for l in lines)


def _dance_row(reg, style, row, entries) -> None:
    rid, eid = reg["registration_id"], row["event_id"]
    row_entries = entries.get(eid)
    entered = bool(_labels(row_entries))
    role = _my_role(reg, style)
    options = ["With Partner", "TBA"] + (["Solo*"] if _solo_id(row, role) else [])
    chk_key, mode_key = f"chk_{rid}_{eid}", f"mode_{rid}_{eid}"
    # The database is the source of truth: sync widget state before drawing.
    st.session_state[chk_key] = entered
    if entered:
        st.session_state[mode_key] = _labels(row_entries)
    else:
        draft = [m for m in (st.session_state.get(mode_key) or []) if m in options]
        st.session_state[mode_key] = draft or ["With Partner"]
    previous = list(st.session_state[mode_key])
    n = len(_labels(row_entries))
    price = "Included"

    with st.container(key=f"dance{'in' if entered else ''}_{eid}"):
        c1, c2 = st.columns([5, 1], vertical_alignment="center")
        with c1:
            st.checkbox(row["dance"], key=chk_key, on_change=_on_check, args=(reg, style, row))
        with c2:
            ui.html(f'<div class="price">{price}</div>')
        st.pills("Entry type", options, key=mode_key, selection_mode="multi", label_visibility="collapsed",
                 on_change=_on_mode, args=(reg, style, row, entered, previous))
        ui.html(_row_lines(row_entries, st.session_state.get(mode_key) or [],
                           st.session_state.get(_partner_key(rid, style)), role, reg["status"] == "paid"))


def render() -> None:
    pid = st.session_state.profile_id
    cid = router.param("comp_id")
    comp = db.get_comp(cid)
    reg = db.get_registration_for(pid, cid)
    if not reg:
        router.go("register", comp_id=cid)
        st.rerun()

    ui.back_header("Sign Up for Events", router.back, "su")
    compmini_link(comp)
    ui.html(ui.step_bar(2))
    ui.html(ui.section_title("Select Your Events", "Eligible entries only"))

    groups = db.list_events(cid, reg["registration_id"])
    if not groups:
        ui.html(ui.placeholder("No eligible events", "Choose a level in at least one style on step 1."))
        return
    # One tab per registered (style, level); a second level in a style gets its own tab ("Gold Latin").
    labels = [g["label"] for g in groups]
    style = ui.segmented(f"su_style_{reg['registration_id']}", labels)
    if style not in labels:  # levels changed on step 1
        style = labels[0]
        st.session_state[f"seg_value_su_style_{reg['registration_id']}"] = style
    group = next(g for g in groups if g["label"] == style)
    entries = db.entries_by_dance(reg["registration_id"])

    c1, c2 = st.columns([3, 2], vertical_alignment="center")
    c1.markdown(f'<div class="filterline" style="margin:0">{ui.e(group["level"])} {ui.e(group["style"])}</div>',
                unsafe_allow_html=True)
    with c2, st.container(key="link_level"):
        st.button("Change level", key="su_change_level", on_click=router.go, args=("register",),
                  kwargs={"comp_id": cid}, icon=":material/expand_more:")

    if st.session_state.get("su_error"):
        st.error(st.session_state.su_error)

    _partner_picker(reg, style, group, entries)
    for row in group["rows"]:
        _dance_row(reg, style, row, entries)

    ui.html(ui.note("*Solo Proficiency is a distinct eligible event—not a solo entry in a couples event; it can be "
                    "added next to a partner or TBA entry. Named partners get an FYI notification; no acceptance step. TBA partners are always from "
                    "another school and both must accept."))
    price = db.price_order(reg["registration_id"])
    n = len(price["lines"])
    ui.html(ui.fee_line(f"{n} event{'s' if n != 1 else ''} selected \u00b7 all included",
                        f"{ui.money(price['registration_fee'])} flat", ico=None))
    ui.html(ui.note("One flat registration fee covers as many events as you enter. Each dancer pays their own."))
    st.button("Continue to Review & Pay", type="primary", width="stretch", key="su_continue",
              on_click=router.go, args=("review_pay",), kwargs={"comp_id": cid}, disabled=n == 0)
