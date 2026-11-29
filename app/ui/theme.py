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
  min-height: 100vh;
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


def inject() -> None:
    """Inject all CSS. Call once per run, before rendering any view."""
    css = _image_vars() + DESIGN_CSS.read_text() + STREAMLIT_CSS
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
