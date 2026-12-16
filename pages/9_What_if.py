import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import joblib
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.nav import render_top_nav
from src.common import MODELS
from src.data_hub import get_flow_data, get_station_catalog
from src.extras import weather_hourly
from src.features import add_features, complete_grid
from styles import (
    METRO_BLUE,
    METRO_RED,
    NAVY,
    apply_styles,
    error_state,
    insight_callout,
    page_footer,
    page_header,
    style_chart,
)

apply_styles()
render_top_nav("whatif", breadcrumb_group="Forecasting", breadcrumb_page="What-If Scenarios")
page_header(
    "What-If Weather Scenarios",
    "Sensitivity of predicted daily station inflow under counterfactual temperature, rainfall, and wind inputs.",
    eyebrow="Forecasting · Counterfactual Sensitivity",
)

weather_model_file = MODELS / "model_weather.joblib"
if not weather_model_file.exists():
    error_state(f"Required model missing: {weather_model_file}. Run `python -m src.train_model` first.")
    st.stop()

try:
    flow = get_flow_data()
    bundle = joblib.load(weather_model_file)
    weather = weather_hourly()
except Exception as error:
    error_state(str(error))
    st.stop()

weather_columns = [f for f in bundle.get("features", []) if f.startswith("w_")]
station_codes = bundle["station_codes"]
catalog = get_station_catalog()
name_map = dict(zip(catalog["stationID"], catalog["name"]))
stations = sorted(set(flow["station"]).intersection(station_codes), key=lambda s: name_map.get(s, s))

c1, c2 = st.columns([1.3, 1.0])
with c1:
    station = st.selectbox("Station", stations, format_func=lambda s: f"{name_map.get(s, 'Station')} ({s})", key="wi_stn")
station_flow = flow[flow["station"] == station]
days = sorted(station_flow["timestamp"].dt.date.unique())
with c2:
    reference_day = st.selectbox("Reference day", days, index=len(days) - 1, format_func=lambda d: f"{d:%d %b %Y (%a)}", key="wi_day")

grid = complete_grid(station_flow)
featured = add_features(grid, station_codes)
featured["hour_timestamp"] = featured["timestamp"].dt.floor("h")
featured = featured.merge(weather, on="hour_timestamp", how="left", validate="many_to_one").drop(columns="hour_timestamp")
selected = featured[featured["timestamp"].dt.date == reference_day].copy()
selected = selected[selected["hour"].isin(bundle.get("hours", selected["hour"].unique()))].dropna(subset=bundle["features"])
if selected.empty:
    st.info("No complete model intervals with weather and traffic history are available for this day.")
    page_footer(flow)
    st.stop()

weather_labels = {
    "w_temperature_2m": "Temperature at 2 m (°C)",
    "w_apparent_temperature": "Apparent temperature (°C)",
    "w_rain": "Hourly rainfall (mm)",
    "w_wind_speed_10m": "Wind speed at 10 m (km/h)",
}

slider_cols = st.columns(len(weather_columns))
scenario = {}
observed_means = {}
for idx, column in enumerate(weather_columns):
    values = weather[column].dropna()
    minimum, maximum = float(values.min()), float(values.max())
    actual_mean = float(selected[column].mean())
    observed_means[column] = actual_mean
    step = max((maximum - minimum) / 100, 0.01)
    with slider_cols[idx]:
        scenario[column] = st.slider(
            weather_labels.get(column, column),
            min_value=minimum, max_value=maximum,
            value=min(max(actual_mean, minimum), maximum),
            step=step, format="%.1f", key=f"wi_{column}",
        )

actual_weather_features = selected[bundle["features"]]
scenario_features = actual_weather_features.copy()
for column, value in scenario.items():
    scenario_features[column] = value

actual_weather_prediction = bundle["model"].predict(actual_weather_features).clip(min=0)
scenario_prediction = bundle["model"].predict(scenario_features).clip(min=0)
actual_inflow = float(selected["inflow"].sum())
actual_weather_total = float(actual_weather_prediction.sum())
scenario_total = float(scenario_prediction.sum())
percent_change = (scenario_total / actual_weather_total - 1) * 100 if actual_weather_total else float("nan")

metrics = st.columns(3)
metrics[0].metric("Observed Daily Entries", f"{actual_inflow:,.0f}")
metrics[1].metric("Baseline Forecast (Observed Weather)", f"{actual_weather_total:,.0f}")
metrics[2].metric(
    "Scenario Forecast",
    f"{scenario_total:,.0f}",
    f"{percent_change:+.1f}% vs baseline" if pd.notna(percent_change) else "Change undefined",
    delta_color="off",
)

figure = go.Figure()
for values, label, color, dash, width in (
    (selected["inflow"], "Observed inflow", NAVY, "solid", 2.0),
    (actual_weather_prediction, "Baseline forecast (observed weather)", METRO_BLUE, "dot", 2.0),
    (scenario_prediction, "Scenario forecast", METRO_RED, "solid", 2.4),
):
    figure.add_scatter(x=selected["timestamp"], y=values, mode="lines", name=label, line=dict(color=color, dash=dash, width=width))

st_label = name_map.get(station, f"Station {station}")
figure.update_layout(
    title=f"{st_label} on {reference_day:%d %b %Y}: scenario shifts daily forecast by {percent_change:+.1f}%",
    xaxis_title="Time of day",
    yaxis_title="Passengers / 10 min",
)

left, right = st.columns([2.25, 1], gap="medium")
with left:
    st.plotly_chart(style_chart(figure, height=400), width="stretch")
with right:
    deltas = [f"<strong>{weather_labels.get(col, col).split(' (')[0]}:</strong> {observed_means[col]:.1f} → {scenario[col]:.1f}" for col in weather_columns]
    insight_callout(
        "<strong>Applied scenario overrides:</strong><br>" + "<br>".join(deltas)
        + "<br><br>Observed traffic lags remain fixed; this isolates the Random Forest model's learned weather sensitivity rather than causal elasticity.",
        label="WHAT DOES THIS DATA TELL US?",
        tone="cyan",
    )

page_footer(flow)
