"""Theme: design tokens + the vendored design CSS + Streamlit overrides.

Visual source: docs/design/style.css and the 12 HTML screens. Streamlit cannot be
pixel-perfect, so this aims for a close approximation in a ~430px phone-like column.
"""
from __future__ import annotations

import base64
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "docs" / "design" / "assets"
DESIGN_CSS = Path(__file__).with_name("design.css")

TOKENS = {
    "bg": "#130D19",
    "surface": "#2E2037",
    "surface2": "#392840",
    "lav": "#D995FF",
    "cta_from": "#EDAFFF",
    "cta_to": "#BB74E7",
    "text": "#FFF9FF",
    "muted": "#C6B6CE",
    "green": "#A4E8B6",
    "amber": "#EEC37C",
}

HERO_IMAGES = ["dancefloor.jpg", "dancers.jpg", "stage.jpg", "tower.jpg"]


def img_var(filename: str | None) -> str:
    """CSS variable holding a hero image, e.g. var(--img-dancers)."""
    stem = Path(filename or "dancefloor.jpg").stem
    return f"var(--img-{stem})"


@st.cache_data(show_spinner=False)
def _image_vars() -> str:
    parts = []
    for name in HERO_IMAGES:
        data = base64.b64encode((ASSETS / name).read_bytes()).decode()
        parts.append(f"--img-{Path(name).stem}:url(data:image/jpeg;base64,{data});")
    return ":root{" + "".join(parts) + "}"


