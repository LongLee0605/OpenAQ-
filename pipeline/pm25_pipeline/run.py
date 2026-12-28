from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from pyspark.sql import SparkSession

from .features import make_hourly_features
from .models import evaluate_models, predict_next_hour, train_lstm_artifact, validate_training_artifact
from .publish import write_result_atomic
from .schema import build_result
from .sources.openaq import OpenAQClient
from .spark_job import process_observations


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _spark_session() -> SparkSession:
    if os.name == "nt":
        os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
        os.environ.setdefault("PYSPARK_DRIVER_PYTHON", sys.executable)
    return (SparkSession.builder.master("local[*]")
            .appName("hanoi-pm25-pipeline")
            .config("spark.ui.enabled", "false")
            .config("spark.driver.host", "127.0.0.1")
            .config("spark.driver.bindAddress", "127.0.0.1")
            .getOrCreate())


def _run_pipeline(output_path: str | Path, artifact_dir: str | Path | None = None, train: bool = False) -> dict:
    now = _now()
    source = {"name": "OpenAQ", "kind": "live", "last_observed_at": None}
    try:
        client = OpenAQClient()
        stations, records = client.fetch_observations(since_hours=24 * 30, now=now)
    except Exception as exc:
        if train:
            raise RuntimeError(f"OpenAQ data fetch failed during model training: {type(exc).__name__}: {exc}") from exc
        payload = {
            "status": "unavailable", "generated_at": now.isoformat(), "source": source,
            "forecast": None, "history": [], "metrics": [], "stations": [],
            "message": f"Không lấy được dữ liệu OpenAQ: {type(exc).__name__}. Kiểm tra API key, mạng và trạng thái nguồn.",
        }
        result = build_result(payload)
        write_result_atomic(result, output_path)
        return result

    eligible = [station for station in stations if station.get("sensor_id")]
    if not records or not eligible:
        if train:
            raise RuntimeError(
                f"OpenAQ returned no usable Hanoi PM2.5 data: {len(eligible)} stations and {len(records)} hourly records. "
                "Check the location discovery results and available hourly observations."
            )
        payload = {
            "status": "unavailable", "generated_at": now.isoformat(), "source": source,
            "forecast": None, "history": [], "metrics": [], "stations": [],
            "message": "OpenAQ chưa trả về quan trắc PM2.5 theo giờ cho trạm Hà Nội đủ điều kiện.",
        }
        result = build_result(payload)
        write_result_atomic(result, output_path)
        return result

    spark = _spark_session()
    try:
        tuples = [(row["station_id"], row["timestamp"], float(row["pm25"])) for row in records]
        aggregated = process_observations(spark, tuples)
        local = aggregated.toPandas().rename(columns={"station_id": "station_id"})
    finally:
        spark.stop()

    local["timestamp"] = pd.to_datetime(local["timestamp"], utc=True)
    local["pm25"] = pd.to_numeric(local["pm25"], errors="coerce")
    feature_frame = make_hourly_features(local[["station_id", "timestamp", "pm25"]])
    latest_observation = feature_frame["timestamp"].max()
    source["last_observed_at"] = latest_observation.isoformat() if pd.notna(latest_observation) else None
    source["kind"] = "live"

    artifact_path = Path(artifact_dir) if artifact_dir else None
    if train:
        evaluation = evaluate_models(feature_frame)
        target_dir = artifact_path or Path("artifacts")
        target_dir.mkdir(parents=True, exist_ok=True)
        lstm_file = train_lstm_artifact(feature_frame, str(target_dir), sequence_length=24, minimum_windows=50)
        if lstm_file is None:
            raise RuntimeError(
                f"LSTM artifact was not created: insufficient contiguous hourly windows in {len(feature_frame)} rows. "
                "At least 50 training windows are required."
            )
        metadata = {
            "trained_at": now.isoformat(),
            "source": "OpenAQ",
            "locations": [station["location_id"] for station in eligible],
            "rows": int(len(feature_frame)),
            "metrics": evaluation["metrics"],
            "lstm_available": lstm_file is not None,
            "artifact_sha256": __import__("hashlib").sha256(lstm_file.read_bytes()).hexdigest() if lstm_file else None,
        }
        (target_dir / "training-metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
        return metadata

    if not artifact_path or not (artifact_path / "lstm.pt").exists() or not (artifact_path / "training-metadata.json").exists():
        payload = {
            "status": "unavailable", "generated_at": now.isoformat(), "source": source,
            "forecast": None, "history": [], "metrics": [], "stations": [],
            "message": "Đã nhận dữ liệu quan trắc nhưng chưa có artifact PyTorch hợp lệ. Chạy workflow train-model và tải artifact trước.",
        }
        result = build_result(payload)
        write_result_atomic(result, output_path)
        return result

    try:
        metadata = json.loads((artifact_path / "training-metadata.json").read_text(encoding="utf-8"))
        if not isinstance(metadata, dict):
            raise ValueError("training metadata must be an object")
        validate_training_artifact(str(artifact_path / "lstm.pt"), metadata)
        metrics = metadata.get("metrics", [])
        if not isinstance(metrics, list):
            raise ValueError("training metrics must be an array")
    except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
        result = build_result({
            "status": "unavailable", "generated_at": now.isoformat(), "source": source,
            "forecast": None, "history": [], "metrics": [], "stations": [],
            "message": f"Artifact mô hình không hợp lệ: {type(exc).__name__}.",
        })
        write_result_atomic(result, output_path)
        return result
    station_results = []
    for station in eligible:
        station_id = f"{station['location_id']}:{station['sensor_id']}"
        station_rows = feature_frame[feature_frame["station_id"] == station_id]
        valid = station_rows.dropna(subset=["pm25"]).sort_values("timestamp")
        if valid.empty:
            continue
        last_24 = valid.tail(24)
        times = pd.to_datetime(last_24["timestamp"], utc=True).tolist()
        contiguous = len(last_24) == 24 and all((times[index + 1] - times[index]).total_seconds() == 3600 for index in range(23))
        forecast = None
        if contiguous:
            try:
                predicted = predict_next_hour(str(artifact_path / "lstm.pt"), last_24["pm25"].astype(float).tolist())
                forecast = {"target_at": (times[-1] + pd.Timedelta(hours=1)).isoformat(), "value": max(0.0, predicted)}
            except Exception:
                forecast = None
        station_results.append({
            "id": station_id,
            "name": station["location_name"],
            "timezone": station["timezone"],
            "unit": station["unit"],
            "forecast": forecast,
            "history": [{"timestamp": row.timestamp.isoformat(), "value": float(row.pm25)} for row in valid.tail(48).itertuples()],
            "metrics": metrics,
        })

    available = [station for station in station_results if station["forecast"] is not None]
    if available:
        chosen = available[0]
        payload = {
            "status": "ready", "generated_at": now.isoformat(), "source": source,
            "forecast": {**chosen["forecast"], "station_id": chosen["id"]},
            "history": chosen["history"], "metrics": chosen["metrics"], "stations": station_results,
        }
    else:
        payload = {
            "status": "unavailable", "generated_at": now.isoformat(), "source": source,
            "forecast": None, "history": [], "metrics": metrics, "stations": station_results,
            "message": "Không có 24 quan trắc liên tục gần nhất cho một trạm; không tạo dự báo giờ kế tiếp.",
        }
    result = build_result(payload)
    write_result_atomic(result, output_path)
    return result


def run_pipeline(output_path: str | Path, artifact_dir: str | Path | None = None, train: bool = False) -> dict:
    try:
        return _run_pipeline(output_path, artifact_dir, train)
    except Exception as exc:
        if train:
            raise
        now = _now()
        result = build_result({
            "status": "unavailable", "generated_at": now.isoformat(),
            "source": {"name": "OpenAQ", "kind": "live", "last_observed_at": None},
            "forecast": None, "history": [], "metrics": [], "stations": [],
            "message": f"Pipeline lỗi khi xử lý dữ liệu: {type(exc).__name__}.",
        })
        write_result_atomic(result, output_path)
        return json.loads(Path(output_path).read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Spark/PyTorch Hanoi PM2.5 pipeline")
    parser.add_argument("--output", default="../web/public/results/latest.json")
    parser.add_argument("--artifact-dir", default=os.environ.get("PM25_ARTIFACT_DIR", "../artifacts"))
    parser.add_argument("--train", action="store_true", help="train/evaluate models as a separate workflow")
    args = parser.parse_args()
    run_pipeline(args.output, args.artifact_dir, train=args.train)
    return 0


if __name__ == "__main__":
    sys.exit(main())
