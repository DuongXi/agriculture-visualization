"""Read Kafka envelopes; validation and sink writes happen in later stages."""
import os


def read_weather_stream(spark):
    return (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", os.environ["KAFKA_BROKER"])
        .option("subscribe", os.environ["KAFKA_TOPIC"])
        .option("startingOffsets", "earliest")
        .option("failOnDataLoss", "true")
        .option("maxOffsetsPerTrigger", "1000")
        .load()
        .selectExpr("CAST(value AS STRING) AS payload", "topic", "partition", "offset")
    )