STREAMLIT_CSS = """
/* ---------- page frame ---------- */
html, body, .stApp { background: #0b0710; color: #fff9ff; }
.stApp {
  background: radial-gradient(ellipse at 50% 0%, #2a1532 0%, #130d19 45%, #0b0710 100%) fixed;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Helvetica Neue", Arial, sans-serif;
  -webkit-font-smoothing: antialiased;
}
header[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], footer, #MainMenu,
[data-testid="stStatusWidget"] { display: none !important; }

[data-testid="stMainBlockContainer"], .block-container {
  max-width: 430px !important;
  min-height: 100vh; height: auto !important; flex-shrink: 0 !important;  /* flex child of the scrolling section: never shrink */
  padding: 18px 17px 120px !important;
  background: radial-gradient(ellipse at 51% 6%, #281530 0%, #180e1e 43%, #120c18 87%);
  border-left: 1px solid #2c1f33; border-right: 1px solid #2c1f33;
  box-shadow: 0 0 60px #00000080;
}
[data-testid="stVerticalBlock"] { gap: 0.55rem; }
[data-testid="stHorizontalBlock"] { gap: 8px; flex-wrap: nowrap !important; }
[data-testid="stHorizontalBlock"] > [data-testid="stColumn"] { min-width: 0 !important; }
/* Streamlit gives markdown a -1rem bottom margin to cancel <p> spacing; design HTML has none */
[data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }
[data-testid="stMarkdownContainer"] p { margin-bottom: 0; }
.stMarkdown { width: 100%; }

/* Streamlit wraps markdown headings with anchor links and its own spacing; the design owns headings */
[data-testid="stHeaderActionElements"] { display: none !important; }
[data-testid="stHeadingWithActionElements"] h1, [data-testid="stHeadingWithActionElements"] h2,
[data-testid="stHeadingWithActionElements"] h3 { padding: 0 !important; font-family: inherit; color: inherit; }
[data-testid="stHeadingWithActionElements"] :is(h1, h2, h3) > span[id] { font-size: inherit !important; color: inherit !important; font-weight: inherit !important; }
.greet h1, .pagehead h1 { font-size: 24px !important; font-weight: 800 !important; letter-spacing: -.85px; line-height: 1.12; margin: 0 !important; }
.section-title h2 { font-size: 16.5px !important; font-weight: 700 !important; letter-spacing: -.45px; margin: 0 !important; }
.comp-card h3 { font-size: 17px !important; font-weight: 700 !important; margin: 0 0 5px !important; }
.detail-photo-copy h1 { font-size: 23px !important; font-weight: 800 !important; line-height: 1.08; margin: 9px 0 !important; }

/* design blocks bring their own margins; trim the ones that double up with Streamlit gaps */
.section-title { margin: 10px 0 0; }
.pagehead, .greet { margin: 0; }
.comp-card { margin: 0; }

/* ---------- buttons ---------- */
.stButton button, .stDownloadButton button, [data-testid="stPopover"] button {
  border-radius: 23px; min-height: 37px; font-weight: 750; font-size: 12px;
  background: #34243e; border: 1px solid #816189; color: #fff9ff;
}
.stButton button:hover, [data-testid="stPopover"] button:hover { border-color: #d995ff; color: #fff; }
.stButton button:focus:not(:active) { border-color: #d995ff; color: #fff; }
[data-testid="stBaseButton-primary"] {
  background: linear-gradient(110deg, #edaeff, #bb74e7) !important; color: #25112c !important;
  border: 0 !important; min-height: 43px !important; border-radius: 28px !important; font-weight: 800 !important;
}

/* ---------- inputs ---------- */
[data-testid="stTextInput"] input {
  background: #382740; color: #fff9ff; border-radius: 25px; font-size: 12px;
}
[data-testid="stTextInput"] > div > div { border-radius: 25px; border: 1px solid #55405e; background: #382740; }
[data-baseweb="select"] > div { background: #33233b !important; border-color: #65496c !important; border-radius: 14px !important; }
[data-baseweb="popover"] ul, [data-baseweb="menu"] { background: #2e2037 !important; }
label, .stCheckbox label p, .stToggle label p { color: #c6b6ce !important; font-size: 11px !important; }
[data-testid="stPopoverBody"] { background: #2e2037; border: 1px solid #65496c; border-radius: 16px; }

/* ---------- tap overlay: a design card made clickable by an invisible full-size button ---------- */
[class*="st-key-tap_"] { position: relative; gap: 0 !important; }
[class*="st-key-ovl_"] { position: absolute !important; inset: 0; width: 100% !important; height: 100% !important; z-index: 3; margin: 0 !important; }
[class*="st-key-ovl_"] .stButton, [class*="st-key-ovl_"] button {
  width: 100% !important; height: 100% !important; min-height: 0 !important; opacity: 0; cursor: pointer;
}
/* small overlay (heart on a comp card) sits above the card overlay */
[class*="st-key-fav_"] {
  position: absolute !important; top: 10px; right: 10px; width: 32px !important; height: 32px; z-index: 4; margin: 0 !important;
}
[class*="st-key-fav_"] .stButton, [class*="st-key-fav_"] button {
  width: 32px !important; height: 32px !important; min-height: 0 !important; padding: 0 !important; opacity: 0; cursor: pointer;
}
.favorite.saved svg g { fill: #f36d93; stroke: #f36d93; }
[class*="st-key-chip"] [data-testid="stPopover"] button p { font-size: 10px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

/* ---------- segmented control (row of buttons styled as the design's .segmented) ---------- */
[class*="st-key-seg_"] {
  background: #251a2e; padding: 3px; border: 1px solid #563e5d; border-radius: 24px;
}
[class*="st-key-seg_"] [data-testid="stHorizontalBlock"] { gap: 4px; }
[class*="st-key-seg_"] button {
  min-height: 30px !important; height: 30px; border: 0 !important; background: transparent !important;
  color: #dfd2e6 !important; font-size: 10.5px !important; font-weight: 500 !important; border-radius: 20px !important;
  padding: 0 4px !important;
}
[class*="st-key-seg_"] [data-testid="stBaseButton-primary"] {
  background: linear-gradient(105deg, #e4a7ff, #bb78e9) !important; color: #25102d !important; font-weight: 750 !important;
}

/* ---------- filter chips (popovers styled as .chip) ---------- */
[class*="st-key-chips"] [data-testid="stPopover"] button {
  min-height: 32px; height: 32px; padding: 0 8px; font-size: 10px; font-weight: 500;
  background: #312238; border: 1px solid #65506d; border-radius: 30px; width: 100%;
}
[class*="st-key-chips"] .chip-on [data-testid="stPopover"] button,
[class*="st-key-chipon_"] button {
  background: linear-gradient(105deg, #e4a7ff, #bb78e9) !important; color: #25102d !important; font-weight: 750 !important;
}

/* ---------- persona picker ---------- */
.st-key-persona_box { background: #2a1d31; border: 1px dashed #6b4f75; border-radius: 14px; padding: 6px 10px 8px; }
.st-key-persona_box label p { font-size: 10px !important; letter-spacing: .6px; text-transform: uppercase; }

/* ---------- fixed bottom nav ---------- */
.st-key-bottomnav {
  position: fixed !important; bottom: 0; left: 50%; transform: translateX(-50%);
  width: min(430px, 100vw); z-index: 1000; padding: 7px 6px 14px;
  background: linear-gradient(#26192d, #1d1323); border-top: 1px solid #4a3551;
}
.st-key-bottomnav [data-testid="stHorizontalBlock"] { gap: 0; }
.st-key-bottomnav button {
  background: transparent !important; border: 0 !important; color: #c7b9cc !important;
  min-height: 52px !important; padding: 0 !important; width: 100%;
  font-size: 9.5px !important; font-weight: 500 !important;
}
.st-key-bottomnav button > div > span { display: flex; flex-direction: column !important; align-items: center; gap: 2px !important; }
.st-key-bottomnav button p { font-size: 9.5px !important; }
.st-key-bottomnav button [data-testid="stIconMaterial"] {
  font-size: 21px !important; width: 31px; height: 31px; display: grid; place-items: center; border-radius: 100%;
  margin: 0 !important;
}
.st-key-bottomnav [data-testid="stBaseButton-primary"] { color: #fff !important; font-weight: 700 !important; min-height: 52px !important; }
.st-key-bottomnav [data-testid="stBaseButton-primary"] [data-testid="stIconMaterial"] {
  background: linear-gradient(125deg, #e4a8ff, #ae60db); color: #fff;
}
.st-key-bottomnav [data-testid="stBaseButton-primary"] p { font-weight: 700 !important; }

/* ---------- misc ---------- */
.demo-label { font-size: 9px; letter-spacing: .6px; color: #c0afc8; text-transform: uppercase; }
.placeholder-card { background: #32223a; border: 1px solid #55415d; border-radius: 16px; padding: 18px; }
.placeholder-card b { font-size: 14px; }
.placeholder-card p { font-size: 11px; color: #c7b6cf; margin: 6px 0 0; }
.hero-name { font-size: 23px; line-height: 1.06; letter-spacing: -.8px; margin: 9px 0 10px; font-weight: 800; }
"""

