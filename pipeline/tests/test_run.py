import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pm25_pipeline import run as pipeline_run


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
