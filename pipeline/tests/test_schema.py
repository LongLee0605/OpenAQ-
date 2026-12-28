import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from pm25_pipeline.schema import build_result


def test_build_result_preserves_null_forecast_and_missing_values():
    payload = {
        "status": "unavailable",
        "generated_at": None,
        "source": {"name": "OpenAQ", "kind": "live", "last_observed_at": None},
        "forecast": None,
        "history": [{"timestamp": "2026-01-01T00:00:00Z", "value": None}],
        "metrics": [],
        "stations": [],
        "message": "No eligible observations.",
    }

    result = build_result(payload)

    assert result["schemaVersion"] == 1
    assert result["forecast"] is None
    assert result["history"][0]["value"] is None


def test_build_result_rejects_nonfinite_measurement():
    payload = {
        "status": "ready",
        "generated_at": "2026-01-01T00:00:00Z",
        "source": {"name": "OpenAQ", "kind": "live"},
        "forecast": {"target_at": "2026-01-01T01:00:00Z", "value": float("nan")},
        "history": [],
        "metrics": [],
        "stations": [],
    }
    with pytest.raises(ValueError, match="finite"):
        build_result(payload)


def test_metric_time_ranges_survive_public_result_round_trip():
    payload = {
        "status": "ready",
        "generated_at": "2026-01-01T00:00:00Z",
        "source": {"name": "OpenAQ", "kind": "live"},
        "forecast": {"target_at": "2026-01-01T01:00:00Z", "value": 18.0},
        "history": [],
        "metrics": [{
            "model": "Last hour baseline", "mae": 1.0, "rmse": 1.5, "samples": 10,
            "train_start_at": "2025-12-01T00:00:00Z", "train_end_at": "2025-12-20T00:00:00Z",
            "test_start_at": "2025-12-21T00:00:00Z", "test_end_at": "2025-12-28T00:00:00Z",
        }],
        "stations": [],
    }

    public = build_result(payload)
    rebuilt = build_result({
        "status": public["status"], "generated_at": public["generatedAt"],
        "source": {"name": public["source"]["name"], "kind": public["source"]["kind"]},
        "forecast": {"target_at": public["forecast"]["targetAt"], "value": public["forecast"]["value"]},
        "history": public["history"], "metrics": public["metrics"], "stations": [],
    })

    assert rebuilt["metrics"][0]["testStartAt"] == "2025-12-21T00:00:00Z"


def test_build_result_rejects_invalid_station_timezone():
    payload = {
        "status": "unavailable",
        "generated_at": None,
        "source": {"name": "OpenAQ", "kind": "live"},
        "forecast": None,
        "history": [],
        "metrics": [],
        "stations": [{"id": "bad", "name": "Invalid Zone", "timezone": "UTC+7", "unit": "µg/m³"}],
    }

    with pytest.raises(ValueError, match="timezone"):
        build_result(payload)


def test_station_payload_is_normalized_for_dashboard_contract():
    payload = {
        "status": "ready",
        "generated_at": "2026-01-01T00:00:00Z",
        "source": {"name": "OpenAQ", "kind": "live"},
        "forecast": None,
        "history": [],
        "metrics": [],
        "stations": [{
            "id": "7441:99", "name": "Hanoi", "timezone": "Asia/Ho_Chi_Minh", "unit": "µg/m³",
            "forecast": {"target_at": "2026-01-01T01:00:00Z", "value": 18.0},
            "history": [{"timestamp": "2026-01-01T00:00:00Z", "value": 17.0}], "metrics": [],
        }],
    }
    result = build_result(payload)
    assert result["stations"][0]["forecast"]["targetAt"] == "2026-01-01T01:00:00Z"
    assert result["stations"][0]["forecast"]["value"] == 18.0
