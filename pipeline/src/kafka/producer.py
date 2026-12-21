"""Submit source records and return their delivery receipt keys."""
import json
import os

from etl.extract.team import digest
from src.kafka.topics import TOPIC, receipt_key
from storage.objects import Store


class Producer:
    def __init__(self):
        from kafka import KafkaProducer

        self.client = KafkaProducer(bootstrap_servers=os.getenv("KAFKA_BROKER", "localhost:9092"), acks="all")

    def land(self, record, root=None):
        payload = json.dumps(record, sort_keys=True).encode()
        sent = self.client.send(TOPIC, payload).get(timeout=30)
        return receipt_key(sent.partition, sent.offset, digest(payload))

    def put(self, key, data):
        # The point API collector also retains failed HTTP responses.
        Store("s3://quarantine").put(key, data)

    def close(self):
        self.client.close()
