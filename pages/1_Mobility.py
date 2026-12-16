import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from components.nav import (
    init_global_filters,
    render_active_filter_bar,
    render_top_nav,
    reset_global_filters,
)
from src.data_hub import (
    LINE_ORDER,
    filter_flow,
    get_flow_data,
    get_station_catalog,
    line_color,
)
from styles import (
    CYAN,
    METRO_BLUE,
    METRO_RED,
    SIGNAL_ORANGE,
    SUCCESS_GREEN,
    apply_styles,
    empty_state,
    insight_callout,
    page_footer,
    page_header,
    style_chart,
)

apply_styles()
render_top_nav("passenger", breadcrumb_group="Observatory", breadcrumb_page="Passenger Analytics")
page_header(
    "Passenger Analytics",
    "Behavioural research suite across time, lines, peak periods, station distributions, and hourly activity.",
    eyebrow="Observatory · Behavioural Research",
)

flow = get_flow_data()
catalog = get_station_catalog()
d0, d1 = init_global_filters(flow)
h_min, h_max = int(flow["hour"].min()), int(flow["hour"].max())

line_options = [f"Line {n}" for n in LINE_ORDER] + ["Interchange Hub"]
station_map = dict(zip(catalog["stationID"], catalog["name"]))
all_stations = sorted(flow["station"].unique(), key=lambda s: station_map.get(s, s))

# ---- Interactive Global Filter Bar ----
with st.expander("Interactive Filters & Scope Controls", expanded=True):
    fc1, fc2, fc3, fc4, fc5 = st.columns([1.25, 1.15, 1.35, 0.95, 1.05], vertical_alignment="bottom")
    with fc1:
        date_rng = st.date_input("Date range", value=st.session_state["gf_date_range"], min_value=d0, max_value=d1, key="pa_dates")
    with fc2:
        sel_lines = st.multiselect("Metro lines / hub tier", line_options, default=st.session_state["gf_lines"], key="pa_lines", placeholder="All lines")
    with fc3:
        sel_stations = st.multiselect(
            "Specific stations",
            all_stations,
            default=st.session_state["gf_stations"],
            format_func=lambda s: f"{station_map.get(s, 'Station')} ({s})",
            key="pa_stations",
            placeholder="All stations",
        )
    with fc4:
        day_types = st.multiselect("Schedule", ["Workday", "Non-workday"], default=st.session_state["gf_day_types"], key="pa_days")
    with fc5:
        hr_rng = st.slider("Operating hours", h_min, h_max, value=st.session_state["gf_hour_range"], key="pa_hours")

    st.session_state["gf_date_range"] = date_rng if len(date_rng) == 2 else (d0, d1)
    st.session_state["gf_lines"] = sel_lines
    st.session_state["gf_stations"] = sel_stations
    st.session_state["gf_day_types"] = day_types if day_types else ["Workday", "Non-workday"]
    st.session_state["gf_hour_range"] = hr_rng

    b1, b2, _ = st.columns([0.8, 1.1, 4.0])
    with b1:
        if st.button("Reset Filters", width="stretch", key="pa_reset"):
            reset_global_filters(d0, d1, h_min, h_max)
            st.rerun()

df = filter_flow(
    flow,
    date_range=st.session_state["gf_date_range"],
    line_labels=sel_lines,
    stations=sel_stations,
    day_types=st.session_state["gf_day_types"],
    hour_range=hr_rng,
)

render_active_filter_bar(
    st.session_state["gf_date_range"],
    st.session_state["gf_day_types"],
    hr_rng,
    sel_lines,
    sel_stations,
    len(flow),
    len(df),
)

if df.empty:
    empty_state("No passenger intervals match the selected filter combination. Click Reset Filters to restore full coverage.")
    page_footer(flow)
    st.stop()

# Download filtered daily summary CSV cleanly without huge memory overhead
daily_export = df.groupby(["date", "day_type", "dow"], observed=True)["inflow"].agg(
    total_inflow="sum", mean_per_interval="mean", active_stations="nunique"
).reset_index()
with b2:
    st.download_button(
        "Download Daily CSV",
        data=daily_export.to_csv(index=False).encode("utf-8"),
        file_name="metro_shanghai_filtered_daily.csv",
        mime="text/csv",
        width="stretch",
    )

# ---- Passenger Overview KPIs ----
total_in = int(df["inflow"].sum())
total_out = int(df["outflow"].sum()) if "outflow" in df.columns else None
mean_in = float(df["inflow"].mean())
max_in = int(df["inflow"].max())
min_in = int(df["inflow"].min())
peak_row = df.loc[df["inflow"].idxmax()]
peak_stn_name = station_map.get(peak_row["station"], peak_row["station"])

