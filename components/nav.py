"""Sticky custom top navigation bar, search jump, breadcrumbs, and global filter state."""

import html
import streamlit as st

PRIMARY_NAV = [
    ("overview", "Overview", "pages/0_Overview.py"),
    ("network", "Network Explorer", "pages/6_Network_Map.py"),
    ("passenger", "Passenger Analytics", "pages/1_Mobility.py"),
    ("station", "Station Intelligence", "pages/10_Station_Intelligence.py"),
    ("line", "Line Performance", "pages/11_Line_Performance.py"),
    ("time", "Time Analysis", "pages/7_Insights.py"),
    ("eda", "EDA Laboratory", "pages/12_EDA_Laboratory.py"),
    ("methodology", "Data & Methodology", "pages/4_Methodology.py"),
]

MORE_NAV = [
    ("Demand Forecast (ML)", "pages/3_Prediction.py"),
    ("Trip Purpose Breakdown", "pages/5_Trip_Purpose.py"),
    ("Weather & Calendar Tests", "pages/2_Environment.py"),
    ("Capacity & Peak Load", "pages/8_Optimizer.py"),
    ("What-If Weather Scenarios", "pages/9_What_if.py"),
]

SEARCH_ROUTES = {
    "Overview — Metro Control Centre": "pages/0_Overview.py",
    "Network Explorer — Interactive Map & Topology": "pages/6_Network_Map.py",
    "Passenger Analytics — 9-Chart Behaviour Suite": "pages/1_Mobility.py",
    "Station Intelligence — Dossier & Comparisons": "pages/10_Station_Intelligence.py",
    "Line Performance — 14 Lines & Interchange Hubs": "pages/11_Line_Performance.py",
    "Time Analysis — Heatmaps, Anomalies & Profiles": "pages/7_Insights.py",
    "EDA Laboratory — Cleaning, Outliers & Hypothesis Tests": "pages/12_EDA_Laboratory.py",
    "Data & Methodology — Audit & Limitations": "pages/4_Methodology.py",
    "Forecasting — 10-Min Station Demand Model": "pages/3_Prediction.py",
    "Trip Purpose — Commuting vs HBO vs NHB": "pages/5_Trip_Purpose.py",
    "Weather & Calendar — Spearman & Welch Tests": "pages/2_Environment.py",
    "Operations — Capacity & Peak Load Screening": "pages/8_Optimizer.py",
    "Scenarios — What-If Weather Sensitivity": "pages/9_What_if.py",
}


def _on_search_jump():
    choice = st.session_state.get("_metro_nav_search")
    if choice and choice in SEARCH_ROUTES:
        st.session_state["_metro_nav_target"] = SEARCH_ROUTES[choice]
        st.session_state["_metro_nav_search"] = None


def render_top_nav(active_key: str, breadcrumb_group: str = "Observatory", breadcrumb_page: str | None = None):
    """Render sticky custom top bar + optional breadcrumb strip."""
    if "_metro_nav_target" in st.session_state:
        target = st.session_state.pop("_metro_nav_target")
        st.switch_page(target)

    with st.container(key="metro_topnav"):
        # Brand + 8 primary nav items + More dropdown + Search jump
        widths = [1.55, 0.8, 1.15, 1.25, 1.25, 1.15, 0.95, 1.05, 1.2, 0.85, 1.35]
        cols = st.columns(widths, gap="small", vertical_alignment="center")

        with cols[0]:
            st.markdown(
                """
                <div class="metro-brand-lockup">
                    <div class="metro-brand-mark">M</div>
                    <div class="metro-brand-text">
                        <div class="metro-brand-name">METRO SHANGHAI</div>
                        <div class="metro-brand-sub">Transit Intelligence</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        for idx, (key, label, path) in enumerate(PRIMARY_NAV, start=1):
            with cols[idx]:
                st.page_link(path, label=label, width="stretch")

        with cols[9]:
            with st.popover("More ▾", width="stretch"):
                st.caption("Forecasting & Operations")
                for lbl, path in MORE_NAV:
                    st.page_link(path, label=lbl, width="stretch")

        with cols[10]:
            st.selectbox(
                "Jump to page",
                options=list(SEARCH_ROUTES.keys()),
                index=None,
                placeholder="Search pages...",
                key="_metro_nav_search",
                label_visibility="collapsed",
                on_change=_on_search_jump,
            )

    if breadcrumb_page:
        st.markdown(
            f'<div class="metro-breadcrumb">'
            f'<span>METRO SHANGHAI</span><span class="sep">/</span>'
            f'<span>{html.escape(breadcrumb_group)}</span><span class="sep">/</span>'
            f'<span class="current">{html.escape(breadcrumb_page)}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )


def init_global_filters(df):
    """Initialize consistent session-state filter defaults from actual dataset bounds."""
    d0 = df["timestamp"].min().date()
    d1 = df["timestamp"].max().date()
    if "gf_date_range" not in st.session_state:
        st.session_state["gf_date_range"] = (d0, d1)
    if "gf_day_types" not in st.session_state:
        st.session_state["gf_day_types"] = ["Workday", "Non-workday"]
    if "gf_hour_range" not in st.session_state:
        st.session_state["gf_hour_range"] = (int(df["hour"].min()), int(df["hour"].max()))
    if "gf_lines" not in st.session_state:
        st.session_state["gf_lines"] = []
    if "gf_stations" not in st.session_state:
        st.session_state["gf_stations"] = []
    return d0, d1


def reset_global_filters(d0, d1, h_min=6, h_max=22):
    st.session_state["gf_date_range"] = (d0, d1)
    st.session_state["gf_day_types"] = ["Workday", "Non-workday"]
    st.session_state["gf_hour_range"] = (h_min, h_max)
    st.session_state["gf_lines"] = []
    st.session_state["gf_stations"] = []


def render_active_filter_bar(date_range, day_types, hour_range, lines, stations, total_rows: int, filtered_rows: int):
    """Render visible active-filter pills and filtered record count."""
    pills = []
    if date_range and len(date_range) == 2:
        pills.append(f"Dates: {date_range[0]:%d %b} – {date_range[1]:%d %b %Y}")
    if day_types and len(day_types) == 1:
        pills.append(f"Schedule: {day_types[0]}")
    else:
        pills.append("Schedule: All days")
    if hour_range:
        pills.append(f"Hours: {hour_range[0]:02d}:00 – {hour_range[1]:02d}:50")
    if lines:
        pills.append(f"Lines: {', '.join(lines[:3])}" + (f" +{len(lines)-3}" if len(lines) > 3 else ""))
    if stations:
        pills.append(f"Stations selected: {len(stations)}")
    pills.append(f"Intervals: {filtered_rows:,} / {total_rows:,}")

    pills_html = "".join(f'<span class="filter-pill">{html.escape(p)}</span>' for p in pills)
    st.markdown(
        f'<div class="filter-pill-bar"><strong>Active Scope</strong> {pills_html}</div>',
        unsafe_allow_html=True,
    )
