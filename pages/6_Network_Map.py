import html
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from components.nav import render_top_nav
from src.data_hub import (
    LINE_ORDER,
    get_flow_data,
    get_network_edges,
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
    SUCCESS_GREEN,
    apply_styles,
    insight_callout,
    page_footer,
    page_header,
    style_chart,
)

apply_styles()
render_top_nav("network", breadcrumb_group="Observatory", breadcrumb_page="Network Explorer")
page_header(
    "Network Explorer",
    "Interactive Shanghai Metro topology, station search, route highlighting, and interchange hub analytics.",
    eyebrow="Observatory · Spatial Network Intelligence",
)

flow = get_flow_data()
catalog = get_station_catalog()
edges = get_network_edges()
st_agg = get_station_aggregates()

if catalog.empty or flow.empty:
    st.error("Required station metadata or flow records are unavailable.")
    st.stop()

# ---- Filter Toolbar ----
if "ne_line" not in st.session_state:
    st.session_state["ne_line"] = []
if "ne_stations" not in st.session_state:
    st.session_state["ne_stations"] = []

line_options = [f"Line {n}" for n in LINE_ORDER] + ["Interchange Hub"]
station_options = [f"{r['name']} ({r['stationID']})" for _, r in catalog.sort_values("name").iterrows()]
label_to_id = {f"{r['name']} ({r['stationID']})": r["stationID"] for _, r in catalog.iterrows()}

with st.container():
    f1, f2, f3, f4, f5 = st.columns([1.2, 1.5, 0.9, 1.15, 0.65], vertical_alignment="bottom")
    with f1:
        sel_lines = st.multiselect("Highlight metro lines", line_options, key="ne_line", placeholder="All lines")
    with f2:
        sel_station_labels = st.multiselect("Search & pin stations", station_options, key="ne_stations", placeholder="Search station name or ID...")
    with f3:
        day_type = st.selectbox("Schedule", ["All days", "Workday", "Non-workday"], key="ne_day")
    with f4:
        measure_options = {
            "Mean inflow / 10 min": "inflow_mean",
            "95th-pct inflow / 10 min": "inflow_p95",
        }
        if "outflow" in flow.columns:
            measure_options["Mean outflow / 10 min"] = "outflow_mean"
        if {"c_in", "hbo_in", "nhb_in"}.issubset(flow.columns):
            measure_options["Commuting share (%)"] = "commuting_share"
        metric_label = st.selectbox("Station metric", list(measure_options), key="ne_metric")
    with f5:
        if st.button("Reset", width="stretch", key="ne_reset"):
            st.session_state["ne_line"] = []
            st.session_state["ne_stations"] = []
            st.rerun()

t1, t2, t3, t4 = st.columns([1.5, 0.9, 0.9, 0.9], vertical_alignment="center")
with t1:
    avail_hours = sorted(flow["hour"].unique().tolist())
    hour = st.slider("Hour of day", int(min(avail_hours)), int(max(avail_hours)), 8 if 8 in avail_hours else int(avail_hours[0]))
with t2:
    animate = st.checkbox("Animate all hours", value=False, key="ne_animate")
with t3:
    show_edges = st.checkbox("Show track topology", value=True, key="ne_edges")
with t4:
    map_theme = st.radio("Map style", ["Dark", "Light"], horizontal=True, key="ne_theme")

metric_key = measure_options[metric_label]
day_flow = flow if day_type == "All days" else flow[flow["day_type"] == day_type]

@st.cache_data(show_spinner=False)
def _compute_hourly_map_table(day_filter: str):
    sub = flow if day_filter == "All days" else flow[flow["day_type"] == day_filter]
    grp = sub.groupby(["station", "hour"], observed=True)
    agg_parts = {
        "inflow_mean": grp["inflow"].mean(),
        "inflow_p95": grp["inflow"].quantile(0.95),
    }
    if "outflow" in sub.columns:
        agg_parts["outflow_mean"] = grp["outflow"].mean()
    if {"c_in", "hbo_in", "nhb_in"}.issubset(sub.columns):
        p_sum = grp[["c_in", "hbo_in", "nhb_in"]].sum()
        agg_parts["commuting_share"] = p_sum["c_in"] / p_sum.sum(axis=1).replace(0, np.nan) * 100
    tbl = pd.DataFrame(agg_parts).reset_index()
    return tbl.merge(
        catalog[["stationID", "name", "lon", "lat", "line_label", "is_interchange", "connected_lines_str", "degree", "color"]],
        left_on="station",
        right_on="stationID",
        how="inner",
    )

hourly = _compute_hourly_map_table(day_type)
pinned_ids = [label_to_id[lbl] for lbl in sel_station_labels if lbl in label_to_id]

if sel_lines:
    active_mask = hourly["line_label"].isin(sel_lines)
