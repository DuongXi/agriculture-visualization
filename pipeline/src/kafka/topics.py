"""Kafka topic setup and delivery receipt keys."""
import os

TOPIC = "team_raw"


def create_topics():
    from kafka.admin import KafkaAdminClient, NewTopic
    from kafka.errors import TopicAlreadyExistsError

    admin = KafkaAdminClient(bootstrap_servers=os.environ["KAFKA_BROKER"])
    try:
        for topic in (os.environ["KAFKA_TOPIC"], TOPIC):
            try:
                admin.create_topics([NewTopic(topic, 1, 1)])
            except TopicAlreadyExistsError:
                pass
    finally:
        admin.close()


def receipt_key(partition, offset, checksum):
    return f"receipts/{TOPIC}/{partition}/{offset}-{checksum}.json"
