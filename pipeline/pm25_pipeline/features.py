from __future__ import annotations

import pandas as pd


def make_hourly_features(frame: pd.DataFrame) -> pd.DataFrame:
    required = {"station_id", "timestamp", "pm25"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"missing columns: {', '.join(sorted(missing))}")
    data = frame.copy()
    data["timestamp"] = pd.to_datetime(data["timestamp"], utc=True, errors="coerce")
    data["pm25"] = pd.to_numeric(data["pm25"], errors="coerce")
    data = data.dropna(subset=["station_id", "timestamp", "pm25"])
    data = data.sort_values(["station_id", "timestamp"]).drop_duplicates(["station_id", "timestamp"], keep="last")
    data["hour"] = data["timestamp"].dt.hour
    data["day_of_week"] = data["timestamp"].dt.dayofweek
    data["target_pm25"] = data.groupby("station_id", sort=False)["pm25"].shift(-1)
    next_time = data.groupby("station_id", sort=False)["timestamp"].shift(-1)
    contiguous = (next_time - data["timestamp"]) == pd.Timedelta(hours=1)
    data.loc[~contiguous, "target_pm25"] = None
    return data.reset_index(drop=True)


def chronological_split(frame: pd.DataFrame, train_fraction: float = 0.7, validation_fraction: float = 0.15):
    if not 0 < train_fraction < 1 or not 0 < validation_fraction < 1 or train_fraction + validation_fraction >= 1:
        raise ValueError("split fractions must be positive and sum to less than one")
    ordered = frame.sort_values("timestamp").reset_index(drop=True)
    train_end = int(len(ordered) * train_fraction)
    validation_end = train_end + int(len(ordered) * validation_fraction)
    return ordered.iloc[:train_end].copy(), ordered.iloc[train_end:validation_end].copy(), ordered.iloc[validation_end:].copy()