else:
    active_mask = pd.Series(True, index=hourly.index)

if pinned_ids:
    active_mask = active_mask & hourly["station"].isin(pinned_ids)

current_hour_df = hourly[hourly["hour"] == hour].copy()
active_hour_df = current_hour_df[active_mask[current_hour_df.index]].copy()
if active_hour_df.empty:
    active_hour_df = current_hour_df.copy()
    st.warning("No stations matched both the line and station filters together; showing full network for this hour.")

busiest_row = active_hour_df.loc[active_hour_df[metric_key].idxmax()]
hub_share = float(st_agg[st_agg["is_interchange"]]["total_inflow"].sum() / st_agg["total_inflow"].sum() * 100)

kpis = st.columns(5)
kpis[0].metric("Mapped Stations", f"{catalog['stationID'].nunique():,}", f"{len(edges):,} track segments", delta_color="off")
kpis[1].metric("Lines & Hubs", f"{len(LINE_ORDER)} lines", f"{int(catalog['is_interchange'].sum())} interchange hubs", delta_color="off")
kpis[2].metric(f"Peak at {hour:02d}:00", busiest_row["name"], f"{busiest_row[metric_key]:,.1f}", delta_color="off")
kpis[3].metric(f"Median ({hour:02d}:00)", f"{active_hour_df[metric_key].median():,.1f}", metric_label, delta_color="off")
kpis[4].metric("Hub Traffic Share", f"{hub_share:.1f}%", "Entries at 57 hubs", delta_color="off")

# ---- Main Interactive Map + Station Details Panel ----
map_col, detail_col = st.columns([2.25, 1], gap="medium")
map_style_str = "carto-darkmatter" if map_theme == "Dark" else "carto-positron"
color_max = 100.0 if metric_key == "commuting_share" else max(float(hourly[metric_key].max()), 1.0)
color_scale = [[0.0, METRO_BLUE], [0.55, CYAN], [1.0, METRO_RED]]

with map_col:
    if animate:
        anim_df = hourly[active_mask].sort_values(["hour", "station"]).copy()
        if anim_df.empty:
            anim_df = hourly.sort_values(["hour", "station"]).copy()
        fig = px.scatter_map(
            anim_df,
            lat="lat",
            lon="lon",
            size=metric_key,
            color=metric_key,
            animation_frame="hour",
            animation_group="station",
            hover_name="name",
            hover_data={"lat": False, "lon": False, "station": True, "line_label": True, metric_key: ":.1f"},
            size_max=19,
            color_continuous_scale=color_scale,
            range_color=[0.0, color_max],
            map_style=map_style_str,
            center={"lat": float(catalog["lat"].mean()), "lon": float(catalog["lon"].mean())},
            zoom=10.2,
            title=f"Animated {day_type.lower()} demand ({metric_label})",
        )
        if show_edges and not edges.empty:
            elats, elons = [], []
            for e in edges.itertuples():
                elats.extend([e.u_lat, e.v_lat, None])
                elons.extend([e.u_lon, e.v_lon, None])
            fig.add_trace(
                go.Scattermap(
                    lat=elats,
                    lon=elons,
                    mode="lines",
                    line=dict(width=1.2, color="rgba(167,176,188,0.35)"),
                    hoverinfo="skip",
                    showlegend=False,
                )
            )
    else:
        fig = go.Figure()
        if show_edges and not edges.empty:
            dim_lats, dim_lons, hi_lats, hi_lons = [], [], [], []
            for e in edges.itertuples():
                is_hi = (not sel_lines) or (e.line_label in sel_lines)
                tl, tn = (hi_lats, hi_lons) if is_hi else (dim_lats, dim_lons)
                tl.extend([e.u_lat, e.v_lat, None])
                tn.extend([e.u_lon, e.v_lon, None])
            if dim_lats:
                fig.add_trace(
                    go.Scattermap(
                        lat=dim_lats, lon=dim_lons, mode="lines",
                        line=dict(width=1.1, color="rgba(140,152,168,0.28)"),
                        hoverinfo="skip", showlegend=False,
                    )
                )
            if hi_lats:
                fig.add_trace(
                    go.Scattermap(
                        lat=hi_lats, lon=hi_lons, mode="lines",
                        line=dict(width=2.0 if sel_lines else 1.4, color="rgba(57,185,206,0.55)" if map_theme == "Dark" else "rgba(40,120,200,0.45)"),
                        hoverinfo="skip", showlegend=False,
                    )
                )

        inactive_df = current_hour_df[~current_hour_df["station"].isin(set(active_hour_df["station"]))]
        if not inactive_df.empty:
            fig.add_trace(
                go.Scattermap(
                    lat=inactive_df["lat"], lon=inactive_df["lon"], mode="markers",
                    marker=dict(size=5, color="#738092", opacity=0.4),
                    text=inactive_df["name"], hovertemplate="%{text}<extra>Filtered out</extra>", showlegend=False,
                )
            )

        sizes = np.clip(np.sqrt(active_hour_df[metric_key].fillna(1)) * 0.72, 5, 22)
        fig.add_trace(
            go.Scattermap(
                lat=active_hour_df["lat"],
                lon=active_hour_df["lon"],
                mode="markers",
                marker=dict(
                    size=sizes,
                    color=active_hour_df[metric_key],
                    colorscale=color_scale,
                    cmin=0.0,
                    cmax=color_max,
                    opacity=0.92,
                    colorbar=dict(title=dict(text=metric_label, font=dict(size=10)), thickness=12, len=0.72),
                ),
                customdata=np.stack(
                    [active_hour_df["name"], active_hour_df["station"], active_hour_df["line_label"], active_hour_df["connected_lines_str"], active_hour_df[metric_key]],
                    axis=-1,
                ),
                hovertemplate=(
                    "<b>%{customdata[0]}</b> (ID %{customdata[1]})<br>"
                    "%{customdata[2]} · %{customdata[3]}<br>"
                    f"{metric_label}: " + "%{customdata[4]:.1f}<extra></extra>"
                ),
                showlegend=False,
            )
        )
        if pinned_ids:
            pin_df = current_hour_df[current_hour_df["station"].isin(pinned_ids)]
            if not pin_df.empty:
                fig.add_trace(
                    go.Scattermap(
                        lat=pin_df["lat"], lon=pin_df["lon"], mode="markers",
                        marker=dict(size=20, color=SIGNAL_ORANGE, opacity=0.95),
                        text=pin_df["name"], hovertemplate="Pinned: %{text}<extra></extra>", showlegend=False,
                    )
                )
                c_lat, c_lon = float(pin_df["lat"].mean()), float(pin_df["lon"].mean())
                zoom_v = 12.0 if len(pin_df) == 1 else 10.8
            else:
                c_lat, c_lon, zoom_v = float(catalog["lat"].mean()), float(catalog["lon"].mean()), 10.2
        else:
            c_lat, c_lon, zoom_v = float(catalog["lat"].mean()), float(catalog["lon"].mean()), 10.2

        fig.update_layout(
            title=f"{day_type} network at {hour:02d}:00 — peak: {busiest_row['name']} ({busiest_row[metric_key]:,.1f})",
            map=dict(style=map_style_str, center=dict(lat=c_lat, lon=c_lon), zoom=zoom_v),
        )

    fig.update_layout(margin=dict(l=0, r=0, t=48 if not animate else 54, b=0))
    map_event = st.plotly_chart(style_chart(fig, height=560), width="stretch", on_select="rerun", key="ne_map_chart")