STREAMLIT_CSS += """
[data-testid="stMarkdownContainer"] p.body-copy { font-size: 12px !important; line-height: 1.4; }
[data-testid="stMarkdownContainer"] .note { font-size: 9.4px; }

/* ---------- back header ---------- */
[class*="st-key-backhead_"] [data-testid="stHorizontalBlock"] { align-items: center; }
[class*="st-key-backhead_"] button {
  background: transparent !important; border: 0 !important; min-height: 30px !important; padding: 0 !important;
  width: 30px; color: #fff9ff !important;
}
[class*="st-key-backhead_"] button [data-testid="stMarkdownContainer"] { display: none; }
[class*="st-key-backhead_"] button [data-testid="stIconMaterial"] { font-size: 20px; }

/* ---------- panels of form rows (design .panel / .formrow) ---------- */
[class*="st-key-panel_"] {
  background: #33233b; border: 1px solid #65496c; border-radius: 15px; padding: 6px 12px; gap: 0 !important;
}
[class*="st-key-panel_"] > [data-testid="stLayoutWrapper"], [class*="st-key-panel_"] > div { border-bottom: 1px solid #604965; }
[class*="st-key-panel_"] > div:last-child { border-bottom: 0; }
[class*="st-key-panel_"] [data-testid="stHorizontalBlock"] { align-items: center; min-height: 44px; }
.formlabel { font-size: 11.5px; font-weight: 700; }
.formvalue { font-size: 11px; color: #f4eafa; text-align: right; }
.formvalue .ok { color: #a4e8b6; }
[class*="st-key-panel_"] .stSelectbox [role="group"] { min-height: 32px !important; background: #3b2a44 !important; border-color: #65496c !important; border-radius: 14px !important; }
[class*="st-key-panel_"] .stSelectbox input { font-size: 11.5px !important; }
[class*="st-key-panel_"] [class*="st-key-seg_"] { padding: 2px; }
[class*="st-key-panel_"] [class*="st-key-seg_"] button { min-height: 26px !important; height: 26px; }

/* ---------- dance rows on Sign Up (design .dance-entry) ---------- */
[class*="st-key-dance_"], [class*="st-key-dancein_"] {
  background: #34233e; border: 1px solid #60496b; border-radius: 12px; padding: 9px 11px 10px; gap: 4px !important;
}
[class*="st-key-dancein_"] { border-color: #b579d0; }
[class*="st-key-dance"] .stCheckbox label p, [class*="st-key-dance"] .stCheckbox label div { font-size: 13px !important; font-weight: 700 !important; color: #fff9ff !important; }
[class*="st-key-dance"] .price { text-align: right; font-size: 11px !important; color: #d0bdd9; }
[data-testid="stButtonGroup"] button[data-variant="pills"] {
  padding: 4px 9px !important; min-height: 24px !important; height: 24px; border-radius: 30px !important;
  background: #4a394f !important; color: #f6e8fa !important; border: 0 !important;
}
[data-testid="stButtonGroup"] button[data-variant="pills"] p { font-size: 9.5px !important; font-weight: 650 !important; }
[data-testid="stButtonGroup"] button[data-variant="pills"][data-selected="true"] {
  background: #e1a8f9 !important; color: #2f1439 !important;
}
[data-testid="stButtonGroup"] [role="radiogroup"], [data-testid="stButtonGroup"] [role="toolbar"] { gap: 5px; }
.partnerline { gap: 4px; }
.partnerline .ico { width: 13px; height: 13px; }

/* ---------- partner picker ---------- */
[class*="st-key-partnerpick_"] {
  background: #2f2137; border: 1px solid #5d4466; border-radius: 13px; padding: 9px 10px; gap: 6px !important;
}
[class*="st-key-partnerpick_"] .stButton button { min-height: 30px; font-size: 11px; justify-content: flex-start; }
.pick-title { font-size: 10px; letter-spacing: .6px; text-transform: uppercase; color: #e9b9ff; font-weight: 800; }

/* ---------- link-style button ---------- */
[class*="st-key-link_"] button {
  background: transparent !important; border: 0 !important; color: #e2a9fb !important; min-height: 22px !important;
  padding: 0 !important; font-size: 11px !important; font-weight: 600 !important;
}
[class*="st-key-link_"] { display: flex; justify-content: flex-end; }

/* ---------- comp info hero with overlay buttons ---------- */
[class*="st-key-photo_"] { position: relative; margin: -18px -17px 0; gap: 0 !important; }
[class*="st-key-photo_"] .detail-photo { margin: 0; border-radius: 0 0 20px 20px; }
[class*="st-key-bk_"] {
  position: absolute !important; top: 6px; left: 8px; width: 36px !important; height: 36px; z-index: 4; margin: 0 !important;
}
[class*="st-key-bk_"] button { width: 36px !important; height: 36px !important; min-height: 0 !important; padding: 0 !important; opacity: 0; }
.top-actions .ico { width: 20px; height: 20px; }

/* ---------- receipt ---------- */
.receipt { background: #33233b; border: 1px solid #65496c; border-radius: 15px; padding: 12px 13px; }
.receipt .rrow { display: flex; justify-content: space-between; font-size: 11px; padding: 5px 0; border-bottom: 1px solid #4f3a57; gap: 10px; }
.receipt .rrow:last-child { border-bottom: 0; }
.receipt .rrow span { color: #c7b6cf; }
.receipt .rrow b { text-align: right; }
.receipt .rtotal { font-size: 14px; }
.okcard { background: linear-gradient(115deg, #2f4c3a, #263a30); border: 1px solid #528568; border-radius: 18px; padding: 16px; }
.okcard h2 { margin: 8px 0 4px; font-size: 22px; }
.okcard p { margin: 0; font-size: 11px; color: #c3eed1; }
"""