k = st.columns(5)
k[0].metric("Total Passenger Entries", f"{total_in / 1_000_000:.2f}M" if total_in >= 1_000_000 else f"{total_in:,}")
k[1].metric("Average / 10 min", f"{mean_in:.1f}", f"Median {df['inflow'].median():.0f}", delta_color="off")
k[2].metric("Highest 10-Min Activity", f"{max_in:,}", f"{peak_stn_name} · {peak_row['timestamp']:%d %b %H:%M}", delta_color="off")
k[3].metric("Lowest 10-Min Activity", f"{min_in:,}", "per station interval", delta_color="off")
k[4].metric(
    "Total Exits" if total_out is not None else "Time Coverage",
    f"{total_out / 1_000_000:.2f}M" if total_out is not None and total_out >= 1_000_000 else (f"{total_out:,}" if total_out is not None else f"{daily_export['date'].nunique()} days"),
    f"{df['timestamp'].min():%d %b} – {df['timestamp'].max():%d %b %Y}",
    delta_color="off",
)

# ---- Visualisation Suite (9 Interactive Plotly Charts) ----
tab_ts, tab_dist, tab_comp = st.tabs([
    "1 · Time Series, Peak Bands & Hourly",
    "2 · Stations, Lines & Distribution",
    "3 · Station Comparison & Heatmap",
])

with tab_ts:
    # 1. Passenger traffic over time (switcher: Daily / Hourly, Line / Area)
    c_sw1, c_sw2, _ = st.columns([1, 1, 2.5])
    with c_sw1:
        ts_gran = st.radio("Aggregation", ["Daily", "Monthly"], horizontal=True, key="pa_ts_gran")
    with c_sw2:
        ts_type = st.radio("Chart style", ["Area", "Bar"], horizontal=True, key="pa_ts_style")

    if ts_gran == "Daily":
        ts_df = df.groupby(["date", "day_type"], observed=True)["inflow"].sum().reset_index().sort_values("date")
        x_col = "date"
    else:
        ts_df = df.groupby(["month"], observed=True)["inflow"].sum().reset_index().sort_values("month")
        ts_df["day_type"] = "All"
        x_col = "month"

    fig1 = go.Figure()
    if ts_type == "Area":
        if ts_gran == "Daily":
            fig1.add_scatter(
                x=ts_df["date"], y=ts_df["inflow"], mode="lines", name="Total entries",
                line=dict(color=METRO_BLUE, width=2.1), fill="tozeroy", fillcolor="rgba(40,120,200,0.09)",
                hovertemplate="%{x|%d %b %Y}<br>%{y:,.0f} entries<extra></extra>",
            )
        else:
            fig1.add_scatter(
                x=ts_df["month"], y=ts_df["inflow"], mode="lines+markers", name="Monthly entries",
                line=dict(color=METRO_BLUE, width=2.4), fill="tozeroy", fillcolor="rgba(40,120,200,0.09)",
                hovertemplate="%{x}<br>%{y:,.0f} entries<extra></extra>",
            )
    else:
        fig1.add_bar(
            x=ts_df[x_col], y=ts_df["inflow"],
            marker_color=METRO_BLUE,
            hovertemplate="%{x}<br>%{y:,.0f} entries<extra></extra>",
            showlegend=False,
        )
    fig1.update_layout(title=f"1. Passenger traffic over time ({ts_gran.lower()})", xaxis_title=ts_gran, yaxis_title="Passenger entries")
    st.plotly_chart(style_chart(fig1, height=340), width="stretch")

    # 4. Peak vs Off-Peak + 5. Hourly passenger distribution
    col_p, col_h = st.columns(2, gap="medium")
    with col_p:
        def _band(h):
            if 7 <= h <= 9:
                return "Morning Peak (07–09)"
            if 10 <= h <= 16:
                return "Midday (10–16)"
            if 17 <= h <= 19:
                return "Evening Peak (17–19)"
            return "Off-Peak (06, 20–22)"

        band_series = df["hour"].map(_band)
        band_agg = df.groupby([band_series, "day_type"], observed=True)["inflow"].mean().reset_index()
        band_agg.columns = ["band", "day_type", "mean_inflow"]
        band_order = ["Morning Peak (07–09)", "Midday (10–16)", "Evening Peak (17–19)", "Off-Peak (06, 20–22)"]
        fig4 = px.bar(
            band_agg, x="band", y="mean_inflow", color="day_type", barmode="group",
            category_orders={"band": band_order},
            color_discrete_map={"Workday": METRO_RED, "Non-workday": METRO_BLUE},
            labels={"band": "Time band", "mean_inflow": "Mean entries / 10 min", "day_type": ""},
            title="4. Peak vs off-peak mean station demand",
        )
        st.plotly_chart(style_chart(fig4, height=350), width="stretch")

    with col_h:
        hr_df = df.groupby(["date", "hour", "day_type"], observed=True)["inflow"].sum().groupby(["hour", "day_type"], observed=True).mean().reset_index()
        fig5 = px.line(
            hr_df, x="hour", y="inflow", color="day_type", markers=True,
            color_discrete_map={"Workday": METRO_RED, "Non-workday": METRO_BLUE},
            labels={"hour": "Hour of day", "inflow": "Avg entries / hour", "day_type": ""},
            title="5. Hourly passenger distribution by schedule",
        )
        fig5.update_xaxes(tickmode="linear", dtick=2)
        st.plotly_chart(style_chart(fig5, height=350), width="stretch")

    # 6. Daily passenger patterns (Weekday)
    order_dow = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    daily_dow = df.groupby(["date", "dow"], observed=True)["inflow"].sum().reset_index()
    dow_style = st.radio("Weekday view", ["Mean Bar", "Daily Box Distribution"], horizontal=True, key="pa_dow_style")
    if dow_style == "Mean Bar":
        dow_mean = daily_dow.groupby("dow", observed=True)["inflow"].mean().reindex(order_dow).dropna().reset_index()
        fig6 = go.Figure(
            go.Bar(
                x=dow_mean["dow"], y=dow_mean["inflow"],
                marker_color=[CYAN if d in ("Saturday", "Sunday") else METRO_BLUE for d in dow_mean["dow"]],
                hovertemplate="%{x}<br>%{y:,.0f} avg entries/day<extra></extra>",
                showlegend=False,
            )
        )
    else:
        fig6 = px.box(
            daily_dow, x="dow", y="inflow", category_orders={"dow": order_dow}, points="all",
            color_discrete_sequence=[METRO_BLUE],
        )
    fig6.update_layout(title="6. Daily passenger patterns across weekdays", xaxis_title="Day of week", yaxis_title="Daily entries")
    st.plotly_chart(style_chart(fig6, height=330), width="stretch")

    peak_band_top = band_agg.loc[band_agg["mean_inflow"].idxmax()]
    best_dow = daily_dow.groupby("dow", observed=True)["inflow"].mean().idxmax()
    insight_callout(
        f"<strong>{peak_band_top['band']} on {peak_band_top['day_type'].lower()}s</strong> carries the highest intensity at "
        f"<strong>{peak_band_top['mean_inflow']:.1f}</strong> entries per station per 10 minutes. "
        f"Across weekdays, <strong>{best_dow}</strong> averages the highest total network ridership.",
        label="WHAT DOES THIS DATA TELL US?",
        tone="blue",
    )

