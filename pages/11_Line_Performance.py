import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from components.nav import render_top_nav
from src.data_hub import (
    LINE_ORDER,
    get_flow_data,
    get_station_aggregates,
    get_station_catalog,
    line_color,
)
from styles import (
    METRO_BLUE,
    apply_styles,
    insight_callout,
    page_footer,
    page_header,
    style_chart,
)

apply_styles()
render_top_nav("line", breadcrumb_group="Observatory", breadcrumb_page="Line Performance")
page_header(
    "Metro Line Performance",
    "Corridor-level traffic comparison, station contribution, peak-hour concentration, and hourly heatmaps.",
    eyebrow="Observatory · Corridor Analytics",
)

flow = get_flow_data()
catalog = get_station_catalog()
st_agg = get_station_aggregates()

st_to_line = dict(zip(catalog["stationID"], catalog["line_label"]))
flow_line = flow["station"].map(st_to_line).fillna("Unmapped")
line_options = [f"Line {n}" for n in LINE_ORDER] + ["Interchange Hub"]

st.info(
    "Data-accuracy note: MetroFlow encodes single-line membership directly in `stationID // 100` for stations < 2000 "
    "(14 lines: Lines 1–13 & 16). The 57 stations with `stationID ≥ 2000` are multi-line interchange hubs whose turnstile counts "
    "cannot be split per individual line, so they are grouped transparently as **Interchange Hub**."
)

tab_single, tab_compare = st.tabs(["Single-Line Deep Dive", "Multi-Line Comparison Mode"])

with tab_single:
    c_sel1, c_sel2, c_sel3 = st.columns([1.3, 1.1, 0.9], vertical_alignment="bottom")
    with c_sel1:
        picked_line = st.selectbox("Select metro line or hub tier", line_options, index=0, key="lp_single_line")
    with c_sel2:
        sched = st.radio("Schedule filter", ["All days", "Workday", "Non-workday"], horizontal=True, key="lp_sched")

    line_stations = st_agg[st_agg["line_label"] == picked_line].sort_values("total_inflow", ascending=False).copy()
    sub_flow = flow[flow_line == picked_line]
    if sched != "All days":
        sub_flow = sub_flow[sub_flow["day_type"] == sched]

    line_daily = sub_flow.groupby(["date", "day_type"], observed=True)["inflow"].sum().reset_index().sort_values("date")
    with c_sel3:
        st.download_button(
            "Download Line Daily CSV",
            data=line_daily.to_csv(index=False).encode("utf-8"),
            file_name=f"metro_shanghai_{picked_line.replace(' ', '_').lower()}.csv",
            mime="text/csv",
            width="stretch",
        )

    if sub_flow.empty or line_stations.empty:
        st.warning("No observations available for this line selection.")
    else:
        tot_line_in = int(sub_flow["inflow"].sum())
        avg_stn_in = float(sub_flow["inflow"].mean())
        hr_sum = sub_flow.groupby("hour", observed=True)["inflow"].sum()
        pk_hr = int(hr_sum.idxmax())
        top_stn = line_stations.iloc[0]
        top_share = float(top_stn["total_inflow"] / line_stations["total_inflow"].sum() * 100)
        l_col = line_color(picked_line)

        k = st.columns(5)
        k[0].metric("Stations in Scope", f"{len(line_stations):,}")
        k[1].metric("Total Entries", f"{tot_line_in / 1_000_000:.2f}M")
        k[2].metric("Mean / Stn / 10m", f"{avg_stn_in:.1f}")
        k[3].metric("Peak Hour", f"{pk_hr:02d}:00", f"{hr_sum.max() / hr_sum.sum() * 100:.1f}% of volume", delta_color="off")
        k[4].metric("Top Station", top_stn["name"], f"{top_share:.1f}% of line total", delta_color="off")

        g1, g2 = st.columns([1.15, 1], gap="medium")
        with g1:
            # Station contribution to line traffic
            show_stns = line_stations.head(20).sort_values("total_inflow", ascending=True)
            fig_contrib = go.Figure(
                go.Bar(
                    x=show_stns["total_inflow"] / 1_000_000,
                    y=show_stns["name"],
                    orientation="h",
                    marker_color=l_col,
                    hovertemplate="%{y}<br>%{x:.2f}M entries<extra></extra>",
                    showlegend=False,
                )
            )
            fig_contrib.update_layout(
                title=f"{picked_line}: station contribution to line traffic (top {len(show_stns)})",
                xaxis_title="Total entries (millions)",
                yaxis_title="",
            )
            st.plotly_chart(style_chart(fig_contrib, height=440), width="stretch")

        with g2:
            # Daily trend
            fig_l_tr = go.Figure(
                go.Scatter(
                    x=line_daily["date"], y=line_daily["inflow"], mode="lines",
                    line=dict(color=l_col, width=2.2), fill="tozeroy", fillcolor="rgba(40,120,200,0.07)",
                    hovertemplate="%{x|%d %b %Y}<br>%{y:,.0f} entries<extra></extra>",
                    showlegend=False,
                )
            )
            fig_l_tr.update_layout(title=f"{picked_line}: daily entry trend ({sched})", xaxis_title="Date", yaxis_title="Passengers / day")
            st.plotly_chart(style_chart(fig_l_tr, height=220), width="stretch")

            # Hourly line pattern
            hr_l = sub_flow.groupby(["date", "hour", "day_type"], observed=True)["inflow"].sum().groupby(["hour", "day_type"], observed=True).mean().reset_index()
            fig_l_hr = px.line(
                hr_l, x="hour", y="inflow", color="day_type", markers=True,
                color_discrete_map={"Workday": l_col, "Non-workday": "#6C7888"},
                labels={"hour": "Hour of day", "inflow": "Avg entries / hr", "day_type": ""},
                title=f"{picked_line}: average hourly curve",
            )
            fig_l_hr.update_xaxes(tickmode="linear", dtick=3)
            st.plotly_chart(style_chart(fig_l_hr, height=212), width="stretch")

        # Station x Hour Heatmap for selected line
        st_name_map = dict(zip(catalog["stationID"], catalog["name"]))
        top_ids = line_stations.head(20)["station"].tolist()
        hm_df = sub_flow[sub_flow["station"].isin(top_ids)].groupby(["station", "hour"], observed=True)["inflow"].mean().unstack(fill_value=0)
        hm_df.index = [st_name_map.get(s, s) for s in hm_df.index]
        hm_df = hm_df.loc[hm_df.sum(axis=1).sort_values(ascending=False).index]
        fig_hm = px.imshow(
            hm_df, aspect="auto",
            color_continuous_scale=["#F5F6F3", "#9EDCE8", l_col, "#101B2D"],
            labels={"x": "Hour of day", "y": "Station", "color": "Mean / 10m"},
            title=f"{picked_line}: station × hour mean inflow intensity",
        )
        fig_hm.update_xaxes(tickmode="linear", dtick=2)
        st.plotly_chart(style_chart(fig_hm, height=max(320, 22 * len(hm_df) + 100)), width="stretch")

        insight_callout(
            f"On <strong>{picked_line}</strong>, the single busiest station (<strong>{top_stn['name']}</strong>) contributes "
            f"<strong>{top_share:.1f}%</strong> of corridor volume, and system demand peaks at <strong>{pk_hr:02d}:00</strong>.",
            label="WHAT DOES THIS DATA TELL US?",
            tone="blue",
        )

