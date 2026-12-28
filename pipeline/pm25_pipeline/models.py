from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd


def _regression_metrics(actual: np.ndarray, predicted: np.ndarray) -> tuple[float | None, float | None]:
    if len(actual) == 0:
        return None, None
    difference = actual - predicted
    return float(np.mean(np.abs(difference))), float(np.sqrt(np.mean(difference**2)))


def chronological_sequence_indices(target_times: list[datetime], train_fraction: float = 0.7, validation_fraction: float = 0.15) -> tuple[list[int], list[int], list[int]]:
    if not 0 < train_fraction < 1 or not 0 < validation_fraction < 1 or train_fraction + validation_fraction >= 1:
        raise ValueError("split fractions must be positive and sum to less than one")
    timestamps = sorted(set(target_times))
    train_end = max(1, int(len(timestamps) * train_fraction))
    validation_end = min(len(timestamps) - 1, train_end + max(1, int(len(timestamps) * validation_fraction)))
    train_times = set(timestamps[:train_end])
    validation_times = set(timestamps[train_end:validation_end])
    test_times = set(timestamps[validation_end:])
    return (
        [index for index, timestamp in enumerate(target_times) if timestamp in train_times],
        [index for index, timestamp in enumerate(target_times) if timestamp in validation_times],
        [index for index, timestamp in enumerate(target_times) if timestamp in test_times],
    )


def purge_overlapping_sequences(train_indices: list[int], test_indices: list[int], target_times: list[datetime], sequence_length: int) -> tuple[list[int], list[int]]:
    if not train_indices or not test_indices:
        return train_indices, test_indices
    cutoff = max(target_times[index] for index in train_indices) + pd.Timedelta(hours=sequence_length)
    return train_indices, [index for index in test_indices if target_times[index] >= cutoff]


def _continuous_sequences(frame: pd.DataFrame, sequence_length: int) -> tuple[np.ndarray, np.ndarray, list[datetime]]:
    sequences: list[np.ndarray] = []
    targets: list[float] = []
    target_times: list[datetime] = []
    for _, station in frame.sort_values("timestamp").groupby("station_id"):
        station = station.sort_values("timestamp").reset_index(drop=True)
        values = pd.to_numeric(station["pm25"], errors="coerce").to_numpy(dtype=float)
        targets_column = pd.to_numeric(station["target_pm25"], errors="coerce").to_numpy(dtype=float)
        times = pd.to_datetime(station["timestamp"], utc=True).to_numpy()
        for end in range(sequence_length, len(station)):
            window = values[end - sequence_length:end]
            contiguous = all(times[index + 1] - times[index] == np.timedelta64(1, "h") for index in range(end - sequence_length, end - 1))
            if contiguous and np.isfinite(window).all() and np.isfinite(targets_column[end - 1]):
                sequences.append(window)
                targets.append(float(targets_column[end - 1]))
                target_times.append(pd.Timestamp(times[end - 1]).to_pydatetime())
    return np.asarray(sequences, dtype=np.float32), np.asarray(targets, dtype=np.float32), target_times


