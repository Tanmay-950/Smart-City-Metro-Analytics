import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.nav import render_top_nav
from src.common import FLOW_FILE, RAW, is_workday
from src.data_hub import get_flow_data, get_station_catalog
from src.extras import weather_daily
from styles import (
    CYAN,
    GREY_LIGHT,
    METRO_BLUE,
    METRO_RED,
    apply_styles,
    insight_callout,
    page_footer,
    page_header,
    style_chart,
)

apply_styles()
render_top_nav("optimizer", breadcrumb_group="Operations", breadcrumb_page="Capacity & Peak Load")
page_header(
    "Capacity & Peak Load Screening",
    "Identifying stations and operating hours that exceed an adjustable 10-minute demand threshold.",
    eyebrow="Operations · Load Screening",
)

flow = get_flow_data()
catalog = get_station_catalog()
name_map = dict(zip(catalog["stationID"], catalog["name"]))

network_p99 = float(flow["inflow"].quantile(0.99))
network_max = max(1, int(math.ceil(float(flow["inflow"].max()))))

c1, c2, c3, c4 = st.columns([0.9, 1.0, 1.35, 0.95])
with c1:
    day_type = st.selectbox("Schedule", ["Workday", "Non-workday"], key="op_day")
with c2:
    percentile = st.slider("Peak percentile", 80, 99, 95, key="op_pct")
with c3:
    threshold = st.slider(
        "Capacity threshold (entries / 10 min)",
        min_value=0, max_value=network_max,
        value=min(network_max, max(0, int(round(network_p99)))),
        step=1, key="op_thresh",
    )
with c4:
    top_n = st.slider("Stations to rank", 5, 25, 12, key="op_topn")

data = flow[flow["day_type"] == day_type].copy()
data["over_capacity"] = data["inflow"] > threshold
station_groups = data.groupby("station", observed=True)
station_summary = pd.concat(
    [
        station_groups["inflow"].quantile(percentile / 100).rename("peak_percentile"),
        station_groups["inflow"].mean().rename("station_average"),
        station_groups["inflow"].max().rename("observed_peak"),
        station_groups["over_capacity"].mean().mul(100).rename("over_capacity_pct"),
    ],
    axis=1,
).reset_index()
station_summary["station_label"] = station_summary["station"].map(lambda s: name_map.get(s, f"Station {s}"))

exceeding_stations = int((station_summary["over_capacity_pct"] > 0).sum())
network_exceeding_share = float(data["over_capacity"].mean() * 100)
busiest = station_summary.loc[station_summary["observed_peak"].idxmax()]

kpis = st.columns(4)
kpis[0].metric("Stations Exceeding Threshold", f"{exceeding_stations:,}", f"of {len(station_summary):,} stations", delta_color="off")
kpis[1].metric("Intervals Over Threshold", f"{network_exceeding_share:.2f}%", f"> {threshold:,} / 10 min", delta_color="off")
kpis[2].metric("Highest Single Peak", busiest["station_label"], f"{busiest['observed_peak']:,.0f} entries", delta_color="off")
kpis[3].metric("Screening Scope", day_type, f"P{percentile} ranking", delta_color="off")

ranked = station_summary.nlargest(top_n, "peak_percentile").sort_values("peak_percentile", ascending=False)
ranked_asc = ranked.sort_values("peak_percentile", ascending=True)
leading = ranked.iloc[0]

bar = go.Figure(
    go.Bar(
        x=ranked_asc["peak_percentile"],
        y=ranked_asc["station_label"],
        orientation="h",
        marker=dict(
            color=ranked_asc["over_capacity_pct"],
            colorscale=[[0.0, METRO_BLUE], [0.5, CYAN], [1.0, METRO_RED]],
            cmin=0,
            cmax=max(float(ranked_asc["over_capacity_pct"].max()), 1.0),
            colorbar=dict(title=dict(text="% over", font=dict(size=10)), thickness=11),
        ),
        customdata=ranked_asc[["over_capacity_pct", "station_average"]],
        hovertemplate="%{y}<br>P" + str(percentile) + ": %{x:,.0f} / 10m<br>Mean: %{customdata[1]:,.0f}<br>Over threshold: %{customdata[0]:.1f}%<extra></extra>",
        showlegend=False,
    )
)
bar.add_vline(x=threshold, line_width=1.5, line_dash="dash", line_color=METRO_RED)
bar.update_layout(title=f"Top {len(ranked)} stations by P{percentile} inflow", xaxis_title=f"P{percentile} inflow (entries / 10 min)", yaxis_title="")

hourly = data.groupby("hour", observed=True)["over_capacity"].agg(over_count="sum", interval_count="count")
hourly["over_capacity_pct"] = hourly["over_count"] / hourly["interval_count"] * 100
stress_hour = int(hourly["over_capacity_pct"].idxmax())
stress_rate = float(hourly.loc[stress_hour, "over_capacity_pct"])