with tab_compare:
    cmp_lines = st.multiselect(
        "Select lines to compare (authentic Shanghai Metro line colours preserved)",
        line_options,
        default=["Line 1", "Line 2", "Line 8", "Line 9", "Line 11"],
        key="lp_cmp_lines",
    )
    if not cmp_lines:
        st.info("Select at least one line above to compare corridor metrics.")
    else:
        cmp_mask = flow_line.isin(cmp_lines)
        cmp_sub = flow[cmp_mask].assign(line_label=flow_line[cmp_mask])
        color_map = {lbl: line_color(lbl) for lbl in cmp_lines}

        summary = (
            st_agg[st_agg["line_label"].isin(cmp_lines)]
            .groupby("line_label", observed=True)
            .agg(
                stations=("station", "count"),
                total_inflow=("total_inflow", "sum"),
                mean_per_station_10m=("mean_inflow", "mean"),
                p95_station=("p95_inflow", "mean"),
            )
            .reset_index()
            .sort_values("total_inflow", ascending=False)
        )

        c1, c2 = st.columns(2, gap="medium")
        with c1:
            s_asc = summary.sort_values("total_inflow", ascending=True)
            fig_c1 = go.Figure(
                go.Bar(
                    x=s_asc["total_inflow"] / 1_000_000, y=s_asc["line_label"], orientation="h",
                    marker_color=[color_map[l] for l in s_asc["line_label"]],
                    hovertemplate="%{y}: %{x:.2f}M entries<extra></extra>", showlegend=False,
                )
            )
            fig_c1.update_layout(title="Total entries across selected lines", xaxis_title="Entries (millions)", yaxis_title="")
            st.plotly_chart(style_chart(fig_c1, height=340), width="stretch")

        with c2:
            s_m = summary.sort_values("mean_per_station_10m", ascending=True)
            fig_c2 = go.Figure(
                go.Bar(
                    x=s_m["mean_per_station_10m"], y=s_m["line_label"], orientation="h",
                    marker_color=[color_map[l] for l in s_m["line_label"]],
                    hovertemplate="%{y}: %{x:.1f} / stn / 10m<extra></extra>", showlegend=False,
                )
            )
            fig_c2.update_layout(title="Mean station intensity (entries / station / 10 min)", xaxis_title="Mean entries / stn / 10m", yaxis_title="")
            st.plotly_chart(style_chart(fig_c2, height=340), width="stretch")

        # Daily comparative trend
        daily_cmp = cmp_sub.groupby(["date", "line_label"], observed=True)["inflow"].sum().reset_index()
        fig_ltr = px.line(
            daily_cmp, x="date", y="inflow", color="line_label",
            color_discrete_map=color_map,
            labels={"date": "Date", "inflow": "Daily entries", "line_label": "Line"},
            title="Daily corridor ridership comparison",
        )
        st.plotly_chart(style_chart(fig_ltr, height=360), width="stretch")

        # Distribution across stations within each line
        fig_box = px.box(
            st_agg[st_agg["line_label"].isin(cmp_lines)],
            x="line_label", y="mean_inflow", color="line_label", points="all",
            color_discrete_map=color_map,
            labels={"line_label": "", "mean_inflow": "Station mean inflow / 10 min"},
            title="Station-level traffic dispersion within each line",
        )
        fig_box.update_layout(showlegend=False)
        st.plotly_chart(style_chart(fig_box, height=350), width="stretch")

page_footer(flow)
