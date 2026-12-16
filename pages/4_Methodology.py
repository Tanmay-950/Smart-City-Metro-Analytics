import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
import streamlit as st

from components.nav import render_top_nav
from src.data_hub import get_cleaning_log, get_metrics, get_platform_status
from styles import apply_styles, insight_callout, page_footer, page_header

apply_styles()
render_top_nav("methodology", breadcrumb_group="Documentation", breadcrumb_page="Data & Methodology")
page_header(
    "Data & Methodology",
    "Dataset provenance, preprocessing audit, feature engineering, chronological model validation, and known boundaries.",
    eyebrow="Documentation · Technical Architecture",
)

m = get_metrics()
log = get_cleaning_log()
status = get_platform_status()

st.subheader("Platform Status & Archive Provenance")
sk = st.columns(4)
sk[0].metric("Observation Window", f"{status['date_min']}", f"to {status['date_max']}", delta_color="off")
sk[1].metric("Cleaned Records", f"{status['rows']:,}", "10-minute intervals", delta_color="off")
sk[2].metric("Active Stations", f"{status['stations']:,}", "Shanghai Metro", delta_color="off")
sk[3].metric("Last Processed", status["last_processed"], "Static archive (non-live)", delta_color="off")

if m:
    st.subheader("Chronological Validation & Model Benchmark Setup")
    kpis = st.columns(4)
    kpis[0].metric("Selected Model", m["selected_model"].replace("_", " ").title())
    kpis[1].metric("Stations Modeled", f"{m['stations']:,}")
    kpis[2].metric("Training Sample Rows", f"{m['rows']['train_used_for_fit']:,}")
    kpis[3].metric("Mean Test Inflow", f"{m['mean_actual_inflow_test']:.1f}", "passengers / 10 min", delta_color="off")

    split_rows = []
    for key, label in (("train", "Training"), ("validation", "Validation"), ("test", "Held-out Test")):
        start, end = m["splits"][key]
        row_count = m["rows"]["train_total"] if key == "train" else m["rows"][key]
        split_rows.append(
            {
                "Split": label,
                "Start Date": start,
                "End Date": end,
                "Row Count": f"{row_count:,}",
                "Purpose": (
                    "Fit model parameters"
                    if key == "train"
                    else ("Select best model" if key == "validation" else "Final unbiased reporting")
                ),
            }
        )
    st.dataframe(pd.DataFrame(split_rows), hide_index=True, width="stretch")

if log:
    st.subheader("Preprocessing Audit (`cleaning_log.json`)")
    ck = st.columns(4)
    ck[0].metric("Raw Rows Ingested", f"{log['rows_raw']:,}")
    ck[1].metric("Clean Rows Retained", f"{log['rows_after_negative_removed']:,}")
    ck[2].metric("Duplicate Keys Merged", f"{log['duplicate_station_timestamp_rows']:,}")
    ck[3].metric("Base Resolution", f"{log['smallest_gaps_minutes'][0]} min" if log.get("smallest_gaps_minutes") else "10 min")

c1, c2 = st.columns(2, gap="medium")
with c1:
    st.markdown(
        """
        <div class="explorer-panel">
            <div class="explorer-tag">Data &amp; Feature Engineering</div>
            <div class="explorer-title">Pipeline Design</div>
            <div class="explorer-desc">
                <ul>
                    <li><strong>Primary Source:</strong> MetroFlow (Sun et al., <em>Scientific Data</em>, 2025), Shanghai Metro smart-card flows (May–Aug 2017, 302 stations, 10-min intervals).</li>
                    <li><strong>Line Derivation:</strong> Non-interchange stations (<code>stationID &lt; 2000</code>) encode line numbers in <code>stationID // 100</code> (Lines 1–13, 16). Stations <code>≥ 2000</code> are 57 multi-line interchange hubs.</li>
                    <li><strong>Forecasting Lags:</strong> Shifted 1, 2, 3, 6 intervals, 24h lag (144 steps), 7-day lag (1008 steps), and shifted 6- &amp; 18-interval rolling means—strictly leak-free.</li>
                    <li><strong>Error Metrics:</strong> MAE and RMSE in passengers / station / 10 min. MAPE is excluded because off-peak counts reach zero.</li>
                </ul>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with c2:
    st.markdown(
        """
        <div class="explorer-panel">
            <div class="explorer-tag">Accuracy &amp; Boundaries</div>
            <div class="explorer-title">Distinctions &amp; Limitations</div>
            <div class="explorer-desc">
                <ul>
                    <li><strong>Measured vs. Derived:</strong> Gate entry/exit counts are measured directly; line totals exclude multi-line hubs to avoid misattribution.</li>
                    <li><strong>Missing Grid Intervals:</strong> Unrecorded station-intervals on the complete 10-min grid are treated as zero entries during lag creation.</li>
                    <li><strong>Holiday Schedule:</strong> Mainland China May–Aug 2017 holidays and make-up workdays are explicitly encoded in <code>src/common.py</code>.</li>
                    <li><strong>Non-Causal Scope:</strong> Weather correlations and what-if forecasts capture historical statistical associations, not causal ridership elasticity.</li>
                </ul>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

insight_callout(
    "Every statistic displayed across METRO SHANGHAI is computed directly from the cleaned 2017 archive (`flow_clean.csv.gz`), `stationInfo.csv`, `shanghai_weatherHourly.csv`, and trained model artifacts—no synthetic or placeholder values are generated.",
    label="DATA INTEGRITY GUARANTEE",
    tone="green",
)

page_footer()
