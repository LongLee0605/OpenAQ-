from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any

API_ROOT = "https://api.openaq.org/v3"
PARAMETER_PM25 = 2


def is_hanoi_location(location: dict[str, Any]) -> bool:
    locality = str(location.get("locality") or "").strip().casefold()
    if "hanoi" in locality or "ha noi" in locality or "hà nội" in locality:
        return True
    coordinates = location.get("coordinates") or {}
    try:
        lat, lon = float(coordinates["latitude"]), float(coordinates["longitude"])
    except (KeyError, TypeError, ValueError):
        return False
    return 20.8 <= lat <= 21.4 and 105.3 <= lon <= 106.1


def normalize_hourly_records(
    payload: dict[str, Any],
    sensor_id: int,
    location_id: int,
    location_name: str,
    unit: str | None = None,
) -> list[dict[str, Any]]:
    records = []
    for item in payload.get("results", []):
        parameter = item.get("parameter") or {}
        parameter_name = parameter.get("name")
        if parameter_name and parameter_name not in {"pm25", "pm2.5"}:
            continue
        date_values = item.get("datetime") or {}
        period = item.get("period") or {}
        period_start = period.get("datetimeFrom") or {}
        timestamp = date_values.get("utc") or period_start.get("utc")
        if not isinstance(timestamp, str):
            local_timestamp = date_values.get("local") or period_start.get("local")
            if isinstance(local_timestamp, str):
                try:
                    parsed = datetime.fromisoformat(local_timestamp.replace("Z", "+00:00"))
                    if parsed.tzinfo is not None:
                        timestamp = parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
                except ValueError:
                    timestamp = None
        value = item.get("value")
        units = parameter.get("units") or unit
        if not isinstance(timestamp, str) or not isinstance(value, (int, float)) or isinstance(value, bool):
            continue
        if not units:
            continue
        records.append({
            "station_id": f"{location_id}:{sensor_id}",
            "location_id": int(location_id),
            "sensor_id": int(sensor_id),
            "station_name": str(location_name),
            "timestamp": timestamp,
            "pm25": float(value),
            "unit": str(units),
        })
    return records


class OpenAQClient:
    def __init__(self, api_key: str | None = None, timeout: int = 30):
        self.api_key = api_key or os.environ.get("OPENAQ_API_KEY")
        self.timeout = timeout
        if not self.api_key:
            raise ValueError("OPENAQ_API_KEY is required for OpenAQ API v3")

    def _get(self, path: str, query: dict[str, Any]) -> dict[str, Any]:
        url = f"{API_ROOT}{path}?{urllib.parse.urlencode(query)}"
        request = urllib.request.Request(url, headers={"X-API-Key": self.api_key, "Accept": "application/json"})
        for attempt in range(3):
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    return json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                if exc.code == 429 and attempt < 2:
                    time.sleep(2 ** attempt)
                    continue
                raise RuntimeError(f"OpenAQ request failed with HTTP {exc.code}") from exc
            except urllib.error.URLError as exc:
                if attempt < 2:
                    time.sleep(2 ** attempt)
                    continue
                raise RuntimeError(f"OpenAQ request failed: {exc.reason}") from exc
        raise RuntimeError("OpenAQ request failed after retries")

    def discover_hanoi_pm25_sensors(self) -> list[dict[str, Any]]:
        locations: list[dict[str, Any]] = []
        page = 1
        while True:
            response = self._get("/locations", {
                "iso": "VN",
                "coordinates": "21.0285,105.8542",
                "radius": 25000,
                "parameters_id": PARAMETER_PM25,
                "limit": 100,
                "page": page,
            })
            batch = response.get("results", [])
            if not batch:
                break
            locations.extend(item for item in batch if is_hanoi_location(item))
            if len(batch) < 100:
                break
            page += 1

        sensors = []
        for location in locations:
            location_id = location.get("id")
            for sensor in location.get("sensors", []):
                parameter = sensor.get("parameter") or {}
                if parameter.get("id") == PARAMETER_PM25 or parameter.get("name") in {"pm25", "pm2.5"}:
                    sensors.append({
                        "location_id": int(location_id),
                        "location_name": str(location.get("name") or location_id),
                        "timezone": str(location.get("timezone") or "Asia/Ho_Chi_Minh"),
                        "sensor_id": int(sensor["id"]),
                        "unit": str(parameter.get("units") or "µg/m³"),
                    })
        return sensors

    def fetch_observations(self, since_hours: int = 168, now: datetime | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        current = now or datetime.now(timezone.utc)
        start = current - timedelta(hours=since_hours)
        stations = self.discover_hanoi_pm25_sensors()
        records: list[dict[str, Any]] = []
        for station in stations:
            page = 1
            while True:
                response = self._get(f"/sensors/{station['sensor_id']}/hours", {
                    "datetime_from": start.isoformat().replace("+00:00", "Z"),
                    "datetime_to": current.isoformat().replace("+00:00", "Z"),
                    "limit": 100,
                    "page": page,
                })
                batch = normalize_hourly_records(
                    response,
                    station["sensor_id"],
                    station["location_id"],
                    station["location_name"],
                    station["unit"],
                )
                records.extend(batch)
                if len(response.get("results", [])) < 100:
                    break
                page += 1
        return stations, records
