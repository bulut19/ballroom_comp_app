"""Reusable UI pieces built from the design's CSS classes.

HTML helpers return strings (no leading whitespace or newlines, so Streamlit's
markdown parser never turns them into code blocks). Streamlit helpers render.
"""
from __future__ import annotations

from datetime import date, datetime
from html import escape
from typing import Callable

import streamlit as st

from app.ui.icons import icon
from app.ui.theme import img_var


def html(s: str) -> None:
    st.markdown(s, unsafe_allow_html=True)


def e(s) -> str:
    return escape(str(s if s is not None else ""))


# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------

def fmt_date(d: str | date) -> str:
    if isinstance(d, str):
        d = datetime.strptime(d[:10], "%Y-%m-%d").date()
    return f"{d.strftime('%b')} {d.day}, {d.year}"


def fmt_range(start: str, end: str) -> str:
    s = datetime.strptime(start, "%Y-%m-%d").date()
    t = datetime.strptime(end, "%Y-%m-%d").date()
    if s == t:
        return fmt_date(s)
    if s.month == t.month:
        return f"{s.strftime('%b')} {s.day}–{t.day}, {t.year}"
    return f"{s.strftime('%b')} {s.day} – {fmt_date(t)}"


def ordinal(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


# ---------------------------------------------------------------------------
# HTML snippets
# ---------------------------------------------------------------------------

def pill(text: str, cls: str = "") -> str:
    return f'<span class="pill {cls}">{e(text)}</span>'


def section_title(title: str, right: str = "") -> str:
    return f'<div class="section-title"><h2>{e(title)}</h2><span>{e(right)}</span></div>'


def note(text: str) -> str:
    return f'<div class="note">{e(text)}</div>'


def pagehead(title: str) -> str:
    return f'<header class="pagehead"><h1>{e(title)}</h1></header>'


def stats_grid(items: list[tuple[str, str | int, str]]) -> str:
    """items: (icon name, value, label)."""
    cls = "stats-grid three" if len(items) == 3 else "stats-grid"
    cells = "".join(f'<div class="ministat">{icon(i)}<b>{e(v)}</b><span>{e(l)}</span></div>' for i, v, l in items)
    return f'<div class="{cls}">{cells}</div>'


def date_place(comp: dict) -> str:
    return (f'{icon("calendar")} {e(fmt_range(comp["start_date"], comp["end_date"]))}&nbsp;&nbsp;'
            f'{icon("map")} {e(comp["city"])}, {e(comp["state"])}')


def comp_card(comp: dict, show_heart: bool = True) -> str:
    """Image-led directory card (screen 02)."""
    tags = "".join(pill(s) for s in comp["styles"][:4])
    if len(comp["styles"]) > 4:
        tags += pill(f"+{len(comp['styles']) - 4}")
    saved = " saved" if comp.get("saved") else ""
    heart = f'<div class="favorite{saved}">{icon("heart")}</div>' if show_heart else ""
    bg = f"background-image:linear-gradient(180deg,transparent 12%,#17101df2 98%),{img_var(comp['hero_image'])}"
    return (f'<div class="comp-card" style="{bg}"><span class="badge">{e(comp["badge"])}</span>{heart}'
            f'<div class="comp-card-content"><h3>{e(comp["name"])}</h3><p>{date_place(comp)}</p>'
            f'<div class="small-tags">{tags}</div></div></div>')


def hero_card(comp: dict, label: str) -> str:
    """Home 'next competition' hero (screen 01)."""
    bg = f"background-image:linear-gradient(180deg,transparent 6%,#1b1023f0 100%),{img_var(comp['hero_image'])}"
    return (f'<div class="hero dancer" style="{bg}"><div class="hero-inner">{pill(label, "lav")}'
            f'<div class="hero-name">{e(comp["name"])}</div><p>{date_place(comp)}</p></div>'
            f'<div class="circle-arrow">{icon("chevron")}</div></div>')


def compmini(comp: dict) -> str:
    """Compact comp row used at the top of 04-08."""
    return (f'<div class="compmini"><div class="miniimage" style="background-image:{img_var(comp["hero_image"])}"></div>'
            f'<div><b>{e(comp["name"])}</b><small>{icon("calendar")} {e(fmt_range(comp["start_date"], comp["end_date"]))}'
            f' &nbsp;·&nbsp; {e(comp["city"])}, {e(comp["state"])}</small></div>'
            f'{icon("chevron", "right-icon")}</div>')


def action_tile(title: str, sub: str, ico: str, tone: str) -> str:
    return f'<div class="action {tone}">{icon(ico)}<b>{e(title)}</b><small>{e(sub)}</small></div>'


def roundicon(ico: str, dot: bool = False) -> str:
    d = '<i class="dot"></i>' if dot else ""
    return f'<div class="roundicon" style="display:inline-block">{icon(ico)}{d}</div>'


def placeholder(title: str, body: str) -> str:
    return f'<div class="placeholder-card"><b>{e(title)}</b><p>{e(body)}</p></div>'


# ---------------------------------------------------------------------------
# Streamlit helpers
# ---------------------------------------------------------------------------

def tap(key: str, card_html: str, on_click: Callable, args: tuple = (), label: str = "Open",
        extra: Callable | None = None, kwargs: dict | None = None) -> None:
    """Render a design card and make the whole card clickable.

    `extra` can render more overlay widgets inside the same container (e.g. the heart)."""
    with st.container(key=f"tap_{key}"):
        html(card_html)
        st.button(label, key=f"ovl_{key}", on_click=on_click, args=args, kwargs=kwargs)
        if extra:
            extra()


def segmented(key: str, options: list[str], default: str | None = None) -> str:
    """Design .segmented control. Returns the selected option (kept in session_state)."""
    state_key = f"seg_value_{key}"
    if state_key not in st.session_state:
        st.session_state[state_key] = default or options[0]

    def _set(v):
        st.session_state[state_key] = v

    with st.container(key=f"seg_{key}"):
        cols = st.columns(len(options))
        for col, opt in zip(cols, options):
            with col:
                st.button(opt, key=f"segbtn_{key}_{opt}", on_click=_set, args=(opt,),
                          type="primary" if st.session_state[state_key] == opt else "secondary",
                          width="stretch")
    return st.session_state[state_key]


def bottom_nav(items: list[tuple[str, str, str]], active: str, on_click: Callable) -> None:
    """Fixed bottom nav. items: (target, label, material icon)."""
    with st.container(key="bottomnav"):
        cols = st.columns(len(items))
        for col, (target, label, mat) in zip(cols, items):
            with col:
                st.button(label, key=f"nav_{target}", icon=f":material/{mat}:", on_click=on_click, args=(target,),
                          type="primary" if target == active else "secondary", width="stretch")


# ---------------------------------------------------------------------------
# Registration flow pieces (screens 04, 05, Review & Pay, Confirm)
# ---------------------------------------------------------------------------

STEP_LABELS = ["Registration", "Events", "Review & Pay", "Confirm"]


def step_bar(current: int, labels: list[str] | None = None) -> str:
    """Step indicator shared by 04, 05, Review & Pay, Confirm (and the Setup Wizard with its own labels)."""
    labels = labels or STEP_LABELS
    cells = []
    for i, label in enumerate(labels, 1):
        cls = "current" if i == current else ("complete" if i < current else "")
        inner = icon("check") if i < current else str(i)
        cells.append(f'<div class="step {cls}"><div class="bubble">{inner}</div><small>{e(label)}</small></div>')
    cols = f' style="grid-template-columns:repeat({len(labels)},1fr)"' if len(labels) != 4 else ""
    return f'<div class="steps"{cols}>{"".join(cells)}</div>'


def back_header(title: str, on_back: Callable, key: str) -> None:
    """Page header with a back chevron (design .pagehead with .back)."""
    with st.container(key=f"backhead_{key}"):
        c1, c2 = st.columns([1, 9], vertical_alignment="center")
        with c1:
            st.button("Back", key=f"back_{key}", icon=":material/arrow_back_ios_new:", on_click=on_back)
        with c2:
            html(pagehead(title))


def money(x: float) -> str:
    return f"${x:,.2f}"


def fee_line(label: str, amount: str, ico: str | None = "receipt") -> str:
    i = icon(ico) if ico else ""
    return f'<div class="fee-line">{i}<span>{e(label)}</span><strong>{e(amount)}</strong></div>'


def listrow(title: str, sub: str = "", right: str = "", chevron: bool = False) -> str:
    chev = icon("chevron") if chevron else ""
    return (f'<div class="listrow"><div class="rowmain"><b>{e(title)}</b><small>{e(sub)}</small></div>'
            f'{right}{chev}</div>')


def warning_bar(text: str) -> str:
    return f'<div class="warning-bar">{icon("warning")}<span>{e(text)}</span></div>'


def status_pill(status: str, paid: bool = True) -> str:
    """Entry status chip: green confirmed, amber pending, lavender TBA."""
    if not paid:
        return pill("Unpaid", "amber")
    return {
        "confirmed": pill("Confirmed", "positive"),
        "pending_partner": pill("Partner unpaid", "amber"),
        "tba": pill("TBA pending", "amber"),
        "scratched": pill("Scratched"),
    }.get(status, pill(status))


# ---------------------------------------------------------------------------
# My Events and Notifications pieces (screens 06, 11)
# ---------------------------------------------------------------------------

ENTRY_CHIPS = {
    "confirmed": ("Confirmed", "positive"),
    "pending": ("Pending", "amber"),
    "unpaid": ("Unpaid", "amber"),
    "partner_unpaid": ("Partner unpaid", "amber"),
}

NOTIF_ICONS = {
    "on_deck": "calendar", "schedule_delay": "clock", "announcement": "bell", "round_posted": "trophy",
    "tba_proposed": "users", "tba_matched": "users", "tba_unmatched": "users", "partner_fyi": "user",
    "registered_by_other": "user", "registration_confirmed": "check",
}


def header_with_bell(title: str, unread: bool, on_bell: Callable, key: str) -> None:
    left, right = st.columns([5, 1], vertical_alignment="center")
    with left:
        html(pagehead(title))
    with right:
        tap(f"bell_{key}", roundicon("bell", dot=unread), on_bell, label="Notifications")


def entry_row(entry: dict) -> str:
    label, cls = ENTRY_CHIPS.get(entry["chip"], (entry["chip"], ""))
    return listrow(entry["label"], entry["detail"], right=pill(label, cls))


def proposal_body(p: dict) -> str:
    """Inside of the design .proposal card (the buttons are Streamlit widgets below it)."""
    them_chip = (pill("ACCEPTED", "positive") if p["them_accepted"] == 1 else
                 pill("DECLINED", "amber") if p["them_accepted"] == 0 else pill("WAITING", "amber"))
    if p["status"] == "pending":
        mine = ("waiting on your response" if p["me_accepted"] is None else
                f"you accepted · waiting on {p['them_name'].split()[0]}")
        right = f'<span>{icon("clock")} {e(p["remaining"])}</span>'
    else:
        mine = {"accepted": "matched · both accepted", "declined": "declined · back in the pool",
                "expired": "expired · back in the pool"}[p["status"]]
        right = pill(p["status"].upper(), "positive" if p["status"] == "accepted" else "amber")
    badge = pill("CROSS-SCHOOL MATCH", "lav") if p["cross_school"] else pill("MATCH")
    return (f'<div class="proposal-top">{badge}{right}</div><h3>{e(p["label"])}</h3>'
            f'<p>Your role: {e(p["my_role"].title())} · {e(mine)}</p>'
            f'<div class="partnerbox"><div class="avatar">{e(p["them_initials"])}</div>'
            f'<div><b>{e(p["them_name"])}</b><small>{e(p["them_school"])} · {e(p["them_role"].title())}</small></div>'
            f'{them_chip}</div>')


def notification_card(n: dict, when: str) -> str:
    unread = n["read_at"] is None
    dot = '<i class="unread-dot"></i>' if unread else ""
    title = n["payload"].get("title", n["type"]).upper()
    return (f'<div class="notification{" unread" if unread else ""}"><div class="notif-icon">'
            f'{icon(NOTIF_ICONS.get(n["type"], "bell"))}</div><div><b>{e(title)}</b>'
            f'<p>{e(n["payload"].get("body", ""))}</p><small>{e(when)}</small></div>{dot}</div>')


# ---------------------------------------------------------------------------
# Schedule pieces (screen 07)
# ---------------------------------------------------------------------------

def hm(t) -> str:
    return t.strftime("%-I:%M %p")


def confidence_text(tier: str, offset: float) -> str:
    """'+12 MIN CONFIRMED' / 'ON TIME · CONFIRMED' / '+8 MIN LIKELY' / 'SCHEDULED · NOT LIVE'."""
    if tier == "scheduled":
        return "SCHEDULED · NOT LIVE"
    mins = round(offset)
    head = f"+{mins} MIN" if mins > 0 else "ON TIME"
    return f"{head} {tier.upper()}" if mins > 0 else f"{head} · {tier.upper()}"


def livebar(ring: dict, stage: str) -> str:
    """Ring status banner: Confirmed (green), Likely (amber), Scheduled / not live (soft)."""
    name = ring["ring"].upper()
    if ring["tier"] == "confirmed":
        right = f"Running +{round(ring['offset'])} min behind" if ring["offset"] >= 1 else "On time"
        if ring.get("current"):
            right += f" · Heat {ring['current']} on floor"
        return f'<div class="livebar">{icon("clock")} <b>LIVE DEMO · {e(name)}</b><span>{e(right)}</span></div>'
    if ring["tier"] == "likely":
        return (f'<div class="livebar likely">{icon("clock")} <b>LIKELY · {e(name)}</b>'
                f'<span>~{round(ring["offset"])} min behind (results posting late)</span></div>')
    return (f'<div class="livebar soft">{icon("clock")} <b>SCHEDULED · {e(name)}</b>'
            f'<span>Not live · scheduled times</span></div>')


def next_heat_card(item: dict) -> str:
    tier, off = item["tier"], item["offset"]
    if item["status"] == "started":
        upper = "ON THE FLOOR NOW"
    elif item["heats_away"] is not None:
        n = item["heats_away"]
        upper = f"UP NEXT · {n} HEAT{'S' if n != 1 else ''} AWAY"
    else:
        upper = "UP NEXT"
    small = "estimated" if tier != "scheduled" else "scheduled · not live"
    detail = " · ".join(x for x in (f"Heat {item['heat_number']}", item["ring"], item.get("detail")) if x)
    color = {"confirmed": "#b2edbb", "likely": "#f3cf9b", "scheduled": "#e9cdf1"}[tier]
    return (f'<div class="nextheat"><div class="muted-upper">{e(upper)}</div>'
            f'<div class="bigtime">{e(hm(item["eta"]))} <small>{e(small)}</small></div>'
            f'<h3>{e(item["label"])}</h3><p>{e(detail)}</p><div class="hr"></div>'
            f'<div class="splittext"><span>Originally {e(hm(item["scheduled"]))}</span>'
            f'<b style="color:{color}">{e(confidence_text(tier, off))}</b></div></div>')


def schedule_row(item: dict, selected: bool = False, show_mine: bool = False) -> str:
    if item["kind"] == "break":
        return (f'<div class="schedule-row"><div class="timecol">{e(hm(item["scheduled"]))}</div>'
                f'<div><b>{e(item["label"])}</b><small>{e(item["ring"])} · {round(item["duration_min"])} min</small></div></div>')
    num = f"Heat {item['heat_number']}"
    if item["status"] == "ended":
        status = "Completed"
    elif item["status"] == "started":
        status = "On the floor now"
    elif item.get("presumed_done"):
        status = "Scheduled earlier · not live"
    elif item["tier"] == "scheduled":
        status = f"{item['ring']} · scheduled, not live"
    elif item["offset"] >= 1:
        status = f"Now estimated {item['eta'].strftime('%-I:%M')} ({item['tier']})"
    else:
        status = f"On time ({item['tier']})"
    parts = [num, status]
    if item.get("later_round"):
        parts.insert(1, f"{item['round_name']} · if recalled")
    if item.get("pending_partner") and item["status"] == "scheduled":
        parts = [num, "Pending partner"]
    mine = f" {pill('You', 'lav')}" if show_mine and item.get("mine") else ""
    return (f'<div class="schedule-row{" selected" if selected else ""}"><div class="timecol">{e(hm(item["scheduled"]))}</div>'
            f'<div><b>{e(item["label"])}{mine}</b><small>{e(" · ".join(parts))}</small></div></div>')


# ---------------------------------------------------------------------------
# Results and profile pieces (screens 08, 09, 10)
# ---------------------------------------------------------------------------

def result_row(r: dict) -> str:
    text, cls = r["pill"]
    return (f'<div class="result-row"><div><b>{e(r["label"])}</b><small>{e(r["text"])}</small></div>'
            f'{pill(text, cls)}{icon("chevron")}</div>')


def recall_strip(judges: list[dict], marks: list[bool]) -> str:
    cells = "".join(f'<div class="recall {"yes" if m else "no"}"><span>{e(j["label"])}</span><i>{"✓" if m else "–"}</i></div>'
                    for j, m in zip(judges, marks))
    cls = "recallstrip" + (" j5" if len(judges) == 5 else "")
    return f'<div class="{cls}" style="grid-template-columns:repeat({len(judges)},1fr)">{cells}</div>'


def judge_grid(judges: list[dict], marks: list[int]) -> str:
    cells = "".join(f'<div class="judge"><b>{e(j["label"])}</b><strong>{e(m)}</strong></div>' for j, m in zip(judges, marks))
    return f'<div class="judge-grid" style="grid-template-columns:repeat({len(judges)},1fr)">{cells}</div>'


def judge_legend(judges: list[dict]) -> str:
    names = " · ".join(f"{j['label']} {j['full_name']}" for j in judges if j.get("full_name"))
    return f'<div class="judge-legend">Judges: {e(names)}</div>' if names else ""


def bce_callback_table(rnd: dict) -> str:
    """BCE-style callback sheet: No., couple, one column per judge with a check, total. Non-advancers greyed."""
    head = "".join(f"<th>{e(j['label'])}</th>" for j in rnd["judges"])
    rows = []
    for r in rnd["rows"]:
        cls = "mine" if r["mine"] else ("" if r["advanced"] else "out")
        cells = "".join(f'<td class="chk">✓</td>' if m else "<td></td>" for m in r["marks"])
        rows.append(f'<tr class="{cls}"><td>{e(r["number"])}</td><td class="couple">{e(r["couple"])}</td>{cells}'
                    f'<td><b>{e(r["total"])}</b></td></tr>')
    return (f'<div class="bce-wrap"><table class="bce"><thead><tr><th>No.</th><th class="couple">Couple</th>{head}'
            f'<th>Total</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>')


def bce_final_table(rnd: dict) -> str:
    """BCE-style final: No., couple, each judge's placement, official place (as published)."""
    head = "".join(f"<th>{e(j['label'])}</th>" for j in rnd["judges"])
    rows = []
    for r in rnd["rows"]:
        cells = "".join(f"<td>{e(m)}</td>" for m in r["marks"])
        rows.append(f'<tr class="{"mine" if r["mine"] else ""}"><td>{e(r["number"])}</td><td class="couple">{e(r["couple"])}</td>'
                    f'{cells}<td><b>{e(ordinal(r["place"]) if r["place"] else "")}</b></td></tr>')
    return (f'<div class="bce-wrap"><table class="bce"><thead><tr><th>No.</th><th class="couple">Couple</th>{head}'
            f'<th>Place</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>')


def placement_table_html(table: dict) -> str:
    head = "".join(f"<th>{e(label)}</th>" for _, label in table["columns"])
    body = []
    for r in table["rows"]:
        short = r["comp"].replace(" Collegiate Classic", "").replace(" Invitational", "").replace(" Classic", "") \
                         .replace(" Kickoff", "")
        body.append(f"<tr><td>{e(short)}</td>" + "".join(f"<td>{r[k]}</td>" for k, _ in table["columns"]) + "</tr>")
    body.append('<tr class="total"><td>Total</td>' + "".join(f"<td>{table['total'][k]}</td>" for k, _ in table["columns"]) + "</tr>")
    return f'<table class="pltable"><thead><tr><th>Competition</th>{head}</tr></thead><tbody>{"".join(body)}</tbody></table>'


def matrix_grid(matrix: dict, levels_by_style: dict) -> str:
    """Styles x levels overview: number of dances offered in each cell."""
    all_levels = []
    for lv in levels_by_style.values():
        for x in lv:
            if x not in all_levels:
                all_levels.append(x)
    short = {"Newcomer": "New", "Championship": "Chp", "Pre-Champ": "Pre"}
    head = "".join(f"<th>{e(short.get(l, l[:3]))}</th>" for l in all_levels)
    rows = []
    for style, lv in levels_by_style.items():
        cells = []
        for l in all_levels:
            n = len(matrix.get(style, {}).get(l, []))
            if l not in lv:
                cells.append('<td class="na">\u00b7</td>')
            else:
                cells.append(f'<td class="{"on" if n else ""}">{n or "\u2013"}</td>')
        rows.append(f'<tr class="{"" if style in matrix else "off"}"><td>{e(style)}</td>{"".join(cells)}</tr>')
    return f'<table class="pltable matrix"><thead><tr><th>Style</th>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table>'
