"""Train + evaluate. Chronological split, baselines vs ML models, MAE/RMSE.

    python -m src.train_model [--train-sample 400000] [--stations 0]
"""
import argparse
import json

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression

from .common import METRICS_FILE, MODEL_FILE, MODELS, PREDS_FILE, load_flow
from .features import FEATURES_LIN, FEATURES_ML, add_features, complete_grid, operating_hours


def score(y, p):
    e = np.asarray(y, dtype="float64") - np.asarray(p, dtype="float64")
    return {"mae": float(np.mean(np.abs(e))), "rmse": float(np.sqrt(np.mean(e ** 2)))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train-sample", type=int, default=400_000, help="rows sampled for fitting (0=all)")
    ap.add_argument("--stations", type=int, default=0, help="use only the N busiest stations (0=all)")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    flow = load_flow()
    if args.stations:
        top = flow.groupby("station")["inflow"].sum().nlargest(args.stations).index
        flow = flow[flow["station"].isin(top)]
    hours = operating_hours(flow)
    codes = {s: i for i, s in enumerate(sorted(flow["station"].unique()))}

    g = add_features(complete_grid(flow), codes)
    g = g[g["hour"].isin(hours)].dropna(subset=["lag1008"]).copy()   # need a full week of history

    # ---- chronological split by DATE: 70% / 15% / 15% ----
    dates = np.sort(g["timestamp"].dt.normalize().unique())
    i1, i2 = int(len(dates) * 0.70), int(len(dates) * 0.85)
    d_tr, d_va, d_te = dates[:i1], dates[i1:i2], dates[i2:]
    day = g["timestamp"].dt.normalize()
    tr, va, te = g[day.isin(d_tr)], g[day.isin(d_va)], g[day.isin(d_te)]
    assert tr["timestamp"].max() < va["timestamp"].min() <= te["timestamp"].min()

    fit = tr.sample(args.train_sample, random_state=args.seed) if 0 < args.train_sample < len(tr) else tr
    models = {
        "linear_regression": (LinearRegression(), FEATURES_LIN),
        "random_forest": (RandomForestRegressor(n_estimators=100, max_depth=20, min_samples_leaf=5,
                                                n_jobs=-1, random_state=args.seed), FEATURES_ML),
    }
    results = {
        "baseline_last_interval": {"val": score(va["inflow"], va["lag1"]), "test": score(te["inflow"], te["lag1"])},
        "baseline_same_time_last_week": {"val": score(va["inflow"], va["lag1008"]), "test": score(te["inflow"], te["lag1008"])},
    }
    fitted, test_pred = {}, {}
    for name, (mdl, feats) in models.items():
        mdl.fit(fit[feats], fit["inflow"])
        pv = np.clip(mdl.predict(va[feats]), 0, None)
        pt = np.clip(mdl.predict(te[feats]), 0, None)
        results[name] = {"val": score(va["inflow"], pv), "test": score(te["inflow"], pt)}
        fitted[name], test_pred[name] = (mdl, feats), pt

    # Model selection uses VALIDATION only; test is reported, never used to choose.
    best = min(models, key=lambda n: results[n]["val"]["rmse"])
    mdl, feats = fitted[best]
    MODELS.mkdir(exist_ok=True)
    joblib.dump({"model": mdl, "features": feats, "station_codes": codes, "name": best, "hours": hours}, MODEL_FILE)

    out = te[["station", "timestamp", "inflow", "lag1"]].rename(columns={"inflow": "actual", "lag1": "pred_baseline"})
    out["pred_model"] = test_pred[best]
    out.to_csv(PREDS_FILE, index=False)

    fmt = lambda a: [str(pd.Timestamp(a[0]).date()), str(pd.Timestamp(a[-1]).date())]
    metrics = {
        "target": "passenger inflow at a station in a 10-minute interval, predicted from data up to the previous interval",
        "units": "passengers per station per 10-minute interval",
        "splits": {"train": fmt(d_tr), "validation": fmt(d_va), "test": fmt(d_te)},
        "rows": {"train_total": len(tr), "train_used_for_fit": len(fit), "validation": len(va), "test": len(te)},
        "stations": len(codes), "operating_hours": hours,
        "selected_model": best, "results": results,
        "mean_actual_inflow_test": float(te["inflow"].mean()),
    }
    METRICS_FILE.write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
