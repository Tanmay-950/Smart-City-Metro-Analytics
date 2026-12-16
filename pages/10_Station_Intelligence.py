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
from src.data_hub import get_flow_data, get_station_aggregates, get_station_catalog
from styles import (
    CHART_PALETTE,
    CYAN,
    METRO_BLUE,
    METRO_RED,
    SIGNAL_ORANGE,
    SUCCESS_GREEN,
    apply_styles,
    insight_callout,
    page_footer,
    page_header,
    style_chart,
)

apply_styles()
render_top_nav("station", breadcrumb_group="Observatory", breadcrumb_page="Station Intelligence")
page_header(
    "Station Intelligence",
    "Searchable station dossiers, hourly entry-exit rhythms, historical trends, and multi-station comparisons.",
    eyebrow="Observatory · Station-Level Telemetry",
)

flow = get_flow_data()
catalog = get_station_catalog()
st_agg = get_station_aggregates().sort_values("total_inflow", ascending=False).reset_index(drop=True)

station_options = st_agg["station"].tolist()
name_map = dict(zip(st_agg["station"], st_agg["name"]))
line_map = dict(zip(st_agg["station"], st_agg["line_label"]))

default_sid = st.session_state.get("si_selected_station", station_options[0])
if default_sid not in station_options:
    default_sid = station_options[0]

mode_tab1, mode_tab2 = st.tabs(["Single Station Dossier", "Multi-Station Comparison Mode"])

