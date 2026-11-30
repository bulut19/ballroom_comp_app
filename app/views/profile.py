"""Screen 10: My Profile. Identity, season counters, Season Progress chart (finishing place,
1st at top, labeled with field size; finals only; NO percentile), Placements by Competition
table, Recent Competitions (no overall badge), claim past results by registration ID."""
from __future__ import annotations

import json

import plotly.graph_objects as go
import streamlit as st

from app import router
from app.ui import components as ui
from app.ui.icons import icon
from core import db

ROLE = {"lead": "Lead", "follow": "Follow", "both": "Lead & Follow"}
STYLE_ORDER = ["Latin", "Smooth", "Rhythm", "Standard", "Country Western", "Night Club"]
LAV, INK, MUTED, GRID, SURFACE = "#d79af6", "#fff9ff", "#c9abd8", "#4a3653", "#35243e"


def _chart(points: list[dict]) -> go.Figure:
    """One series: finishing place per final over time. y reversed so 1st is at the top."""
    worst = max([p["place"] for p in points] + [6])
    fig = go.Figure(go.Scatter(
        x=[p["date"] for p in points], y=[p["place"] for p in points], mode="lines+markers+text",
        line=dict(color=LAV, width=2), marker=dict(size=10, color=LAV, line=dict(color=SURFACE, width=2)),
        text=[p["label"] for p in points], textposition="top center", textfont=dict(color=INK, size=10),
        customdata=[[p["comp"], p["label"]] for p in points],
        hovertemplate="%{customdata[0]}<br>%{customdata[1]}<extra></extra>", cliponaxis=False))
    fig.update_layout(
        height=210, margin=dict(l=34, r=14, t=18, b=28), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=MUTED, size=10, family="-apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"),
        showlegend=False, hoverlabel=dict(bgcolor="#2e2037", bordercolor=LAV, font=dict(color=INK, size=11)),
        xaxis=dict(showgrid=False, tickformat="%b %-d", zeroline=False, linecolor=GRID),
        yaxis=dict(autorange=False, range=[worst + 0.6, 0.4], dtick=1, gridcolor=GRID, zeroline=False,
                   title=dict(text="Place", font=dict(size=9)), tickprefix=""))
    return fig


LEVELS = ["Newcomer", "Bronze", "Silver", "Gold", "Novice", "Pre-Champ", "Championship"]


def _progression_chart(points: list[dict]) -> go.Figure:
    """One series: the highest level danced in a style at each comp, over time (step line)."""
    top = max(p["rank"] for p in points)
    fig = go.Figure(go.Scatter(
        x=[p["date"] for p in points], y=[p["rank"] for p in points], mode="lines+markers",
        line=dict(color=LAV, width=2, shape="hv"), marker=dict(size=10, color=LAV, line=dict(color=SURFACE, width=2)),
        customdata=[[p["comp"], p["label"]] for p in points],
        hovertemplate="%{customdata[0]}<br>%{customdata[1]}<extra></extra>"))
    fig.update_layout(
        height=190, margin=dict(l=74, r=14, t=10, b=28), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=MUTED, size=10, family="-apple-system, BlinkMacSystemFont, Segoe UI, sans-serif"), showlegend=False,
        hoverlabel=dict(bgcolor="#2e2037", bordercolor=LAV, font=dict(color=INK, size=11)),
        xaxis=dict(showgrid=False, tickformat="%b '%y", zeroline=False, linecolor=GRID),
        yaxis=dict(range=[0.5, max(top, 3) + 0.5], tickvals=list(range(1, len(LEVELS) + 1)), ticktext=LEVELS,
                   gridcolor=GRID, zeroline=False))
    return fig