with tab_dist:
    # 2. Passenger traffic by station & 3. Passenger traffic by metro line
    col_s, col_l = st.columns(2, gap="medium")
    with col_s:
        top_n = st.slider("Top stations to show", 5, 25, 12, key="pa_topn")
        top_st = df.groupby("station", observed=True)["inflow"].sum().nlargest(top_n).sort_values(ascending=True).reset_index()
        top_st["label"] = top_st["station"].map(lambda s: station_map.get(s, s))
        fig2 = go.Figure(
            go.Bar(
                x=top_st["inflow"] / 1_000_000, y=top_st["label"], orientation="h",
                marker_color=[METRO_RED if i == len(top_st) - 1 else METRO_BLUE for i in range(len(top_st))],
                hovertemplate="%{y}<br>%{x:.2f}M entries<extra></extra>", showlegend=False,
            )
        )
        fig2.update_layout(title=f"2. Passenger traffic by station (top {len(top_st)})", xaxis_title="Entries (millions)", yaxis_title="")
        st.plotly_chart(style_chart(fig2, height=430), width="stretch")

    with col_l:
        st_to_line = dict(zip(catalog["stationID"], catalog["line_label"]))
        line_ser = df["station"].map(st_to_line).fillna("Unmapped")
        line_sum = df.groupby(line_ser, observed=True)["inflow"].sum().sort_values(ascending=True).reset_index()
        line_sum.columns = ["line_label", "inflow"]
        fig3 = go.Figure(
            go.Bar(
                x=line_sum["inflow"] / 1_000_000, y=line_sum["line_label"], orientation="h",
                marker_color=[line_color(lbl) for lbl in line_sum["line_label"]],
                hovertemplate="%{y}<br>%{x:.2f}M entries<extra></extra>", showlegend=False,
            )
        )
        fig3.update_layout(
            title="3. Passenger traffic by metro line & hub tier",
            xaxis_title="Entries (millions)",
            yaxis_title="",
        )
        st.plotly_chart(style_chart(fig3, height=430), width="stretch")

    # 7. Passenger distribution histogram
    h_col1, h_col2 = st.columns([2.2, 1], gap="medium")
    with h_col1:
        log_scale = st.checkbox("Logarithmic Y-axis (interval count)", value=True, key="pa_hist_log")
        # Sample cleanly if huge to keep browser JSON light while keeping exact shape? Wait: compute exact histogram bins in numpy!
        vals = df["inflow"].to_numpy()
        counts, edges = np.histogram(vals, bins=50)
        centers = 0.5 * (edges[:-1] + edges[1:])
        fig7 = go.Figure(
            go.Bar(
                x=centers, y=counts,
                marker_color=CYAN,
                hovertemplate="Inflow ~%{x:,.0f} / 10m<br>%{y:,} intervals<extra></extra>",
                showlegend=False,
            )
        )
        fig7.update_layout(
            title="7. Distribution of 10-minute station inflow counts (exact binned counts)",
            xaxis_title="Passengers / 10-minute interval",
            yaxis_title="Number of station-intervals",
            yaxis_type="log" if log_scale else "linear",
        )
        st.plotly_chart(style_chart(fig7, height=340), width="stretch")
    with h_col2:
        p50, p90, p99 = np.percentile(vals, [50, 90, 99])
        insight_callout(
            f"<strong>Right-skewed demand distribution:</strong> 50% of 10-minute station intervals record "
            f"<strong>≤ {p50:,.0f}</strong> entries, 90% are <strong>≤ {p90:,.0f}</strong>, while the top 1% of rush-hour intervals exceed "
            f"<strong>{p99:,.0f}</strong> (peaking at <strong>{max_in:,}</strong>).",
            label="WHAT DOES THIS DATA TELL US?",
            tone="orange",
        )

