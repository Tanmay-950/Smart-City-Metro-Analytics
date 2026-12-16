"""Shared paths, constants and loaders."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
MODELS = ROOT / "models"

FLOW_FILE = PROC / "flow_clean.csv.gz"
PREDS_FILE = PROC / "test_predictions.csv.gz"
MODEL_FILE = MODELS / "model.joblib"
METRICS_FILE = MODELS / "metrics.json"
COLUMN_MAP_FILE = ROOT / "data" / "column_map.json"   # optional manual override

# Mainland-China public-holiday calendar for May-Aug 2017.
# VERIFY against an official source before submitting.
HOLIDAYS = pd.to_datetime(["2017-05-01", "2017-05-28", "2017-05-29", "2017-05-30"])
MAKEUP_WORKDAYS = pd.to_datetime(["2017-05-27"])


def is_workday(dates: pd.Series) -> pd.Series:
    d = pd.to_datetime(dates).dt.normalize()
    base = (d.dt.dayofweek < 5) & ~d.isin(HOLIDAYS)
    return (base | d.isin(MAKEUP_WORKDAYS)).astype("int8")


def load_flow() -> pd.DataFrame:
    if not FLOW_FILE.exists():
        raise FileNotFoundError("Run `python -m src.preprocessing` first.")
    return pd.read_csv(FLOW_FILE, parse_dates=["timestamp"], dtype={"station": str})


def load_metrics():
    if METRICS_FILE.exists():
        return json.loads(METRICS_FILE.read_text())
    return None
