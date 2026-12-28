import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
from pm25_pipeline.models import evaluate_models, chronological_sequence_indices


def test_lstm_is_skipped_with_reason_when_contiguous_windows_are_insufficient():
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    frame = pd.DataFrame({
        "station_id": ["A", "A", "A"],
        "timestamp": [start + timedelta(hours=hour) for hour in range(3)],
        "pm25": [12.0, 13.0, 11.0],
        "target_pm25": [13.0, 11.0, None],
    })

    result = evaluate_models(frame, minimum_lstm_windows=20, sequence_length=4)

    lstm = next(metric for metric in result["metrics"] if metric["model"] == "PyTorch LSTM")
    assert lstm["mae"] is None
    assert "insufficient" in lstm["reason"].lower()


def test_sequence_split_keeps_equal_timestamps_in_same_partition():
    timestamp = datetime(2026, 1, 1, tzinfo=timezone.utc)
    times = [timestamp + timedelta(hours=hour) for hour in range(6) for _ in range(4)]

    train, validation, test = chronological_sequence_indices(times)

    partitions = [set(times[index] for index in indices) for indices in (train, validation, test)]
    assert all(not partitions[left].intersection(partitions[right]) for left, right in ((0, 1), (0, 2), (1, 2)))
    assert max(times[index] for index in train) < min(times[index] for index in validation)


def test_model_metrics_include_training_and_test_time_ranges():
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    frame = pd.DataFrame({
        "station_id": ["A"] * 20,
        "timestamp": [start + timedelta(hours=hour) for hour in range(20)],
        "pm25": [float(hour) for hour in range(20)],
        "target_pm25": [float(hour + 1) if hour < 19 else None for hour in range(20)],
        "hour": [hour % 24 for hour in range(20)],
        "day_of_week": [0] * 20,
    })

    result = evaluate_models(frame, minimum_lstm_windows=100, sequence_length=4)
    baseline = next(metric for metric in result["metrics"] if metric["model"] == "Last hour baseline")

    assert baseline["train_start_at"] == start.isoformat()
    assert baseline["test_end_at"] == (start + timedelta(hours=18)).isoformat()


def test_lstm_split_purges_overlapping_input_windows():
    from pm25_pipeline.models import purge_overlapping_sequences

    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    times = [start + timedelta(hours=hour) for hour in range(100)]
    train, test = purge_overlapping_sequences(list(range(70)), list(range(70, 100)), times, sequence_length=24)

    assert min(times[index] for index in test) >= max(times[index] for index in train) + timedelta(hours=24)
    assert min(times[index] for index in test) >= times[70]


def test_sequence_split_uses_global_target_time_not_station_group_order():
    first_station = [datetime(2026, 1, 1, h, tzinfo=timezone.utc) for h in range(6)]
    second_station = [datetime(2026, 1, 2, h, tzinfo=timezone.utc) for h in range(6)]
    # Input lists are deliberately station-grouped; later station dates must remain after earlier station dates.
    train, validation, test = chronological_sequence_indices(first_station + second_station)

    all_times = first_station + second_station
    assert set(train + validation + test) == set(range(12))
    assert max(all_times[index] for index in train) < min(all_times[index] for index in validation)
    assert max(all_times[index] for index in validation) < min(all_times[index] for index in test)
