"""Inspect and clean the raw Shanghai metro in/out-flow file.

Usage:
    python -m src.preprocessing --inspect    # print columns + head, detected mapping
    python -m src.preprocessing              # clean -> data/processed/flow_clean.csv.gz

If auto-detection picks the wrong columns, create data/column_map.json, e.g.
    {"station": "stationID", "time": "startTime", "inflow": "inFlow", "date": null}
"""
import argparse
import json
import re

import pandas as pd

from .common import COLUMN_MAP_FILE, FLOW_FILE, PROC, RAW

CANDIDATES = {
    "station": ["stationid", "station", "stationno", "stationindex", "stat", "id"],
    "time": ["timestamp", "datetime", "starttime", "time", "timeslot", "slot", "timeinterval"],
    "date": ["date", "day"],
    "inflow": ["inflow", "in", "flowin", "inflowcount", "entry", "entries"],
    "outflow": ["outflow", "out", "flowout", "outflowcount", "exit", "exits"],
}


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def find_flow_file():
    files = sorted(RAW.glob("*.csv"))
    hits = [f for f in files if "inout" in norm(f.name) or "inflow" in norm(f.name)]
    if not hits:
        raise FileNotFoundError(
            f"No in/out-flow CSV found in {RAW}. Files present: {[f.name for f in files]}")
    return hits[0]


def detect_columns(cols):
    mapping = {}
    if COLUMN_MAP_FILE.exists():
        mapping.update(json.loads(COLUMN_MAP_FILE.read_text()))
    lookup = {norm(c): c for c in cols}
    for key, cands in CANDIDATES.items():
        if key in mapping:
            continue
        mapping[key] = next((lookup[c] for c in cands if c in lookup), None)
    return mapping


def build_timestamp(df, m):
    t = df[m["time"]]
    if m.get("date"):
        d = pd.to_datetime(df[m["date"]].astype(str))
        if pd.api.types.is_numeric_dtype(t):
            lo, hi = t.min(), t.max()
            if hi <= 24:                        # hour of day
                return d + pd.to_timedelta(t, unit="h")
            if hi <= 144:                       # 10-minute slot index
                if lo >= 1:
                    t = t - 1                   # 1-based slots
                return d + pd.to_timedelta(t * 10, unit="min")
            raise ValueError("Numeric time column not understood; set it in column_map.json")
        return d + pd.to_timedelta(t.astype(str))
    return pd.to_datetime(t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inspect", action="store_true")
    args = ap.parse_args()

    path = find_flow_file()
    head = pd.read_csv(path, nrows=5)
    print(f"File: {path.name}\nColumns: {list(head.columns)}\n{head}\n")
    m = detect_columns(head.columns)
    print("Detected mapping:", m)
    if args.inspect:
        return
    if not (m["station"] and m["time"] and m["inflow"]):
        raise SystemExit("Could not detect station/time/inflow columns. "
                         "Create data/column_map.json (see module docstring).")

    use = [c for c in {m["station"], m["time"], m.get("date"), m["inflow"], m.get("outflow")} if c]
    df = pd.read_csv(path, usecols=use)
    log = {"rows_raw": len(df)}

    out = pd.DataFrame({
        "station": df[m["station"]].astype(str),
        "timestamp": build_timestamp(df, m),
        "inflow": pd.to_numeric(df[m["inflow"]], errors="coerce"),
    })
    if m.get("outflow"):
        out["outflow"] = pd.to_numeric(df[m["outflow"]], errors="coerce")

    out = out.dropna(subset=["station", "timestamp", "inflow"])
    log["rows_after_dropna"] = len(out)
    out = out[out["inflow"] >= 0]
    log["rows_after_negative_removed"] = len(out)
    dup = int(out.duplicated(["station", "timestamp"]).sum())
    log["duplicate_station_timestamp_rows"] = dup
    if dup:   # counts split across duplicate rows -> add them
        out = out.groupby(["station", "timestamp"], as_index=False).sum(numeric_only=True)
    out = out.sort_values(["station", "timestamp"]).reset_index(drop=True)
    gaps = out.groupby("station")["timestamp"].diff().dropna()
    mins = (gaps.dt.total_seconds() / 60).round().astype(int)
    log["smallest_gaps_minutes"] = sorted(mins[mins > 0].unique().tolist())[:6]
    log["stations"] = int(out["station"].nunique())
    log["date_min"], log["date_max"] = str(out["timestamp"].min()), str(out["timestamp"].max())

    PROC.mkdir(parents=True, exist_ok=True)
    out.to_csv(FLOW_FILE, index=False)
    (PROC / "cleaning_log.json").write_text(json.dumps(log, indent=2))
    print("Cleaning log:", json.dumps(log, indent=2))
    print("Check that 'smallest_gaps_minutes' starts with 10 -> confirms 10-minute intervals.")


if __name__ == "__main__":
    main()
