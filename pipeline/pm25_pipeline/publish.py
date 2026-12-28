from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from .schema import build_result


def _validate_public_result(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict) or payload.get("schemaVersion") != 1 or payload.get("status") not in {"ready", "stale", "unavailable"}:
        raise ValueError("invalid results payload")
    if not isinstance(payload.get("generatedAt"), (str, type(None))):
        raise ValueError("generatedAt must be an ISO timestamp or null")
    source = payload.get("source")
    if not isinstance(source, dict) or not isinstance(source.get("name"), str) or source.get("kind") not in {"live", "archive", "demo"}:
        raise ValueError("invalid result source")
    if payload.get("status") == "ready" and (not isinstance(payload.get("forecast"), dict) or payload["forecast"].get("value") is None):
        raise ValueError("ready result requires a forecast value")
    if payload.get("status") == "stale" and (not isinstance(payload.get("forecast"), dict) or payload["forecast"].get("value") is None):
        raise ValueError("stale result requires the previous forecast")
    normalized = build_result({
        "status": payload["status"],
        "generated_at": payload.get("generatedAt"),
        "source": {"name": source["name"], "kind": source["kind"], "last_observed_at": source.get("lastObservedAt")},
        "forecast": (None if payload.get("forecast") is None else {
            "target_at": payload["forecast"].get("targetAt"), "value": payload["forecast"].get("value"),
            "station_id": payload["forecast"].get("stationId"),
        }),
        "history": payload.get("history", []),
        "metrics": payload.get("metrics", []),
        "stations": [{
            "id": station.get("id"), "name": station.get("name"), "timezone": station.get("timezone"), "unit": station.get("unit"),
            "forecast": None if station.get("forecast") is None else {"target_at": station["forecast"].get("targetAt"), "value": station["forecast"].get("value")},
            "history": station.get("history", []), "metrics": station.get("metrics", []),
        } for station in payload.get("stations", []) if isinstance(station, dict)],
        "message": payload.get("message"),
    })
    return normalized


def write_result_atomic(payload: dict[str, Any], target: str | Path) -> Path:
    normalized = _validate_public_result(payload) if "schemaVersion" in payload else build_result(payload)
    if normalized.get("schemaVersion") != 1 or normalized.get("status") not in {"ready", "stale", "unavailable"}:
        raise ValueError("invalid results payload")
    path = Path(target)
    path.parent.mkdir(parents=True, exist_ok=True)
    if normalized.get("status") == "unavailable" and path.exists():
        try:
            previous = _validate_public_result(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            previous = None
        if isinstance(previous, dict) and previous.get("status") in {"ready", "stale"} and previous.get("forecast") is not None:
            normalized = dict(previous)
            normalized["status"] = "stale"
            normalized["message"] = payload.get("message") or "Lần cập nhật gần nhất thất bại; đang giữ dự báo hợp lệ trước đó."
    serialized = json.dumps(normalized, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False, suffix=".tmp") as handle:
        temporary = Path(handle.name)
        handle.write(serialized)
        handle.flush()
        os.fsync(handle.fileno())
    try:
        json.loads(temporary.read_text(encoding="utf-8"))
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return path
