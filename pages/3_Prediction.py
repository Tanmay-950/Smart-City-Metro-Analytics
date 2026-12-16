import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import joblib
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.nav import render_top_nav
from src.common import MODEL_FILE
from src.data_hub import get_flow_data, get_metrics, get_station_catalog, get_test_predictions
from src.features import add_features, complete_grid
from styles import (
    GREY_LIGHT,
    METRO_BLUE,
    METRO_RED,
    NAVY,
    apply_styles,
    insight_callout,
    page_footer,
    page_header,
    style_chart,
)

apply_styles()
render_top_nav("forecast", breadcrumb_group="Forecasting", breadcrumb_page="Demand Forecast")
page_header(
    "Demand Forecast",
    "Ten-minute station inflow predictions evaluated on a held-out chronological test window.",
    eyebrow="Forecasting · Next-Interval Predictive Model",
)

MODEL_NAMES = {
    "baseline_last_interval": "Last-interval persistence",
    "baseline_same_time_last_week": "Same time last week",
    "linear_regression": "Linear regression",
    "random_forest": "Random forest",
    "random_forest_with_weather": "Random forest + weather",
}

met = get_metrics()
if met is None or not MODEL_FILE.exists():
    st.error("No trained model found. Run `python -m src.train_model` first.")
    st.stop()


@st.cache_resource
def bundle():
    return joblib.load(MODEL_FILE)


@st.cache_data(show_spinner=False)
def station_featured(station_id: str):
    b_obj = bundle()
    df_all = get_flow_data()
    return add_features(complete_grid(df_all[df_all["station"] == station_id]), b_obj["station_codes"])


b = bundle()
flow = get_flow_data()
pr = get_test_predictions()
catalog = get_station_catalog()
name_map = dict(zip(catalog["stationID"], catalog["name"]))
te0, te1 = met["splits"]["test"]

stations = sorted(pr["station"].unique(), key=lambda s: name_map.get(s, s))

c_f1, c_f2, c_f3 = st.columns([1.2, 1.0, 1.4])
with c_f1:
    station = st.selectbox("Station", stations, format_func=lambda s: f"{name_map.get(s, 'Station')} ({s})", key="pr_stn")
sp = pr[pr["station"] == station]
days = sorted(sp["timestamp"].dt.date.unique())
with c_f2:
    day = st.selectbox("Held-out test day", days, index=len(days) - 1, format_func=lambda d: f"{d:%d %b %Y (%a)}", key="pr_day")
day_slice = sp[sp["timestamp"].dt.date == day].sort_values("timestamp")
times = list(day_slice["timestamp"])
with c_f3:
    target = st.select_slider(
        "Target 10-minute interval",
        options=times,
        value=times[min(len(times) // 2, len(times) - 1)],
        format_func=lambda t: t.strftime("%H:%M"),
        key="pr_time",
    )

g = station_featured(station)
row = g[g["timestamp"] == target]
st_label = name_map.get(station, f"Station {station}")
model_label = MODEL_NAMES.get(b["name"], b["name"])

if row.empty or row[b["features"]].isna().any(axis=None):
    st.warning("Not enough prior lag history before this interval to generate a forecast.")
else:
    est = max(float(b["model"].predict(row[b["features"]])[0]), 0.0)
    baseline_val = float(row["lag1"].iloc[0])
    actual = float(row["inflow"].iloc[0])
    err = est - actual
    kpis = st.columns(4)
    kpis[0].metric(f"Forecast ({target:%H:%M})", f"{est:,.0f}", f"{err:+.0f} vs actual", delta_color="off")
    kpis[1].metric("Actual (held-out)", f"{actual:,.0f}", "passengers / 10 min", delta_color="off")
    kpis[2].metric("Last-Interval Baseline", f"{baseline_val:,.0f}", f"{baseline_val - actual:+.0f} vs actual", delta_color="off")
    kpis[3].metric("Selected Model", model_label, f"Test RMSE {met['results'][b['name']]['test']['rmse']:.1f}", delta_color="off")

fig = go.Figure()
fig.add_scatter(x=day_slice["timestamp"], y=day_slice["actual"], mode="lines", name="Actual inflow", line=dict(color=NAVY, width=2.2))
fig.add_scatter(x=day_slice["timestamp"], y=day_slice["pred_model"], mode="lines", name=f"Forecast ({model_label})", line=dict(color=METRO_RED, width=2.2))
fig.add_scatter(x=day_slice["timestamp"], y=day_slice["pred_baseline"], mode="lines", name="Baseline (last interval)", line=dict(color=METRO_BLUE, width=1.6, dash="dot"))
fig.add_vline(x=target, line_width=1.5, line_dash="dash", line_color=METRO_RED, opacity=0.7)
fig.update_layout(title=f"{st_label} on {day:%d %b %Y}: actual vs 10-minute forecast", xaxis_title="Time of day", yaxis_title="Passengers / 10 min")

left, right = st.columns([2.25, 1], gap="medium")
with left:
    st.plotly_chart(style_chart(fig, height=390), width="stretch")
with right:
    day_mae = float((day_slice["actual"] - day_slice["pred_model"]).abs().mean())
    base_mae = float((day_slice["actual"] - day_slice["pred_baseline"]).abs().mean())
    insight_callout(
        f"On <strong>{day:%d %b %Y}</strong> at <strong>{st_label}</strong>, {model_label} achieves a daily MAE of "
        f"<strong>{day_mae:.1f}</strong> entries/10 min vs. <strong>{base_mae:.1f}</strong> for persistence.",
        label="WHAT DOES THIS DATA TELL US?",
        tone="blue",
    )

st.subheader(f"Held-out Benchmark Comparison ({te0} to {te1})")
rows = [
    {
        "Model": MODEL_NAMES.get(name, name),
        "Status": "Selected" if name == met["selected_model"] else "",
        "Val MAE": round(r["val"]["mae"], 2),
        "Val RMSE": round(r["val"]["rmse"], 2),
        "Test MAE": round(r["test"]["mae"], 2),
        "Test RMSE": round(r["test"]["rmse"], 2),
    }
    for name, r in met["results"].items()
]
bench_df = pd.DataFrame(rows).sort_values("Test RMSE", ascending=True)
b1, b2 = st.columns([1.3, 1], gap="medium")
with b1:
    st.dataframe(bench_df, hide_index=True, width="stretch")
with b2:
    plot_b = bench_df.sort_values("Test RMSE", ascending=False)
    fig_b = go.Figure(
        go.Bar(
            x=plot_b["Test RMSE"], y=plot_b["Model"], orientation="h",
            marker_color=[METRO_RED if s == "Selected" else GREY_LIGHT for s in plot_b["Status"]],
            text=[f"{v:.1f}" for v in plot_b["Test RMSE"]], textposition="outside", showlegend=False,
        )
    )
    fig_b.update_layout(title="Test RMSE by model (lower is better)", xaxis_title=f"RMSE ({met['units']})", yaxis_title="", xaxis=dict(range=[0, plot_b["Test RMSE"].max() * 1.18]))
    st.plotly_chart(style_chart(fig_b, height=260), width="stretch")

page_footer(flow)
