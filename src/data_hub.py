"""Centralized, cached data access and Shanghai Metro domain intelligence."""

import ast
import json

from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from src.common import FLOW_FILE, METRICS_FILE, MODELS, PREDS_FILE, PROC, RAW, is_workday, load_flow

# Authentic Shanghai Metro line colours (Lines 1-13, 16 present in MetroFlow 2017)
SHANGHAI_LINE_COLORS = {
    1: "#D94D50",
    2: "#64A98B",
    3: "#E6B422",
    4: "#7B4FA3",
    5: "#9C5AA0",
    6: "#C84B84",
    7: "#EF9850",
    8: "#2878C8",
    9: "#5CA8D6",
    10: "#A88FC7",
    11: "#8C3B4A",
    12: "#2C8C76",
    13: "#D47FA6",
    16: "#39B9CE",
    "Interchange": "#39B9CE",
}

LINE_ORDER = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 16]


def line_color(line_key) -> str:
    if line_key in SHANGHAI_LINE_COLORS:
        return SHANGHAI_LINE_COLORS[line_key]
    if isinstance(line_key, str) and line_key.startswith("Line "):
        try:
            num = int(line_key.replace("Line ", "").strip())
            return SHANGHAI_LINE_COLORS.get(num, "#2878C8")
        except ValueError:
            pass
    return "#39B9CE"


