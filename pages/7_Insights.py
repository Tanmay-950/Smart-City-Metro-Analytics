import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from sklearn.cluster import KMeans

from components.nav import render_top_nav
from src.data_hub import get_daily_aggregates, get_flow_data, get_station_catalog
from styles import (
    CHART_PALETTE,
    CYAN,
    METRO_BLUE,
    METRO_RED,
    SIGNAL_ORANGE,
    apply_styles,
    insight_callout,
    page_footer,
    page_header,
    style_chart,
)

apply_styles()
render_top_nav("time", breadcrumb_group="Observatory", breadcrumb_page="Time Analysis")
page_header(
    "Time Analysis",
    "Hourly, daily, and monthly dynamics, peak vs off-peak shifts, MAD anomaly detection, and K-Means station profiles.",
    eyebrow="Observatory · Temporal Dynamics",
)

flow = get_flow_data()
catalog = get_station_catalog()
daily_all = get_daily_aggregates()
name_map = dict(zip(catalog["stationID"], catalog["name"]))

# Temporal filter controls
f1, f2, f3 = st.columns([1.1, 1.0, 1.0])
with f1:
    d0, d1 = flow["timestamp"].min().date(), flow["timestamp"].max().date()
    drng = st.date_input("Date window", (d0, d1), min_value=d0, max_value=d1, key="ta_dates")
with f2:
    threshold = st.slider("MAD anomaly sensitivity", 2.0, 6.0, 3.5, 0.5, key="ta_thresh")
with f3:
    cluster_count = st.slider("Station profile clusters (k)", 2, 6, 4, key="ta_k")

sub = flow
if len(drng) == 2:
    sub = flow[(flow["date"] >= pd.Timestamp(drng[0])) & (flow["date"] <= pd.Timestamp(drng[1]))]

if sub.empty:
    st.info("No records fall inside the selected date window.")
    page_footer(flow)
    st.stop()

tab_trends, tab_heat, tab_anomaly, tab_clusters = st.tabs(
    ["Temporal Trends (Hourly / Daily / Monthly)", "Rush-Hour Heatmap", "Unusual Days (MAD)", "Station Profiles (K-Means)"]
)

with tab_trends:
    # Monthly trends + Weekday vs Weekend + Peak vs Off-Peak
    m_df = sub.groupby(["month", "day_type"], observed=True)["inflow"].sum().reset_index()
    d_df = sub.groupby(["date", "day_type"], observed=True)["inflow"].sum().reset_index().sort_values("date")
    h_df = sub.groupby(["date", "hour", "day_type"], observed=True)["inflow"].sum().groupby(["hour", "day_type"], observed=True).mean().reset_index()

    c1, c2 = st.columns(2, gap="medium")
    with c1:
        fig_m = px.bar(
            m_df, x="month", y="inflow", color="day_type", barmode="stack",
            color_discrete_map={"Workday": METRO_BLUE, "Non-workday": CYAN},
            labels={"month": "Month", "inflow": "Total entries", "day_type": ""},
            title="Monthly ridership composition (Workday vs Non-workday)",
        )
        st.plotly_chart(style_chart(fig_m, height=340), width="stretch")

    with c2:
        fig_h = px.line(
            h_df, x="hour", y="inflow", color="day_type", markers=True,
            color_discrete_map={"Workday": METRO_RED, "Non-workday": METRO_BLUE},
            labels={"hour": "Hour of day", "inflow": "Avg entries / hour", "day_type": ""},
            title="Hourly profile: Workday vs Non-workday",
        )
        fig_h.update_xaxes(tickmode="linear", dtick=2)
        st.plotly_chart(style_chart(fig_h, height=340), width="stretch")

    fig_d = px.line(
        d_df, x="date", y="inflow", color="day_type", markers=True,
        color_discrete_map={"Workday": METRO_BLUE, "Non-workday": SIGNAL_ORANGE},
        labels={"date": "Date", "inflow": "Daily entries", "day_type": ""},
        title="Daily ridership trajectory separated by schedule type",
    )
    st.plotly_chart(style_chart(fig_d, height=340), width="stretch")

    best_m = m_df.groupby("month")["inflow"].sum().idxmax()
    insight_callout(
        f"Across the selected dates, <strong>{best_m}</strong> recorded the highest monthly total, while separating workdays from weekends "
        f"reveals a consistent two-tier ridership regime throughout the summer.",
        label="WHAT DOES THIS DATA TELL US?",
        tone="blue",
    )

with tab_heat:
    order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    daily_hour = sub.groupby(["date", "hour"], as_index=False)["inflow"].sum()
    daily_hour["dow"] = daily_hour["date"].dt.day_name()
    pivot = daily_hour.groupby(["dow", "hour"])["inflow"].mean().unstack().reindex(order)
    peak_hour = int(daily_hour.groupby("hour")["inflow"].mean().idxmax())
    peak_day = pivot[peak_hour].idxmax()

    fig = px.imshow(
        pivot,
        aspect="auto",
        color_continuous_scale=["#F5F6F3", "#9EDCE8", METRO_BLUE, "#101B2D"],
        labels={"x": "Hour of day", "y": "Day of week", "color": "Avg entries / hr"},
        title=f"Network inflow peaks at {peak_hour:02d}:00 on {peak_day}",
    )
    fig.add_scatter(
        x=[peak_hour],
        y=[peak_day],
        mode="markers",
        marker=dict(color=METRO_RED, size=13, symbol="circle-open", line=dict(width=2.5)),
        showlegend=False,
        hovertemplate=f"Peak: {peak_day}, {peak_hour:02d}:00<extra></extra>",
    )
    fig.update_xaxes(tickmode="linear", dtick=2)
    st.plotly_chart(style_chart(fig, height=400), width="stretch")
    insight_callout(
        f"<strong>{peak_hour:02d}:00 on {peak_day}</strong> records the highest hourly network demand "
        f"(<strong>{pivot.loc[peak_day, peak_hour]:,.0f}</strong> entries/hr). Morning rush dominates weekdays while Saturday–Sunday peak softly around midday.",
        label="WHAT DOES THIS DATA TELL US?",
        tone="cyan",
    )