# Allow clicking directly on a map station or picking from pinned stations
clicked_sid = None
if map_event and getattr(map_event, "selection", None) and map_event.selection.get("points"):
    pt = map_event.selection["points"][0]
    cd = pt.get("customdata")
    if cd and len(cd) >= 2:
        clicked_sid = str(cd[1])

focus_sid = clicked_sid or (pinned_ids[0] if pinned_ids else str(busiest_row["station"]))
focus_agg = st_agg[st_agg["station"] == focus_sid]
focus_cat = catalog[catalog["stationID"] == focus_sid]

with detail_col:
    if not focus_agg.empty and not focus_cat.empty:
        fa = focus_agg.iloc[0]
        fc = focus_cat.iloc[0]
        nb_list = fc["neighbours"] if isinstance(fc["neighbours"], list) else []
        nb_names = [
            catalog.loc[catalog["stationID"] == nb, "name"].iloc[0]
            for nb in nb_list
            if nb in set(catalog["stationID"])
        ]
        hr_val = active_hour_df.loc[active_hour_df["station"] == focus_sid, metric_key]
        hr_display = f"{float(hr_val.iloc[0]):,.1f}" if not hr_val.empty else "—"
        st.markdown(
            f"""
            <div class="station-dossier">
                <div style="font-family:'IBM Plex Mono',monospace;font-size:0.66rem;color:#39B9CE;text-transform:uppercase;letter-spacing:0.08em;margin-bottom:0.35rem;">
                    {'Selected Station' if (clicked_sid or pinned_ids) else f'Top Station at {hour:02d}:00'}
                </div>
                <span class="badge">ID {html.escape(focus_sid)}</span>
                <span class="badge">{html.escape(str(fc['line_label']))}</span>
                <h4 style="margin-top:0.55rem;">{html.escape(str(fc['name']))}</h4>
                <p style="color:#A7B0BC;font-size:0.79rem;margin-bottom:0.75rem;">
                    Lat {fc['lat']:.4f}, Lon {fc['lon']:.4f} · Degree {int(fc['degree'])} · Lines: {html.escape(str(fc['connected_lines_str']))}
                </p>
                <div style="display:grid;grid-template-columns:1fr 1fr;gap:0.6rem;font-family:'IBM Plex Mono',monospace;font-size:0.77rem;">
                    <div><span style="color:#A7B0BC;">At {hour:02d}:00</span><br><strong>{hr_display}</strong></div>
                    <div><span style="color:#A7B0BC;">Total Inflow</span><br><strong>{int(fa['total_inflow']):,}</strong></div>
                    <div><span style="color:#A7B0BC;">Mean / 10m</span><br><strong>{fa['mean_inflow']:.1f}</strong></div>
                    <div><span style="color:#A7B0BC;">Peak Hour</span><br><strong>{int(fa['peak_hour']):02d}:00</strong></div>
                    <div><span style="color:#A7B0BC;">Workday Avg</span><br><strong>{fa['Workday']:.1f}</strong></div>
                    <div><span style="color:#A7B0BC;">Commute %</span><br><strong>{fa.get('commute_share_pct', 0):.1f}%</strong></div>
                </div>
                <div style="margin-top:0.8rem;padding-top:0.65rem;border-top:1px solid #263954;font-size:0.77rem;color:#C7D0DC;">
                    <strong>Connected Neighbours ({len(nb_names)}):</strong><br>
                    {', '.join(html.escape(n) for n in nb_names) if nb_names else 'None recorded'}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Analyze in Station Intelligence →", type="primary", width="stretch", key="ne_go_si"):
            st.session_state["si_selected_station"] = focus_sid
            st.switch_page("pages/10_Station_Intelligence.py")

    st.markdown("##### Top 10 Stations at Selected Hour")
    top10 = active_hour_df.nlargest(10, metric_key)[["name", "line_label", metric_key]].copy()
    top10[metric_key] = top10[metric_key].round(1)
    st.dataframe(
        top10.rename(columns={"name": "Station", "line_label": "Line / Tier", metric_key: metric_label}),
        hide_index=True,
        width="stretch",
        height=290,
    )

# ---- Network Analytics Section ----
st.subheader("Network Structure & Line Distribution")
na1, na2 = st.columns(2, gap="medium")

with na1:
    stn_per_line = catalog.groupby("line_label", observed=True)["stationID"].count().reset_index(name="stations")
    stn_per_line = stn_per_line.sort_values("stations", ascending=True)
    fig_spl = go.Figure(
        go.Bar(
            x=stn_per_line["stations"],
            y=stn_per_line["line_label"],
            orientation="h",
            marker_color=[line_color(lbl) for lbl in stn_per_line["line_label"]],
            text=stn_per_line["stations"],
            textposition="outside",
            hovertemplate="%{y}: %{x} stations<extra></extra>",
            showlegend=False,
        )
    )
    fig_spl.update_layout(
        title="Station count by line code and interchange tier",
        xaxis_title="Number of stations",
        yaxis_title="",
        xaxis=dict(range=[0, stn_per_line["stations"].max() * 1.18]),
    )
    st.plotly_chart(style_chart(fig_spl, height=430), width="stretch")

with na2:
    line_traffic = (
        st_agg.groupby("line_label", observed=True)["total_inflow"]
        .sum()
        .reset_index()
        .sort_values("total_inflow", ascending=True)
    )
    fig_lt = go.Figure(
        go.Bar(
            x=line_traffic["total_inflow"] / 1_000_000,
            y=line_traffic["line_label"],
            orientation="h",
            marker_color=[line_color(lbl) for lbl in line_traffic["line_label"]],
            text=[f"{v / 1e6:.1f}M" for v in line_traffic["total_inflow"]],
            textposition="outside",
            hovertemplate="%{y}: %{x:.2f}M entries<extra></extra>",
            showlegend=False,
        )
    )
    fig_lt.update_layout(
        title="Cumulative entries by line (single-line) vs interchange hubs",
        xaxis_title="Total passenger entries (millions)",
        yaxis_title="",
        xaxis=dict(range=[0, (line_traffic["total_inflow"].max() / 1e6) * 1.2]),
    )
    st.plotly_chart(style_chart(fig_lt, height=430), width="stretch")

insight_callout(
    f"<strong>57 interchange hubs generate {hub_share:.1f}% of all metro entries</strong> despite accounting for only "
    f"{catalog['is_interchange'].mean() * 100:.1f}% of stations (302 total). "
    f"Interchange hubs average <strong>{st_agg[st_agg['is_interchange']]['mean_inflow'].mean():.1f}</strong> entries per 10-minute interval "
    f"compared to <strong>{st_agg[~st_agg['is_interchange']]['mean_inflow'].mean():.1f}</strong> at single-line stations.",
    label="WHAT DOES THIS DATA TELL US?",
    tone="cyan",
)

page_footer(flow)
