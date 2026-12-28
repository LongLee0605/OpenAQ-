import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import pytest
from pm25_pipeline.models import predict_next_hour, train_lstm_artifact


def make_frame(rows=80):
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    values = np.linspace(10, 20, rows)
    return pd.DataFrame({
        "station_id": ["A"] * rows,
        "timestamp": [start + timedelta(hours=i) for i in range(rows)],
        "pm25": values,
        "target_pm25": np.r_[values[1:], np.nan],
    })


def test_training_writes_loadable_lstm_artifact_and_inference_returns_finite_value(tmp_path):
    pytest.importorskip("torch")
    artifact = train_lstm_artifact(make_frame(), tmp_path, sequence_length=8, minimum_windows=20)
    prediction = predict_next_hour(artifact, [17.0 + i / 10 for i in range(8)])

    assert artifact.exists()
    assert np.isfinite(prediction)


def test_training_metadata_rejects_artifact_hash_mismatch(tmp_path):
    from pm25_pipeline.models import validate_training_artifact

    artifact_path = tmp_path / "lstm.pt"
    artifact_path.write_bytes(b"model weights")
    metadata = {"source": "OpenAQ", "lstm_available": True, "artifact_sha256": "0" * 64}

    with pytest.raises(ValueError, match="artifact"):
        validate_training_artifact(artifact_path, metadata)


def test_inference_rejects_artifact_with_invalid_scaler(tmp_path):
    torch = pytest.importorskip("torch")
    artifact_path = tmp_path / "invalid.pt"
    torch.save({"state_dict": {}, "mean": 0.0, "scale": 0.0, "sequence_length": 8}, artifact_path)

    with pytest.raises(ValueError, match="artifact"):
        predict_next_hour(str(artifact_path), [1.0] * 8)


def test_training_skips_when_contiguous_windows_are_too_few(tmp_path):
    frame = make_frame(rows=10)

    artifact = train_lstm_artifact(frame, tmp_path, sequence_length=8, minimum_windows=20)

    assert artifact is None
    assert not (tmp_path / "lstm.pt").exists()