with tab_comp:
    # 8. Station-level comparisons
    default_cmp = all_stations[:3] if len(all_stations) >= 3 else all_stations
    cmp_pick = st.multiselect(
        "Select stations to compare (8. Station-level comparison)",
        all_stations,
        default=sel_stations[:5] if sel_stations else default_cmp,
        format_func=lambda s: f"{station_map.get(s, 'Station')} ({s})",
        key="pa_cmp_stations",
    )
    if cmp_pick:
        cmp_df = df[df["station"].isin(cmp_pick)].groupby(["station", "hour"], observed=True)["inflow"].mean().reset_index()
        cmp_df["Station"] = cmp_df["station"].map(lambda s: station_map.get(s, s))
        fig8 = px.line(
            cmp_df, x="hour", y="inflow", color="Station", markers=True,
            labels={"hour": "Hour of day", "inflow": "Mean entries / 10 min"},
            title="8. Mean hourly station inflow comparison",
        )
        fig8.update_xaxes(tickmode="linear", dtick=2)
        st.plotly_chart(style_chart(fig8, height=360), width="stretch")

    # 9. Heatmap of passenger activity (Weekday x Hour)
    order_dow = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    hm_raw = df.groupby(["date", "dow", "hour"], observed=True)["inflow"].sum().reset_index()
    hm_piv = hm_raw.groupby(["dow", "hour"], observed=True)["inflow"].mean().unstack().reindex(order_dow)
    fig9 = px.imshow(
        hm_piv,
        aspect="auto",
        color_continuous_scale=["#F5F6F3", "#9EDCE8", METRO_BLUE, "#101B2D"],
        labels={"x": "Hour of day", "y": "Day of week", "color": "Avg entries / hr"},
        title="9. Network passenger activity heatmap (Weekday × Hour)",
    )
    fig9.update_xaxes(tickmode="linear", dtick=2)
    st.plotly_chart(style_chart(fig9, height=370), width="stretch")

    if not hm_piv.empty:
        peak_hr_hm = int(hm_piv.mean(axis=0).idxmax())
        peak_day_hm = hm_piv[peak_hr_hm].idxmax()
        insight_callout(
            f"Within the filtered scope, network density concentrates at <strong>{peak_hr_hm:02d}:00 on {peak_day_hm}</strong> "
            f"(<strong>{hm_piv.loc[peak_day_hm, peak_hr_hm]:,.0f}</strong> entries/hr). "
            f"Multi-station curves reveal whether stations act as morning residential origins or evening commercial destinations.",
            label="WHAT DOES THIS DATA TELL US?",
            tone="green",
        )

page_footer(df)
