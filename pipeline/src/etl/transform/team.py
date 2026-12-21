"""Unverified cache measurements remain isolated from published metrics."""
import tempfile
import zipfile
import io
from pathlib import Path
from pyspark.sql import functions as F


def weather(spark, record, data, output):
    daily = record["source"] == "open-cache"
    if daily:
        fields = "time precipitation_sum temperature_2m_max et0_fao_evapotranspiration soil_moisture_0_to_7cm_mean soil_moisture_7_to_28cm_mean vapour_pressure_deficit_max temperature_2m_min province_name"
        location, metric = "province_name", "precipitation_sum"
    elif record["source"] == "nasa-monthly":
        fields = "Year Month ALLSKY_SFC_SW_DWN T2M T2M_MAX T2M_MIN RH2M PRECTOTCORR GWETROOT tinh_thanh"
        location, metric = "tinh_thanh", "PRECTOTCORR"
    else:
        raise ValueError("unsupported source")
    with tempfile.TemporaryDirectory() as tmp:
        if daily:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                for i, name in enumerate(archive.namelist()):
                    if name.endswith(".csv"):
                        payload = archive.read(name)
                        group = "full" if b"temperature_2m_min" in payload.split(b"\n", 1)[0] else "short"
                        directory = Path(tmp, group)
                        directory.mkdir(exist_ok=True)
                        (directory / f"{i}.csv").write_bytes(payload)
        else:
            Path(tmp, "monthly.csv").write_bytes(data)
        frame = None
        for folder in sorted(Path(tmp).iterdir()) if daily else [Path(tmp)]:
            columns = fields.replace("temperature_2m_min ", "") if folder.name == "short" else fields
            schema = ",".join(f"{name} string" for name in columns.split())
            part = spark.read.csv(str(folder), schema=schema, header=True, enforceSchema=False, mode="FAILFAST").select(
                location, metric, *(["time"] if daily else ["Year", "Month"])
            )
            frame = part if frame is None else frame.unionByName(part)
        date = F.to_date("time") if daily else F.make_date("Year", "Month", F.lit(1))
        value = F.col(metric).cast("double")
        rows = frame.select(
            F.trim(location).alias("province"),
            date.alias("period"),
            F.when(value.between(0, 1e6), value).alias("raw_precipitation"),
            F.col(metric).alias("original"),
        )
        rows = (
            rows.withColumn("year", F.year("period"))
            .withColumn("source", F.lit(record["source"]))
            .withColumn("sha256", F.lit(record["sha256"]))
            .withColumn("version", F.lit(record["version"]))
            .cache()
        )
        try:
            counts = rows.agg(
                F.count("*"),
                F.countDistinct("province", "period"),
                F.count("raw_precipitation"),
                F.min(F.length("province")),
            ).first()
            total, keys, valid, shortest = counts
            if not shortest or total != keys:
                raise ValueError("missing or duplicate weather key")
            rows.write.partitionBy("year").parquet(output)
            return dict(parsed=total, accepted=keys, missing_metric=total - valid, rejected=0)
        finally:
            rows.unpersist()
