"""Screen 12, Setup Wizard tab. Basics & venue -> Styles x levels x dances -> Schedule & rings ->
Judges & rules -> Preview & publish. Built in the design's style (step bar, panels, chips,
list rows, primary buttons); the wizard itself had no mockup."""
from __future__ import annotations

from datetime import date, time, timedelta

import streamlit as st

from app import router
from app.ui import components as ui
from core import db
from seed.names import JUDGE_NAMES

STEPS = ["Basics", "Matrix", "Schedule", "Judges", "Publish"]
HEROES = ["dancefloor.jpg", "dancers.jpg", "stage.jpg", "tower.jpg"]


def _go(step: int) -> None:
    st.session_state.wz_step = step


def _flash(msg: str, kind: str = "success") -> None:
    st.session_state.wz_flash = (kind, msg)


# ---------------------------------------------------------------------------
# Step 1
# ---------------------------------------------------------------------------

def _basics(cid: int | None) -> None:
    b = db.wizard_basics(cid) if cid else {}
    schools = db.list_schools()
    ids = [s["school_id"] for s in schools]
    names = {s["school_id"]: s["name"] for s in schools}
    today = date.today()
    start0 = date.fromisoformat(b["start_date"]) if b else today + timedelta(days=45)
    with st.form("wz_basics"):
        name = st.text_input("Competition name", value=b.get("name", ""), placeholder="e.g. Bayou Spring Collegiate")
        host = st.selectbox("Host school", ids, format_func=names.get,
                            index=ids.index(b["host_school_id"]) if b else 0)
        c1, c2 = st.columns([2, 1])
        venue = c1.text_input("Venue", value=b.get("venue", ""))
        state = c2.text_input("State", value=b.get("state", ""), max_chars=2)
        city = st.text_input("City", value=b.get("city", ""))
        c1, c2 = st.columns(2)
        start = c1.date_input("First day", value=start0)
        days = c2.selectbox("Days", [1, 2], index=(1 if b and b["end_date"] != b["start_date"] else 0))
        c1, c2, c3 = st.columns(3)
        reg_open = c1.date_input("Registration opens", value=date.fromisoformat(b["registration_open"][:10]) if b else today)
        reg_close = c2.date_input("Closes", value=date.fromisoformat(b["registration_close"][:10]) if b else start0 - timedelta(days=3))
        tba = c3.date_input("TBA deadline", value=date.fromisoformat(b["tba_deadline"][:10]) if b else start0 - timedelta(days=2))
        c1, c2, c3 = st.columns(3)
        reg_fee = c1.number_input("Registration $", 0.0, 200.0, float(b.get("registration_fee", 25)), step=1.0)
        ev_fee = c2.number_input("Per event $", 0.0, 50.0, float(b.get("event_fee", 10)), step=1.0)
        late = c3.number_input("Late fee $", 0.0, 100.0, float(b.get("late_fee", 10)), step=1.0)
        rings = st.text_input("Rings (comma separated)", value=", ".join(b.get("rings", ["Floor A", "Floor B"])))
        hero = st.selectbox("Card image", HEROES, index=HEROES.index(b["hero_image"]) if b and b.get("hero_image") in HEROES else 2)
        about = st.text_area("About", value=b.get("about", ""), height=70)
        submitted = st.form_submit_button("Save & continue", type="primary", width="stretch")
    if submitted:
        try:
            new_id = db.create_comp(dict(comp_id=cid, name=name, host_school_id=host, venue=venue, city=city, state=state,
                                         start_date=start, days=days, registration_open=reg_open, registration_close=reg_close,
                                         tba_deadline=tba, registration_fee=reg_fee, event_fee=ev_fee, late_fee=late,
                                         hero_image=hero, about=about, rings=rings.split(",")))
        except db.WizardError as err:
            st.error(str(err))
            return
        st.session_state.wz_comp = new_id
        _go(2)
        _flash("Basics saved. Draft is not visible in the directory until you publish.")
        st.rerun()


# ---------------------------------------------------------------------------
# Step 2: styles x levels x dances
# ---------------------------------------------------------------------------

# The matrix lives in a plain session dict (wz_mx). Chip widgets are only views of it: Streamlit drops
# the state of widgets that are not drawn in a run, so per-style chips can't be the source of truth.

def _mx(cid: int) -> dict:
    return st.session_state.setdefault("wz_mx", {}).setdefault(cid, {})


def _load_matrix(cid: int, matrix: dict, ref: dict) -> None:
    """Replace the working matrix (template, copy, or the saved config)."""
    st.session_state.setdefault("wz_mx", {})[cid] = {s: {lv: list(d) for lv, d in lvs.items()} for s, lvs in matrix.items()}
    for style in ref:
        st.session_state[f"wz_on_{cid}_{style}"] = style in matrix


