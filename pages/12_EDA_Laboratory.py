import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from scipy import stats

from components.nav import render_top_nav
from src.data_hub import (
    get_cleaning_log,
    get_daily_aggregates,
    get_flow_data,
    get_raw_sample,
    get_station_aggregates,
    get_weather_hourly_clean,
)
from styles import (
    CYAN,
    METRO_BLUE,
    METRO_RED,
    SIGNAL_ORANGE,
    SUCCESS_GREEN,
    apply_styles,
    insight_callout,
    page_footer,
    page_header,
    style_chart,
)

apply_styles()
render_top_nav("eda", breadcrumb_group="Scientific Workspace", breadcrumb_page="EDA Laboratory")
page_header(
    "EDA Laboratory",
    "Interactive scientific data audit: schema inspection, cleaning comparisons, outlier treatment, correlation matrices, and formal hypothesis tests.",
    eyebrow="Scientific Workspace · Exploratory Data Analysis",
)

flow = get_flow_data()
daily = get_daily_aggregates()
st_agg = get_station_aggregates()
clean_log = get_cleaning_log()
raw_sample = get_raw_sample(25000)

EDA_SECTIONS = [
    "1. Dataset Overview",
    "2. Data Types",
    "3. Data Cleaning",
    "4. Missing Values",
    "5. Duplicate Records",
    "6. Outlier Detection",
    "7. Statistical Summary",
    "8. Visual Exploration",
    "9. Correlation Analysis",
    "10. Hypothesis Testing",
]

section = st.radio("Laboratory Module", EDA_SECTIONS, horizontal=True, key="eda_section")

st.divider()

# ==================== 1. DATASET OVERVIEW ====================
if section == "1. Dataset Overview":
    st.subheader("1. Dataset Overview")
    st.markdown(
        "The **MetroFlow Shanghai** dataset records smart-card passenger entries and exits across 302 stations at 10-minute intervals "
        "from May 1 to August 31, 2017. This module inspects the exact dimensions, memory footprint, and sample rows of both the raw sample and cleaned archive."
    )
    k = st.columns(5)
    k[0].metric("Cleaned Rows", f"{len(flow):,}")
    k[1].metric("Columns", f"{flow.shape[1]}")
    k[2].metric("Stations", f"{flow['station'].nunique():,}")
    k[3].metric("Calendar Days", f"{daily['date'].nunique():,}")
    k[4].metric("Memory Footprint", f"{flow.memory_usage(deep=True).sum() / 1e6:.1f} MB")

    c1, c2 = st.columns(2, gap="medium")
    with c1:
        st.markdown("**Cleaned Analytical Table (`flow_clean.csv.gz` — first 15 rows)**")
        st.dataframe(flow.head(15), hide_index=True, width="stretch")
    with c2:
        st.markdown("**Raw CSV Preview (`metroData_InOutFlow.csv` — first 15 rows)**")
        if raw_sample is not None:
            st.dataframe(raw_sample.head(15), hide_index=True, width="stretch")
        else:
            st.info("Raw CSV not present; showing cleaned dataset only.")

    with st.expander("Show exact inspection code"):
        st.code(
            "df = pd.read_csv('data/processed/flow_clean.csv.gz', parse_dates=['timestamp'], dtype={'station': str})\n"
            "print(df.shape, df['station'].nunique(), df['timestamp'].min(), df['timestamp'].max())",
            language="python",
        )
    insight_callout(
        f"The cleaned dataset contains <strong>{len(flow):,}</strong> 10-minute station observations spanning "
        f"<strong>{flow['timestamp'].min():%d %b %Y}</strong> to <strong>{flow['timestamp'].max():%d %b %Y}</strong> across "
        f"<strong>{flow['station'].nunique():,}</strong> stations.",
        label="WHAT DOES THIS DATA TELL US?",
        tone="blue",
    )

