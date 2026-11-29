"""Screen 03: Competition Info. Phase 1 shows the hero and overview; phase 2 adds the
Events/Schedule/Results tabs, rules sections and the Register CTA flow."""
from __future__ import annotations

import streamlit as st

from app import router
from app.ui import components as ui
from app.ui.icons import icon
from app.ui.theme import img_var
from core import db


def render() -> None:
    comp = db.get_comp(router.param("comp_id"))
    st.button("Back", icon=":material/arrow_back:", on_click=router.back, key="back_comp")
    if not comp:
        ui.html(ui.placeholder("Competition not found", "Go back to the directory."))
        return

    bg = f"background-image:linear-gradient(180deg,#1b0d1d22 4%,#180d20f8 100%),{img_var(comp['hero_image'])}"
    ui.html(f'<div class="detail-photo" style="{bg};margin:0"><div class="detail-photo-copy">'
            f'{ui.pill(comp["badge"].upper(), "lav")}<h1>{ui.e(comp["name"])}</h1>'
            f'<p>{ui.date_place(comp)}</p></div></div>')

    ui.html(ui.section_title("Competition Details"))
    ui.html(f'<div class="triptych"><div class="ministat">{icon("school")}<b>{ui.e(comp["host_abbr"])}</b><span>Host</span></div>'
            f'<div class="ministat">{icon("users")}<b>{ui.e(comp["comp_type"])}</b><span>Type</span></div>'
            f'<div class="ministat">{icon("layers")}<b>{len(comp["styles"])} styles</b><span>Offered</span></div></div>')
    ui.html(ui.section_title("About"))
    ui.html(f'<div class="body-copy">{ui.e(comp["about"])}</div>')
    ui.html(ui.placeholder("Registration and full details", "Tabs, rules pages and the Register & Pay flow arrive in phase 2."))
