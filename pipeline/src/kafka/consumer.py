"""Land Kafka records in Bronze before committing offsets."""
import json
import os
from pathlib import Path

from etl.extract.team import digest
from src.kafka.topics import TOPIC, receipt_key
from storage.objects import Store


def handle(event, root, bronze, quarantine):
    checksum = digest(event.value)
    receipt = receipt_key(event.partition, event.offset, checksum)
    try:
        record = json.loads(event.value)
        if not all(
            isinstance(record[k], str) and record[k] for k in ("source", "version", "filename", "retrieved", "sha256")
        ):
            raise ValueError("invalid source metadata")
        manifest = bronze.land(record, root, topic=TOPIC, partition=event.partition, offset=event.offset)
        result = {"manifest": manifest}
    except (ValueError, KeyError, TypeError, AttributeError, FileNotFoundError) as exc:
        quarantine.put("rejected/" + checksum, event.value)
        result = {"error": str(exc), "sha256": checksum}
    bronze.put(receipt, json.dumps(result).encode())


def consume(root, bronze):
    from kafka import KafkaConsumer

    consumer = KafkaConsumer(
        TOPIC,
        bootstrap_servers=os.getenv("KAFKA_BROKER", "localhost:9092"),
        group_id="team-bronze",
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        max_poll_records=1,
    )
    quarantine = Store("s3://quarantine") if bronze.client else Store(str(Path(bronze.location) / "quarantine"))
    try:
        for event in consumer:
            handle(event, root, bronze, quarantine)
            consumer.commit()
    finally:
        consumer.close()