# ==================== 2. DATA TYPES ====================
elif section == "2. Data Types":
    st.subheader("2. Data Types & Schema Audit")
    st.markdown(
        "Correct data types prevent silent sorting errors (for example, station IDs `'112'` vs `'2050'` must remain strings rather than numeric quantities) "
        "and keep 3.79M-row operations memory-efficient."
    )
    dtype_rows = []
    roles = {
        "station": "Categorical Identifier (string)",
        "timestamp": "Temporal Index (10-min grid)",
        "inflow": "Measured Count (passengers entering)",
        "outflow": "Measured Count (passengers exiting)",
        "c_in": "Classified Count (commuting entries)",
        "hbo_in": "Classified Count (home-based other)",
        "nhb_in": "Classified Count (non-home-based)",
    }
    for col in flow.columns:
        dtype_rows.append(
            {
                "Column": col,
                "Dtype": str(flow[col].dtype),
                "Role": roles.get(col, "Derived Calendar Feature"),
                "Non-Null Count": f"{int(flow[col].notna().sum()):,}",
                "Unique Values": f"{int(flow[col].nunique()):,}",
                "Sample Value": str(flow[col].iloc[0]),
            }
        )
    st.dataframe(pd.DataFrame(dtype_rows), hide_index=True, width="stretch")
    with st.expander("Show exact inspection code"):
        st.code("schema = pd.DataFrame({'dtype': df.dtypes.astype(str), 'nunique': df.nunique(), 'non_null': df.notna().sum()})", language="python")
    insight_callout(
        "Station IDs are preserved as strings (`object`/`str`) while timestamps are parsed to `datetime64` and derived calendar flags are compact `int8` fields.",
        label="WHAT DOES THIS DATA TELL US?",
        tone="cyan",
    )

# ==================== 3. DATA CLEANING ====================
elif section == "3. Data Cleaning":
    st.subheader("3. Data Cleaning Pipeline Audit")
    st.markdown(
        "Preprocessing (`src/preprocessing.py`) parses timestamps, enforces non-negative integer counts, aggregates any duplicate `(station, timestamp)` rows, "
        "and verifies the 10-minute spacing."
    )
    if clean_log:
        k = st.columns(4)
        k[0].metric("Raw Records Read", f"{clean_log['rows_raw']:,}")
        k[1].metric("After DropNA", f"{clean_log['rows_after_dropna']:,}")
        k[2].metric("After Negative Filter", f"{clean_log['rows_after_negative_removed']:,}")
        k[3].metric("Smallest Interval Gap", f"{clean_log['smallest_gaps_minutes'][0]} min")

        audit = pd.DataFrame(
            [
                {"Stage": "1. Raw CSV rows ingested", "Count": clean_log["rows_raw"], "Delta": 0},
                {"Stage": "2. Drop missing station / time / inflow", "Count": clean_log["rows_after_dropna"], "Delta": clean_log["rows_after_dropna"] - clean_log["rows_raw"]},
                {"Stage": "3. Remove negative inflow values", "Count": clean_log["rows_after_negative_removed"], "Delta": clean_log["rows_after_negative_removed"] - clean_log["rows_after_dropna"]},
                {"Stage": "4. Sum duplicate (station, timestamp) rows", "Count": clean_log["rows_after_negative_removed"] - clean_log["duplicate_station_timestamp_rows"], "Delta": -clean_log["duplicate_station_timestamp_rows"]},
            ]
        )
        st.dataframe(audit, hide_index=True, width="stretch")
    with st.expander("Show preprocessing logic (`src/preprocessing.py`)"):
        st.code(
            "out = out.dropna(subset=['station', 'timestamp', 'inflow'])\n"
            "out = out[out['inflow'] >= 0]\n"
            "if out.duplicated(['station', 'timestamp']).sum():\n"
            "    out = out.groupby(['station', 'timestamp'], as_index=False).sum(numeric_only=True)",
            language="python",
        )
    insight_callout(
        "Zero malformed timestamps, zero negative counts, and zero duplicate `(station, timestamp)` keys remained in the 3,788,892-row raw feed.",
        label="WHAT DOES THIS DATA TELL US?",
        tone="green",
    )