def _current_matrix(cid: int, ref: dict) -> dict:
    mx = _mx(cid)
    return {s: {lv: d for lv, d in mx[s].items() if d} for s in ref
            if st.session_state.get(f"wz_on_{cid}_{s}") and s in mx and any(mx[s].values())}


def _style_toggled(cid: int, style: str) -> None:
    mx = _mx(cid)
    if st.session_state.get(f"wz_on_{cid}_{style}") and not mx.get(style):
        mx[style] = db.wizard_template("all6")[style]


def _level_changed(cid: int, style: str) -> None:
    mx = _mx(cid).setdefault(style, {})
    chosen = st.session_state.get(f"wz_lv_{cid}_{style}") or []
    for lv in list(mx):
        if lv not in chosen:
            del mx[lv]
    for lv in chosen:
        if not mx.get(lv):
            mx[lv] = db.wizard_default_dances(style, lv)


def _dances_changed(cid: int, style: str, lv: str) -> None:
    _mx(cid).setdefault(style, {})[lv] = list(st.session_state.get(f"wz_dn_{cid}_{style}_{lv}") or [])


def _matrix(cid: int) -> None:
    ref = db.wizard_reference()
    if st.session_state.get("wz_matrix_loaded") != cid:
        saved = db.wizard_matrix(cid)
        _load_matrix(cid, saved or db.wizard_template("collegiate4"), ref)
        st.session_state.wz_matrix_loaded = cid

    ui.html(ui.section_title("Start from", "Templates"))
    c1, c2 = st.columns(2)
    c1.button("4-style collegiate", key="wz_t4", width="stretch",
              on_click=lambda: _load_matrix(cid, db.wizard_template("collegiate4"), ref))
    c2.button("All six styles", key="wz_t6", width="stretch",
              on_click=lambda: _load_matrix(cid, db.wizard_template("all6"), ref))
    comps = [c for c in db.all_comps_for_copy() if c["comp_id"] != cid]
    labels = {c["comp_id"]: f"{c['name']} · {ui.fmt_date(c['start_date'])}" for c in comps}
    c1, c2 = st.columns([3, 2], vertical_alignment="bottom")
    src = c1.selectbox("Copy from a previous comp", list(labels), format_func=labels.get, key="wz_copy_src")
    c2.button("Copy matrix", key="wz_copy", width="stretch",
              on_click=lambda: _load_matrix(cid, db.wizard_matrix(src), ref))

    ui.html(ui.section_title("Styles offered", "Not every comp offers every style"))
    cols = st.columns(3)
    for i, style in enumerate(ref):
        cols[i % 3].toggle(style, key=f"wz_on_{cid}_{style}", on_change=_style_toggled, args=(cid, style))
    on = [s for s in ref if st.session_state.get(f"wz_on_{cid}_{s}")]
    if on:
        style = ui.segmented(f"wz_styletab_{cid}", on) if len(on) > 1 else on[0]
        if style not in on:
            style = on[0]
        mx = _mx(cid).setdefault(style, {})
        levels = [lv for lv in ref[style]["levels"] if lv in mx]
        st.session_state[f"wz_lv_{cid}_{style}"] = levels  # draw from the working matrix
        with st.container(key=f"wzstyle_{style.replace(' ', '')}"):
            ui.html(f'<div class="pick-title">{ui.e(style)} \u00b7 levels</div>')
            st.pills("Levels", ref[style]["levels"], selection_mode="multi", key=f"wz_lv_{cid}_{style}",
                     label_visibility="collapsed", on_change=_level_changed, args=(cid, style))
            for lv in levels:
                st.session_state[f"wz_dn_{cid}_{style}_{lv}"] = list(mx.get(lv, []))
                ui.html(f'<div class="wz-level">{ui.e(lv)} {ui.e(style)} \u00b7 dances</div>')
                st.pills(f"{lv} dances", ref[style]["dances"], selection_mode="multi", key=f"wz_dn_{cid}_{style}_{lv}",
                         label_visibility="collapsed", on_change=_dances_changed, args=(cid, style, lv))
    matrix = _current_matrix(cid, ref)
    ui.html(ui.section_title("Styles × levels × dances", "Dances per cell"))
    ui.html(f'<div class="graph-panel">{ui.matrix_grid(matrix, {s: ref[s]["levels"] for s in ref})}'
            f'<p>Each number is how many dances are offered at that level. Grey rows are styles this comp does not offer.</p></div>')
    solo = st.toggle("Offer Solo Proficiency events (Bronze to Gold, leaders' and followers')", value=True, key=f"wz_solo_{cid}")
    n = sum(len(d) for lv in matrix.values() for d in lv.values())
    c1, c2 = st.columns(2)
    c1.button("Back", key="wz_back2", width="stretch", on_click=_go, args=(1,))
    if c2.button(f"Save {n} events", type="primary", key="wz_save2", width="stretch"):
        try:
            r = db.save_style_level_matrix(cid, matrix, solo)
        except db.WizardError as err:
            st.error(str(err))
            return
        _go(3)
        _flash(f"Saved {r['styles']} styles, {r['couples_events']} couples events and {r['solo_events']} Solo Proficiency events.")
        st.rerun()


