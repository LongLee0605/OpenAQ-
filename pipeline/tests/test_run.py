import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pm25_pipeline import run as pipeline_run


def test_training_surfaces_openaq_fetch_failure(tmp_path, monkeypatch):
    def fail_fetch(*args, **kwargs):
        raise RuntimeError("HTTP 503")

    monkeypatch.setattr(pipeline_run, "OpenAQClient", lambda: type("Client", (), {"fetch_observations": fail_fetch})())

    try:
        pipeline_run.run_pipeline(tmp_path / "latest.json", tmp_path / "artifacts", train=True)
    except RuntimeError as exc:
        assert "HTTP 503" in str(exc)
    else:
        raise AssertionError("training must surface OpenAQ fetch failures")


def test_training_fails_when_openaq_has_no_hanoi_observations(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline_run, "OpenAQClient", lambda: type("Client", (), {"fetch_observations": lambda *args, **kwargs: ([], [])})())

    try:
        pipeline_run.run_pipeline(tmp_path / "latest.json", tmp_path / "artifacts", train=True)
    except RuntimeError as exc:
        assert "0 stations" in str(exc)
        assert "0 hourly records" in str(exc)
    else:
        raise AssertionError("training must fail when OpenAQ returns no usable observations")


def test_training_fails_when_lstm_artifact_cannot_be_created(tmp_path, monkeypatch):
    station = {"location_id": 1, "sensor_id": 2}
    records = [{"station_id": "1:2", "timestamp": "2026-12-27T00:00:00Z", "pm25": 10.0}]
    monkeypatch.setattr(pipeline_run, "OpenAQClient", lambda: type("Client", (), {"fetch_observations": lambda *args, **kwargs: ([station], records)})())
    monkeypatch.setattr(pipeline_run, "_spark_session", lambda: object())
    monkeypatch.setattr(pipeline_run, "process_observations", lambda *args: type("Frame", (), {"toPandas": lambda self: __import__("pandas").DataFrame({"station_id": ["1:2"], "timestamp": ["2026-12-27T00:00:00Z"], "pm25": [10.0]})})())
    monkeypatch.setattr(pipeline_run, "evaluate_models", lambda frame: {"metrics": []})
    monkeypatch.setattr(pipeline_run, "train_lstm_artifact", lambda *args, **kwargs: None)
    monkeypatch.setattr(pipeline_run, "_now", lambda: __import__("datetime").datetime(2026, 12, 28, tzinfo=__import__("datetime").timezone.utc))
    class Spark:
        def stop(self):
            pass
    monkeypatch.setattr(pipeline_run, "_spark_session", lambda: Spark())

    try:
        pipeline_run.run_pipeline(tmp_path / "latest.json", tmp_path / "artifacts", train=True)
    except RuntimeError as exc:
        assert "LSTM artifact was not created" in str(exc)
    else:
        raise AssertionError("training must fail if no LSTM artifact was created")


def test_pipeline_processing_failure_publishes_unavailable_or_stale_result(tmp_path, monkeypatch):
    target = tmp_path / "latest.json"
    previous = {
        "schemaVersion": 1,
        "status": "ready",
        "generatedAt": "2026-01-01T00:00:00Z",
        "source": {"name": "OpenAQ", "kind": "live"},
        "forecast": {"targetAt": "2026-01-01T01:00:00Z", "value": 12.5},
        "history": [],
        "metrics": [],
    }
    target.write_text(json.dumps(previous), encoding="utf-8")

    def fail_after_fetch(*args, **kwargs):
        raise RuntimeError("Spark processing failed")

    monkeypatch.setattr(pipeline_run, "_run_pipeline", fail_after_fetch)
    result = pipeline_run.run_pipeline(target)

    published = json.loads(target.read_text(encoding="utf-8"))
    assert result["status"] == "stale"
    assert published["status"] == "stale"
    assert published["forecast"]["value"] == 12.5
    assert "RuntimeError" in published["message"]
