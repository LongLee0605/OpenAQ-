import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pm25_pipeline.sources.openaq import normalize_hourly_records, is_hanoi_location


def test_discovery_searches_pm25_locations_near_hanoi_by_coordinates(monkeypatch):
    from pm25_pipeline.sources.openaq import OpenAQClient

    calls = []
    def get(path, query):
        calls.append((path, query))
        return {"results": []}

    client = OpenAQClient(api_key="test-key")
    monkeypatch.setattr(client, "_get", get)
    assert client.discover_hanoi_pm25_sensors() == []
    assert calls[0][0] == "/locations"
    assert calls[0][1]["coordinates"] == "21.0285,105.8542"
    assert calls[0][1]["radius"] == 25000
    assert calls[0][1]["parameters_id"] == 2


def test_normalize_hourly_records_reads_openaq_v3_hourly_period_schema():
    payload = {
        "results": [{
            "period": {"datetimeFrom": {"utc": "2026-01-01T00:00:00Z"}},
            "value": 18.4,
        }]
    }

    records = normalize_hourly_records(payload, sensor_id=99, location_id=7441, location_name="Hanoi", unit="µg/m³")

    assert records[0]["timestamp"] == "2026-01-01T00:00:00Z"
    assert records[0]["pm25"] == 18.4
    assert records[0]["unit"] == "µg/m³"


def test_normalize_hourly_records_keeps_pm25_units_and_station_identity():
    payload = {
        "results": [{
            "datetime": {"utc": "2026-01-01T00:00:00Z"},
            "value": 18.4,
            "parameter": {"name": "pm25", "units": "µg/m³"},
            "locationsId": 7441,
            "locations": "Hanoi",
        }]
    }

    records = normalize_hourly_records(payload, sensor_id=99, location_id=7441, location_name="Hanoi")

    assert records == [{
        "station_id": "7441:99",
        "location_id": 7441,
        "sensor_id": 99,
        "station_name": "Hanoi",
        "timestamp": "2026-01-01T00:00:00Z",
        "pm25": 18.4,
        "unit": "µg/m³",
    }]


def test_normalize_hourly_records_drops_local_only_timestamps_without_utc_offset():
    payload = {
        "results": [{
            "datetime": {"local": "2026-01-01T07:00:00"},
            "value": 18.4,
            "parameter": {"name": "pm25", "units": "µg/m³"},
        }]
    }

    assert normalize_hourly_records(payload, sensor_id=99, location_id=7441, location_name="Hanoi") == []


def test_normalize_hourly_records_converts_offset_local_timestamp_to_utc():
    payload = {
        "results": [{
            "datetime": {"local": "2026-01-01T07:00:00+07:00"},
            "value": 18.4,
            "parameter": {"name": "pm25", "units": "µg/m³"},
        }]
    }

    records = normalize_hourly_records(payload, sensor_id=99, location_id=7441, location_name="Hanoi")

    assert records[0]["timestamp"] == "2026-01-01T00:00:00Z"


def test_hanoi_filter_accepts_location_inside_hanoi_by_coordinates_without_name_match():
    assert is_hanoi_location({"name": "Station 42", "locality": "Vietnam", "coordinates": {"latitude": 21.0285, "longitude": 105.8542}})


def test_hanoi_filter_does_not_accept_other_vietnamese_cities():
    assert is_hanoi_location({"name": "Hoan Kiem", "locality": "Hanoi", "coordinates": {"latitude": 21.03, "longitude": 105.85}})
    assert not is_hanoi_location({"name": "Da Nang", "locality": "Da Nang", "coordinates": {"latitude": 16.05, "longitude": 108.2}})
    assert not is_hanoi_location({"name": "Station 42", "locality": "Vietnam", "coordinates": {"latitude": 16.05, "longitude": 108.2}})
