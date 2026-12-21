"""Local rice source -> Bronze -> normalized Spark frame -> Silver publication."""
import logging

from etl.common import digest
from etl.extract.rice import parse_rice_csv, read_rice_file
from etl.load.bronze import preserve_rice_source
from etl.load.quarantine import quarantine
from etl.load.silver import publish_rice_snapshot
from spark.session import spark_session
from etl.transform.rice import normalize_rice, transform_rice

log = logging.getLogger(__name__)


def run_batch(path=None):
    filename, content = read_rice_file(path)
    version = digest(content)
    raw_uri = preserve_rice_source(filename, content, version)
    accepted, seen = [], set()
    for raw in parse_rice_csv(content):
        try:
            row = normalize_rice(raw)
            key = (row["province_code"], row["year"], row["season"])
            if key in seen:
                raise ValueError("Duplicate province-year-season")
            seen.add(key)
            accepted.append(row)
        except (ValueError, KeyError) as exc:
            quarantine(raw, str(exc))
            raise ValueError("Rice release failed validation; prior release retained") from exc
    if not accepted:
        raise ValueError("Empty rice release")
    spark = spark_session("RiceBatch")
    try:
        frame = transform_rice(spark, accepted)
        row_count = publish_rice_snapshot(frame, version, raw_uri)
    finally:
        spark.stop()
    log.info("Batch published %s rice records, source version %s", row_count, version)
    return version
