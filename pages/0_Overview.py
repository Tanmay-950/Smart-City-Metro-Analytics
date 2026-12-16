import html
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.nav import render_top_nav
from src.data_hub import (
    LINE_ORDER,
    get_daily_aggregates,
    get_flow_data,
    get_network_edges,
    get_platform_status,
    get_station_aggregates,
    get_station_catalog,
    line_color,
)
from styles import (
    CYAN,
    METRO_BLUE,
    METRO_RED,
    NAVY,
    SIGNAL_ORANGE,
    SOFT_GREY,
    SUCCESS_GREEN,
    apply_styles,
    error_state,
    insight_callout,
    page_footer,
    style_chart,
)

apply_styles()
render_top_nav("overview", breadcrumb_group="Metro Control Centre")

try:
    flow = get_flow_data()
except FileNotFoundError as e:
    error_state(str(e))
    st.stop()

catalog = get_station_catalog()
edges = get_network_edges()
station_agg = get_station_aggregates()
daily_agg = get_daily_aggregates()
status = get_platform_status()


@st.cache_data(show_spinner=False)
def _build_hero_network_svg() -> str:
    """Render an animated SVG illustration using real stationInfo.csv coordinates and neighbour edges."""
    if catalog.empty or edges.empty:
        return ""
    # Focus viewport slightly on urban core while keeping outer lines visible via percentiles
    lon_min, lon_max = catalog["lon"].quantile(0.01), catalog["lon"].quantile(0.99)
    lat_min, lat_max = catalog["lat"].quantile(0.01), catalog["lat"].quantile(0.99)
    w, h, pad = 620, 410, 22

    def proj(lon, lat):
        x = pad + (lon - lon_min) / max(lon_max - lon_min, 1e-6) * (w - 2 * pad)
        y = h - pad - (lat - lat_min) / max(lat_max - lat_min, 1e-6) * (h - 2 * pad)
        return x, y

    # Subtle geographical grid lines
    grid_lines = []
    for gx in range(60, w, 80):
        grid_lines.append(f'<line x1="{gx}" y1="0" x2="{gx}" y2="{h}" stroke="rgba(167,176,188,0.08)" stroke-width="1"/>')
    for gy in range(50, h, 75):
        grid_lines.append(f'<line x1="0" y1="{gy}" x2="{w}" y2="{gy}" stroke="rgba(167,176,188,0.08)" stroke-width="1"/>')

    # Real metro route segments
    edge_svg = []
    pulse_svg = []
    for idx, e in enumerate(edges.itertuples()):
        x1, y1 = proj(e.u_lon, e.u_lat)
        x2, y2 = proj(e.v_lon, e.v_lat)
        edge_svg.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{e.color}" stroke-width="2.1" stroke-opacity="0.72" stroke-linecap="round"/>'
        )
        if idx % 7 == 0:
            pulse_svg.append(
                f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                f'stroke="#39B9CE" stroke-width="2.3" stroke-opacity="0.85" '
                f'stroke-dasharray="5 18" stroke-linecap="round">'
                f'<animate attributeName="stroke-dashoffset" from="23" to="0" dur="{2.2 + (idx % 4) * 0.5:.1f}s" repeatCount="indefinite"/>'
                f"</line>"
            )

    # Real station nodes + pulsing interchange hubs
    top_hubs = set(station_agg.nlargest(6, "total_inflow")["station"].tolist())
    node_svg = []
    label_svg = []
    for s in catalog.itertuples():
        sx, sy = proj(s.lon, s.lat)
        if not (-20 <= sx <= w + 20 and -20 <= sy <= h + 20):
            continue
        if s.is_interchange:
            node_svg.append(
                f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="3.4" fill="#F5F6F3" stroke="#101B2D" stroke-width="1.2"/>'
            )
            if s.stationID in top_hubs:
                node_svg.append(
                    f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="5" fill="none" stroke="#39B9CE" stroke-width="1.4" opacity="0.85">'
                    f'<animate attributeName="r" values="4;12;4" dur="3.4s" repeatCount="indefinite"/>'
                    f'<animate attributeName="opacity" values="0.9;0.1;0.9" dur="3.4s" repeatCount="indefinite"/>'
                    f"</circle>"
                )
                label_svg.append(
                    f'<text x="{sx + 8:.1f}" y="{sy + 3:.1f}" fill="#E3E8EE" font-family="IBM Plex Mono, monospace" '
                    f'font-size="9.5" font-weight="600">{html.escape(s.name)}</text>'
                )
        else:
            node_svg.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="1.9" fill="{s.color}" opacity="0.88"/>')

    return (
        f'<svg viewBox="0 0 {w} {h}" width="100%" style="display:block;border-radius:10px;'
        f'background:radial-gradient(circle at 52% 48%, #182942 0%, #0D1626 100%);border:1px solid #263954;">'
        + "".join(grid_lines)
        + "".join(edge_svg)
        + "".join(pulse_svg)
        + "".join(node_svg)
        + "".join(label_svg)
        + f'<text x="16" y="{h - 14}" fill="#A7B0BC" font-family="IBM Plex Mono, monospace" font-size="9.5">'
        f'REAL TOPOLOGY · {len(catalog)} STATIONS · {len(edges)} TRACK SEGMENTS (stationInfo.csv)</text>'
        + "</svg>"
    )


