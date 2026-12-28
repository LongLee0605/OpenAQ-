import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
from pm25_pipeline.features import chronological_split


def test_chronological_split_keeps_timestamps_ordered_and_nonoverlapping():
    frame = pd.DataFrame({
        "timestamp": [datetime(2026, 1, 1, h, tzinfo=timezone.utc) for h in range(10)],
        "value": list(range(10)),
    })

    train, validation, test = chronological_split(frame, train_fraction=0.6, validation_fraction=0.2)

    assert train["timestamp"].max() < validation["timestamp"].min()
    assert validation["timestamp"].max() < test["timestamp"].min()
    assert len(train) == 6
    assert len(validation) == 2
    assert len(test) == 2
