import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from pyspark.sql import SparkSession
from pm25_pipeline.spark_job import process_observations


@pytest.fixture(scope="module")
def spark():
    os.environ["PYSPARK_PYTHON"] = sys.executable
    os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable
    session = (SparkSession.builder.master("local[2]").appName("pm25-test")
               .config("spark.ui.enabled", "false")
               .config("spark.driver.host", "127.0.0.1")
               .config("spark.driver.bindAddress", "127.0.0.1").getOrCreate())
    yield session
    session.stop()


def test_process_observations_uses_utc_for_hour_buckets(spark):
    spark.conf.set("spark.sql.session.timeZone", "America/Los_Angeles")
    rows = [("A", "2026-01-01T00:10:00Z", 10.0)]

    result = process_observations(spark, rows)

    assert result.selectExpr("CAST(timestamp AS BIGINT) AS epoch").first()["epoch"] == 1767225600


def test_process_observations_deduplicates_station_hour_and_counts(spark):
    rows = [
        ("A", "2026-01-01T00:10:00Z", 10.0),
        ("A", "2026-01-01T00:40:00Z", 20.0),
        ("A", "2026-01-01T01:10:00Z", 15.0),
    ]
    result = process_observations(spark, rows)
    values = result.orderBy("timestamp").select("pm25", "sample_count").collect()

    assert len(values) == 2
    assert values[0]["pm25"] == 15.0
    assert values[0]["sample_count"] == 2