STREAMLIT_CSS += """
/* ---------- TBA proposal card with widget buttons (design .proposal) ---------- */
[class*="st-key-prop_"] {
  background: linear-gradient(135deg, #47304f, #2b1c34); border: 1px solid #996aa8; border-radius: 17px; padding: 12px;
  gap: 8px !important;
}
[class*="st-key-prop_"].matched, [class*="st-key-propdone_"] {
  background: #2f2238; border: 1px solid #5d4466; border-radius: 17px; padding: 12px; gap: 8px !important;
}
[class*="st-key-prop_"] h3, [class*="st-key-propdone_"] h3 { font-size: 16px !important; margin: 13px 0 5px !important; font-weight: 700 !important; }
[class*="st-key-prop_"] [data-testid="stBaseButton-primary"] { min-height: 37px !important; font-size: 11px !important; }
[class*="st-key-prop"] [data-testid="stMarkdownContainer"] p { font-size: 10px !important; color: #d9c5df; margin: 0 0 10px; }
.notification p { font-size: 11px !important; }
.proposal-top { display: flex; justify-content: space-between; align-items: center; }
.proposal-top > span:not(.pill) { font-size: 10px; display: flex; align-items: center; gap: 3px; }
.proposal-top .ico { width: 12px; height: 12px; }
.tba-state { background: #32223a; border: 1px solid #55415d; border-radius: 12px; padding: 11px 12px; }
.tba-state b { font-size: 12px; }
.tba-state small { display: block; font-size: 10px; color: #c7b6cf; margin-top: 4px; line-height: 1.35; }
.tba-state .pill { float: right; }

/* ---------- notifications ---------- */
[class*="st-key-tap_notif_"] .notification { margin: 0; }
[class*="st-key-link_markall"] { justify-content: flex-end; }

/* ---------- demo control tiles (design .demo-grid) ---------- */
.st-key-demogrid [data-testid="stHorizontalBlock"] { gap: 7px; }
.st-key-demogrid button {
  min-height: 78px !important; border: 1px solid #73547e !important; border-radius: 12px !important;
  background: linear-gradient(130deg, #4c3158, #38243f) !important; color: #fff9ff !important; width: 100%;
}
.st-key-demogrid button > div > span { display: flex; flex-direction: column !important; align-items: center; gap: 5px; }
.st-key-demogrid button p { font-size: 10px !important; font-weight: 700; text-align: center; line-height: 1.2; }
.st-key-demogrid button [data-testid="stIconMaterial"] { color: #dfa3f9; font-size: 22px; }
.st-key-demogrid button:disabled { opacity: .45; }
.st-key-demogrid [data-testid="stPopover"] button { min-height: 78px !important; }
.st-key-demogrid [data-testid="stPopover"] button > div, .st-key-demogrid [data-testid="stPopover"] button > div > span { flex-direction: column !important; gap: 5px; }
[data-testid="stAlert"] p { font-size: 11px !important; }
"""

