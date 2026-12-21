"""Aggregate Silver inputs and publish the Gold release."""
from spark.session import spark_session


def publish(summary):
    from spark.seasonal import aggregate
    from postgres.publisher import publish_release

    spark = spark_session("RiceGold")
    try:
        inputs = summary["inputs"]
        rice = spark.read.parquet(inputs["harvest"]["path"])
        weather = spark.read.parquet(inputs["daily"]["path"])
        facts = aggregate(rice, weather)
        return publish_release(summary, facts.toLocalIterator())
    finally:
        spark.stop()
