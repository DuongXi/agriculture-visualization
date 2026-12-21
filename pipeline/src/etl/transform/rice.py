"""Normalize the synthetic rice source contract and derive canonical units."""
import math
import unicodedata


def normalize_rice(raw):
    """Validate a known source contract before Spark derives canonical measures."""
    row = dict(raw)
    row["province_name"] = " ".join(unicodedata.normalize("NFC", row["province_name"]).split())
    for key in ("province_code", "province_name", "region_code", "season", "source_dataset"):
        if not row[key]:
            raise ValueError(f"Missing {key}")
    if not row["source_dataset"].startswith("synthetic_"):
        raise ValueError("This reference source contract is synthetic; configure a real source contract first")
    if row["region_code"] not in ("MEKONG", "RR"):
        raise ValueError("Unsupported region_code")
    for key in ("year", "month_start", "month_end"):
        row[key] = int(row[key])
    if not 1 <= row["year"] <= 9999:
        raise ValueError("Invalid statistical year")
    for key in ("latitude", "longitude", "area_ha", "production_thousand_tonnes"):
        row[key] = float(row[key])
        if not math.isfinite(row[key]):
            raise ValueError(f"Non-finite {key}")
    if not -90 <= row["latitude"] <= 90 or not -180 <= row["longitude"] <= 180:
        raise ValueError("Invalid coordinates")
    if not 1 <= row["month_start"] <= 12 or not 1 <= row["month_end"] <= 12:
        raise ValueError("Invalid month")
    if row["area_ha"] <= 0 or row["production_thousand_tonnes"] < 0:
        raise ValueError("Invalid area or production")
    return row


def transform_rice(spark, accepted):
    """Convert the source's ha/thousand-tonne contract into ha, tonnes, and t/ha."""
    from pyspark.sql import functions as F

    return (
        spark.createDataFrame(accepted)
        .withColumnRenamed("area_ha", "area")
        .withColumn("production", F.col("production_thousand_tonnes") * 1000)
        .withColumn("yield", F.col("production") / F.col("area"))
        .drop("production_thousand_tonnes")
    )
