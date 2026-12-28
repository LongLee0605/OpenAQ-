import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
from pm25_pipeline.features import make_hourly_features


def test_next_hour_target_uses_following_observation_not_current_value():
    frame = pd.DataFrame({
        "station_id": ["A", "A", "A"],
        "timestamp": [
            datetime(2026, 1, 1, 0, tzinfo=timezone.utc),
            datetime(2026, 1, 1, 1, tzinfo=timezone.utc),
            datetime(2026, 1, 1, 2, tzinfo=timezone.utc),
        ],
        "pm25": [10.0, 14.0, 11.0],
    })

    result = make_hourly_features(frame)

    assert result.loc[0, "target_pm25"] == 14.0
    assert result.loc[1, "target_pm25"] == 11.0
    assert result.loc[2, "target_pm25"] is None or pd.isna(result.loc[2, "target_pm25"])


def test_hourly_features_do_not_bridge_a_gap():
    frame = pd.DataFrame({
        "station_id": ["A", "A"],
        "timestamp": [
            datetime(2026, 1, 1, 0, tzinfo=timezone.utc),
            datetime(2026, 1, 1, 2, tzinfo=timezone.utc),
        ],
        "pm25": [10.0, 14.0],
    })

    result = make_hourly_features(frame)

    assert result["target_pm25"].isna().all()
