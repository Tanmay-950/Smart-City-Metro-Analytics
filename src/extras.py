"""Loaders for the optional MetroFlow side files (weather, station info).
Column names are auto-detected, so they work even if the headers differ slightly."""
import pandas as pd

from .common import RAW


def _read(path):
    d = pd.read_csv(path, skipinitialspace=True)
    d.columns = [c.strip() for c in d.columns]
    return d


def _parse_dt(s):
    s = s.astype(str).str.strip()
    if s.str.fullmatch(r"\d{10}").all():
        return pd.to_datetime(s, format="%Y%m%d%H", errors="coerce")
    if s.str.fullmatch(r"\d{8}").all():
        return pd.to_datetime(s, format="%Y%m%d", errors="coerce")
    return pd.to_datetime(s, errors="coerce")


def weather_daily():
    """Return {"daily": DataFrame(date + weather columns), "rain_col": name|None} or None."""
    files = [f for f in RAW.glob("*.csv") if any(k in f.name.lower() for k in ("weather", "meteo"))]
    if not files:
        return None
    w = _read(files[0])
    low = {c.lower(): c for c in w.columns}
    dcol = next((low[k] for k in low if k in ("datetime", "date_time", "timestamp", "time")), None) \
        or next((low[k] for k in low if "date" in k), None) \
        or next((low[k] for k in low if "time" in k), None)
    if dcol is None:
        return None
    dt = _parse_dt(w[dcol])
    hcol = next((low[k] for k in low if k in ("hour", "hr", "hours")), None)
    if hcol is not None and dt.dt.hour.eq(0).all():
        dt = dt + pd.to_timedelta(pd.to_numeric(w[hcol], errors="coerce"), unit="h")
    w["date"] = dt.dt.normalize()
    skip = {dcol, hcol, "date"}
    num = [c for c in w.select_dtypes("number").columns if c not in skip and w[c].nunique() > 1]
    w = w.dropna(subset=["date"])
    rain = [c for c in num if any(k in c.lower() for k in ("rain", "precip"))]
    agg = {c: ("sum" if c in rain else "mean") for c in num}
    daily = w.groupby("date").agg(agg).reset_index()
    return {"daily": daily, "rain_col": rain[0] if rain else None}


def weather_hourly():
    """Load hourly MetroFlow weather with prefixed feature names."""
    path = RAW / "shanghai_weatherHourly.csv"
    if not path.exists():
        raise FileNotFoundError(f"Required weather file is missing: {path}")
    weather = _read(path)
    required = {
        "date",
        "temperature_2m",
        "apparent_temperature",
        "rain",
        "wind_speed_10m",
    }
    missing = sorted(required - set(weather.columns))
    if missing:
        raise ValueError(f"{path} is missing required columns: {', '.join(missing)}")

    weather["hour_timestamp"] = _parse_dt(weather["date"]).dt.floor("h")
    weather = weather.dropna(subset=["hour_timestamp"])
    columns = sorted(required - {"date"})
    weather = weather[["hour_timestamp", *columns]].rename(
        columns={column: f"w_{column}" for column in columns}
    )
    for column in weather.columns.difference(["hour_timestamp"]):
        weather[column] = pd.to_numeric(weather[column], errors="coerce")
    if weather["hour_timestamp"].duplicated().any():
        raise ValueError(f"{path} contains duplicate hourly timestamps")
    return weather


def station_labels():
    """Return {station_id(str): 'id name (line)'}; empty dict if no usable file."""
    f = RAW / "stationInfo.csv"
    if not f.exists():
        return {}
    try:
        s = _read(f)
        low = {c.lower(): c for c in s.columns}
        idc = next((low[k] for k in low if k in ("stationid", "station_id", "station", "id")), None) \
            or next((low[k] for k in low if "station" in k and "name" not in k), s.columns[0])
        real = {k: v for k, v in low.items() if not k.startswith("unnamed")}
        namec = real.get("name") or next((v for k, v in real.items() if "name" in k), None)
        linec = next((v for k, v in real.items() if k == "line" or k.endswith("line")), None)
        out = {}
        for _, r in s.iterrows():
            lab = str(r[idc]).strip()
            if namec:
                lab += f" {str(r[namec]).strip()}"
            if linec:
                lab += f" (line {str(r[linec]).strip()})"
            out[str(r[idc]).strip()] = lab
        return out
    except Exception:
        return {}
