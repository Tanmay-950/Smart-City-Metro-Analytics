"""Leakage-safe features. Every lag/rolling feature is shifted, so the row for
time t only uses values observed at t-10min or earlier."""
import pandas as pd

from .common import is_workday

LAGS = [1, 2, 3, 6, 144, 1008]          # 10 min ... 1 day ... 1 week (10-min steps)
CAL = ["hour", "slot", "dow", "is_workday"]
LAGF = [f"lag{k}" for k in LAGS] + ["roll6", "roll18"]
FEATURES_ML = ["station_code"] + CAL + LAGF      # random forest
FEATURES_LIN = CAL + LAGF                        # linear model (no arbitrary station id)


def complete_grid(flow):
    """One row per station x 10-min interval; intervals with no record = 0 passengers."""
    stations = sorted(flow["station"].unique())
    ts = pd.date_range(flow["timestamp"].min().normalize(),
                       flow["timestamp"].max().normalize() + pd.Timedelta(days=1)
                       - pd.Timedelta(minutes=10), freq="10min")
    idx = pd.MultiIndex.from_product([stations, ts], names=["station", "timestamp"])
    return (flow.set_index(["station", "timestamp"])["inflow"]
                .reindex(idx, fill_value=0).astype("float32").reset_index())


def operating_hours(flow):
    tot = flow.groupby(flow["timestamp"].dt.hour)["inflow"].sum()
    return sorted(int(h) for h in tot[tot > 0.01 * tot.max()].index)


def add_features(g, station_codes):
    g = g.sort_values(["station", "timestamp"]).reset_index(drop=True)
    grp = g.groupby("station", sort=False)["inflow"]
    for k in LAGS:
        g[f"lag{k}"] = grp.shift(k)
    sh = grp.shift(1)                                    # shift BEFORE rolling -> past only
    by = g["station"]
    g["roll6"] = sh.groupby(by, sort=False).rolling(6).mean().reset_index(level=0, drop=True)
    g["roll18"] = sh.groupby(by, sort=False).rolling(18).mean().reset_index(level=0, drop=True)
    ts = g["timestamp"]
    g["hour"] = ts.dt.hour.astype("int8")
    g["slot"] = (ts.dt.hour * 6 + ts.dt.minute // 10).astype("int16")
    g["dow"] = ts.dt.dayofweek.astype("int8")
    g["is_workday"] = is_workday(ts)
    g["station_code"] = g["station"].map(station_codes).astype("int16")
    return g
