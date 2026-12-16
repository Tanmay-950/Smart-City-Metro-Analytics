import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from components.nav import render_top_nav
from src.data_hub import get_flow_data, get_station_catalog
from styles import (
    METRO_BLUE,
    METRO_RED,
    SUCCESS_GREEN,
    apply_styles,
    empty_state,
    insight_callout,
    page_footer,
    page_header,
    style_chart,
)

apply_styles()
render_top_nav("purpose", breadcrumb_group="Observatory", breadcrumb_page="Trip Purpose")
page_header(
    "Trip Purpose Breakdown",
    "Comparing commuting, home-based other, and non-home-based entries across hours and stations.",
    eyebrow="Observatory · Passenger Segmentation",
)

PURPOSES = {"c_in": "Commuting", "hbo_in": "Home-based other", "nhb_in": "Non-home-based"}
COLORS = {"Commuting": METRO_RED, "Home-based other": METRO_BLUE, "Non-home-based": SUCCESS_GREEN}

df = get_flow_data()
catalog = get_station_catalog()
name_map = dict(zip(catalog["stationID"], catalog["name"]))

if not all(column in df.columns for column in PURPOSES):
    st.error("Trip-purpose fields are missing. Rebuild the processed flow data with the current preprocessing.")
    st.stop()
if df.empty:
    empty_state("No station-flow records are available for this period.")
    page_footer(df)
    st.stop()

totals = df[list(PURPOSES)].sum()
share = (totals / totals.sum() * 100).rename(index=PURPOSES).reset_index()
share.columns = ["purpose", "share_%"]
share = share.sort_values("share_%", ascending=False)

kpis = st.columns(3)
for idx, row in enumerate(share.itertuples()):
    raw_key = next(k for k, v in PURPOSES.items() if v == row.purpose)
    kpis[idx].metric(f"{row.purpose} Share", f"{row._2:.1f}%", f"{int(totals[raw_key]):,} entries", delta_color="off")

daily_hour = df.groupby(["date", "hour", "day_type"], observed=True)[list(PURPOSES)].sum().reset_index()
profile = (
    daily_hour.groupby(["hour", "day_type"], observed=True)[list(PURPOSES)]
    .mean()
    .reset_index()
    .melt(id_vars=["hour", "day_type"], var_name="purpose", value_name="avg_inflow")
)
profile["purpose"] = profile["purpose"].map(PURPOSES)
peak = profile.loc[profile["avg_inflow"].idxmax()]

fig = px.line(
    profile, x="hour", y="avg_inflow", color="purpose", facet_col="day_type", markers=True,
    color_discrete_map=COLORS,
    labels={"hour": "Hour of day", "avg_inflow": "Average passengers / hour", "purpose": "", "day_type": ""},
)
fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1], font=dict(size=13, weight=700)))
fig.update_xaxes(tickmode="linear", dtick=4)
fig.update_layout(title=f"{peak['purpose']} peaks at {int(peak['hour']):02d}:00 on {peak['day_type'].lower()}s", margin=dict(t=84, b=40))

left, right = st.columns([2.25, 1], gap="medium")
with left:
    st.plotly_chart(style_chart(fig, height=380), width="stretch")
with right:
    insight_callout(
        f"<strong>{peak['purpose']} reaches {peak['avg_inflow']:,.0f} entries/hr at {int(peak['hour']):02d}:00</strong> "
        f"on {peak['day_type'].lower()}s, driving the sharp bimodal rush profile that flattens on weekends.",
        label="WHAT DOES THIS DATA TELL US?",
        tone="red",
    )

station_totals = df.groupby("station", observed=True)[list(PURPOSES) + ["inflow"]].sum()
station_totals = station_totals[station_totals["inflow"] >= station_totals["inflow"].median()]
station_totals["commute_share_%"] = station_totals["c_in"] / station_totals[list(PURPOSES)].sum(axis=1) * 100
station_totals = station_totals.reset_index()
station_totals["station"] = station_totals["station"].map(lambda s: name_map.get(s, s))

col_cfg = {"Commuting share (%)": st.column_config.ProgressColumn("Commuting share (%)", format="%.1f%%", min_value=0, max_value=100)}
l_col, r_col = st.columns(2, gap="medium")
with l_col:
    st.subheader("Highest Commuting Share Stations")
    st.dataframe(
        station_totals.nlargest(10, "commute_share_%")[["station", "commute_share_%"]].rename(columns={"station": "Station", "commute_share_%": "Commuting share (%)"}).round(1),
        hide_index=True, width="stretch", column_config=col_cfg,
    )
with r_col:
    st.subheader("Lowest Commuting Share Stations")
    st.dataframe(
        station_totals.nsmallest(10, "commute_share_%")[["station", "commute_share_%"]].rename(columns={"station": "Station", "commute_share_%": "Commuting share (%)"}).round(1),
        hide_index=True, width="stretch", column_config=col_cfg,
    )

page_footer(df)