# ---------------------------------------------------------------------------
# Step 3: schedule and rings
# ---------------------------------------------------------------------------

def _schedule(cid: int) -> None:
    b = db.wizard_basics(cid)
    plan = db.wizard_plan(cid) or {"day_start": "09:00", "lunch": "12:30", "lunch_min": 30, "heat_min": 3.0,
                                   "style_rings": db.wizard_suggest_rings(cid)}
    styles = [s for s in db.wizard_matrix(cid)]
    if not styles:
        ui.html(ui.placeholder("No styles yet", "Set up the matrix in step 2 first."))
        st.button("Back to matrix", on_click=_go, args=(2,), key="wz_back3a")
        return
    ui.html(ui.section_title("Rings", "Which floor runs each style"))
    rings = b["rings"]
    with st.container(key="panel_rings"):
        style_rings = {}
        for s in styles:
            c1, c2 = st.columns([1, 1.4])
            c1.markdown(f'<span class="formlabel">{ui.e(s)}</span>', unsafe_allow_html=True)
            pre = plan["style_rings"].get(s, rings[0])
            style_rings[s] = c2.selectbox(s, rings, index=rings.index(pre) if pre in rings else 0, key=f"wz_ring_{cid}_{s}",
                                          label_visibility="collapsed")
    ui.html(ui.section_title("Day plan"))
    c1, c2 = st.columns(2)
    day_start = c1.time_input("First heat", value=time.fromisoformat(plan["day_start"]), key=f"wz_ds_{cid}", step=300)
    lunch = c2.time_input("Lunch", value=time.fromisoformat(plan["lunch"]), key=f"wz_lu_{cid}", step=300)
    c1, c2 = st.columns(2)
    lunch_min = c1.number_input("Lunch minutes", 0, 90, int(plan["lunch_min"]), step=5, key=f"wz_lm_{cid}")
    heat_min = c2.number_input("Minutes per heat", 1.0, 10.0, float(plan["heat_min"]), step=0.5, key=f"wz_hm_{cid}")
    new_plan = {"day_start": day_start.strftime("%H:%M"), "lunch": lunch.strftime("%H:%M"), "lunch_min": lunch_min,
                "heat_min": heat_min, "style_rings": style_rings}
    ui.html(ui.section_title("Auto-draft", "One heat per event (estimate)"))
    for blk in db.wizard_draft_schedule(cid, new_plan):
        ui.html(f'<div class="schedule-row"><div class="timecol">{ui.hm(blk["start"])}</div><div><b>{ui.e(blk["label"])}</b>'
                f'<small>{ui.e(blk["ring"])} · until {ui.hm(blk["end"])}</small></div></div>')
    ui.html(ui.note("The real heat list is drafted from entries after registration closes: rounds by field size, "
                    "first rounds in the morning, finals after lunch, no dancer in two heats at once."))
    c1, c2 = st.columns(2)
    c1.button("Back", key="wz_back3", width="stretch", on_click=_go, args=(2,))
    if c2.button("Save schedule", type="primary", key="wz_save3", width="stretch"):
        try:
            db.save_schedule(cid, new_plan)
        except db.WizardError as err:
            st.error(str(err))
            return
        _go(4)
        _flash("Schedule plan saved.")
        st.rerun()


# ---------------------------------------------------------------------------
# Step 4: judges and rules
# ---------------------------------------------------------------------------

