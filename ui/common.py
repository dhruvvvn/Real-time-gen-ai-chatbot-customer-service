"""Shared Streamlit helpers and White & Blue Hospital styling across all UI views."""
import base64
import html
import os
from pathlib import Path

import httpx
import streamlit as st

API_BASE = os.getenv("CHATBOT_API_BASE", "http://127.0.0.1:8000/api/v1")
ASSETS_DIR = Path(__file__).resolve().parent / "assets"

ENTITY_COLORS = {
    "DISEASE": "#fee2e2",
    "SYMPTOM": "#fef3c7",
    "TREATMENT": "#dcfce7",
    "TEST": "#e0f2fe",
}
ENTITY_TEXT_COLORS = {
    "DISEASE": "#991b1b",
    "SYMPTOM": "#92400e",
    "TREATMENT": "#166534",
    "TEST": "#075985",
}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

/* Hide Streamlit Deploy button, top toolbar, main menu, status widget, and footer */
#MainMenu {visibility: hidden !important; display: none !important;}
header[data-testid="stHeader"] {visibility: hidden !important; display: none !important; height: 0 !important;}
.stDeployButton, [data-testid="stDeployButton"], [data-testid="stAppDeployButton"] {display: none !important; visibility: hidden !important;}
[data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"] {display: none !important; visibility: hidden !important;}
footer {visibility: hidden !important; display: none !important;}

/* Clean White & Blue Clinical Theme */
html, body, [data-testid="stAppViewContainer"], [data-testid="stApp"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    background-color: #f8fafc !important;
    color: #0f172a !important;
}

.block-container {
    padding-top: 1.2rem !important;
    padding-bottom: 5rem !important;
    max-width: 1280px !important;
}

/* Hospital Top Navbar */
.hosp-nav {
    display: flex;
    justify-content: space-between;
    align-items: center;
    background: #ffffff;
    border-bottom: 2px solid #e0f2fe;
    padding: 0.85rem 1.5rem;
    border-radius: 12px;
    box-shadow: 0 2px 12px rgba(2, 132, 199, 0.07);
    margin-bottom: 1.25rem;
}
.hosp-brand {
    display: flex;
    align-items: center;
    gap: 12px;
}
.hosp-cross {
    width: 38px;
    height: 38px;
    border-radius: 10px;
    background: linear-gradient(135deg, #0284c7 0%, #1d4ed8 100%);
    color: #ffffff;
    display: flex;
    align-items: center;
    justify-content: center;
    font-weight: 800;
    font-size: 1.3rem;
    box-shadow: 0 4px 10px rgba(2, 132, 199, 0.25);
}
.hosp-title {
    font-size: 1.2rem;
    font-weight: 700;
    color: #0f172a;
    line-height: 1.2;
}
.hosp-subtitle {
    font-size: 0.78rem;
    color: #0369a1;
    font-weight: 500;
}
.hosp-links {
    display: flex;
    gap: 1.5rem;
    align-items: center;
    font-size: 0.9rem;
    font-weight: 500;
    color: #334155;
}
.hosp-emergency {
    background: #eff6ff;
    color: #1d4ed8;
    border: 1px solid #bfdbfe;
    padding: 0.4rem 0.85rem;
    border-radius: 999px;
    font-weight: 600;
    font-size: 0.82rem;
}

/* Hero Banner */
.hero {
    padding: 1.4rem 1.75rem;
    border-radius: 14px;
    margin-bottom: 1.2rem;
    color: #ffffff;
    background: linear-gradient(135deg, #0369a1 0%, #1d4ed8 100%);
    box-shadow: 0 6px 20px rgba(2, 132, 199, 0.18);
}
.hero h1 { margin: 0; font-size: 1.65rem; color: #ffffff !important; font-weight: 700; }
.hero p { margin: 0.35rem 0 0; opacity: 0.94; font-size: 0.95rem; color: #e0f2fe !important; }

/* Cards */
.card {
    border: 1px solid #dbeafe;
    border-radius: 12px;
    padding: 1rem 1.15rem;
    margin-bottom: 0.75rem;
    background: #ffffff;
    color: #0f172a;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
    transition: transform 0.15s ease, box-shadow 0.15s ease;
}
.card:hover {
    transform: translateY(-2px);
    box-shadow: 0 8px 20px rgba(2, 132, 199, 0.10);
    border-color: #93c5fd;
}

/* Department Image Cards */
.dept-card {
    background: #ffffff;
    border: 1px solid #dbeafe;
    border-radius: 14px;
    overflow: hidden;
    box-shadow: 0 4px 14px rgba(2, 132, 199, 0.06);
    height: 100%;
    margin-bottom: 1rem;
}
.dept-card img {
    width: 100%;
    height: 190px;
    object-fit: cover;
    border-bottom: 2px solid #e0f2fe;
}
.dept-body {
    padding: 1rem 1.2rem;
}
.dept-body h4 {
    margin: 0 0 0.4rem 0;
    color: #0369a1;
    font-size: 1.05rem;
    font-weight: 700;
}
.dept-body p {
    margin: 0;
    color: #475569;
    font-size: 0.88rem;
    line-height: 1.5;
}

/* Pills & Badges */
.pill {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 999px;
    font-size: 0.75rem;
    font-weight: 600;
    margin: 2px 4px 2px 0;
    background: #eff6ff;
    color: #0369a1;
    border: 1px solid #bfdbfe;
}
.ent {
    padding: 2px 7px;
    border-radius: 6px;
    font-weight: 600;
    display: inline-block;
    margin: 0 2px;
    border: 1px solid rgba(0,0,0,0.08);
}
.ent small {
    font-size: 0.62rem;
    margin-left: 4px;
    opacity: 0.85;
    font-weight: 700;
}
.disclaimer {
    font-size: 0.82rem;
    color: #0369a1;
    background: #f0f9ff;
    border-left: 4px solid #0284c7;
    padding: 0.55rem 0.8rem;
    border-radius: 0 8px 8px 0;
    margin-top: 0.6rem;
}
.metric-row { display: flex; gap: 0.6rem; flex-wrap: wrap; margin: 0.4rem 0; }
.metric {
    padding: 0.35rem 0.75rem;
    border-radius: 8px;
    background: #f0f7ff;
    border: 1px solid #bae6fd;
    color: #0369a1;
    font-size: 0.8rem;
}

/* Floating Bottom-Right Chatbot Icon Launcher */
div[data-testid="stVerticalBlock"]:has(> div.element-container .chatbot-fab-anchor) {
    position: fixed !important;
    bottom: 24px !important;
    right: 28px !important;
    z-index: 999999 !important;
    width: auto !important;
    background: transparent !important;
}
div[data-testid="stVerticalBlock"]:has(> div.element-container .chatbot-fab-anchor) button {
    border-radius: 999px !important;
    background: linear-gradient(135deg, #0284c7 0%, #1d4ed8 100%) !important;
    color: #ffffff !important;
    border: 2px solid #ffffff !important;
    padding: 0.7rem 1.35rem !important;
    font-weight: 700 !important;
    font-size: 0.98rem !important;
    box-shadow: 0 10px 28px rgba(2, 132, 199, 0.45) !important;
    transition: transform 0.2s ease, box-shadow 0.2s ease !important;
}
div[data-testid="stVerticalBlock"]:has(> div.element-container .chatbot-fab-anchor) button:hover {
    transform: translateY(-3px) scale(1.03) !important;
    box-shadow: 0 14px 32px rgba(29, 78, 216, 0.55) !important;
}

/* Chatbot Drawer Container */
.chatbot-shell-header {
    background: linear-gradient(135deg, #0284c7 0%, #1d4ed8 100%);
    color: #ffffff;
    padding: 1rem 1.4rem;
    border-radius: 14px;
    margin-bottom: 0.8rem;
    display: flex;
    justify-content: space-between;
    align-items: center;
    box-shadow: 0 6px 20px rgba(2, 132, 199, 0.2);
}
</style>
"""


def get_asset_b64(filename: str) -> str:
    path = ASSETS_DIR / filename
    if not path.exists():
        return ""
    mime = "image/jpeg" if filename.lower().endswith((".jpg", ".jpeg")) else "image/png"
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def setup(title: str, subtitle: str, icon: str, c1: str = "#0369a1", c2: str = "#1d4ed8"):
    st.set_page_config(page_title=title, page_icon=icon, layout="wide", initial_sidebar_state="collapsed")
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown(
        f'<div class="hero" style="background: linear-gradient(135deg, {c1} 0%, {c2} 100%);">'
        f'<h1>{icon} {html.escape(title)}</h1>'
        f'<p>{html.escape(subtitle)}</p></div>',
        unsafe_allow_html=True,
    )


def api(method: str, path: str, timeout: float = 300, silent: bool = False, **kw):
    try:
        r = httpx.request(method, f"{API_BASE}{path}", timeout=timeout, **kw)
        if r.status_code == 503:
            if not silent:
                st.error(f"Service initializing or index not ready: {r.json().get('detail')}")
            return None
        r.raise_for_status()
        return r.json()
    except httpx.HTTPError as e:
        if not silent:
            st.error(f"Backend service unavailable ({e}). Start with run_all.bat or zzrun.bat.")
        return None


def highlight_entities(text: str, entities: list[dict]) -> str:
    out, pos = [], 0
    for e in sorted(entities, key=lambda x: x["start"]):
        if e["start"] < pos:
            continue
        out.append(html.escape(text[pos:e["start"]]))
        bg = ENTITY_COLORS.get(e["label"], "#e2e8f0")
        fg = ENTITY_TEXT_COLORS.get(e["label"], "#0f172a")
        out.append(
            f'<span class="ent" style="background:{bg}; color:{fg}" title="{e["source"]} ({e["score"]})">'
            f'{html.escape(text[e["start"]:e["end"]])}<small>{e["label"]}</small></span>'
        )
        pos = e["end"]
    out.append(html.escape(text[pos:]))
    return "".join(out)


def legend() -> str:
    return " ".join(
        f'<span class="ent" style="background:{ENTITY_COLORS[l]}; color:{ENTITY_TEXT_COLORS[l]}">{l}</span>'
        for l in ENTITY_COLORS
    )