# ==================== HERO SECTION ====================
with st.container():
    hero_l, hero_r = st.columns([1.1, 1.15], gap="large", vertical_alignment="center")
    with hero_l:
        st.markdown(
            f"""
            <div class="hero-shell" style="margin-bottom:0.5rem;">
                <div class="hero-eyebrow">URBAN MOBILITY INTELLIGENCE | SHANGHAI</div>
                <div class="hero-title">UNDERSTANDING THE CITY THROUGH ITS MOVEMENT.</div>
                <p class="hero-desc">
                    Explore Shanghai's metro ecosystem through passenger patterns, station performance,
                    network behaviour and data-driven transportation insights.
                </p>
                <div class="hero-meta-strip">
                    <span><strong>{status['stations']:,}</strong> Stations</span>
                    <span><strong>{status['lines_detected']}</strong> Lines + <strong>57</strong> Hubs</span>
                    <span><strong>{status['date_min']}</strong> – <strong>{status['date_max']}</strong></span>
                    <span><strong>10-min</strong> Resolution</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        btn_c1, btn_c2, _ = st.columns([1.15, 1.25, 0.8])
        with btn_c1:
            if st.button("Explore Metro Network", type="primary", width="stretch"):
                st.switch_page("pages/6_Network_Map.py")
        with btn_c2:
            if st.button("Analyse Passenger Data", width="stretch"):
                st.switch_page("pages/1_Mobility.py")

    with hero_r:
        st.markdown(_build_hero_network_svg(), unsafe_allow_html=True)

# ==================== A. NETWORK SNAPSHOT ====================
st.markdown('<div class="section-kicker">A · Network Snapshot</div>', unsafe_allow_html=True)
st.subheader("Measured System Scale & Traffic Highlights")

total_entries = int(flow["inflow"].sum())
total_exits = int(flow["outflow"].sum()) if "outflow" in flow.columns else None
avg_interval = float(flow["inflow"].mean())
busiest_st = station_agg.loc[station_agg["total_inflow"].idxmax()]

single_line_agg = station_agg[~station_agg["is_interchange"] & station_agg["line_num"].notna()]
line_totals = single_line_agg.groupby("line_label", observed=True)["total_inflow"].sum()
top_line_name = line_totals.idxmax()
top_line_val = int(line_totals.max())

snap = st.columns(6)
snap[0].metric("Total Stations", f"{catalog['stationID'].nunique():,}", "stationInfo.csv", delta_color="off")
snap[1].metric("Metro Lines", f"{len(LINE_ORDER)}", "+ 57 interchange hubs", delta_color="off")
snap[2].metric(
    "Total Entries",
    f"{total_entries / 1_000_000:.1f}M",
    f"{status['date_min']} – {status['date_max']}",
    delta_color="off",
)
snap[3].metric("Mean Traffic", f"{avg_interval:.1f}", "entries / stn / 10 min", delta_color="off")
snap[4].metric(
    "Busiest Station",
    busiest_st["name"],
    f"{busiest_st['total_inflow'] / 1_000_000:.2f}M entries",
    delta_color="off",
)
snap[5].metric(
    "Top Line (Single-Line)",
    top_line_name,
    f"{top_line_val / 1_000_000:.1f}M entries",
    delta_color="off",
)
st.caption(
    "Source: MetroFlow Shanghai Metro (May–Aug 2017, 10-minute smart-card intervals). "
    "Line totals aggregate single-line stations (stationID < 2000); 57 multi-line interchange hubs are reported separately so multi-line counts are not misattributed."
)

# ==================== B. EXPLORE SHANGHAI METRO ====================
st.markdown('<div class="section-kicker">B · Interactive Geography</div>', unsafe_allow_html=True)
st.subheader("Explore Shanghai Metro Network")

map_ctrl1, map_ctrl2, map_ctrl3 = st.columns([1.2, 1.3, 1.0])
with map_ctrl1:
    line_opts = ["All Lines"] + [f"Line {n}" for n in LINE_ORDER] + ["Interchange Hub"]
    home_line = st.selectbox("Highlight line or hub tier", line_opts, key="home_map_line")
with map_ctrl2:
    station_names_sorted = station_agg.sort_values("total_inflow", ascending=False)
    station_pick_opts = ["(Top overview — none pinned)"] + [
        f"{r['name']} ({r['station']})" for _, r in station_names_sorted.iterrows()
    ]
    home_station_pick = st.selectbox("Inspect station", station_pick_opts, key="home_map_station")
with map_ctrl3:
    home_day = st.radio("Schedule filter", ["All days", "Workday", "Non-workday"], horizontal=True, key="home_map_day")

mapped_stations = station_agg.dropna(subset=["lat", "lon"]).copy()
if home_day == "Workday":
    mapped_stations["display_val"] = mapped_stations["Workday"]
    metric_unit = "Avg workday entries / 10 min"
elif home_day == "Non-workday":
    mapped_stations["display_val"] = mapped_stations["Non-workday"]
    metric_unit = "Avg non-workday entries / 10 min"
else:
    mapped_stations["display_val"] = mapped_stations["mean_inflow"]
    metric_unit = "Avg entries / 10 min"

selected_sid = None
if home_station_pick != "(Top overview — none pinned)":
    selected_sid = home_station_pick.rsplit("(", 1)[-1].rstrip(")")

home_map_col, home_panel_col = st.columns([2.25, 1], gap="medium")
with home_map_col:
    fig_map = go.Figure()
    # Base track edges
    if not edges.empty:
        dim_lats, dim_lons, hi_lats, hi_lons = [], [], [], []
        for e in edges.itertuples():
            is_hi = home_line == "All Lines" or e.line_label == home_line
            target_lat, target_lon = (hi_lats, hi_lons) if is_hi else (dim_lats, dim_lons)
            target_lat.extend([e.u_lat, e.v_lat, None])
            target_lon.extend([e.u_lon, e.v_lon, None])
        if dim_lats:
            fig_map.add_trace(
                go.Scattermap(
                    lat=dim_lats,
                    lon=dim_lons,
                    mode="lines",
                    line=dict(width=1.1, color="rgba(167,176,188,0.28)"),
                    hoverinfo="skip",
                    showlegend=False,
                )
            )
        if hi_lats:
            hi_col = line_color(home_line) if home_line != "All Lines" else "rgba(57,185,206,0.55)"
            fig_map.add_trace(
                go.Scattermap(
                    lat=hi_lats,
                    lon=hi_lons,
                    mode="lines",
                    line=dict(width=2.2 if home_line != "All Lines" else 1.5, color=hi_col),
                    hoverinfo="skip",
                    showlegend=False,
                )
            )

    if home_line != "All Lines":
        bg_pts = mapped_stations[mapped_stations["line_label"] != home_line]
        fg_pts = mapped_stations[mapped_stations["line_label"] == home_line]
    else:
        bg_pts = mapped_stations.iloc[0:0]
        fg_pts = mapped_stations

    if not bg_pts.empty:
        fig_map.add_trace(
            go.Scattermap(
                lat=bg_pts["lat"],
                lon=bg_pts["lon"],
                mode="markers",
                marker=dict(size=5, color="#526072", opacity=0.45),
                text=bg_pts["name"],
                hovertemplate="%{text}<extra>Other line</extra>",
                showlegend=False,
            )
        )

    sizes = np.clip(np.sqrt(fg_pts["display_val"].fillna(1)) * 0.72, 5, 22)
    fig_map.add_trace(
        go.Scattermap(
            lat=fg_pts["lat"],
            lon=fg_pts["lon"],
            mode="markers",
            marker=dict(
                size=sizes,
                color=fg_pts["display_val"],
                colorscale=[[0.0, "#2878C8"], [0.5, "#39B9CE"], [1.0, "#D94D50"]],
                opacity=0.92,
                colorbar=dict(title=dict(text="Entries/10m", font=dict(size=10, color="#F5F6F3")), tickfont=dict(color="#F5F6F3"), thickness=11, len=0.68),
            ),
            customdata=np.stack([fg_pts["name"], fg_pts["station"], fg_pts["line_label"], fg_pts["display_val"]], axis=-1),
            hovertemplate="<b>%{customdata[0]}</b> (ID %{customdata[1]})<br>%{customdata[2]}<br>%{customdata[3]:.1f} entries / 10 min<extra></extra>",
            showlegend=False,
        )
    )

    center_lat = float(mapped_stations["lat"].mean())
    center_lon = float(mapped_stations["lon"].mean())
    zoom_lvl = 10.2
    if selected_sid and selected_sid in set(mapped_stations["station"]):
        sel_row = mapped_stations[mapped_stations["station"] == selected_sid].iloc[0]
        center_lat, center_lon, zoom_lvl = float(sel_row["lat"]), float(sel_row["lon"]), 12.2
        fig_map.add_trace(
            go.Scattermap(
                lat=[sel_row["lat"]],
                lon=[sel_row["lon"]],
                mode="markers",
                marker=dict(size=22, color=SIGNAL_ORANGE, opacity=0.95),
                text=[sel_row["name"]],
                hovertemplate="Selected: %{text}<extra></extra>",
                showlegend=False,
            )
        )

    fig_map.update_layout(
        map=dict(style="carto-darkmatter", center=dict(lat=center_lat, lon=center_lon), zoom=zoom_lvl),
        margin=dict(l=0, r=0, t=0, b=0),
        paper_bgcolor=NAVY,
    )
    st.plotly_chart(style_chart(fig_map, height=450), width="stretch")

with home_panel_col:
    if selected_sid and selected_sid in set(mapped_stations["station"]):
        srow = mapped_stations[mapped_stations["station"] == selected_sid].iloc[0]
        rank_pos = int((station_agg["total_inflow"] > srow["total_inflow"]).sum()) + 1
        nb_names = [
            station_agg.loc[station_agg["station"] == nb, "name"].iloc[0]
            for nb in (srow["neighbours"] if isinstance(srow["neighbours"], list) else [])
            if nb in set(station_agg["station"])
        ]
        st.markdown(
            f"""
            <div class="station-dossier">
                <span class="badge">ID {html.escape(str(srow['station']))}</span>
                <span class="badge">{html.escape(str(srow['line_label']))}</span>
                <h4 style="margin-top:0.55rem;">{html.escape(str(srow['name']))}</h4>
                <p style="color:#A7B0BC;font-size:0.82rem;margin-bottom:0.8rem;">
                    Network rank #{rank_pos} of {len(station_agg)} · Connected lines: {html.escape(str(srow.get('connected_lines_str', '—')))}
                </p>
                <div style="display:grid;grid-template-columns:1fr 1fr;gap:0.6rem;font-family:'IBM Plex Mono',monospace;font-size:0.78rem;">
                    <div><span style="color:#A7B0BC;">Total Inflow</span><br><strong>{int(srow['total_inflow']):,}</strong></div>
                    <div><span style="color:#A7B0BC;">Mean / 10 min</span><br><strong>{srow['mean_inflow']:.1f}</strong></div>
                    <div><span style="color:#A7B0BC;">Peak Hour</span><br><strong>{int(srow['peak_hour']):02d}:00</strong></div>
                    <div><span style="color:#A7B0BC;">95th Pct / 10m</span><br><strong>{srow['p95_inflow']:.0f}</strong></div>
                </div>
                <div style="margin-top:0.85rem;padding-top:0.65rem;border-top:1px solid #263954;font-size:0.78rem;color:#C7D0DC;">
                    <strong>Adjacent stations ({len(nb_names)}):</strong> {', '.join(html.escape(n) for n in nb_names) if nb_names else 'None recorded'}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Open Full Station Dossier", type="primary", width="stretch", key="home_open_stn"):
            st.session_state["si_selected_station"] = selected_sid
            st.switch_page("pages/10_Station_Intelligence.py")
    else:
        top5 = mapped_stations.nlargest(5, "display_val")
        top5_html = "".join(
            f"<div style='display:flex;justify-content:space-between;padding:0.35rem 0;border-bottom:1px solid #243652;font-size:0.8rem;'>"
            f"<span>{html.escape(r.name)}</span><strong style='color:#39B9CE;font-family:IBM Plex Mono,monospace;'>{r.display_val:,.0f}</strong></div>"
            for r in top5.itertuples()
        )
        st.markdown(
            f"""
            <div class="station-dossier">
                <div style="font-family:'IBM Plex Mono',monospace;font-size:0.68rem;color:#39B9CE;letter-spacing:0.08em;text-transform:uppercase;margin-bottom:0.3rem;">
                    Network Highlights · {html.escape(home_day)}
                </div>
                <h4>Top Active Stations</h4>
                <p style="color:#A7B0BC;font-size:0.8rem;margin-bottom:0.7rem;">{html.escape(metric_unit)}</p>
                {top5_html}
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Launch Full Network Explorer", width="stretch", key="home_open_map"):
            st.switch_page("pages/6_Network_Map.py")

# ==================== C. PASSENGER MOVEMENT ====================
st.markdown('<div class="section-kicker">C · Passenger Movement Flow</div>', unsafe_allow_html=True)
st.subheader("How Smart-Card Journeys Are Captured Across the Network")

commute_pct = float(flow["c_in"].sum() / (flow["c_in"].sum() + flow["hbo_in"].sum() + flow["nhb_in"].sum()) * 100) if "c_in" in flow.columns else 0.0
hub_share_pct = float(station_agg[station_agg["is_interchange"]]["total_inflow"].sum() / station_agg["total_inflow"].sum() * 100)
exit_str = f"{total_exits / 1_000_000:.1f}M recorded exits" if total_exits is not None else "Exit stream unavailable"

st.markdown(
    f"""
    <div class="journey-grid">
        <div class="journey-step step-entry">
            <div class="journey-num">01 · Passenger Entry</div>
            <div class="journey-title">Tap-In Gate Aggregation</div>
            <div class="journey-copy">Every smart-card tap-in is binned into 10-minute intervals per station (06:00–22:50 operating window).</div>
            <div class="journey-stat">{total_entries / 1_000_000:.1f}M measured entries</div>
        </div>
        <div class="journey-step step-ride">
            <div class="journey-num">02 · Metro Journey</div>
            <div class="journey-title">Purpose Classification</div>
            <div class="journey-copy">MetroFlow classifies entries into Commuting (C), Home-Based Other (HBO), and Non-Home-Based (NHB) trips.</div>
            <div class="journey-stat">{commute_pct:.1f}% commuting share</div>
        </div>
        <div class="journey-step step-hub">
            <div class="journey-num">03 · Interchange</div>
            <div class="journey-title">Multi-Line Hub Transfers</div>
            <div class="journey-copy">57 stations serve multiple lines (stationID ≥ 2000). Gate entries at hubs reflect combined multi-line demand.</div>
            <div class="journey-stat">{hub_share_pct:.1f}% of entries at hubs</div>
        </div>
        <div class="journey-step step-exit">
            <div class="journey-num">04 · Passenger Exit</div>
            <div class="journey-title">Tap-Out Gate Dispersion</div>
            <div class="journey-copy">Station exit counts capture destination arrival waves, peaking at commercial/employment hubs in the morning.</div>
            <div class="journey-stat">{exit_str}</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)
st.caption(
    "Data boundary: The dashboard aggregates station-level 10-minute tap-in/tap-out counts (`flow_clean.csv.gz`). "
    "Origin–destination pair matrices (`metroData_ODFlow.csv`) and within-system transfer-tunnel counts are excluded to keep interactive analysis responsive."
)

# ==================== D. PLATFORM EXPLORER ====================
st.markdown('<div class="section-kicker">D · Platform Explorer</div>', unsafe_allow_html=True)
st.subheader("Analytical Workspaces")

r1_c1, r1_c2 = st.columns([1.25, 1], gap="medium")
with r1_c1:
    st.markdown(
        """
        <div class="explorer-panel">
            <div class="explorer-tag">01 · Spatial Topology</div>
            <div class="explorer-title">Metro Network Explorer</div>
            <div class="explorer-desc">
                Interactive Dark/Light transit map with real neighbour track edges, line filtering,
                station search, hourly animation, and interchange hub analytics across 302 stations.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("Open Network Explorer →", key="exp_net"):
        st.switch_page("pages/6_Network_Map.py")
with r1_c2:
    st.markdown(
        """
        <div class="explorer-panel">
            <div class="explorer-tag">02 · Behavioural Research</div>
            <div class="explorer-title">Passenger Analytics</div>
            <div class="explorer-desc">
                Nine interactive Plotly views covering time-series flow, peak vs off-peak bands,
                hourly distributions, heatmaps, station rankings, and CSV exports.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("Open Passenger Analytics →", key="exp_pax"):
        st.switch_page("pages/1_Mobility.py")

r2_c1, r2_c2, r2_c3 = st.columns(3, gap="medium")
with r2_c1:
    st.markdown(
        """
        <div class="explorer-panel">
            <div class="explorer-tag">03 · Station Dossier</div>
            <div class="explorer-title">Station Intelligence</div>
            <div class="explorer-desc">Deep-dive single-station telemetry, hourly curves, and multi-station side-by-side comparison mode.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("Open Station Intelligence →", key="exp_stn"):
        st.switch_page("pages/10_Station_Intelligence.py")
with r2_c2:
    st.markdown(
        """
        <div class="explorer-panel">
            <div class="explorer-tag">04 · Corridor Metrics</div>
            <div class="explorer-title">Line Performance</div>
            <div class="explorer-desc">Compare all 14 Shanghai Metro lines (plus Interchange Hubs) with station contributions and hourly heatmaps.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("Open Line Performance →", key="exp_line"):
        st.switch_page("pages/11_Line_Performance.py")
with r2_c3:
    st.markdown(
        """
        <div class="explorer-panel">
            <div class="explorer-tag">05 · Temporal Dynamics</div>
            <div class="explorer-title">Time Analysis</div>
            <div class="explorer-desc">Hourly, daily, and monthly dynamics, MAD anomaly detection, and K-Means station demand archetypes.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("Open Time Analysis →", key="exp_time"):
        st.switch_page("pages/7_Insights.py")

r3_c1, r3_c2 = st.columns([1.15, 1], gap="medium")
with r3_c1:
    st.markdown(
        """
        <div class="explorer-panel">
            <div class="explorer-tag">06 · Scientific Workspace</div>
            <div class="explorer-title">EDA Laboratory</div>
            <div class="explorer-desc">
                Ten-module scientific audit: schema types, interactive missing-value &amp; outlier treatment comparisons,
                correlations, and hypothesis testing with H₀/H₁ and p-values.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("Open EDA Laboratory →", key="exp_eda"):
        st.switch_page("pages/12_EDA_Laboratory.py")
with r3_c2:
    st.markdown(
        """
        <div class="explorer-panel">
            <div class="explorer-tag">07 · Prediction &amp; Operations</div>
            <div class="explorer-title">Demand Forecast &amp; Peak Screening</div>
            <div class="explorer-desc">
                Random Forest 10-minute inflow forecasting, weather sensitivity scenarios, and station capacity threshold screening.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    f_b1, f_b2 = st.columns(2)
    with f_b1:
        if st.button("Demand Forecast →", key="exp_pred"):
            st.switch_page("pages/3_Prediction.py")
    with f_b2:
        if st.button("Capacity Screening →", key="exp_opt"):
            st.switch_page("pages/8_Optimizer.py")

# ==================== E. LATEST DATA INSIGHTS ====================
st.markdown('<div class="section-kicker">E · Calculated Observations</div>', unsafe_allow_html=True)
st.subheader("Latest Data Insights")

peak_day_row = daily_agg.loc[daily_agg["total_inflow"].idxmax()]
low_day_row = daily_agg.loc[daily_agg["total_inflow"].idxmin()]
wd_mean_daily = float(daily_agg.loc[daily_agg["day_type"] == "Workday", "total_inflow"].mean())
nwd_mean_daily = float(daily_agg.loc[daily_agg["day_type"] == "Non-workday", "total_inflow"].mean())
wd_premium = (wd_mean_daily / nwd_mean_daily - 1) * 100 if nwd_mean_daily else 0.0

hr_tot = flow.groupby("hour", observed=True)["inflow"].sum()
peak_hr = int(hr_tot.idxmax())
peak_hr_share = float(hr_tot.max() / hr_tot.sum() * 100)

trend_col, insights_col = st.columns([1.55, 1], gap="medium")
with trend_col:
    fig_daily = go.Figure()
    fig_daily.add_scatter(
        x=daily_agg["date"],
        y=daily_agg["total_inflow"],
        mode="lines",
        name="Daily network inflow",
        line=dict(color=METRO_BLUE, width=2.1),
        fill="tozeroy",
        fillcolor="rgba(40, 120, 200, 0.09)",
        hovertemplate="%{x|%d %b %Y}<br>%{y:,.0f} entries<extra></extra>",
    )
    fig_daily.add_scatter(
        x=[peak_day_row["date"], low_day_row["date"]],
        y=[peak_day_row["total_inflow"], low_day_row["total_inflow"]],
        mode="markers",
        name="Extremes",
        marker=dict(color=[SUCCESS_GREEN, METRO_RED], size=9, line=dict(width=1.5, color="#FFFFFF")),
        text=["Highest day", "Lowest day"],
        hovertemplate="%{text}<br>%{x|%d %b %Y}: %{y:,.0f} entries<extra></extra>",
    )
    fig_daily.update_layout(
        title="Observed daily network passenger entries (May–Aug 2017)",
        xaxis_title="Date",
        yaxis_title="Passengers / day",
    )
    st.plotly_chart(style_chart(fig_daily, height=340), width="stretch")

with insights_col:
    insight_callout(
        f"<strong>Highest traffic day:</strong> {peak_day_row['date']:%d %b %Y} ({peak_day_row['dow']}) recorded "
        f"<strong>{int(peak_day_row['total_inflow']):,}</strong> entries.<br>"
        f"<strong>Lowest traffic day:</strong> {low_day_row['date']:%d %b %Y} ({low_day_row['dow']}) recorded "
        f"<strong>{int(low_day_row['total_inflow']):,}</strong> entries (likely partial sensor coverage if far below median).<br>"
        f"<strong>Peak hour:</strong> <strong>{peak_hr:02d}:00–{peak_hr:02d}:50</strong> captures <strong>{peak_hr_share:.1f}%</strong> of all network entries.<br>"
        f"<strong>Weekday vs. weekend:</strong> Workdays average <strong>{wd_mean_daily:,.0f}</strong> entries/day vs. "
        f"<strong>{nwd_mean_daily:,.0f}</strong> on non-workdays (<strong>{wd_premium:+.1f}%</strong>).<br>"
        f"<strong>Top line (single-line stations):</strong> <strong>{top_line_name}</strong> leads with <strong>{top_line_val:,}</strong> entries.",
        label="WHAT DOES THIS DATA TELL US?",
        tone="cyan",
    )

page_footer(flow)
