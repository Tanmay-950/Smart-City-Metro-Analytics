"""METRO SHANGHAI — Design system, CSS architecture, and Plotly visual template."""

import html
import re

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

# Official METRO SHANGHAI palette
NAVY = "#101B2D"         # Midnight navy
CHARCOAL = "#182433"     # Deep charcoal
METRO_BLUE = "#2878C8"   # Primary brand & transit blue
CYAN = "#39B9CE"         # Electric cyan highlight
WARM_WHITE = "#F5F6F3"   # Warm architectural paper
SOFT_GREY = "#A7B0BC"    # Muted technical labels
SIGNAL_ORANGE = "#EF9850"
METRO_RED = "#D94D50"
SUCCESS_GREEN = "#64A98B"

# Semantic aliases & compatibility exports
ACCENT = METRO_RED
SLATE_BLUE = METRO_BLUE
TEAL = SUCCESS_GREEN
AMBER = SIGNAL_ORANGE
PURPLE = "#7B4FA3"
INK = NAVY
GREY_DARK = "#3B4758"
GREY = "#6C7888"
GREY_LIGHT = "#D8DDE4"
PAPER = "#FFFFFF"
GRID = "#E6E8E4"
BORDER = "#DCE0E5"
BACKGROUND = WARM_WHITE
BLUE = METRO_BLUE
GREEN = SUCCESS_GREEN
YELLOW = SIGNAL_ORANGE

CHART_PALETTE = [METRO_BLUE, METRO_RED, CYAN, SIGNAL_ORANGE, SUCCESS_GREEN, "#7B4FA3", SOFT_GREY]

_TEMPLATE = go.layout.Template(
    layout=go.Layout(
        font=dict(family="IBM Plex Sans, Inter, sans-serif", size=12.5, color=NAVY),
        title=dict(
            font=dict(family="Manrope, Inter, sans-serif", size=15.5, color=NAVY, weight=700),
            x=0.0,
            xanchor="left",
            y=0.96,
            yanchor="top",
        ),
        paper_bgcolor=PAPER,
        plot_bgcolor=PAPER,
        margin=dict(l=16, r=20, t=64, b=40),
        colorway=CHART_PALETTE,
        hoverlabel=dict(
            bgcolor=NAVY,
            bordercolor=CYAN,
            font=dict(family="IBM Plex Sans, Inter, sans-serif", color=WARM_WHITE, size=12),
        ),
        xaxis=dict(
            showgrid=False,
            showline=True,
            linecolor=BORDER,
            linewidth=1,
            tickcolor=GREY_LIGHT,
            tickfont=dict(color=GREY_DARK, size=11.5),
            zeroline=False,
            title=dict(font=dict(color=GREY_DARK, size=12), standoff=10),
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor=GRID,
            gridwidth=1,
            showline=False,
            zeroline=False,
            tickfont=dict(color=GREY_DARK, size=11.5),
            title=dict(font=dict(color=GREY_DARK, size=12), standoff=10),
        ),
        legend=dict(
            bgcolor="rgba(255,255,255,0.92)",
            borderwidth=0,
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            font=dict(size=11.5, color=GREY_DARK),
        ),
    )
)