STREAMLIT_CSS += """
.livebar.likely { background: linear-gradient(110deg, #4b3a2b, #3a2d25); border-color: #8b6a47; }
.livebar.likely .ico, .livebar.likely span { color: #f3cf9b; }
.livebar.soft .ico { color: #d7b5e6; }
.livebar.soft span { color: #d9c5df; }
.livebar { margin: 0; }
.nextheat h3 { font-size: 14px !important; margin: 6px 0 !important; font-weight: 700 !important; }
[data-testid="stMarkdownContainer"] .nextheat p { font-size: 11px !important; margin: 6px 0; }
.schedule-row { margin: 0; }
.schedule-row b .pill { font-size: 8px; padding: 2px 6px; margin-left: 4px; vertical-align: middle; }
"""

STREAMLIT_CSS += """
/* ---------- results (08, 09) ---------- */
.result-row { margin: 0; }
.score-hero h2 { font-size: 26px !important; margin: 13px 0 4px !important; font-weight: 800 !important; }
[data-testid="stMarkdownContainer"] .score-hero p { font-size: 10px !important; color: #decce5; }
.roundrow { margin: 0; }
.roundrow.muted { opacity: .55; }
.recallstrip { display: grid; grid-template-columns: repeat(7, 1fr); gap: 4px; margin: 2px 0 4px 40px; }
.recallstrip.j5 { grid-template-columns: repeat(5, 1fr); }
.recall { display: flex; flex-direction: column; align-items: center; gap: 2px; border-radius: 8px; padding: 4px 0;
  background: #2c1d35; border: 1px solid #4f3a58; font-size: 8.5px; color: #bda9c8; }
.recall i { font-style: normal; font-size: 11px; font-weight: 800; }
.recall.yes { background: #294b35; border-color: #3d6a4c; color: #ade8b9; }
.recall.no i { color: #7d6a86; }
.judge-grid.j5 { grid-template-columns: repeat(5, 1fr); }
.bce-wrap { overflow-x: auto; background: #2d2035; border: 1px solid #513c5a; border-radius: 12px; padding: 6px; }
table.bce { width: 100%; border-collapse: collapse; font-size: 9.5px; }
table.bce th { color: #c9abd8; font-weight: 650; padding: 4px 3px; border-bottom: 1px solid #60456a; text-align: center; }
table.bce td { padding: 5px 3px; border-bottom: 1px solid #3e2d46; text-align: center; color: #f0e2f3; }
table.bce td.couple, table.bce th.couple { text-align: left; }
table.bce td.couple { max-width: 120px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
table.bce tr.out td { color: #7d6a86; }
table.bce tr.mine td { background: #4a2e57; color: #fff; font-weight: 700; }
table.bce td.chk { color: #ade8b9; font-weight: 800; }
.judge-legend { font-size: 9px; color: #bda8c7; line-height: 1.5; margin: 4px 2px; }
.info-card small { font-size: 10px !important; }
/* ---------- profile (10) ---------- */
.pltable { width: 100%; border-collapse: collapse; font-size: 10px; }
.pltable th { font-size: 8.5px; color: #c9abd8; font-weight: 600; text-align: center; padding: 5px 2px; border-bottom: 1px solid #60456a; }
.pltable td { text-align: center; padding: 8px 2px; border-bottom: 1px solid #4b3654; color: #f0e2f3; }
.pltable th:first-child, .pltable td:first-child { text-align: left; width: 34%; }
.pltable td:first-child { color: #fff; font-weight: 650; }
.pltable tr.total td { font-weight: 800; color: #e9b9ff; border-bottom: 0; }
.st-key-graphpanel { background: #35243e; border: 1px solid #60456a; border-radius: 17px; padding: 11px 11px 10px; gap: 4px !important; }
.st-key-graphpanel .stSelectbox [role="group"] { min-height: 30px !important; border-radius: 30px !important;
  background: #e1a8f9 !important; border: 0 !important; }
.st-key-graphpanel .stSelectbox input { color: #2f1439 !important; font-size: 11px !important; font-weight: 700; }
.st-key-graphpanel .stSelectbox svg { color: #2f1439 !important; }
.graph-h3 { display: flex; justify-content: space-between; font-size: 12px; font-weight: 700; margin: 8px 0 0; }
.graph-h3 span { font-size: 10px; font-weight: 500; color: #c9abd8; }
[data-testid="stMarkdownContainer"] p.graph-cap, .graph-panel p { font-size: 9px !important; color: #cbb7d4 !important; }
.graph-cap { font-size: 9px; color: #cbb7d4; line-height: 1.35; margin: 2px 0; }
.profile-card { margin: 0; }
.st-key-claimbox { background: #2f2137; border: 1px solid #5d4466; border-radius: 13px; padding: 10px; gap: 6px !important; }
"""