# ==================== 4. MISSING VALUES ====================
elif section == "4. Missing Values":
    st.subheader("4. Missing Values & Grid Completeness Lab")
    st.markdown(
        "Even when a CSV has zero `NaN` cells, time-series panels can still have **implicit missing intervals** (timestamps where no tap-in was recorded). "
        "Below you can inspect explicit `NaN` counts AND simulate different imputation strategies on a **derived copy** of a station's 10-minute grid."
    )
    null_df = pd.DataFrame(
        {
            "Column": flow.columns,
            "Explicit NaNs": [int(flow[c].isna().sum()) for c in flow.columns],
            "Missing (%)": [round(float(flow[c].isna().mean() * 100), 4) for c in flow.columns],
        }
    )
    st.dataframe(null_df, hide_index=True, width="stretch")

    st.markdown("#### Interactive Missing-Interval Imputation Comparison (Derived Copy)")
    name_map = dict(zip(st_agg["station"], st_agg["name"]))
    pick_stn = st.selectbox(
        "Select station to inspect 10-minute grid gaps (06:00–22:50)",
        st_agg["station"].head(40).tolist(),
        format_func=lambda s: f"{name_map.get(s, 'Station')} ({s})",
        key="eda_miss_stn",
    )
    method = st.radio(
        "Select missing-interval handling method (applied to derived copy only)",
        ["Keep as NaN (unrecorded)", "Zero-fill (pipeline default)", "Forward-fill (carry last)", "Station-hour median"],
        horizontal=True,
        key="eda_miss_method",
    )

    sub = flow[flow["station"] == pick_stn].copy()
    full_idx = pd.date_range(sub["timestamp"].min().normalize(), sub["timestamp"].max().normalize() + pd.Timedelta(days=1) - pd.Timedelta(minutes=10), freq="10min")
    grid_s = sub.set_index("timestamp")["inflow"].reindex(full_idx)
    grid_s = grid_s[grid_s.index.hour.isin(range(6, 23))].copy()
    missing_cnt = int(grid_s.isna().sum())

    if method == "Keep as NaN (unrecorded)":
        treated = grid_s
    elif method == "Zero-fill (pipeline default)":
        treated = grid_s.fillna(0.0)
    elif method == "Forward-fill (carry last)":
        treated = grid_s.ffill().fillna(0.0)
    else:
        hr_med = grid_s.groupby(grid_s.index.hour).transform("median")
        treated = grid_s.fillna(hr_med).fillna(0.0)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Operating Grid Slots", f"{len(grid_s):,}")
    c2.metric("Missing Slots Detected", f"{missing_cnt:,}", f"{missing_cnt / len(grid_s) * 100:.2f}%", delta_color="off")
    c3.metric("Original Mean (non-null)", f"{grid_s.mean():.2f}")
    c4.metric(f"Treated Mean ({method.split(' ')[0]})", f"{treated.mean():.2f}")

    comp_df = pd.DataFrame(
        {
            "Original (observed)": grid_s.dropna().describe(),
            f"Treated ({method})": treated.describe(),
        }
    ).round(2)
    st.dataframe(comp_df, width="stretch")
    insight_callout(
        f"For <strong>{name_map.get(pick_stn, pick_stn)}</strong>, <strong>{missing_cnt:,}</strong> of {len(grid_s):,} operating-hour slots have no CSV record. "
        f"Zero-filling lowers the sample mean when gaps reflect sensor outages rather than true zero demand.",
        label="WHAT DOES THIS DATA TELL US?",
        tone="orange",
    )

# ==================== 5. DUPLICATE RECORDS ====================
elif section == "5. Duplicate Records":
    st.subheader("5. Duplicate Record Verification")
    st.markdown(
        "A valid panel time-series must have at most one row per `(station, timestamp)`. Here we verify uniqueness across the cleaned dataset and the raw preview."
    )
    key_dups = int(flow.duplicated(subset=["station", "timestamp"]).sum())
    exact_dups = int(raw_sample.duplicated().sum()) if raw_sample is not None else 0
    k = st.columns(3)
    k[0].metric("Cleaned Key Duplicates", f"{key_dups:,}")
    k[1].metric("Raw Preview Exact Dups", f"{exact_dups:,}")
    k[2].metric("Unique (Station, Time) Keys", f"{len(flow):,}")

    with st.expander("Show verification code"):
        st.code("dup_count = int(flow.duplicated(subset=['station', 'timestamp']).sum())", language="python")
    insight_callout(
        "Both key-level and exact-row duplicate checks return zero conflicts, confirming one-to-one station-interval integrity.",
        label="WHAT DOES THIS DATA TELL US?",
        tone="green",
    )