def _lstm_metrics(frame: pd.DataFrame, sequence_length: int, minimum_windows: int) -> dict[str, Any]:
    x, y, target_times = _continuous_sequences(frame, sequence_length)
    if len(y) < minimum_windows:
        return {"model": "PyTorch LSTM", "mae": None, "rmse": None, "samples": int(len(y)), "reason": f"Insufficient contiguous windows ({len(y)} < {minimum_windows})."}
    try:
        import torch
        from torch import nn
    except ImportError:
        return {"model": "PyTorch LSTM", "mae": None, "rmse": None, "samples": int(len(y)), "reason": "PyTorch is not installed."}

    train_indices, validation_indices, test_indices = chronological_sequence_indices(target_times)
    validation_indices, test_indices = purge_overlapping_sequences(validation_indices, test_indices, target_times, sequence_length)
    train_indices, validation_indices = purge_overlapping_sequences(train_indices, validation_indices, target_times, sequence_length)
    train_indices = train_indices + validation_indices
    train_x, test_x = x[train_indices], x[test_indices]
    train_y, test_y = y[train_indices], y[test_indices]
    if len(test_y) == 0:
        return {"model": "PyTorch LSTM", "mae": None, "rmse": None, "samples": 0, "reason": "Insufficient chronological holdout samples."}

    mean = float(train_x.mean())
    scale = float(train_x.std()) or 1.0
    train_tensor = torch.tensor(((train_x - mean) / scale).reshape(-1, sequence_length, 1), dtype=torch.float32)
    target_tensor = torch.tensor((train_y - mean) / scale, dtype=torch.float32).reshape(-1, 1)
    test_tensor = torch.tensor(((test_x - mean) / scale).reshape(-1, sequence_length, 1), dtype=torch.float32)

    class SmallLSTM(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.lstm = nn.LSTM(input_size=1, hidden_size=16, batch_first=True)
            self.output = nn.Linear(16, 1)

        def forward(self, values: torch.Tensor) -> torch.Tensor:
            result, _ = self.lstm(values)
            return self.output(result[:, -1, :])

    torch.manual_seed(17)
    model = SmallLSTM()
    optimizer = torch.optim.Adam(model.parameters(), lr=0.01)
    loss_function = nn.MSELoss()
    for _ in range(30):
        optimizer.zero_grad()
        loss = loss_function(model(train_tensor), target_tensor)
        loss.backward()
        optimizer.step()
    with torch.no_grad():
        prediction = model(test_tensor).squeeze(-1).numpy() * scale + mean
    mae, rmse = _regression_metrics(test_y, prediction)
    return {
        "model": "PyTorch LSTM", "mae": mae, "rmse": rmse, "samples": int(len(test_y)),
        "train_start_at": min(target_times[index] for index in train_indices).isoformat(),
        "train_end_at": max(target_times[index] for index in train_indices).isoformat(),
        "test_start_at": min(target_times[index] for index in test_indices).isoformat(),
        "test_end_at": max(target_times[index] for index in test_indices).isoformat(),
    }


def train_lstm_artifact(frame: pd.DataFrame, artifact_dir: str, sequence_length: int = 24, minimum_windows: int = 50):
    import os
    from pathlib import Path
    import torch
    from torch import nn

    x, y, _ = _continuous_sequences(frame, sequence_length)
    if len(y) < minimum_windows:
        return None

    mean = float(x.mean())
    scale = float(x.std()) or 1.0
    train_x = torch.tensor(((x - mean) / scale).reshape(-1, sequence_length, 1), dtype=torch.float32)
    train_y = torch.tensor((y - mean) / scale, dtype=torch.float32).reshape(-1, 1)

    class SmallLSTM(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.lstm = nn.LSTM(input_size=1, hidden_size=16, batch_first=True)
            self.output = nn.Linear(16, 1)

        def forward(self, values: torch.Tensor) -> torch.Tensor:
            result, _ = self.lstm(values)
            return self.output(result[:, -1, :])

    torch.manual_seed(17)
    model = SmallLSTM()
    optimizer = torch.optim.Adam(model.parameters(), lr=0.01)
    loss_function = nn.MSELoss()
    for _ in range(50):
        optimizer.zero_grad()
        loss = loss_function(model(train_x), train_y)
        loss.backward()
        optimizer.step()
    directory = Path(artifact_dir)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / "lstm.pt"
    temporary = directory / "lstm.pt.tmp"
    torch.save({"state_dict": model.state_dict(), "mean": mean, "scale": scale, "sequence_length": sequence_length}, temporary)
    os.replace(temporary, target)
    return target


def validate_training_artifact(artifact_path: str, metadata: dict[str, Any]) -> None:
    import hashlib
    from pathlib import Path

    artifact = Path(artifact_path)
    if not artifact.is_file() or metadata.get("source") != "OpenAQ" or metadata.get("lstm_available") is not True:
        raise ValueError("invalid model artifact provenance")
    expected_hash = metadata.get("artifact_sha256")
    if not isinstance(expected_hash, str) or len(expected_hash) != 64:
        raise ValueError("invalid model artifact hash metadata")
    actual_hash = hashlib.sha256(artifact.read_bytes()).hexdigest()
    if actual_hash != expected_hash:
        raise ValueError("model artifact hash mismatch")


def predict_next_hour(artifact_path: str, values: list[float]) -> float:
    import torch
    from torch import nn

    artifact = torch.load(artifact_path, map_location="cpu", weights_only=True)
    if not isinstance(artifact, dict):
        raise ValueError("invalid model artifact")
    try:
        sequence_length = artifact["sequence_length"]
        mean = float(artifact["mean"])
        scale = float(artifact["scale"])
        state_dict = artifact["state_dict"]
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("invalid model artifact metadata") from exc
    if isinstance(sequence_length, bool) or not isinstance(sequence_length, int) or sequence_length < 1 or not np.isfinite([mean, scale]).all() or scale <= 0 or not isinstance(state_dict, dict):
        raise ValueError("invalid model artifact metadata")
    if len(values) != sequence_length or not np.isfinite(values).all():
        raise ValueError(f"exactly {sequence_length} finite values are required")

    class SmallLSTM(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.lstm = nn.LSTM(input_size=1, hidden_size=16, batch_first=True)
            self.output = nn.Linear(16, 1)

        def forward(self, items: torch.Tensor) -> torch.Tensor:
            result, _ = self.lstm(items)
            return self.output(result[:, -1, :])

    model = SmallLSTM()
    try:
        model.load_state_dict(state_dict)
    except (RuntimeError, TypeError) as exc:
        raise ValueError("invalid model artifact weights") from exc
    model.eval()
    normalized = (np.asarray(values, dtype=np.float32) - mean) / scale
    with torch.no_grad():
        result = model(torch.tensor(normalized.reshape(1, sequence_length, 1), dtype=torch.float32)).item()
    return float(result * float(artifact["scale"]) + float(artifact["mean"]))


def evaluate_models(frame: pd.DataFrame, minimum_lstm_windows: int = 50, sequence_length: int = 24) -> dict[str, Any]:
    required = {"station_id", "timestamp", "pm25", "target_pm25"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"missing model columns: {', '.join(sorted(missing))}")
    data = frame.dropna(subset=["target_pm25"]).sort_values(["timestamp", "station_id"]).reset_index(drop=True)
    if data.empty:
        return {"metrics": [
            {"model": "Last hour baseline", "mae": None, "rmse": None, "samples": 0},
            {"model": "Spark GBT", "mae": None, "rmse": None, "samples": 0, "reason": "No training rows."},
            _lstm_metrics(frame, sequence_length, minimum_lstm_windows),
        ], "predictions": []}

    train, validation, test = _temporal_row_split(data)
    train = pd.concat([train, validation], ignore_index=True)
    y_train = train["target_pm25"].to_numpy(dtype=float)
    y_test = test["target_pm25"].to_numpy(dtype=float)
    baseline = test["pm25"].to_numpy(dtype=float)
    base_mae, base_rmse = _regression_metrics(y_test, baseline)
    metric_range = {
        "train_start_at": train["timestamp"].min().isoformat(),
        "train_end_at": train["timestamp"].max().isoformat(),
        "test_start_at": test["timestamp"].min().isoformat(),
        "test_end_at": test["timestamp"].max().isoformat(),
    }
    metrics: list[dict[str, Any]] = [{"model": "Last hour baseline", "mae": base_mae, "rmse": base_rmse, "samples": int(len(y_test)), **metric_range}]

    try:
        from pyspark.ml.feature import VectorAssembler
        from pyspark.ml.regression import GBTRegressor
        from pyspark.sql import SparkSession

        spark = SparkSession.builder.master("local[*]").appName("pm25-gbt-eval").config("spark.ui.enabled", "false").getOrCreate()
        train_pdf = train[["pm25", "hour", "day_of_week", "target_pm25"]].copy()
        test_pdf = test[["pm25", "hour", "day_of_week", "target_pm25"]].copy()
        train_sdf = spark.createDataFrame(train_pdf)
        test_sdf = spark.createDataFrame(test_pdf)
        assembler = VectorAssembler(inputCols=["pm25", "hour", "day_of_week"], outputCol="features")
        model = GBTRegressor(featuresCol="features", labelCol="target_pm25", maxIter=20, maxDepth=3, seed=17).fit(assembler.transform(train_sdf))
        predicted = model.transform(assembler.transform(test_sdf)).select("prediction").toPandas()["prediction"].to_numpy(dtype=float)
        gbt_mae, gbt_rmse = _regression_metrics(y_test, predicted)
        metrics.append({"model": "Spark GBT", "mae": gbt_mae, "rmse": gbt_rmse, "samples": int(len(y_test)), **metric_range})
        spark.stop()
    except Exception as exc:
        metrics.append({"model": "Spark GBT", "mae": None, "rmse": None, "samples": int(len(y_test)), **metric_range, "reason": f"Spark GBT unavailable: {type(exc).__name__}: {exc}"})

    metrics.append(_lstm_metrics(frame, sequence_length, minimum_lstm_windows))
    return {"metrics": metrics, "predictions": [
        {"station_id": str(row.station_id), "timestamp": row.timestamp.isoformat(), "value": float(row.pm25)}
        for row in data.itertuples(index=False)
    ]}


def _temporal_row_split(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    timestamps = sorted(frame["timestamp"].drop_duplicates())
    if len(timestamps) < 3:
        cutoff = max(1, int(len(frame) * 0.7))
        return frame.iloc[:cutoff], frame.iloc[cutoff:cutoff], frame.iloc[cutoff:]
    train_end = max(1, int(len(timestamps) * 0.7))
    validation_end = min(len(timestamps) - 1, train_end + max(1, int(len(timestamps) * 0.15)))
    train_times = set(timestamps[:train_end])
    validation_times = set(timestamps[train_end:validation_end])
    test_times = set(timestamps[validation_end:])
    return (frame[frame["timestamp"].isin(train_times)], frame[frame["timestamp"].isin(validation_times)], frame[frame["timestamp"].isin(test_times)])
