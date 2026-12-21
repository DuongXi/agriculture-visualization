"""Recompute the latest synthetic release solely from MinIO, with no input mounts."""
import json

from storage.objects import Store
from quality.inputs import read_checked
from spark.session import spark_session
from spark.seasonal import aggregate


def main():
    bronze = Store("s3://bronze")
    silver = Store("s3://silver")
    runs = silver.client.list_objects_v2(Bucket="silver", Prefix="runs/demo/")["Contents"]
    run = json.loads(silver.get(max(runs, key=lambda r: r["LastModified"])["Key"]))
    spark = spark_session("VerifyReplay", local=True)
    try:
        tables = []
        for source in ["harvest", "daily"]:
            record, data = bronze.replay(run["inputs"][source]["manifest"])
            path = "s3a://bronze/raw/" + record["sha256"] + "/payload"
            frame, n = read_checked(spark, path, source, True)
            assert n == run["inputs"][source]["accepted"]
            tables.append(frame)
        rows = aggregate(*tables).collect()
        assert len(rows) == 3 and sum(r.production_t for r in rows) == 17000
        print("Verified replay from MinIO without original files", run["release"])
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