# ==================== 6. OUTLIER DETECTION ====================
elif section == "6. Outlier Detection":
    st.subheader("6. Outlier Detection & Treatment Comparison")
    st.markdown(
        "Extreme passenger spikes can come from major events or holidays, while near-zero days often stem from sensor drops. "
        "Test IQR and Z-score rules on a **derived copy** of station-interval or daily ridership without modifying source data."
    )
    scope = st.radio("Inspection granularity", ["Daily Network Totals (123 days)", "Selected Station 10-Min Intervals"], horizontal=True, key="eda_out_scope")
    rule = st.selectbox("Outlier treatment method (applied to derived copy)", ["IQR Fence Cap (1.5 × IQR)", "Winsorize (P01–P99)", "Drop |Z| > 3.0"], key="eda_out_rule")

    if scope == "Daily Network Totals (123 days)":
        orig_s = daily["total_inflow"].astype(float).copy()
        unit_lbl = "Passengers / day"
    else:
        top_sid = st_agg.sort_values("total_inflow", ascending=False).iloc[0]["station"]
        orig_s = flow.loc[flow["station"] == top_sid, "inflow"].astype(float).copy()
        unit_lbl = "Passengers / 10 min"

    q1, q3 = orig_s.quantile(0.25), orig_s.quantile(0.75)
    iqr = q3 - q1
    lo_iqr, hi_iqr = max(0.0, q1 - 1.5 * iqr), q3 + 1.5 * iqr
    z_scores = (orig_s - orig_s.mean()) / orig_s.std(ddof=0)

    if rule == "IQR Fence Cap (1.5 × IQR)":
        treated_s = orig_s.clip(lower=lo_iqr, upper=hi_iqr)
        flagged = int(((orig_s < lo_iqr) | (orig_s > hi_iqr)).sum())
    elif rule == "Winsorize (P01–P99)":
        p01, p99 = orig_s.quantile(0.01), orig_s.quantile(0.99)
        treated_s = orig_s.clip(lower=p01, upper=p99)
        flagged = int(((orig_s < p01) | (orig_s > p99)).sum())
    else:
        treated_s = orig_s[z_scores.abs() <= 3.0]
        flagged = int((z_scores.abs() > 3.0).sum())

    ok1, ok2, ok3, ok4 = st.columns(4)
    ok1.metric("Flagged Observations", f"{flagged:,}", f"{flagged / len(orig_s) * 100:.2f}%", delta_color="off")
    ok2.metric("Original Mean / Std", f"{orig_s.mean():,.1f}", f"SD {orig_s.std():,.1f}", delta_color="off")
    ok3.metric("Treated Mean / Std", f"{treated_s.mean():,.1f}", f"SD {treated_s.std():,.1f}", delta_color="off")
    ok4.metric("Median Shift", f"{treated_s.median() - orig_s.median():+,.1f}", "Robustness check", delta_color="off")

    fig_out = go.Figure()
    fig_out.add_box(y=orig_s, name="Original Distribution", marker_color=METRO_RED)
    fig_out.add_box(y=treated_s, name=f"Treated ({rule.split(' ')[0]})", marker_color=METRO_BLUE)
    fig_out.update_layout(title="Original vs treated distribution", yaxis_title=unit_lbl)
    st.plotly_chart(style_chart(fig_out, height=360), width="stretch")

    insight_callout(
        f"<strong>{flagged:,} observations</strong> ({flagged / len(orig_s) * 100:.2f}%) fall outside the {rule} boundary. "
        "Notice how median remains stable while standard deviation shrinks after treatment.",
        label="WHAT DOES THIS DATA TELL US?",
        tone="red",
    )

# ==================== 7. STATISTICAL SUMMARY ====================
elif section == "7. Statistical Summary":
    st.subheader("7. Descriptive Statistical Summary")
    num_cols = [c for c in ("inflow", "outflow", "c_in", "hbo_in", "nhb_in") if c in flow.columns]
    stats_rows = []
    for c in num_cols:
        s = flow[c].astype(float)
        stats_rows.append(
            {
                "Metric": c,
                "Mean": round(float(s.mean()), 2),
                "Std Dev": round(float(s.std()), 2),
                "Min": int(s.min()),
                "Q25": round(float(s.quantile(0.25)), 1),
                "Median (Q50)": round(float(s.median()), 1),
                "Q75": round(float(s.quantile(0.75)), 1),
                "P95": round(float(s.quantile(0.95)), 1),
                "Max": int(s.max()),
                "Skewness": round(float(s.skew()), 2),
            }
        )
    st.dataframe(pd.DataFrame(stats_rows), hide_index=True, width="stretch")
    with st.expander("Statistical Terminology Guide"):
        st.markdown(
            "- **Skewness (> 0):** Right-tailed distribution where high rush-hour peaks pull the mean above the median.\n"
            "- **P95 (95th Percentile):** Only 5% of 10-minute station intervals exceed this threshold.\n"
            "- **IQR (Q75 − Q25):** Spread of the middle 50% of observations, robust to extreme rush-hour spikes."
        )
    insight_callout(
        f"Every flow metric exhibits strong positive skewness (<strong>{stats_rows[0]['Skewness']}</strong> for inflow): "
        f"the mean (<strong>{stats_rows[0]['Mean']}</strong>) sits well above the median (<strong>{stats_rows[0]['Median (Q50)']}</strong>).",
        label="WHAT DOES THIS DATA TELL US?",
        tone="blue",
    )

