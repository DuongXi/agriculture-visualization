"""Join only matching dated geography and inclusive harvest windows."""
from pyspark.sql import functions as F


def aggregate(harvest, daily):
    h, w = harvest.alias("h"), daily.alias("w")
    matched = h.join(
        w,
        (h.province_code == w.province_code)
        & (h.boundary_version == w.boundary_version)
        & w.day.between(h.start_date, h.end_date),
        "left",
    ).select("h.*", "w.day", "w.rainfall_mm", "w.temperature_c", "w.humidity_pct")
    return (
        matched.groupBy(*harvest.columns)
        .agg(
            F.count("day").alias("observation_count"),
            F.sum("rainfall_mm").alias("rainfall"),
            F.count("rainfall_mm").alias("rainfall_days"),
            F.avg("temperature_c").alias("mean_temperature"),
            F.count("temperature_c").alias("temperature_days"),
            F.avg("humidity_pct").alias("relative_humidity"),
            F.count("humidity_pct").alias("humidity_days"),
        )
        .withColumn("expected_days", F.datediff("end_date", "start_date") + 1)
        .withColumn("yield_t_ha", F.col("production_t") / F.col("area_ha"))
        .withColumn(
            "coverage_status",
            F.when(F.col("observation_count") == 0, "missing")
            .when(F.least("rainfall_days", "temperature_days", "humidity_days") == F.col("expected_days"), "complete")
            .otherwise("partial_observations"),
        )
    )
