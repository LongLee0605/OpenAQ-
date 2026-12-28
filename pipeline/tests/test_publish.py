import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pm25_pipeline.publish import write_result_atomic


def test_atomic_publish_replaces_target_with_valid_json(tmp_path):
    target = tmp_path / "latest.json"
    target.write_text('{"old": true}', encoding="utf-8")
    payload = {"schemaVersion": 1, "status": "unavailable", "generatedAt": None,
               "source": {"name": "OpenAQ", "kind": "live"}, "forecast": None, "history": [], "metrics": []}

    write_result_atomic(payload, target)

    result = json.loads(target.read_text(encoding="utf-8"))
    assert result["schemaVersion"] == 1
    assert result["status"] == "unavailable"
    assert result["forecast"] is None
    assert result["source"]["name"] == "OpenAQ"
    assert list(tmp_path.iterdir()) == [target]


def test_atomic_publish_rejects_invalid_json_before_replacing_target(tmp_path):
    target = tmp_path / "latest.json"
    original = json.dumps({"schemaVersion": 1, "status": "ready", "generatedAt": "2026-01-01T00:00:00Z",
                          "source": {"name": "OpenAQ", "kind": "live"},
                          "forecast": {"targetAt": "2026-01-01T01:00:00Z", "value": 12.5}, "history": [], "metrics": []})
    target.write_text(original, encoding="utf-8")

    try:
        write_result_atomic({"schemaVersion": 99}, target)
    except ValueError:
        pass
    else:
        raise AssertionError("invalid schema should be rejected")

    assert target.read_text(encoding="utf-8") == original


def test_unavailable_run_keeps_previous_forecast_and_marks_it_stale(tmp_path):
    target = tmp_path / "latest.json"
    previous = {"schemaVersion": 1, "status": "ready", "generatedAt": "2026-01-01T00:00:00Z",
                "source": {"name": "OpenAQ", "kind": "live"},
                "forecast": {"targetAt": "2026-01-01T01:00:00Z", "value": 12.5}, "history": [], "metrics": []}
    target.write_text(json.dumps(previous), encoding="utf-8")

    write_result_atomic({"schemaVersion": 1, "status": "unavailable", "generatedAt": "2026-01-01T02:00:00Z",
                         "source": {"name": "OpenAQ", "kind": "live"}, "forecast": None, "history": [],
                         "metrics": [], "message": "Source timeout"}, target)

    result = json.loads(target.read_text(encoding="utf-8"))
    assert result["status"] == "stale"
    assert result["forecast"]["value"] == 12.5
    assert result["generatedAt"] == "2026-01-01T00:00:00Z"
    assert "Source timeout" in result["message"]


def test_unavailable_run_replaces_corrupt_previous_output(tmp_path):
    target = tmp_path / "latest.json"
    target.write_text('{"schemaVersion": 1,', encoding="utf-8")

    write_result_atomic({"schemaVersion": 1, "status": "unavailable", "generatedAt": None,
                         "source": {"name": "OpenAQ", "kind": "live"}, "forecast": None,
                         "history": [], "metrics": [], "message": "Source timeout"}, target)

    result = json.loads(target.read_text(encoding="utf-8"))
    assert result["status"] == "unavailable"
    assert result["forecast"] is None


def test_unavailable_run_replaces_non_object_previous_output(tmp_path):
    target = tmp_path / "latest.json"
    target.write_text("[]", encoding="utf-8")

    write_result_atomic({"schemaVersion": 1, "status": "unavailable", "generatedAt": None,
                         "source": {"name": "OpenAQ", "kind": "live"}, "forecast": None,
                         "history": [], "metrics": [], "message": "Source timeout"}, target)

    result = json.loads(target.read_text(encoding="utf-8"))
    assert result["status"] == "unavailable"
    assert result["forecast"] is None


def test_schema_version_one_with_malformed_forecast_is_rejected(tmp_path):
    target = tmp_path / "latest.json"
    payload = {"schemaVersion": 1, "status": "ready", "generatedAt": "2026-01-01T00:00:00Z",
               "source": {"name": "OpenAQ", "kind": "live"}, "forecast": "not-an-object", "history": [], "metrics": []}
    try:
        write_result_atomic(payload, target)
    except ValueError:
        pass
    else:
        raise AssertionError("malformed schema-version-1 payload should be rejected")
    assert not target.exists()