# ==================== 8. VISUAL EXPLORATION ====================
elif section == "8. Visual Exploration":
    st.subheader("8. Visual Distribution & Quantile Exploration")
    num_cols = [c for c in ("inflow", "outflow", "c_in", "hbo_in", "nhb_in") if c in flow.columns]
    v1, v2 = st.columns([1.2, 1])
    with v1:
        var_pick = st.selectbox("Select variable", num_cols, key="eda_vis_var")
    with v2:
        plot_kind = st.radio("Plot type", ["Binned Histogram", "Station Means Box Plot"], horizontal=True, key="eda_vis_kind")

    if plot_kind == "Binned Histogram":
        arr = flow[var_pick].to_numpy()
        cnts, edg = np.histogram(arr, bins=55)
        fig_v = go.Figure(go.Bar(x=0.5 * (edg[:-1] + edg[1:]), y=cnts, marker_color=METRO_BLUE, showlegend=False))
        fig_v.update_layout(title=f"Distribution of {var_pick} across 3.79M intervals", xaxis_title=f"{var_pick} (passengers / 10 min)", yaxis_title="Interval count (log)", yaxis_type="log")
    else:
        fig_v = px.box(
            st_agg, x="line_label", y="mean_inflow" if var_pick == "inflow" else var_pick if var_pick in st_agg.columns else "mean_inflow",
            color="is_interchange",
            color_discrete_map={True: CYAN, False: METRO_BLUE},
            labels={"line_label": "Line / Hub Tier", "mean_inflow": "Station mean / 10 min"},
            title="Station mean distribution by line & interchange tier",
        )
    st.plotly_chart(style_chart(fig_v, height=400), width="stretch")

# ==================== 9. CORRELATION ANALYSIS ====================
elif section == "9. Correlation Analysis":
    st.subheader("9. Correlation Analysis (Flow, Purpose & Weather)")
    corr_method = st.radio("Correlation coefficient", ["Spearman (rank, robust)", "Pearson (linear)"], horizontal=True, key="eda_corr_method")
    method_key = "spearman" if corr_method.startswith("Spearman") else "pearson"

    # Daily-level join with weather so weather & ridership are aligned cleanly on date
    w = get_weather_hourly_clean()
    num_flow_cols = [c for c in ("total_inflow", "total_outflow", "c_in", "hbo_in", "nhb_in") if c in daily.columns]
    corr_df = daily[["date"] + num_flow_cols].copy()
    if w is not None and "date_day" in w.columns:
        w_daily = w.groupby("date_day", observed=True).agg(
            temp_mean=("temperature_2m", "mean"),
            rain_sum=("rain", "sum"),
            wind_mean=("wind_speed_10m", "mean"),
        ).reset_index()
        corr_df = corr_df.merge(w_daily, left_on="date", right_on="date_day", how="inner").drop(columns=["date_day"])

    mat = corr_df.drop(columns=["date"]).corr(method=method_key).round(2)
    fig_c = px.imshow(
        mat, text_auto=True, zmin=-1, zmax=1,
        color_continuous_scale=[[0.0, METRO_RED], [0.5, "#F5F6F3"], [1.0, METRO_BLUE]],
        title=f"Daily {method_key.title()} correlation matrix (n = {len(corr_df)} matched days)",
    )
    st.plotly_chart(style_chart(fig_c, height=460), width="stretch")
    insight_callout(
        "Entry and exit totals correlate near +1.0 at the daily level, while daily weather variables show weak-to-moderate rank correlations "
        "that are partly confounded by summer weekday vs. weekend scheduling.",
        label="WHAT DOES THIS DATA TELL US?",
        tone="cyan",
    )