def _level_progression(pid: int) -> None:
    """Level by style over every season the dancer has competed (independent of the season filter)."""
    table = db.get_levels_by_season(pid)
    if not table["rows"]:
        return
    ui.html(ui.section_title("Level Progression", "All seasons"))
    with st.container(key="graphpanel_lv"):
        style = st.selectbox("Style", table["styles"], key="pf_prog_style", label_visibility="collapsed")
        points = db.get_progression_points(pid, style)
        if len(points) > 1:
            st.plotly_chart(_progression_chart(points), config={"displayModeBar": False}, key="pf_prog_chart")
        ui.html(f'<p class="graph-cap">Highest {ui.e(style)} level danced at each competition '
                f'({len(points)} comp{"s" if len(points) != 1 else ""}). Hover a point for the comp.</p>')
    head = "".join(f"<th>{ui.e(s)}</th>" for s in table["styles"])
    body = "".join("<tr><td>" + ui.e(r["season"]) + "</td>" +
                   "".join(f"<td>{ui.e(r[s]) or '\u2013'}</td>" for s in table["styles"]) + "</tr>" for r in table["rows"])
    ui.html(f'<div class="graph-panel"><table class="pltable levels"><thead><tr><th>Season</th>{head}</tr></thead>'
            f'<tbody>{body}</tbody></table><p>Levels entered each season. Two levels (e.g. Silver/Gold) means the '
            f'dancer entered both that season.</p></div>')


def _season_results(pid: int, season: str) -> None:
    """Every event in the season, finals or not (non-finalists show the round reached)."""
    if season == db.ALL_SEASONS:
        return
    groups = db.get_season_results(pid, season)
    ui.html(ui.section_title("Season Results", f"{sum(len(g['rows']) for g in groups)} events"))
    if not groups:
        ui.html(ui.placeholder("No results this season", "Results appear here after each round is posted."))
        return
    for g in groups:
        ui.html(f'<div class="wz-level">{ui.e(g["comp"])} \u00b7 {ui.e(ui.fmt_date(g["date"]))}</div>')
        for r in g["rows"]:
            ui.tap(f"pf_res_{g['comp_id']}_{r['event_id']}", ui.result_row(r), router.go, ("round_detail",),
                   label=r["label"], kwargs={"event_id": r["event_id"]})


def _claim_box(pid: int) -> None:
    ui.html(ui.section_title("Claim Past Results", "By registration ID"))
    if not st.toggle("Link an earlier registration", key="claim_open"):
        return
    with st.container(key="claimbox"):
        ui.html(ui.note("Link an earlier registration by its registration ID plus a verification code. "
                        "Results are never linked by name."))
        rid = st.text_input("Registration ID", key="claim_rid", placeholder="e.g. SBC-0042")
        if not rid:
            return
        try:
            info = db.lookup_claim(rid)
        except db.ClaimError as err:
            st.error(str(err))
            return
        ui.html(ui.listrow(f"{info['registration_id']} \u00b7 {info['comp_name']}",
                           f"{ui.fmt_date(info['date'])} \u00b7 name on source: {info['name_on_source']} "
                           f"({info['school']}) \u00b7 {info['events']} events"))
        if st.button("Send verification code", key="claim_send"):
            st.session_state.claim_sent = info["registration_id"]
        if st.session_state.get("claim_sent") != info["registration_id"]:
            return
        ui.html(ui.warning_bar(f"TEST MODE: a real build emails this code. Demo code: "
                               f"{db.claim_code_for_demo(info['registration_id'])}"))
        code = st.text_input("Verification code", key="claim_code", max_chars=6)
        if st.button("Claim results", type="primary", key="claim_go", width="stretch"):
            try:
                db.claim_registration(pid, info["registration_id"], code)
            except db.ClaimError as err:
                st.error(str(err))
                return
            st.session_state.pop("claim_sent", None)
            st.session_state.claim_flash = f"Linked {info['registration_id']} to your profile."
            st.rerun()