with mode_tab1:
    sel_col1, sel_col2, sel_col3 = st.columns([1.8, 1.0, 0.9], vertical_alignment="bottom")
    with sel_col1:
        sid = st.selectbox(
            "Search station by name or ID",
            station_options,
            index=station_options.index(default_sid),
            format_func=lambda s: f"{name_map.get(s, 'Station')} — {line_map.get(s, '')} (ID {s})",
            key="si_station_pick",
        )
        st.session_state["si_selected_station"] = sid
    with sel_col2:
        sched = st.radio("Schedule view", ["Both", "Workday", "Non-workday"], horizontal=True, key="si_sched")

    s_row = st_agg[st_agg["station"] == sid].iloc[0]
    rank_idx = int(st_agg.index[st_agg["station"] == sid][0]) + 1
    cat_match = catalog[catalog["stationID"] == sid]
    coords_str = (
        f"Lat {cat_match.iloc[0]['lat']:.4f}, Lon {cat_match.iloc[0]['lon']:.4f}"
        if not cat_match.empty
        else "Coordinates unavailable in stationInfo.csv"
    )
    conn_str = cat_match.iloc[0]["connected_lines_str"] if not cat_match.empty else "Unavailable"

    st_df = flow[flow["station"] == sid].copy()
    if sched != "Both":
        st_df = st_df[st_df["day_type"] == sched]

    daily_st = st_df.groupby(["date", "day_type"], observed=True).agg(
        inflow=("inflow", "sum"),
        outflow=("outflow", "sum") if "outflow" in st_df.columns else ("inflow", "count"),
    ).reset_index().sort_values("date")

    with sel_col3:
        st.download_button(
            "Export Station Daily CSV",
            data=daily_st.to_csv(index=False).encode("utf-8"),
            file_name=f"station_{sid}_{name_map.get(sid, 'data').replace(' ', '_')}.csv",
            mime="text/csv",
            width="stretch",
        )

    # Dossier Banner
    st.markdown(
        f"""
        <div class="station-dossier" style="margin:0.5rem 0 1rem;">
            <span class="badge">ID {html.escape(sid)}</span>
            <span class="badge">{html.escape(str(s_row['line_label']))}</span>
            <span class="badge">Network Rank #{rank_idx} / {len(st_agg)}</span>
            <h4 style="margin-top:0.55rem;font-size:1.35rem;">{html.escape(str(s_row['name']))}</h4>
            <p style="color:#A7B0BC;font-size:0.83rem;margin:0;">
                {html.escape(coords_str)} · Connected lines: {html.escape(str(conn_str))} ·
                {'Multi-line interchange hub (counts combine all lines at this station)' if s_row['is_interchange'] else 'Single-line station'}
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    k = st.columns(5)
    k[0].metric("Total Inflow", f"{int(st_df['inflow'].sum()):,}")
    k[1].metric("Total Outflow" if "outflow" in st_df.columns else "Intervals", f"{int(st_df['outflow'].sum()):,}" if "outflow" in st_df.columns else f"{len(st_df):,}")
    k[2].metric("Mean / 10 min", f"{st_df['inflow'].mean():.1f}", f"Network avg {st_agg['mean_inflow'].mean():.1f}", delta_color="off")
    k[3].metric("Peak 10-Min Inflow", f"{int(st_df['inflow'].max()):,}", f"Peak hour {int(s_row['peak_hour']):02d}:00", delta_color="off")
    k[4].metric("95th Pct / 10 min", f"{st_df['inflow'].quantile(0.95):.0f}", f"Commuting {s_row.get('commute_share_pct', 0):.1f}%", delta_color="off")

    c1, c2 = st.columns(2, gap="medium")
    with c1:
        # Hourly pattern (Inflow vs Outflow, Workday vs Non-workday)
        hr_grp = flow[flow["station"] == sid].groupby(["hour", "day_type"], observed=True)["inflow"].mean().reset_index()
        fig_hr = px.line(
            hr_grp, x="hour", y="inflow", color="day_type", markers=True,
            color_discrete_map={"Workday": METRO_RED, "Non-workday": METRO_BLUE},
            labels={"hour": "Hour of day", "inflow": "Mean entries / 10 min", "day_type": ""},
            title=f"{s_row['name']}: hourly entry curve (Workday vs Non-workday)",
        )
        if "outflow" in st_df.columns and sched == "Both":
            hr_out = flow[flow["station"] == sid].groupby("hour", observed=True)["outflow"].mean().reset_index()
            fig_hr.add_scatter(
                x=hr_out["hour"], y=hr_out["outflow"], mode="lines", name="All-day exits (mean)",
                line=dict(color=CYAN, width=2, dash="dot"),
            )
        fig_hr.update_xaxes(tickmode="linear", dtick=2)
        st.plotly_chart(style_chart(fig_hr, height=370), width="stretch")

    with c2:
        # Historical daily trend
        fig_tr = go.Figure()
        fig_tr.add_scatter(
            x=daily_st["date"], y=daily_st["inflow"], mode="lines", name="Daily entries",
            line=dict(color=METRO_BLUE, width=2.0), fill="tozeroy", fillcolor="rgba(40,120,200,0.08)",
            hovertemplate="%{x|%d %b %Y}<br>%{y:,.0f} entries<extra></extra>",
        )
        if "outflow" in st_df.columns:
            fig_tr.add_scatter(
                x=daily_st["date"], y=daily_st["outflow"], mode="lines", name="Daily exits",
                line=dict(color=SUCCESS_GREEN, width=1.6),
                hovertemplate="%{x|%d %b %Y}<br>%{y:,.0f} exits<extra></extra>",
            )
        fig_tr.update_layout(title=f"{s_row['name']}: daily historical trend", xaxis_title="Date", yaxis_title="Passengers / day")
        st.plotly_chart(style_chart(fig_tr, height=370), width="stretch")

    # Purpose & peer comparison
    b1, b2 = st.columns([1, 1.5], gap="medium")
    with b1:
        if {"c_in", "hbo_in", "nhb_in"}.issubset(st_df.columns):
            p_vals = [float(st_df["c_in"].sum()), float(st_df["hbo_in"].sum()), float(st_df["nhb_in"].sum())]
            fig_p = go.Figure(
                go.Pie(
                    labels=["Commuting", "Home-Based Other", "Non-Home-Based"],
                    values=p_vals,
                    hole=0.52,
                    marker=dict(colors=[METRO_RED, METRO_BLUE, SUCCESS_GREEN]),
                    textinfo="label+percent",
                )
            )
            fig_p.update_layout(title="Trip-purpose share at station", showlegend=False)
            st.plotly_chart(style_chart(fig_p, height=320), width="stretch")
    with b2:
        # Nearest peers by total volume in same line/tier
        peers = st_agg[st_agg["line_label"] == s_row["line_label"]].copy()
        peers["diff"] = (peers["total_inflow"] - s_row["total_inflow"]).abs()
        peer_slice = peers.nsmallest(8, "diff").sort_values("total_inflow", ascending=True)
        fig_peer = go.Figure(
            go.Bar(
                x=peer_slice["total_inflow"] / 1_000_000, y=peer_slice["name"], orientation="h",
                marker_color=[SIGNAL_ORANGE if s == sid else METRO_BLUE for s in peer_slice["station"]],
                hovertemplate="%{y}: %{x:.2f}M entries<extra></extra>", showlegend=False,
            )
        )
        fig_peer.update_layout(
            title=f"Comparison with closest-volume peers in {s_row['line_label']}",
            xaxis_title="Total entries (millions)",
            yaxis_title="",
        )
        st.plotly_chart(style_chart(fig_peer, height=320), width="stretch")

    wd_ratio = s_row["Workday"] / s_row["Non-workday"] if s_row["Non-workday"] else float("nan")
    insight_callout(
        f"<strong>{s_row['name']}</strong> ranks <strong>#{rank_idx}</strong> out of {len(st_agg)} stations, peaking at "
        f"<strong>{int(s_row['peak_hour']):02d}:00</strong>. "
        + (f"Workday average traffic is <strong>{wd_ratio:.2f}×</strong> non-workday traffic. " if pd.notna(wd_ratio) else "")
        + ("Because this station is an interchange hub, counts reflect aggregated entries across all intersecting lines."
           if s_row["is_interchange"] else f"It belongs to {s_row['line_label']}."),
        label="WHAT DOES THIS DATA TELL US?",
        tone="cyan",
    )

with mode_tab2:
    default_cmp = st_agg["station"].head(3).tolist()
    cmp_stations = st.multiselect(
        "Select 2 to 6 stations to compare",
        station_options,
        default=default_cmp,
        max_selections=6,
        format_func=lambda s: f"{name_map.get(s, 'Station')} — {line_map.get(s, '')} ({s})",
        key="si_cmp_pick",
    )

    if len(cmp_stations) < 2:
        st.info("Select at least two stations above to unlock side-by-side comparison charts.")
    else:
        cmp_meta = st_agg[st_agg["station"].isin(cmp_stations)].copy()
        has_mix = cmp_meta["is_interchange"].any() and (~cmp_meta["is_interchange"]).any()
        if has_mix:
            st.warning(
                "Fair-comparison note: Your selection mixes multi-line interchange hubs (stationID ≥ 2000) with single-line stations. "
                "Interchange hubs naturally carry higher aggregate volumes because multiple lines converge at the same gate array."
            )

        tbl_cols = ["station", "name", "line_label", "total_inflow", "mean_inflow", "p95_inflow", "max_inflow", "peak_hour"]
        show_cmp = cmp_meta[tbl_cols].copy()
        show_cmp["mean_inflow"] = show_cmp["mean_inflow"].round(1)
        show_cmp["p95_inflow"] = show_cmp["p95_inflow"].round(0)
        show_cmp["peak_hour"] = show_cmp["peak_hour"].apply(lambda h: f"{int(h):02d}:00")
        st.dataframe(
            show_cmp.rename(
                columns={
                    "station": "ID", "name": "Station", "line_label": "Line / Tier",
                    "total_inflow": "Total Entries", "mean_inflow": "Mean / 10m",
                    "p95_inflow": "P95 / 10m", "max_inflow": "Max / 10m", "peak_hour": "Peak Hour",
                }
            ),
            hide_index=True,
            width="stretch",
        )

        cmp_flow = flow[flow["station"].isin(cmp_stations)].copy()
        cmp_flow["Station"] = cmp_flow["station"].map(name_map)

        m1, m2 = st.columns(2, gap="medium")
        with m1:
            fig_tot = px.bar(
                cmp_meta.sort_values("total_inflow", ascending=True),
                x="total_inflow", y="name", orientation="h", color="line_label",
                labels={"total_inflow": "Total passenger entries", "name": "", "line_label": "Line / Tier"},
                title="Total passenger volume comparison",
            )
            st.plotly_chart(style_chart(fig_tot, height=340), width="stretch")

        with m2:
            hr_cmp = cmp_flow.groupby(["Station", "hour"], observed=True)["inflow"].mean().reset_index()
            fig_hcmp = px.line(
                hr_cmp, x="hour", y="inflow", color="Station", markers=True,
                color_discrete_sequence=CHART_PALETTE,
                labels={"hour": "Hour of day", "inflow": "Mean entries / 10 min"},
                title="Hourly inflow signature comparison",
            )
            fig_hcmp.update_xaxes(tickmode="linear", dtick=2)
            st.plotly_chart(style_chart(fig_hcmp, height=340), width="stretch")

        # Traffic distribution comparison (daily box plot for exact un-sampled distribution)
        daily_cmp = cmp_flow.groupby(["Station", "date"], observed=True)["inflow"].sum().reset_index()
        fig_dist = px.box(
            daily_cmp, x="Station", y="inflow", color="Station", points="all",
            color_discrete_sequence=CHART_PALETTE,
            labels={"inflow": "Daily entries", "Station": ""},
            title="Daily passenger volume distribution across compared stations",
        )
        fig_dist.update_layout(showlegend=False)
        st.plotly_chart(style_chart(fig_dist, height=350), width="stretch")

page_footer(flow)