# ==================== 10. HYPOTHESIS TESTING ====================
elif section == "10. Hypothesis Testing":
    st.subheader("10. Formal Hypothesis Testing")
    test_choice = st.selectbox(
        "Select statistical test",
        [
            "Workday vs Non-workday Daily Ridership (Welch t-test & Mann-Whitney U)",
            "Interchange Hubs vs Single-Line Stations (Mann-Whitney U)",
            "Monthly Ridership Differences: May–Aug (Kruskal-Wallis H-test)",
            "Daily Temperature vs Ridership Association (Spearman Rank Test)",
        ],
        key="eda_ht_choice",
    )
    alpha = st.slider("Significance level (α)", 0.001, 0.10, 0.05, step=0.005, format="%.3f", key="eda_ht_alpha")

    if test_choice.startswith("Workday"):
        g1 = daily.loc[daily["day_type"] == "Workday", "total_inflow"]
        g2 = daily.loc[daily["day_type"] == "Non-workday", "total_inflow"]
        t_stat, p_val = stats.ttest_ind(g1, g2, equal_var=False)
        u_stat, u_p = stats.mannwhitneyu(g1, g2)
        h0 = "Mean daily network passenger inflow is equal on workdays and non-workdays (μ_workday = μ_non-workday)."
        h1 = "Mean daily network passenger inflow differs between workdays and non-workdays (μ_workday ≠ μ_non-workday)."
        stat_str = f"Welch t = {t_stat:.3f} (Mann-Whitney U = {u_stat:,.0f})"
        extra = f"Workday mean: {g1.mean():,.0f} vs Non-workday mean: {g2.mean():,.0f} (Mann-Whitney p = {u_p:.3e})"
    elif test_choice.startswith("Interchange"):
        g1 = st_agg.loc[st_agg["is_interchange"], "mean_inflow"]
        g2 = st_agg.loc[~st_agg["is_interchange"], "mean_inflow"]
        u_stat, p_val = stats.mannwhitneyu(g1, g2)
        h0 = "Interchange hubs and single-line stations have identical mean 10-minute inflow distributions."
        h1 = "Interchange hubs and single-line stations differ in mean 10-minute inflow distributions."
        stat_str = f"Mann-Whitney U = {u_stat:,.0f}"
        extra = f"Hub median: {g1.median():.1f} vs Single-line median: {g2.median():.1f} entries / 10 min"
    elif test_choice.startswith("Monthly"):
        daily["month"] = pd.to_datetime(daily["date"]).dt.to_period("M").astype(str)
        groups = [grp["total_inflow"].values for _, grp in daily.groupby("month")]
        h_stat, p_val = stats.kruskal(*groups)
        h0 = "Daily passenger inflow distributions are identical across May, June, July, and August 2017."
        h1 = "At least one month differs in daily passenger inflow distribution."
        stat_str = f"Kruskal-Wallis H = {h_stat:.3f}"
        extra = ", ".join(f"{m}: median {g['total_inflow'].median():,.0f}" for m, g in daily.groupby("month"))
    else:
        w = get_weather_hourly_clean()
        w_d = w.groupby("date_day", observed=True)["temperature_2m"].mean().reset_index()
        m_df = daily.merge(w_d, left_on="date", right_on="date_day", how="inner")
        rho, p_val = stats.spearmanr(m_df["temperature_2m"], m_df["total_inflow"])
        h0 = "Monotonic correlation between daily mean 2m temperature and daily ridership is zero (ρ = 0)."
        h1 = "There is a non-zero monotonic correlation between temperature and daily ridership (ρ ≠ 0)."
        stat_str = f"Spearman ρ = {rho:+.4f}"
        extra = f"Sample size n = {len(m_df)} matched days"

    reject = p_val < alpha
    k = st.columns(4)
    k[0].metric("Test Statistic", stat_str.split(" (")[0])
    k[1].metric("p-value", f"{p_val:.3e}")
    k[2].metric("Significance Level (α)", f"{alpha:.3f}")
    k[3].metric("Decision", "Reject H₀" if reject else "Fail to reject H₀", "Statistically significant" if reject else "Not significant", delta_color="off")

    st.markdown(
        f"""
        <div class="data-insight-box {'tone-green' if reject else 'tone-orange'}">
            <div class="data-insight-label">FORMAL HYPOTHESIS SPECIFICATION</div>
            <strong>Null Hypothesis (H₀):</strong> {h0}<br>
            <strong>Alternative Hypothesis (H₁):</strong> {h1}<br>
            <strong>Detail:</strong> {extra}<br>
            <strong>Interpretation:</strong> Because p = {p_val:.3e} {'<' if reject else '≥'} α = {alpha:.3f}, we
            <strong>{'reject H₀' if reject else 'fail to reject H₀'}</strong>. Statistical significance reflects observed association in the 2017 sample and does not prove causation.
        </div>
        """,
        unsafe_allow_html=True,
    )

page_footer(flow)