def render() -> None:
    pid = st.session_state.profile_id
    me = db.get_dancer(pid)
    organizer = router.is_organizer_view()
    ui.html(ui.pagehead("Organizer Profile" if organizer else "My Profile"))
    initials = (me["first_name"][0] + me["last_name"][0]).upper()
    role = "Organizer" if me["is_organizer"] else ROLE[me["role_pref"]]
    levels = json.loads(me["default_levels_json"] or "{}")
    styles = " · ".join(s for s in STYLE_ORDER if s in levels) or me["account_code"]
    ui.html(f'<div class="profile-card"><div class="avatar photo">{initials}</div><div class="profiledata">'
            f'<b>{ui.e(me["first_name"])} {ui.e(me["last_name"])}</b><small>{ui.e(me["school"])} · {role}</small>'
            f'<span>{ui.e(styles)} · {ui.e(me["account_code"])}</span></div></div>')
    if organizer:
        ui.html(ui.note("Organizer accounts manage competitions; dancer profiles and results live in competitor accounts."))
        return
    if st.session_state.get("claim_flash"):
        st.success(st.session_state.pop("claim_flash"))

    seasons = db.get_seasons(pid) + [db.ALL_SEASONS]
    c1, c2 = st.columns([3, 2], vertical_alignment="center")
    with c2:
        season = st.selectbox("Season", seasons, key="pf_season", label_visibility="collapsed")
    label = season if season == db.ALL_SEASONS else f"Season {season}"
    c1.markdown(f'<div class="filterline" style="margin:0">{ui.e(label)}</div>', unsafe_allow_html=True)
    stats = db.get_profile_stats(pid, season)
    ui.html(ui.stats_grid([("trophy", stats["comps"], "Comps"), ("calendar", stats["events"], "Events"),
                           ("star", stats["finals"], "Finals")]))

    # ---- Season Progress ----
    _level_progression(pid)

    ui.html(f'<div class="section-title"><h2>Season Progress</h2><span title="One point per final. Non-finalists '
            f'have no point; see the table and Season Results.">{icon("info")}</span></div>')
    combos = db.get_chart_filters(pid, season)
    if not combos:
        ui.html(ui.placeholder("No results this season", "Results appear after your rounds are posted."))
    else:
        with st.container(key="graphpanel"):
            styles_ = sorted({c[0] for c in combos}, key=STYLE_ORDER.index)
            f1, f2, f3 = st.columns(3)
            style = f1.selectbox("Style", styles_, index=styles_.index(combos[0][0]), key=f"pf_style_{season}",
                                 label_visibility="collapsed")
            lv = sorted({c[1] for c in combos if c[0] == style})
            pre_lv = combos[0][1] if combos[0][1] in lv else lv[0]
            level = f2.selectbox("Level", lv, index=lv.index(pre_lv), key=f"pf_level_{season}_{style}",
                                 label_visibility="collapsed")
            dn = [c[2] for c in combos if c[0] == style and c[1] == level]
            dance = f3.selectbox("Dance", dn, key=f"pf_dance_{season}_{style}_{level}", label_visibility="collapsed")
            ui.html('<div class="graph-h3">Finishing place <span>↑ 1st at top</span></div>')
            points = db.get_chart_points(pid, style, level, dance, season)
            if points:
                st.plotly_chart(_chart(points), config={"displayModeBar": False}, key=f"pf_chart_{season}")
            else:
                ui.html(ui.placeholder("No finals yet", "Only finals get a chart point. Rounds reached are in the table below."))
            ui.html(f'<p class="graph-cap">{ui.e(level)} {ui.e(style)} {ui.e(dance)} finals only · Each point shows '
                    f'finishing place out of the couples who entered.</p>')
        table = db.get_placement_table(pid, style, level, dance, season)
        ui.html(ui.section_title("Placements by Competition", f"{style} · {level} · {dance}"))
        ui.html(f'<div class="graph-panel">{ui.placement_table_html(table)}<p>Counts follow the style, level and dance '
                f'filters above. "Final" means placed 4th or lower in a final.</p></div>')
        if st.toggle("Show chart data as a table", key="pf_table"):
            st.dataframe([{"Competition": p["comp"], "Date": p["date"], "Place": p["place"], "Field size": p["field_size"]}
                          for p in points], hide_index=True, width="stretch")

    _season_results(pid, season)

    # ---- Recent competitions ----
    comps = db.list_recent_comps(pid, season)
    ui.html(ui.section_title("Recent Competitions", f"{len(comps)} " + ("in all" if season == db.ALL_SEASONS else "this season")))
    for c in comps:
        ui.tap(f"pf_comp_{c['comp_id']}", ui.listrow(c["name"], f"{ui.fmt_date(c['start_date'])} · {c['events']} events",
                                                     chevron=True),
               router.go, ("results",), label=c["name"], kwargs={"comp_id": c["comp_id"]})
    ui.html(ui.note("Tap a competition to open its full event-results list. No single placement badge is shown for a "
                    "multi-event competition."))
    _claim_box(pid)