STREAMLIT_CSS += """
/* ---------- setup wizard ---------- */
.pltable.matrix td.on { color: #2f1439; background: #e1a8f9; font-weight: 800; border-radius: 6px; }
.pltable.matrix td.na { color: #5d4a66; }
.pltable.matrix tr.off td { color: #6f5c78; }
.pltable.matrix td { padding: 6px 2px; }
[class*="st-key-wzstyle_"] { background: #33233b; border: 1px solid #65496c; border-radius: 15px; padding: 10px 12px; gap: 4px !important; }
.wz-level { font-size: 11px; font-weight: 700; margin-top: 4px; }
[data-testid="stForm"] { background: #33233b; border: 1px solid #65496c; border-radius: 15px; padding: 12px; }
[data-testid="stForm"] label p { font-size: 10.5px !important; }
[data-testid="stDateInput"] input, [data-testid="stNumberInput"] input, [data-testid="stTimeInput"] input,
[data-testid="stTextArea"] textarea { background: #3b2a44 !important; color: #fff9ff !important; font-size: 12px !important; }
"""

STREAMLIT_CSS += """
.st-key-roombox { background: #2a1d31; border: 1px dashed #6b4f75; border-radius: 14px; padding: 9px 11px; gap: 6px !important; }
.room-line { font-size: 11px; display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.room-line span { color: #c7b6cf; }
"""

STREAMLIT_CSS += """
.st-key-graphpanel_lv { background: #35243e; border: 1px solid #60456a; border-radius: 17px; padding: 11px 11px 10px; gap: 4px !important; }
.st-key-graphpanel_lv .stSelectbox [role="group"] { min-height: 30px !important; border-radius: 30px !important; background: #e1a8f9 !important; border: 0 !important; }
.st-key-graphpanel_lv .stSelectbox input { color: #2f1439 !important; font-size: 11px !important; font-weight: 700; }
.st-key-graphpanel_lv .stSelectbox svg { color: #2f1439 !important; }
.pltable.levels td { font-size: 9.5px; }
.pltable.levels th:first-child, .pltable.levels td:first-child { width: 22%; }
"""


def inject() -> None:
    """Inject all CSS. Call once per run, before rendering any view."""
    css = _image_vars() + DESIGN_CSS.read_text() + STREAMLIT_CSS
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
