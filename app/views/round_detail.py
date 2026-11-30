"""Screen 09: Round & Final Results. Rounds (per-judge recall marks, tap for the BCE callback
sheet), Final Scores (full scoresheet by judge), About Scoring. Places are as published."""
from __future__ import annotations

import streamlit as st

from app import router
from app.ui import components as ui
from app.ui.icons import icon
from core import db

ABOUT = [
    ("Where results come from", "Official places come from the competition's tabulator (O2CM or Ballroom Comp "
     "Express) and are shown exactly as published. This app never computes a place, and never averages judges' marks."),
    ("Callback rounds", "In quarterfinals and semifinals each judge marks the couples they want to see again. "
     "A ✓ under a judge means that judge recalled you. The couples with the most marks advance; ties at the cut can all advance."),
    ("Finals: the Skating System", "In a final every judge ranks every couple. A couple gets a place when a majority "
     "of judges put them at that place or better (e.g. 4 of 7 judges at 3rd or better). Ties are broken by the larger "
     "majority, then the lower sum of those marks, then the next place column. That is why the place is not an average."),
    ("Field size", "\"15 couples entered\" counts the couples in the event's largest round. \"3rd of 6\" is your place "
     "among the finalists. The profile shows places with field size, never a percentile."),
    ("Demo source", "All marks in this demo are synthetic, produced by a mock tabulator and imported through the same "
     "adapter a real O2CM/BCE export would use. Judge names are fictitious."),
]


def _toggle(key: str) -> None:
    st.session_state[key] = not st.session_state.get(key, False)


def _rounds_tab(d: dict) -> None:
    ui.html(ui.section_title("Round Progression", "Tap a round for all couples"))
    final_mine = None
    for r in d["rounds"]:
        key = f"rd_open_{r['round_id']}"
        if not r["posted"]:
            ui.html(f'<div class="roundrow muted"><div class="roundtick">{icon("clock")}</div><div><b>{ui.e(r["name"])}</b>'
                    f'<small>Not posted yet</small></div></div>')
            continue
        n_j = len(r["judges"])
        m = r["mine"]
        if r["name"] == "Final":
            sub = f"{n_j} judges each ranked your couple" if m else f"{len(r['rows'])} couples · {n_j} judges"
            chip = ui.pill(f"{ui.ordinal(m['place'])} of {len(r['rows'])}", "lav") if m and m["place"] else ""
            tick = "trophy"
            final_mine = (r, m) if m else final_mine
        elif m:
            sub = f"{m['total']} of {n_j} judges voted to recall you"
            chip = ui.pill("Advanced", "positive") if m["advanced"] else ui.pill("Not recalled", "amber")
            tick = "check" if m["advanced"] else "minus"
        else:
            sub = f"{len(r['rows'])} couples · {sum(x['advanced'] for x in r['rows'])} recalled"
            chip, tick = "", "check"
        ui.tap(f"rd_{r['round_id']}", f'<div class="roundrow"><div class="roundtick">{icon(tick)}</div><div><b>{ui.e(r["name"])}</b>'
               f'<small>{ui.e(sub)}</small></div>{chip}</div>', _toggle, (key,), label=f"{r['name']} details")
        if m and r["name"] != "Final":
            ui.html(ui.recall_strip(r["judges"], m["marks"]))
        if st.session_state.get(key):
            ui.html(ui.bce_final_table(r) if r["name"] == "Final" else ui.bce_callback_table(r))
            ui.html(ui.judge_legend(r["judges"]))
    if final_mine:
        r, m = final_mine
        ui.html(ui.section_title("Final placement marks", "Per judge"))
        ui.html(ui.judge_grid(r["judges"], m["marks"]))
        ui.html(ui.judge_legend(r["judges"]))
    ui.html(f'<div class="info-card">{icon("info")}<div><b>How the result is decided</b><small>Final placements use the '
            f'Skating System, not a simple average. See About Scoring for the official mark breakdown.</small></div></div>')
    ui.html(ui.note("Judge names appear when provided by the source feed. Illustrated marks are synthetic; the tabulator "
                    "calculates official placement."))


def _final_tab(d: dict) -> None:
    final = next((r for r in d["rounds"] if r["name"] == "Final" and r["posted"]), None)
    if not final:
        ui.html(ui.placeholder("Final not posted yet", "The full scoresheet appears when the final is posted."))
        posted = [r for r in d["rounds"] if r["posted"]]
        if posted:
            ui.html(ui.section_title(f"Latest: {posted[-1]['name']}", "BCE callback sheet"))
            ui.html(ui.bce_callback_table(posted[-1]))
            ui.html(ui.judge_legend(posted[-1]["judges"]))
        return
    ui.html(ui.section_title("Final Scores", "Placement by judge · official place"))
    ui.html(ui.bce_final_table(final))
    ui.html(ui.judge_legend(final["judges"]))
    ui.html(ui.note("Place column = official place as published by the tabulator (Skating System). Your couple is highlighted."))


def _about_tab() -> None:
    for title, body in ABOUT:
        ui.html(f'<div class="info-card">{icon("info")}<div><b>{ui.e(title)}</b><small>{ui.e(body)}</small></div></div>')


def render() -> None:
    pid = st.session_state.profile_id
    d = db.get_round_results(pid, router.param("event_id"))
    ui.back_header("Round & Final Results", router.back, "rd")
    head = d["headline"] or f"{len([r for r in d['rounds'] if r['posted']])} round(s) posted"
    couple = f" · Couple #{d['couple_number']}" if d["couple_number"] else ""
    field = f" · {d['field_size']} couples entered" if d["field_size"] else ""
    ui.html(f'<div class="score-hero"><span>{ui.pill(d["label"].upper(), "lav")}</span><h2>{ui.e(head)}</h2>'
            f'<p>{ui.e(d["comp_name"])}{ui.e(couple)}{ui.e(field)}</p></div>')
    tab = ui.segmented(f"rd_tab", ["Rounds", "Final Scores", "About Scoring"])
    {"Rounds": lambda: _rounds_tab(d), "Final Scores": lambda: _final_tab(d), "About Scoring": _about_tab}[tab]()