@st.cache_data(show_spinner=False)
def get_station_catalog() -> pd.DataFrame:
    """Load stationInfo.csv with derived line codes (stationID // 100 for <2000) and real neighbour topology."""
    path = RAW / "stationInfo.csv"
    if not path.exists():
        return pd.DataFrame(
            columns=[
                "stationID", "name", "lon", "lat", "neighbours",
                "is_interchange", "line_num", "line_label", "connected_lines", "degree", "color",
            ]
        )
    df = pd.read_csv(path, dtype={"stationID": str})
    df.columns = df.columns.str.strip()
    df["stationID"] = df["stationID"].astype(str).str.strip()
    df["name"] = df["name"].astype(str).str.strip()
    df["lon"] = pd.to_numeric(df["lon"], errors="coerce")
    df["lat"] = pd.to_numeric(df["lat"], errors="coerce")
    df = df.dropna(subset=["stationID", "name", "lon", "lat"]).drop_duplicates("stationID").reset_index(drop=True)

    def _parse_nb(val):
        if pd.isna(val):
            return []
        try:
            parsed = ast.literal_eval(str(val))
            return [str(x).strip() for x in parsed]
        except (ValueError, SyntaxError):
            return []

    df["neighbours"] = df["neighbour"].apply(_parse_nb) if "neighbour" in df.columns else [[] for _ in range(len(df))]
    df["id_num"] = pd.to_numeric(df["stationID"], errors="coerce").fillna(-1).astype(int)
    df["is_interchange"] = df["id_num"] >= 2000
    df["line_num"] = np.where((df["id_num"] > 0) & (df["id_num"] < 2000), df["id_num"] // 100, np.nan)
    df["line_label"] = df.apply(
        lambda r: "Interchange Hub" if r["is_interchange"] else (f"Line {int(r['line_num'])}" if pd.notna(r["line_num"]) else "Unassigned"),
        axis=1,
    )
    df["degree"] = df["neighbours"].apply(len)

    # Trace direct line numbers from neighbour IDs (<2000) so interchange hubs show connected lines
    id_to_line = dict(zip(df["stationID"], df["line_num"]))

    def _connected_lines(row):
        lines = set()
        if pd.notna(row["line_num"]):
            lines.add(int(row["line_num"]))
        for nb in row["neighbours"]:
            nb_line = id_to_line.get(nb)
            if pd.notna(nb_line):
                lines.add(int(nb_line))
        return sorted(lines)

    df["connected_lines"] = df.apply(_connected_lines, axis=1)
    df["connected_lines_str"] = df.apply(
        lambda r: ", ".join(f"L{x}" for x in r["connected_lines"]) if r["connected_lines"] else "Interchange hub",
        axis=1,
    )
    df["color"] = df.apply(
        lambda r: SHANGHAI_LINE_COLORS["Interchange"] if r["is_interchange"] else line_color(int(r["line_num"])) if pd.notna(r["line_num"]) else "#A7B0BC",
        axis=1,
    )
    return df


@st.cache_data(show_spinner=False)
def get_network_edges() -> pd.DataFrame:
    """Build deduplicated metro track edges solely from stationInfo.csv neighbour adjacency."""
    cat = get_station_catalog()
    if cat.empty:
        return pd.DataFrame()
    coords = cat.set_index("stationID")[["name", "lat", "lon", "line_num", "is_interchange", "color"]].to_dict("index")
    seen = set()
    rows = []
    for r in cat.itertuples():
        for nb in r.neighbours:
            if nb in coords and nb != r.stationID:
                pair = tuple(sorted((r.stationID, nb)))
                if pair in seen:
                    continue
                seen.add(pair)
                nb_info = coords[nb]
                # Determine shared or non-interchange line colour if unambiguous
                l1 = None if r.is_interchange else int(r.line_num)
                l2 = None if nb_info["is_interchange"] else int(nb_info["line_num"])
                if l1 is not None and l2 is not None and l1 == l2:
                    e_line = f"Line {l1}"
                    e_color = line_color(l1)
                elif l1 is not None and l2 is None:
                    e_line = f"Line {l1}"
                    e_color = line_color(l1)
                elif l2 is not None and l1 is None:
                    e_line = f"Line {l2}"
                    e_color = line_color(l2)
                else:
                    e_line = "Interchange Link"
                    e_color = "#6E85A3"
                rows.append(
                    {
                        "u": r.stationID,
                        "v": nb,
                        "u_name": r.name,
                        "v_name": nb_info["name"],
                        "u_lat": r.lat,
                        "u_lon": r.lon,
                        "v_lat": nb_info["lat"],
                        "v_lon": nb_info["lon"],
                        "line_label": e_line,
                        "color": e_color,
                    }
                )
    return pd.DataFrame(rows)


@st.cache_data(show_spinner="Loading Shanghai Metro ridership dataset...")
def get_flow_data() -> pd.DataFrame:
    """Load preprocessed 10-min station flow and enrich with calendar flags."""
    df = load_flow()
    df["station"] = df["station"].astype(str).str.strip()
    df["hour"] = df["timestamp"].dt.hour.astype("int8")
    df["date"] = df["timestamp"].dt.normalize()
    df["month"] = df["timestamp"].dt.to_period("M").astype(str)
    df["dow_num"] = df["timestamp"].dt.dayofweek.astype("int8")
    df["dow"] = df["timestamp"].dt.day_name()
    df["is_workday"] = is_workday(df["timestamp"]).astype("int8")
    df["day_type"] = np.where(df["is_workday"] == 1, "Workday", "Non-workday")
    return df


@st.cache_data(show_spinner=False)
def get_station_aggregates() -> pd.DataFrame:
    """Pre-aggregated per-station metrics joined with stationInfo metadata."""
    df = get_flow_data()
    cat = get_station_catalog()
    agg_dict = {
        "total_inflow": ("inflow", "sum"),
        "mean_inflow": ("inflow", "mean"),
        "median_inflow": ("inflow", "median"),
        "p95_inflow": ("inflow", lambda s: s.quantile(0.95)),
        "max_inflow": ("inflow", "max"),
        "intervals": ("inflow", "count"),
    }
    if "outflow" in df.columns:
        agg_dict["total_outflow"] = ("outflow", "sum")
        agg_dict["mean_outflow"] = ("outflow", "mean")
    for col in ("c_in", "hbo_in", "nhb_in"):
        if col in df.columns:
            agg_dict[col] = (col, "sum")

    st_agg = df.groupby("station", observed=True).agg(**agg_dict).reset_index()

    # Workday vs non-workday mean inflow per 10-min interval
    wd_means = (
        df.groupby(["station", "day_type"], observed=True)["inflow"]
        .mean()
        .unstack(fill_value=0)
        .reset_index()
    )
    st_agg = st_agg.merge(wd_means, on="station", how="left")
    if "Workday" not in st_agg.columns:
        st_agg["Workday"] = 0.0
    if "Non-workday" not in st_agg.columns:
        st_agg["Non-workday"] = 0.0

    # Peak hour per station
    hr_means = df.groupby(["station", "hour"], observed=True)["inflow"].mean()
    peak_hr = hr_means.groupby(level=0).idxmax().apply(lambda x: x[1]).rename("peak_hour").reset_index()
    st_agg = st_agg.merge(peak_hr, on="station", how="left")

    if {"c_in", "hbo_in", "nhb_in"}.issubset(st_agg.columns):
        tot_p = (st_agg["c_in"] + st_agg["hbo_in"] + st_agg["nhb_in"]).replace(0, np.nan)
        st_agg["commute_share_pct"] = (st_agg["c_in"] / tot_p * 100).fillna(0.0)

    merged = st_agg.merge(cat, left_on="station", right_on="stationID", how="left")
    merged["name"] = merged["name"].fillna("Station " + merged["station"])
    merged["line_label"] = merged["line_label"].fillna("Unmapped")
    merged["is_interchange"] = merged["is_interchange"].fillna(False)
    merged["color"] = merged["color"].fillna("#2878C8")
    return merged


@st.cache_data(show_spinner=False)
def get_daily_aggregates() -> pd.DataFrame:
    df = get_flow_data()
    cols = {"total_inflow": ("inflow", "sum"), "mean_inflow": ("inflow", "mean"), "stations_active": ("station", "nunique")}
    if "outflow" in df.columns:
        cols["total_outflow"] = ("outflow", "sum")
    for col in ("c_in", "hbo_in", "nhb_in"):
        if col in df.columns:
            cols[col] = (col, "sum")
    daily = df.groupby(["date", "day_type", "dow", "dow_num"], observed=True).agg(**cols).reset_index()
    return daily.sort_values("date").reset_index(drop=True)


@st.cache_data(show_spinner=False)
def get_platform_status() -> dict:
    """Return honest dataset metadata and file processing timestamps."""
    status = {
        "available": FLOW_FILE.exists(),
        "date_min": "—",
        "date_max": "—",
        "last_processed": "—",
        "stations": 0,
        "rows": 0,
        "lines_detected": len(LINE_ORDER),
    }
    if FLOW_FILE.exists():
        mtime = datetime.fromtimestamp(FLOW_FILE.stat().st_mtime)
        status["last_processed"] = mtime.strftime("%d %b %Y, %H:%M")
        df = get_flow_data()
        status["date_min"] = f"{df['timestamp'].min():%d %b %Y}"
        status["date_max"] = f"{df['timestamp'].max():%d %b %Y}"
        status["stations"] = int(df["station"].nunique())
        status["rows"] = int(len(df))
    return status


@st.cache_data(show_spinner=False)
def get_cleaning_log() -> dict | None:
    p = PROC / "cleaning_log.json"
    if p.exists():
        return json.loads(p.read_text())
    return None


@st.cache_data(show_spinner=False)
def get_metrics() -> dict | None:
    if METRICS_FILE.exists():
        return json.loads(METRICS_FILE.read_text())
    return None


@st.cache_data(show_spinner=False)
def get_test_predictions() -> pd.DataFrame | None:
    if PREDS_FILE.exists():
        return pd.read_csv(PREDS_FILE, parse_dates=["timestamp"], dtype={"station": str})
    return None


@st.cache_data(show_spinner=False)
def get_raw_sample(nrows: int = 25000) -> pd.DataFrame | None:
    raw_path = RAW / "metroData_InOutFlow.csv"
    if not raw_path.exists():
        return None
    df = pd.read_csv(raw_path, nrows=nrows, skipinitialspace=True)
    df.columns = [c.strip() for c in df.columns]
    return df


@st.cache_data(show_spinner=False)
def get_weather_hourly_clean() -> pd.DataFrame | None:
    path = RAW / "shanghai_weatherHourly.csv"
    if not path.exists():
        return None
    w = pd.read_csv(path, skipinitialspace=True)
    w.columns = [c.strip() for c in w.columns]
    if "date" in w.columns:
        w["timestamp"] = pd.to_datetime(w["date"].astype(str).str.strip(), errors="coerce")
        w["date_day"] = w["timestamp"].dt.normalize()
    return w


def filter_flow(
    df: pd.DataFrame,
    date_range=None,
    line_labels=None,
    stations=None,
    day_types=None,
    hour_range=(6, 22),
) -> pd.DataFrame:
    """Apply consistent interactive filters across pages without mutating cached frames."""
    out = df
    if date_range and len(date_range) == 2:
        d0, d1 = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
        out = out[(out["date"] >= d0) & (out["date"] <= d1)]
    if line_labels:
        cat = get_station_catalog()
        line_stations = set(cat[cat["line_label"].isin(line_labels)]["stationID"])
        out = out[out["station"].isin(line_stations)]
    if stations:
        out = out[out["station"].isin(stations)]
    if day_types and len(day_types) < 2:
        out = out[out["day_type"].isin(day_types)]
    if hour_range:
        out = out[(out["hour"] >= hour_range[0]) & (out["hour"] <= hour_range[1])]
    return out
