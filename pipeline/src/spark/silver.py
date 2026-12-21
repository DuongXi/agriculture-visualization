"""Bronze replay to MinIO. Only a completed run returns Silver references."""
import json
from uuid import uuid4

from etl.common import digest
from storage.objects import Store
from spark.session import spark_session


def prepare(manifests, mode):
    from quality.inputs import read_checked
    from etl.transform.team import weather

    bronze = Store("s3://bronze")
    silver = Store("s3://silver")
    inputs = {}
    frames = {}
    # Unzip the two team caches on the driver. Reviewed CSVs use the cluster.
    spark = spark_session("RiceSilver", local=mode == "team")
    try:
        for key in manifests:
            record, data = bronze.replay(key)
            source = record["source"]
            expected = ("nasa-monthly", "open-cache") if mode == "team" else ("harvest", "daily")
            if source not in expected or source in inputs or record["version"] != mode:
                raise ValueError("Unexpected or mixed source batch")
            inputs[source] = dict(sha256=record["sha256"], manifest=key)
            if mode != "team":
                uri = f"s3a://bronze/raw/{record['sha256']}/payload"
                frame, count = read_checked(spark, uri, source, mode == "demo")
                frames[source] = frame
                inputs[source]["accepted"] = count
            else:
                frames[source] = (record, data)
        if set(inputs) != set(expected):
            raise ValueError("Missing required source")
        release = digest([mode, "rice-v1", {k: v["sha256"] for k, v in inputs.items()}])
        prefix = f"warehouse/{release}/{uuid4().hex}"
        for source, frame in frames.items():
            path = f"s3a://silver/{prefix}/{source}"
            if mode == "team":
                inputs[source].update(weather(spark, *frame, path))
            else:
                frame.write.parquet(path)
            inputs[source]["path"] = path
        summary = dict(release=release, mode=mode, inputs=inputs, transform="rice-v1")
        silver.put(prefix + "/manifest.json", json.dumps(summary, sort_keys=True).encode())
        return summary
    finally:
        spark.stop()