def apply_styles():
    pio.templates["metro_shanghai"] = _TEMPLATE
    pio.templates.default = "metro_shanghai"
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=IBM+Plex+Sans:wght@400;500;600;700&family=Inter:wght@400;500;600;700&family=Manrope:wght@600;700;800&display=swap');

        html {
            scroll-behavior: smooth;
        }
        html, body, [class*="css"] {
            font-family: "Inter", "IBM Plex Sans", -apple-system, BlinkMacSystemFont, sans-serif;
            color: #101B2D;
        }
        .stApp, [data-testid="stAppViewContainer"] {
            background: #F5F6F3;
            color: #101B2D;
        }
        /* Hide default Streamlit header chrome for clean custom top bar */
        [data-testid="stHeader"] {
            background: transparent;
            height: 0;
            min-height: 0;
            pointer-events: none;
        }
        [data-testid="stToolbar"], [data-testid="stDecoration"], #MainMenu, footer, [data-testid="stAppDeployButton"] {
            display: none !important;
        }
        [data-testid="stMainBlockContainer"] {
            max-width: 1440px;
            padding: 0.75rem 2.25rem 4rem;
        }

        /* ---- Sticky Top Navigation Shell ---- */
        .st-key-metro_topnav {
            position: sticky;
            top: 0;
            z-index: 990;
            background: #101B2D;
            border-bottom: 1px solid #24344D;
            border-radius: 10px;
            padding: 0.42rem 0.9rem;
            margin-bottom: 1rem;
            box-shadow: 0 4px 18px rgba(16, 27, 45, 0.14);
        }
        .st-key-metro_topnav [data-testid="stHorizontalBlock"] {
            align-items: center;
            gap: 0.25rem;
        }
        .metro-brand-lockup {
            display: flex;
            align-items: center;
            gap: 0.55rem;
            padding: 0.1rem 0;
        }
        .metro-brand-mark {
            width: 26px;
            height: 26px;
            border-radius: 5px;
            background: linear-gradient(135deg, #2878C8 0%, #39B9CE 100%);
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-family: "Manrope", sans-serif;
            font-weight: 800;
            font-size: 0.85rem;
            color: #FFFFFF;
            letter-spacing: -0.04em;
            flex-shrink: 0;
        }
        .metro-brand-text {
            line-height: 1.05;
        }
        .metro-brand-name {
            font-family: "Manrope", sans-serif;
            font-size: 0.88rem;
            font-weight: 800;
            letter-spacing: 0.06em;
            color: #F5F6F3;
            white-space: nowrap;
        }
        .metro-brand-sub {
            font-family: "IBM Plex Mono", monospace;
            font-size: 0.58rem;
            letter-spacing: 0.08em;
            color: #39B9CE;
            text-transform: uppercase;
            white-space: nowrap;
        }

        /* Nav links inside topbar */
        .st-key-metro_topnav [data-testid="stPageLink-NavLink"] {
            position: relative;
            padding: 0.36rem 0.42rem !important;
            border-radius: 5px;
            background: transparent !important;
            border: none !important;
            justify-content: center;
            transition: background 140ms ease, color 140ms ease;
        }
        .st-key-metro_topnav [data-testid="stPageLink-NavLink"] p {
            color: #C7D0DC !important;
            font-size: 0.77rem !important;
            font-weight: 600 !important;
            letter-spacing: 0.01em;
            white-space: nowrap !important;
            margin: 0 !important;
        }
        .st-key-metro_topnav [data-testid="stPageLink-NavLink"]::after {
            content: "";
            position: absolute;
            left: 10%;
            right: 10%;
            bottom: 0;
            height: 2px;
            background: #39B9CE;
            transform: scaleX(0);
            transform-origin: center;
            transition: transform 180ms ease;
        }
        .st-key-metro_topnav [data-testid="stPageLink-NavLink"]:hover {
            background: rgba(255, 255, 255, 0.06) !important;
        }
        .st-key-metro_topnav [data-testid="stPageLink-NavLink"]:hover p {
            color: #FFFFFF !important;
        }
        .st-key-metro_topnav [data-testid="stPageLink-NavLink"]:hover::after,
        .st-key-metro_topnav [data-testid="stPageLink-NavLink"][aria-current="page"]::after {
            transform: scaleX(1);
        }
        .st-key-metro_topnav [data-testid="stPageLink-NavLink"][aria-current="page"] p {
            color: #FFFFFF !important;
        }

        /* Topbar popover + quick search */
        .st-key-metro_topnav [data-testid="stPopover"] button {
            background: #182433 !important;
            border: 1px solid #2C3E57 !important;
            color: #E3E8EE !important;
            font-size: 0.75rem !important;
            font-weight: 600 !important;
            padding: 0.3rem 0.55rem !important;
            min-height: 32px !important;
            border-radius: 6px !important;
        }
        .st-key-metro_topnav [data-testid="stPopover"] button:hover {
            border-color: #39B9CE !important;
            color: #FFFFFF !important;
        }
        .st-key-metro_topnav [data-testid="stSelectbox"] > div > div {
            background: #182433 !important;
            border: 1px solid #2C3E57 !important;
            color: #F5F6F3 !important;
            min-height: 32px !important;
            font-size: 0.76rem !important;
        }
        .st-key-metro_topnav [data-testid="stSelectbox"] span,
        .st-key-metro_topnav [data-testid="stSelectbox"] input {
            color: #E3E8EE !important;
            font-size: 0.76rem !important;
        }
        .st-key-metro_topnav [data-testid="stSelectbox"] svg {
            fill: #A7B0BC !important;
        }

        /* ---- Breadcrumbs & Section Headers ---- */
        .metro-breadcrumb {
            display: flex;
            align-items: center;
            gap: 0.45rem;
            font-family: "IBM Plex Mono", monospace;
            font-size: 0.72rem;
            color: #6C7888;
            margin: 0.15rem 0 0.65rem;
        }
        .metro-breadcrumb span.sep {
            color: #A7B0BC;
        }
        .metro-breadcrumb span.current {
            color: #2878C8;
            font-weight: 600;
        }
        .dark-page-banner {
            background: linear-gradient(125deg, #101B2D 0%, #182433 100%);
            color: #F5F6F3;
            border-radius: 10px;
            padding: 1.45rem 1.75rem;
            margin-bottom: 1.25rem;
            border: 1px solid #22324A;
        }
        .dark-page-eyebrow {
            font-family: "IBM Plex Mono", monospace;
            font-size: 0.7rem;
            font-weight: 600;
            letter-spacing: 0.1em;
            text-transform: uppercase;
            color: #39B9CE;
            margin-bottom: 0.4rem;
        }
        .dark-page-banner h1 {
            font-family: "Manrope", "Inter", sans-serif;
            font-size: 1.85rem;
            font-weight: 800;
            letter-spacing: -0.025em;
            color: #F5F6F3;
            margin: 0 0 0.4rem;
            line-height: 1.15;
        }
        .dark-page-banner p {
            color: #A7B0BC;
            font-size: 0.96rem;
            line-height: 1.55;
            margin: 0;
            max-width: 74ch;
        }

        /* ---- Hero Control Centre ---- */
        .hero-shell {
            background: linear-gradient(135deg, #101B2D 0%, #152338 58%, #182433 100%);
            border: 1px solid #23354F;
            border-radius: 12px;
            padding: 2.2rem 2.2rem 1.8rem;
            margin-bottom: 1.35rem;
            color: #F5F6F3;
        }
        .hero-eyebrow {
            font-family: "IBM Plex Mono", monospace;
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.13em;
            text-transform: uppercase;
            color: #39B9CE;
            margin-bottom: 0.75rem;
        }
        .hero-title {
            font-family: "Manrope", "Inter", sans-serif;
            font-size: 2.55rem;
            font-weight: 800;
            line-height: 1.07;
            letter-spacing: -0.03em;
            color: #F5F6F3;
            margin: 0 0 0.95rem;
        }
        .hero-desc {
            color: #C7D0DC;
            font-size: 1rem;
            line-height: 1.6;
            max-width: 52ch;
            margin: 0 0 1.25rem;
        }
        .hero-meta-strip {
            display: flex;
            flex-wrap: wrap;
            gap: 1.2rem;
            padding-top: 0.95rem;
            border-top: 1px solid rgba(167, 176, 188, 0.2);
            font-family: "IBM Plex Mono", monospace;
            font-size: 0.72rem;
            color: #A7B0BC;
        }
        .hero-meta-strip strong {
            color: #F5F6F3;
        }

        /* ---- Headings & Section Dividers ---- */
        h1, h2, h3 {
            font-family: "Manrope", "Inter", sans-serif;
            color: #101B2D;
            letter-spacing: -0.02em;
        }
        h2 {
            font-size: 1.22rem;
            font-weight: 700;
            margin: 1.55rem 0 0.7rem;
            padding-bottom: 0.35rem;
            border-bottom: 1px solid #DCE0E5;
        }
        h3 {
            font-size: 1.02rem;
            font-weight: 700;
        }
        .section-kicker {
            font-family: "IBM Plex Mono", monospace;
            font-size: 0.68rem;
            font-weight: 600;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            color: #2878C8;
            margin-top: 1.25rem;
            margin-bottom: 0.15rem;
        }

        /* ---- KPI Strip & Architectural Panels ---- */
        [data-testid="stMetric"] {
            min-width: 0;
            padding: 0.95rem 1.05rem;
            border: 1px solid #DCE0E5;
            border-top: 2px solid #2878C8;
            border-radius: 6px;
            background: #FFFFFF;
        }
        [data-testid="stMetricLabel"] {
            color: #556172;
            font-size: 0.75rem;
            font-weight: 600;
            letter-spacing: 0.02em;
            white-space: normal;
            overflow: visible;
        }
        [data-testid="stMetricValue"] {
            color: #101B2D;
            font-family: "IBM Plex Sans", "Manrope", sans-serif;
            font-size: 1.55rem;
            font-weight: 700;
            font-variant-numeric: tabular-nums;
            letter-spacing: -0.03em;
            white-space: normal;
            overflow: visible;
        }
        [data-testid="stMetricValue"] .stMarkdownEllipsis {
            white-space: normal !important;
            overflow: visible !important;
            text-overflow: clip !important;
        }
        [data-testid="stMetricDelta"] {
            font-family: "IBM Plex Mono", monospace;
            font-size: 0.74rem;
            color: #556172;
        }

        /* ---- Active Filter Strip & Glossary ---- */
        .filter-pill-bar {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 0.45rem;
            padding: 0.55rem 0.85rem;
            background: #FFFFFF;
            border: 1px solid #DCE0E5;
            border-left: 3px solid #39B9CE;
            border-radius: 6px;
            margin-bottom: 0.9rem;
            font-size: 0.79rem;
            color: #3B4758;
        }
        .filter-pill {
            display: inline-flex;
            align-items: center;
            background: #EEF3F8;
            color: #101B2D;
            border: 1px solid #D3DCE6;
            border-radius: 4px;
            padding: 0.15rem 0.5rem;
            font-family: "IBM Plex Mono", monospace;
            font-size: 0.71rem;
        }

        /* ---- "WHAT DOES THIS DATA TELL US?" Analytical Callouts ---- */
        .data-insight-box {
            background: #FFFFFF;
            border: 1px solid #DCE0E5;
            border-left: 3px solid #2878C8;
            border-radius: 6px;
            padding: 0.95rem 1.15rem;
            margin: 0.35rem 0 1.1rem;
            color: #3B4758;
            font-size: 0.91rem;
            line-height: 1.6;
        }
        .data-insight-box.tone-cyan { border-left-color: #39B9CE; }
        .data-insight-box.tone-orange { border-left-color: #EF9850; }
        .data-insight-box.tone-red { border-left-color: #D94D50; }
        .data-insight-box.tone-green { border-left-color: #64A98B; }
        .data-insight-label {
            font-family: "IBM Plex Mono", monospace;
            font-size: 0.68rem;
            font-weight: 600;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #2878C8;
            margin-bottom: 0.35rem;
        }
        .data-insight-box strong {
            color: #101B2D;
        }

        /* ---- Passenger Journey Diagram ---- */
        .journey-grid {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 0.75rem;
            margin: 0.65rem 0 1rem;
        }
        .journey-step {
            background: #182433;
            color: #F5F6F3;
            border: 1px solid #273850;
            border-top: 3px solid #39B9CE;
            border-radius: 8px;
            padding: 1rem 1.05rem;
            position: relative;
        }
        .journey-step.step-entry { border-top-color: #64A98B; }
        .journey-step.step-ride { border-top-color: #2878C8; }
        .journey-step.step-hub { border-top-color: #EF9850; }
        .journey-step.step-exit { border-top-color: #D94D50; }
        .journey-num {
            font-family: "IBM Plex Mono", monospace;
            font-size: 0.66rem;
            letter-spacing: 0.09em;
            color: #39B9CE;
            text-transform: uppercase;
            margin-bottom: 0.3rem;
        }
        .journey-title {
            font-family: "Manrope", sans-serif;
            font-size: 1rem;
            font-weight: 700;
            margin-bottom: 0.35rem;
            color: #FFFFFF;
        }
        .journey-copy {
            font-size: 0.82rem;
            line-height: 1.5;
            color: #C7D0DC;
        }
        .journey-stat {
            margin-top: 0.55rem;
            padding-top: 0.45rem;
            border-top: 1px solid rgba(167, 176, 188, 0.18);
            font-family: "IBM Plex Mono", monospace;
            font-size: 0.73rem;
            color: #F5F6F3;
        }

        /* ---- Editorial Platform Explorer & Docs ---- */
        .explorer-panel {
            background: #FFFFFF;
            border: 1px solid #DCE0E5;
            border-radius: 8px;
            padding: 1.15rem 1.2rem;
            height: 100%;
            transition: border-color 160ms ease;
        }
        .explorer-panel:hover {
            border-color: #2878C8;
        }
        .explorer-tag {
            font-family: "IBM Plex Mono", monospace;
            font-size: 0.66rem;
            font-weight: 600;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #2878C8;
            margin-bottom: 0.35rem;
        }
        .explorer-title {
            font-family: "Manrope", sans-serif;
            font-size: 1.08rem;
            font-weight: 700;
            color: #101B2D;
            margin-bottom: 0.35rem;
        }
        .explorer-desc {
            font-size: 0.86rem;
            color: #4D596A;
            line-height: 1.55;
            margin-bottom: 0.65rem;
        }

        .station-dossier {
            background: #101B2D;
            color: #F5F6F3;
            border-radius: 8px;
            padding: 1.15rem 1.2rem;
            border: 1px solid #243652;
        }
        .station-dossier h4 {
            color: #FFFFFF;
            margin: 0 0 0.25rem;
            font-family: "Manrope", sans-serif;
            font-size: 1.18rem;
        }
        .station-dossier .badge {
            display: inline-block;
            font-family: "IBM Plex Mono", monospace;
            font-size: 0.68rem;
            padding: 0.15rem 0.5rem;
            border-radius: 4px;
            background: rgba(57, 185, 206, 0.16);
            color: #39B9CE;
            border: 1px solid rgba(57, 185, 206, 0.35);
            margin-right: 0.35rem;
        }

        /* ---- Charts, Tables, Tabs, Sidebar Filter Drawer ---- */
        [data-testid="stPlotlyChart"] {
            margin-bottom: 0.6rem;
            padding: 0.45rem 0.5rem 0.25rem;
            border: 1px solid #DCE0E5;
            border-radius: 8px;
            background: #FFFFFF;
        }
        [data-testid="stDataFrame"], [data-testid="stTable"] {
            border: 1px solid #DCE0E5;
            border-radius: 8px;
            overflow: hidden;
            background: #FFFFFF;
        }
        [data-testid="stTabs"] [role="tablist"] {
            gap: 0.2rem;
            border-bottom: 1px solid #DCE0E5;
        }
        [data-testid="stTabs"] [role="tab"] {
            font-size: 0.85rem;
            font-weight: 600;
            color: #4D596A;
            padding: 0.48rem 0.85rem;
        }
        [data-testid="stTabs"] [role="tab"][aria-selected="true"] {
            color: #2878C8;
        }
        [data-testid="stSidebar"] {
            background: #182433;
            border-right: 1px solid #25364E;
        }
        [data-testid="stSidebar"] p,
        [data-testid="stSidebar"] label,
        [data-testid="stSidebar"] span {
            color: #E3E8EE !important;
        }
        [data-testid="stSidebar"] [data-testid="stSelectbox"] > div > div,
        [data-testid="stSidebar"] [data-testid="stMultiSelect"] > div > div,
        [data-testid="stSidebar"] [data-testid="stDateInput"] > div > div {
            background: #101B2D !important;
            border-color: #2C3F59 !important;
            color: #F5F6F3 !important;
        }
        [data-testid="stButton"] button {
            border-radius: 6px;
            font-weight: 600;
            font-size: 0.84rem;
            transition: all 140ms ease;
        }
        [data-testid="stButton"] button[kind="primary"] {
            background: #2878C8;
            border-color: #2878C8;
            color: #FFFFFF;
        }
        [data-testid="stButton"] button[kind="primary"]:hover {
            background: #1F63A8;
            border-color: #1F63A8;
        }

        /* ---- Floating Back to Top + Footer ---- */
        .back-to-top {
            position: fixed;
            right: 1.35rem;
            bottom: 1.35rem;
            z-index: 980;
            background: #101B2D;
            color: #F5F6F3 !important;
            border: 1px solid #2E4361;
            border-radius: 999px;
            padding: 0.45rem 0.85rem;
            font-family: "IBM Plex Mono", monospace;
            font-size: 0.72rem;
            font-weight: 600;
            text-decoration: none !important;
            box-shadow: 0 6px 16px rgba(16, 27, 45, 0.22);
            transition: transform 150ms ease, border-color 150ms ease;
        }
        .back-to-top:hover {
            transform: translateY(-2px);
            border-color: #39B9CE;
            color: #39B9CE !important;
        }
        .metro-footer {
            margin-top: 2.8rem;
            padding: 1.1rem 1.35rem;
            background: #101B2D;
            color: #A7B0BC;
            border-radius: 8px;
            font-family: "IBM Plex Mono", monospace;
            font-size: 0.72rem;
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            gap: 0.65rem;
        }
        .metro-footer strong {
            color: #F5F6F3;
        }

        @media (max-width: 960px) {
            [data-testid="stMainBlockContainer"] {
                padding: 0.6rem 1rem 3.5rem;
            }
            .hero-title { font-size: 1.85rem; }
            .journey-grid { grid-template-columns: repeat(2, 1fr); }
        }
        @media (max-width: 640px) {
            .journey-grid { grid-template-columns: 1fr; }
        }
        </style>
        <div id="top-anchor"></div>
        """,
        unsafe_allow_html=True,
    )


def page_header(title: str, question: str, eyebrow: str = "METRO SHANGHAI · TRANSIT INTELLIGENCE"):
    st.markdown(
        f'<div class="dark-page-banner">'
        f'<div class="dark-page-eyebrow">{html.escape(eyebrow)}</div>'
        f"<h1>{html.escape(title)}</h1>"
        f"<p>{html.escape(question)}</p>"
        f"</div>",
        unsafe_allow_html=True,
    )


def insight_callout(text: str, label: str = "WHAT DOES THIS DATA TELL US?", tone: str = "blue"):
    tone_cls = f" tone-{tone}" if tone in ("cyan", "orange", "red", "green") else ""
    st.markdown(
        f'<div class="data-insight-box{tone_cls}">'
        f'<div class="data-insight-label">{html.escape(label)}</div>'
        f"{text}"
        f"</div>",
        unsafe_allow_html=True,
    )


# Compatibility alias
takeaway = insight_callout


def style_chart(figure, height=None):
    figure.update_layout(template="metro_shanghai")
    if height is not None:
        figure.update_layout(height=height)
    return figure


def station_name(station, labels):
    label = labels.get(str(station), f"Station {station}")
    return re.sub(r"^\d+\s+", "", label)


def station_display(station, labels):
    sid = str(station)
    name = station_name(sid, labels)
    return f"{name} ({sid})" if name != f"Station {sid}" else sid


def empty_state(message: str):
    st.info(message)


def error_state(message: str):
    st.error(message)


def page_footer(data=None):
    from src.data_hub import get_platform_status

    status = get_platform_status()
    period = f"{status['date_min']} – {status['date_max']}"
    stations = f"{status['stations']:,} stations"
    if data is not None and not data.empty:
        if "station" in data.columns:
            stations = f"{data['station'].nunique():,} active stations"
    st.markdown(
        f'<div class="metro-footer">'
        f'<span><strong>METRO SHANGHAI</strong> · Urban Mobility &amp; Transit Intelligence · Source: MetroFlow (Sun et al., Scientific Data, 2025)</span>'
        f'<span>Coverage: {period} · {stations} · Last processed: {status["last_processed"]} (static archive, non-live)</span>'
        f"</div>"
        f'<a class="back-to-top" href="#top-anchor">↑ Top</a>',
        unsafe_allow_html=True,
    )
