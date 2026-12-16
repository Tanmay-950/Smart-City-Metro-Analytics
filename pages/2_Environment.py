import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from scipy import stats

from components.nav import render_top_nav
from src.data_hub import get_daily_aggregates, get_flow_data, get_weather_hourly_clean
from styles import (
    METRO_BLUE,
    METRO_RED,
    apply_styles,
    insight_callout,
    page_footer,
    page_header,
    style_chart,
)

apply_styles()
render_top_nav("env", breadcrumb_group="Forecasting", breadcrumb_page="Weather & Calendar")
page_header(
    "Weather & Calendar Tests",
    "Statistical comparison of workday versus non-workday ridership and daily weather associations.",
    eyebrow="Forecasting · External Factors",
)

WEATHER_LABELS = {
    "temperature_2m": "Temperature at 2 m (°C)",
    "apparent_temperature": "Apparent temperature (°C)",
    "rain": "Daily rainfall (mm)",
    "wind_speed_10m": "Wind speed at 10 m (km/h)",
}

flow = get_flow_data()
df = get_daily_aggregates()

st.subheader("Workday vs Non-Workday Ridership")
wd = df.loc[df["day_type"] == "Workday", "total_inflow"]
nwd = df.loc[df["day_type"] == "Non-workday", "total_inflow"]

if len(wd) > 1 and len(nwd) > 1:
    t_res = stats.ttest_ind(wd, nwd, equal_var=False)
    u_res = stats.mannwhitneyu(wd, nwd)
    diff_pct = (wd.mean() / nwd.mean() - 1) * 100 if nwd.mean() else 0.0
    kpis = st.columns(4)
    kpis[0].metric("Workday Daily Mean", f"{wd.mean():,.0f}", f"{len(wd)} days", delta_color="off")
    kpis[1].metric("Non-Workday Daily Mean", f"{nwd.mean():,.0f}", f"{len(nwd)} days", delta_color="off")
    kpis[2].metric("Workday Premium", f"{diff_pct:+.1f}%", f"{wd.mean() - nwd.mean():+,.0f} entries/day", delta_color="off")
    kpis[3].metric("Welch t-test p-value", f"{t_res.pvalue:.2e}", f"Mann-Whitney p = {u_res.pvalue:.2e}", delta_color="off")

box_fig = go.Figure()
for label, color in (("Workday", METRO_RED), ("Non-workday", METRO_BLUE)):
    sub = df[df["day_type"] == label]
    box_fig.add_box(
        x=sub["day_type"], y=sub["total_inflow"], name=label, marker_color=color,
        boxpoints="all", jitter=0.35, pointpos=-1.6, marker=dict(size=5, opacity=0.65),
        customdata=sub["date"].dt.strftime("%d %b %Y"),
        hovertemplate="%{customdata}<br>%{y:,.0f} entries<extra>" + label + "</extra>",
        showlegend=False,
    )
box_fig.update_layout(title="Distribution of daily network entries by day type", xaxis_title="", yaxis_title="Passengers / day")

left, right = st.columns([2.25, 1], gap="medium")
with left:
    st.plotly_chart(style_chart(box_fig, height=370), width="stretch")
with right:
    insight_callout(
        "<strong>Workdays and non-workdays separate sharply.</strong> "
        "Welch's t-test and Mann-Whitney U confirm a statistically significant difference in daily totals.",
        label="WHAT DOES THIS DATA TELL US?",
        tone="red",
    )

st.subheader("Daily Weather Association")
w = get_weather_hourly_clean()
if w is None or "date_day" not in w.columns:
    st.info("No weather CSV found in data/raw. Add `shanghai_weatherHourly.csv` to enable this analysis.")
else:
    num_cols = [c for c in ("temperature_2m", "apparent_temperature", "rain", "wind_speed_10m") if c in w.columns]
    agg_map = {c: ("sum" if c == "rain" else "mean") for c in num_cols}
    w_daily = w.dropna(subset=["date_day"]).groupby("date_day", observed=True).agg(agg_map).reset_index()
    m = df.merge(w_daily, left_on="date", right_on="date_day", how="inner")

    var = st.selectbox("Select weather variable", num_cols, format_func=lambda c: WEATHER_LABELS.get(c, c), key="env_var")
    var_label = WEATHER_LABELS.get(var, var)
    rho, p_val = stats.spearmanr(m[var], m["total_inflow"], nan_policy="omit")

    wk = st.columns(3)
    wk[0].metric("Spearman Rank ρ", f"{rho:+.2f}")
    wk[1].metric("Correlation p-value", f"{p_val:.3g}")
    wk[2].metric("Matched Days", f"{len(m):,}")

    scat_fig = go.Figure()
    for label, color in (("Workday", METRO_RED), ("Non-workday", METRO_BLUE)):
        sub = m[m["day_type"] == label]
        scat_fig.add_scatter(
            x=sub[var], y=sub["total_inflow"], mode="markers", name=label,
            marker=dict(color=color, size=8, opacity=0.82),
            customdata=sub["date"].dt.strftime("%d %b %Y"),
            hovertemplate="%{customdata}<br>" + var_label + ": %{x:.1f}<br>%{y:,.0f} entries<extra>" + label + "</extra>",
        )
    scat_fig.update_layout(title=f"Daily passenger entries vs {var_label.lower()}", xaxis_title=var_label, yaxis_title="Passengers / day")

    left, right = st.columns([2.25, 1], gap="medium")
    with left:
        st.plotly_chart(style_chart(scat_fig, height=380), width="stretch")
    with right:
        insight_callout(
            f"<strong>Spearman ρ = {rho:+.2f} (p = {p_val:.3g})</strong> across {len(m)} days. "
            "Day type (workday vs weekend) acts as a major confounder, so weather correlations are associational rather than causal.",
            label="WHAT DOES THIS DATA TELL US?",
            tone="blue",
        )

page_footer(flow)
