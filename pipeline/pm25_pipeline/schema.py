from __future__ import annotations

import math
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def _number_or_none(value: Any, field: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{field} must be finite or null")
    return float(value)


def _iso(value: Any, field: str, nullable: bool = False) -> str | None:
    if value is None and nullable:
        return None
    if isinstance(value, datetime):
        text = value.isoformat().replace("+00:00", "Z")
    elif isinstance(value, str):
        text = value
    else:
        raise ValueError(f"{field} must be an ISO timestamp")
    try:
        datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} must be an ISO timestamp") from exc
    return text


def _metric(metric: dict[str, Any]) -> dict[str, Any]:
    model = metric.get("model")
    samples = metric.get("samples")
    if not isinstance(model, str) or not model.strip():
        raise ValueError("metric model must be a non-empty string")
    if isinstance(samples, bool) or not isinstance(samples, int) or samples < 0:
        raise ValueError("metric samples must be a non-negative integer")
    normalized = {
        "model": model,
        "mae": _number_or_none(metric.get("mae"), "metric mae"),
        "rmse": _number_or_none(metric.get("rmse"), "metric rmse"),
        "samples": samples,
    }
    for source_field, output_field in (("train_start_at", "trainStartAt"), ("train_end_at", "trainEndAt"), ("test_start_at", "testStartAt"), ("test_end_at", "testEndAt")):
        value = metric.get(source_field, metric.get(output_field))
        if value is not None:
            normalized[output_field] = _iso(value, f"metric {source_field}")
    return normalized


def build_result(payload: dict[str, Any]) -> dict[str, Any]:
    status = payload.get("status")
    if status not in {"ready", "stale", "unavailable"}:
        raise ValueError("status must be ready, stale, or unavailable")
    source = payload.get("source")
    if not isinstance(source, dict) or not isinstance(source.get("name"), str):
        raise ValueError("source name is required")
    kind = source.get("kind")
    if kind not in {"live", "archive", "demo"}:
        raise ValueError("source kind is invalid")

    generated_at = _iso(payload.get("generated_at"), "generated_at", nullable=True)
    forecast = payload.get("forecast")
    normalized_forecast = None
    if forecast is not None:
        if not isinstance(forecast, dict):
            raise ValueError("forecast must be an object or null")
        normalized_forecast = {
            "targetAt": _iso(forecast.get("target_at"), "forecast target_at"),
            "value": _number_or_none(forecast.get("value"), "forecast value"),
        }
        if forecast.get("station_id") is not None:
            normalized_forecast["stationId"] = str(forecast["station_id"])

    history = []
    for item in payload.get("history", []):
        if not isinstance(item, dict):
            raise ValueError("history entries must be objects")
        history.append({
            "timestamp": _iso(item.get("timestamp"), "history timestamp"),
            "value": _number_or_none(item.get("value"), "history value"),
        })

    stations = []
    for station in payload.get("stations", []):
        if not isinstance(station, dict):
            raise ValueError("stations must contain objects")
        timezone = str(station.get("timezone", "Asia/Ho_Chi_Minh"))
        try:
            ZoneInfo(timezone)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("station timezone must be a valid IANA timezone") from exc
        station_forecast = station.get("forecast")
        normalized_station_forecast = None
        if station_forecast is not None:
            if not isinstance(station_forecast, dict):
                raise ValueError("station forecast must be an object or null")
            normalized_station_forecast = {
                "targetAt": _iso(station_forecast.get("target_at"), "station forecast target_at"),
                "value": _number_or_none(station_forecast.get("value"), "station forecast value"),
            }
        station_history = []
        for item in station.get("history", []):
            if not isinstance(item, dict):
                raise ValueError("station history entries must be objects")
            station_history.append({
                "timestamp": _iso(item.get("timestamp"), "station history timestamp"),
                "value": _number_or_none(item.get("value"), "station history value"),
            })
        stations.append({
            "id": str(station.get("id", "")),
            "name": str(station.get("name", "Unknown station")),
            "timezone": timezone,
            "unit": str(station.get("unit", "µg/m³")),
            "forecast": normalized_station_forecast,
            "history": station_history,
            "metrics": [_metric(item) for item in station.get("metrics", [])],
        })

    result = {
        "schemaVersion": 1,
        "status": status,
        "generatedAt": generated_at,
        "source": {
            "name": source["name"],
            "kind": kind,
            "lastObservedAt": _iso(source.get("last_observed_at"), "last_observed_at", nullable=True),
        },
        "forecast": normalized_forecast,
        "history": history,
        "metrics": [_metric(item) for item in payload.get("metrics", [])],
        "stations": stations,
    }
    if payload.get("message"):
        result["message"] = str(payload["message"])
    return result