def _judges(cid: int) -> None:
    b = db.wizard_basics(cid)
    pre = "\n".join(b["judges"]) if b["judges"] else "\n".join(JUDGE_NAMES[cid % 10: cid % 10 + 5])
    sec = b["sections"]
    with st.form("wz_judges"):
        judges = st.text_area("Judges (one per line, 3 to 7)", value=pre, height=140)
        venue = st.text_area("Venue & directions", value=sec.get("venue") or f"{b['venue']}, {b['city']}. Parking and check-in details.",
                             height=70)
        rules = st.text_area("Rules & dress code", value=sec.get("rules") or "Collegiate eligibility rules apply. "
                             "Dance at your registered level in each style. Syllabus figures through Gold.", height=70)
        special = st.text_area("Special events (informational only, not sign-up or scored)",
                               value=sec.get("special", ""), height=60, placeholder="e.g. Team match on Saturday evening.")
        submitted = st.form_submit_button("Save & continue", type="primary", width="stretch")
    st.button("Back", key="wz_back4", width="stretch", on_click=_go, args=(3,))
    if submitted:
        try:
            db.save_judges_rules(cid, judges.splitlines(), {"venue": venue, "rules": rules, "special": special})
        except db.WizardError as err:
            st.error(str(err))
            return
        _go(5)
        _flash("Judges and rules saved.")
        st.rerun()


# ---------------------------------------------------------------------------
# Step 5: preview and publish
# ---------------------------------------------------------------------------

def _publish(cid: int) -> None:
    comp = db.get_comp(cid)
    comp["saved"] = False
    ui.html(ui.section_title("Directory card preview"))
    ui.html(ui.comp_card(comp, show_heart=False))
    checks = db.wizard_checklist(cid)
    rows = "".join(f'<div>{ui.icon("check" if ok else "minus")} {ui.e(name)} <span style="color:#c7b6cf">· {ui.e(detail)}</span></div>'
                   for name, ok, detail in checks)
    ui.html(ui.section_title("Checklist"))
    ui.html(f'<div class="setup-status">{rows}</div>')
    ui.html(ui.section_title("Events", f"{sum(r['n'] for r in db.list_comp_events(cid))} couples events"))
    for r in db.list_comp_events(cid):
        ui.html(ui.listrow(f"{r['level']} {r['style']}", f"{r['n']} dances · {r['dances']}"))
    ui.html(ui.listrow("Dates & fees", f"{ui.fmt_range(comp['start_date'], comp['end_date'])} · registration "
                       f"{ui.money(comp['registration_fee'])} · {ui.money(comp['event_fee'])} per event per dancer"))
    if comp["published"]:
        ui.html(ui.note("Published: the comp is in the directory and dancers can register."))
        st.button("Open directory", type="primary", width="stretch", key="wz_dir", on_click=router.nav_to, args=("find",))
        return
    c1, c2 = st.columns(2)
    c1.button("Back", key="wz_back5", width="stretch", on_click=_go, args=(4,))
    if c2.button("Publish to directory", type="primary", key="wz_pub", width="stretch"):
        try:
            db.publish_comp(cid)
        except db.WizardError as err:
            st.error(str(err))
            return
        _flash(f"{comp['name']} is published and visible in Find Competitions.")
        st.rerun()


def render() -> None:
    ui.html(ui.pagehead("Organizer Console"))
    tab = ui.segmented("oc_tab_w", ["Setup Wizard", "Demo Control"], default="Setup Wizard")
    if tab == "Demo Control":
        st.session_state["seg_value_oc_tab_w"] = "Setup Wizard"
        router.nav_to("demo_control")
        st.rerun()

    if st.session_state.get("wz_comp") and not db.get_comp(st.session_state.wz_comp):  # gone after a reset
        st.session_state.wz_comp, st.session_state.wz_step = None, 1
    drafts = db.wizard_drafts()
    options = [None] + [d["comp_id"] for d in drafts]
    if st.session_state.get("wz_comp") and st.session_state.wz_comp not in options:
        options.append(st.session_state.wz_comp)
    labels = {None: "+ New competition", **{d["comp_id"]: f"Draft · {d['name']}" for d in drafts}}
    cur = st.session_state.get("wz_comp")
    if cur and cur not in labels:
        labels[cur] = db.get_comp(cur)["name"]
    st.session_state["wz_pick"] = cur if cur in options else None  # widget follows the wizard state
    st.selectbox("Competition", options, format_func=labels.get, key="wz_pick", label_visibility="collapsed",
                          on_change=lambda: st.session_state.update(
                              wz_comp=st.session_state.wz_pick, wz_step=1 if st.session_state.wz_pick is None else 2))
    cid = st.session_state.get("wz_comp")
    step = st.session_state.get("wz_step", 1) if cid else 1
    ui.html(ui.step_bar(step, STEPS))
    if st.session_state.get("wz_flash"):
        kind, msg = st.session_state.pop("wz_flash")
        getattr(st, kind)(msg)
    {1: lambda: _basics(cid), 2: lambda: _matrix(cid), 3: lambda: _schedule(cid), 4: lambda: _judges(cid),
     5: lambda: _publish(cid)}[step]()
    ui.html(ui.warning_bar("TEST MODE: comps you create here live in the demo database only, never O2CM/BCE."))
