"""Kafka envelopes -> raw archive -> validated Silver -> cache and progress."""
import json
import logging
import threading
import time
from pathlib import Path

from etl.extract.weather import read_weather_stream
from etl.load.bronze import archive_weather_records
from etl.load.cache import refresh_current_conditions
from etl.load.quarantine import quarantine
from etl.load.silver import publish_weather_records, record_stream_progress
from spark.session import spark_session
from etl.transform.weather import validate_weather

log = logging.getLogger(__name__)


def ingest_microbatch(frame, batch_id):
    records = [row.asDict() for row in frame.collect()]
    if not records:
        return
    identifier = archive_weather_records(records)
    accepted = []
    for record in records:
        try:
            accepted.append(validate_weather(json.loads(record["payload"])))
        except (ValueError, KeyError, TypeError) as exc:
            quarantine(record, str(exc))
    publish_weather_records(accepted, identifier)
    refresh_current_conditions({row["province_code"] for row in accepted})
    record_stream_progress(records)
    log.info("Stream batch %s: %s accepted, %s rejected", batch_id, len(accepted), len(records) - len(accepted))


def run_stream():
    spark = spark_session("RiceWeatherStreaming")
    frame = read_weather_stream(spark)
    running = (
        frame.writeStream.foreachBatch(ingest_microbatch)
        .option("checkpointLocation", "/opt/pipeline/checkpoints/weather")
        .trigger(processingTime="5 seconds")
        .start()
    )

    def heartbeat():
        while running.isActive:
            Path("/tmp/rice-stream-heartbeat").write_text(str(time.time()))
            time.sleep(5)

    threading.Thread(target=heartbeat, daemon=True).start()
    running.awaitTermination()


def stream_health():
    age = time.time() - float(Path("/tmp/rice-stream-heartbeat").read_text())
    if age > 30:
        raise RuntimeError("Streaming query heartbeat is stale")