with tab_anomaly:
    daily = sub.groupby("date", as_index=False)["inflow"].sum().rename(columns={"inflow": "total"})
    daily["dow"] = daily["date"].dt.day_of_week
    median = daily.groupby("dow")["total"].transform("median")
    mad = daily.groupby("dow")["total"].transform(lambda values: (values - values.median()).abs().median()) * 1.4826
    daily["z"] = (daily["total"] - median) / mad.replace(0, np.nan)
    daily["vs_typical_%"] = ((daily["total"] / median - 1) * 100).round(1)
    daily["anomaly"] = daily["z"].abs() > threshold
    anomalies = daily[daily["anomaly"]].sort_values("date")

    ak = st.columns(3)
    ak[0].metric("Flagged Days", f"{len(anomalies):,}", f"|z| > {threshold:.1f}", delta_color="off")
    ak[1].metric("Median Daily Entries", f"{daily['total'].median():,.0f}")
    if not anomalies.empty:
        worst = anomalies.loc[anomalies["vs_typical_%"].abs().idxmax()]
        ak[2].metric("Largest Deviation", f"{worst['vs_typical_%']:+.1f}%", f"{worst['date']:%d %b %Y}", delta_color="off")
    else:
        ak[2].metric("Largest Deviation", "None")

    fig_an = go.Figure()
    fig_an.add_scatter(x=daily["date"], y=daily["total"], mode="lines", name="Daily entries", line=dict(color=METRO_BLUE, width=2.0))
    fig_an.add_scatter(
        x=anomalies["date"], y=anomalies["total"], mode="markers", name="Flagged day",
        marker=dict(color=METRO_RED, size=9, line=dict(width=1.5, color="#FFFFFF")),
        hovertemplate="%{x|%d %b %Y}<br>%{y:,.0f} entries<extra>Flagged</extra>",
    )
    fig_an.update_layout(title=f"{len(anomalies)} days outside ±{threshold:.1f} MAD from weekday median", xaxis_title="Date", yaxis_title="Passengers / day")
    st.plotly_chart(style_chart(fig_an, height=370), width="stretch")

    if not anomalies.empty:
        show = anomalies.assign(date=anomalies["date"].dt.date, weekday=anomalies["date"].dt.day_name())
        st.dataframe(
            show[["date", "weekday", "total", "vs_typical_%"]].rename(
                columns={"date": "Date", "weekday": "Weekday", "total": "Total Entries", "vs_typical_%": "vs Typical (%)"}
            ),
            hide_index=True,
            width="stretch",
        )

with tab_clusters:
    profile = sub.groupby(["station", "hour"], observed=True)["inflow"].mean().unstack(fill_value=0)
    profile = profile.div(profile.sum(axis=1), axis=0).fillna(0)
    profile["cluster"] = KMeans(cluster_count, n_init=10, random_state=42).fit_predict(profile)
    cluster_means = profile.groupby("cluster").mean()
    sizes = profile["cluster"].value_counts()

    cluster_order = cluster_means.idxmax(axis=1).sort_values().index.tolist()
    names = {c: f"Profile {idx + 1} · peak {int(cluster_means.loc[c].idxmax()):02d}:00 ({int(sizes[c])} stns)" for idx, c in enumerate(cluster_order)}
    largest_cluster = sizes.idxmax()

    fig_cl = go.Figure()
    for idx, cid in enumerate(cluster_order):
        cname = names[cid]
        y_vals = cluster_means.loc[cid]
        fig_cl.add_scatter(
            x=y_vals.index, y=y_vals.values, mode="lines+markers", name=cname,
            line=dict(color=CHART_PALETTE[idx % len(CHART_PALETTE)], width=2.8 if cid == largest_cluster else 2.0),
            marker=dict(size=4),
        )
    fig_cl.update_layout(
        title=f"Station hourly demand archetypes (k = {cluster_count})",
        xaxis_title="Hour of day", yaxis_title="Share of daily station entries",
        yaxis=dict(tickformat=".0%"), xaxis=dict(tickmode="linear", dtick=2),
    )
    st.plotly_chart(style_chart(fig_cl, height=390), width="stretch")

    type_map = {cid: f"Profile {idx + 1} (peak {int(cluster_means.loc[cid].idxmax()):02d}:00)" for idx, cid in enumerate(cluster_order)}
    st_groups = profile["cluster"].map(type_map).rename("Archetype").reset_index()
    st_groups["Station"] = st_groups["station"].map(lambda s: name_map.get(s, s))
    st.dataframe(st_groups.rename(columns={"station": "ID"})[["ID", "Station", "Archetype"]], hide_index=True, width="stretch")

page_footer(sub)