hourly_chart = go.Figure(
    go.Scatter(
        x=hourly.index, y=hourly["over_capacity_pct"], mode="lines+markers",
        line=dict(color=METRO_RED, width=2.2),
        marker=dict(color=[METRO_RED if h == stress_hour else GREY_LIGHT for h in hourly.index], size=[9 if h == stress_hour else 5 for h in hourly.index]),
        showlegend=False,
    )
)
hourly_chart.update_layout(title=f"Threshold exceedance peaks at {stress_hour:02d}:00 ({stress_rate:.1f}%)", xaxis_title="Hour of day", yaxis_title="Intervals above threshold (%)", xaxis=dict(tickmode="linear", dtick=3))

cl, cr = st.columns([1.25, 1], gap="medium")
with cl:
    st.plotly_chart(style_chart(bar, height=max(390, 26 * len(ranked) + 110)), width="stretch")
with cr:
    st.plotly_chart(style_chart(hourly_chart, height=max(390, 26 * len(ranked) + 110)), width="stretch")

st.subheader("Priority Stations & Operational Focus")
hourly_station_mean = data.groupby(["station", "hour"], observed=True)["inflow"].mean()
purpose_columns = {"c_in", "hbo_in", "nhb_in"}
has_purpose = purpose_columns.issubset(data.columns)

focus_rows = []
for row in ranked.head(8).itertuples():
    peak_hour = int(hourly_station_mean.loc[row.station].idxmax())
    ratio = row.peak_percentile / row.station_average if row.station_average else 0.0
    rec = {
        "Station": row.station_label,
        "Peak Hour": f"{peak_hour:02d}:00",
        f"P{percentile} / 10m": round(row.peak_percentile, 0),
        "Peak / Mean": round(ratio, 1),
        "Over Threshold (%)": round(row.over_capacity_pct, 1),
    }
    if has_purpose:
        st_rows = data[data["station"] == row.station]
        ptot = st_rows[list(purpose_columns)].sum()
        ctot = float(ptot.sum())
        cshare = float(ptot["c_in"] / ctot * 100) if ctot else 0.0
        rec["Commute Share (%)"] = round(cshare, 1)
        rec["Suggested Focus"] = "Peak-hour headways & staggered commutes" if cshare >= 50 else "Crowd routing & off-peak event guidance"
    focus_rows.append(rec)

st.dataframe(pd.DataFrame(focus_rows), hide_index=True, width="stretch")

weather = weather_daily()
if weather is not None and weather["rain_col"] is not None:
    daily_station = (
        flow.loc[flow["is_workday"] == 1]
        .groupby(["station", "date"], observed=True)["inflow"].sum().rename("daily_inflow").reset_index()
    )
    rain_col = weather["rain_col"]
    dw = weather["daily"][["date", rain_col]].copy()
    dw["date"] = pd.to_datetime(dw["date"]).dt.normalize()
    dw = dw.rename(columns={rain_col: "daily_rain_mm"})
    wf = daily_station.merge(dw, on="date", how="inner")
    dry_s = wf[wf["daily_rain_mm"] < 1.0].groupby("station", observed=True).agg(dry_mean=("daily_inflow", "mean"), dry_days=("daily_inflow", "size"))
    rain_s = wf[wf["daily_rain_mm"] >= 1.0].groupby("station", observed=True).agg(rainy_mean=("daily_inflow", "mean"), rainy_days=("daily_inflow", "size"))
    rc = dry_s.join(rain_s, how="inner").reset_index().dropna(subset=["dry_mean", "rainy_mean"])
    rc["change_pct"] = (rc["rainy_mean"] / rc["dry_mean"].replace(0, pd.NA) - 1) * 100
    rc = rc.dropna(subset=["change_pct"])
    rc["station_label"] = rc["station"].map(lambda s: name_map.get(s, f"Station {s}"))
    if not rc.empty:
        rain_tbl = pd.concat([rc.nlargest(5, "change_pct").assign(direction="Rises on rainy days"), rc.nsmallest(5, "change_pct").assign(direction="Falls on rainy days")]).drop_duplicates("station")
        st.subheader("Workday Demand Shift: Rainy (≥ 1.0 mm) vs Dry Days")
        st.dataframe(
            rain_tbl[["direction", "station_label", "dry_mean", "rainy_mean", "change_pct", "dry_days", "rainy_days"]].rename(
                columns={"direction": "Direction", "station_label": "Station", "dry_mean": "Dry Mean / day", "rainy_mean": "Rainy Mean / day", "change_pct": "Change (%)", "dry_days": "Dry Days", "rainy_days": "Rainy Days"}
            ).round(1),
            hide_index=True, width="stretch",
        )

insight_callout(
    f"Under the current threshold (<strong>{threshold:,} entries / 10 min</strong>) on <strong>{day_type.lower()}s</strong>, "
    f"<strong>{exceeding_stations:,} stations</strong> experience exceedance, peaking at <strong>{stress_hour:02d}:00</strong> ({stress_rate:.1f}% of intervals).",
    label="WHAT DOES THIS DATA TELL US?",
    tone="orange",
)

page_footer(flow)
