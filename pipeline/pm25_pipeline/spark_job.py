from __future__ import annotations

from typing import Iterable

from pyspark.sql import DataFrame, SparkSession, functions as F


def process_observations(spark: SparkSession, observations: Iterable[tuple[str, str, float]]) -> DataFrame:
    spark.conf.set("spark.sql.session.timeZone", "UTC")
    schema = "station_id string, observed_at string, pm25 double"
    raw = spark.createDataFrame(list(observations), schema=schema)
    valid = raw.filter(F.col("station_id").isNotNull() & F.col("observed_at").isNotNull() & F.col("pm25").isNotNull())
    hourly = valid.withColumn("observed_at", F.to_timestamp("observed_at")) \
        .filter(F.col("observed_at").isNotNull() & ~F.isnan("pm25")) \
        .withColumn("timestamp", F.date_trunc("hour", F.col("observed_at")))
    return hourly.groupBy("station_id", "timestamp").agg(
        F.avg("pm25").alias("pm25"),
        F.count("pm25").alias("sample_count"),
    ).orderBy("station_id", "timestamp")
