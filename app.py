import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import streamlit as st

from styles import apply_styles

st.set_page_config(
    page_title="METRO SHANGHAI · Urban Mobility & Transit Intelligence",
    layout="wide",
    initial_sidebar_state="collapsed",
)
apply_styles()

pages = [
    st.Page("pages/0_Overview.py", title="Overview", url_path="", default=True),
    st.Page("pages/6_Network_Map.py", title="Network Explorer", url_path="network-explorer"),
    st.Page("pages/1_Mobility.py", title="Passenger Analytics", url_path="passenger-analytics"),
    st.Page("pages/10_Station_Intelligence.py", title="Station Intelligence", url_path="station-intelligence"),
    st.Page("pages/11_Line_Performance.py", title="Line Performance", url_path="line-performance"),
    st.Page("pages/7_Insights.py", title="Time Analysis", url_path="time-analysis"),
    st.Page("pages/12_EDA_Laboratory.py", title="EDA Laboratory", url_path="eda-laboratory"),
    st.Page("pages/4_Methodology.py", title="Data & Methodology", url_path="methodology"),
    st.Page("pages/3_Prediction.py", title="Demand Forecast", url_path="demand-forecast"),
    st.Page("pages/5_Trip_Purpose.py", title="Trip Purpose", url_path="trip-purpose"),
    st.Page("pages/2_Environment.py", title="Weather & Calendar", url_path="weather-calendar"),
    st.Page("pages/8_Optimizer.py", title="Capacity & Peak Load", url_path="capacity-peak-load"),
    st.Page("pages/9_What_if.py", title="What-If Scenarios", url_path="what-if-scenarios"),
]

st.navigation(pages, position="hidden").run()
