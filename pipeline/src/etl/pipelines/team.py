"""Offline import, Kafka handoff and driver-local Spark replay."""
import argparse
from pathlib import Path

from etl.extract.team import digest, message
from storage.objects import Store


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["import", "send", "receive", "replay", "refresh"])
    parser.add_argument("selection", nargs="?")
    parser.add_argument("--root", type=Path, default=Path("dataset/Bronze"))
    parser.add_argument("--store", default="work/bronze")
    parser.add_argument("--output", default="work/silver")
    parser.add_argument("--version", default="team-1")
    parser.add_argument("--source", default="nasa-monthly")
    parser.add_argument("--point", nargs=4, metavar=("LAT", "LON", "START", "END"))
    args = parser.parse_args()
    store = Store(args.store)
    if args.action == "refresh":
        from etl.extract.point import refresh

        if not args.point or not args.selection:
            parser.error("provide province and --point LAT LON START END")
        lat, lon, start, end = args.point
        print(refresh(store, args.selection, float(lat), float(lon), start, end))
    elif args.action == "receive":
        from src.kafka.consumer import consume

        consume(args.root, store)
    elif args.action == "replay":
        from pyspark.sql import SparkSession

        from etl.transform.team import weather

        if not args.selection:
            parser.error("provide a manifest key")
        record, data = store.replay(args.selection)
        spark = SparkSession.builder.master("local[2]").config("spark.sql.shuffle.partitions", 8).getOrCreate()
        try:
            print(weather(spark, record, data, args.output + "/v1/" + digest(args.selection.encode())))
        finally:
            spark.stop()
    else:
        name = args.selection or "nasa_power_weather_monthly_1995_2024.csv"
        path = (args.root / name).resolve()
        path.relative_to(args.root.resolve())
        data = path.read_bytes()
        record = message(args.source, args.version, name, data, len(data) < 500000)
        if args.action == "send":
            from src.kafka.producer import Producer

            queue = Producer()
            try:
                print(queue.land(record))
            finally:
                queue.close()
        else:
            print(store.land(record, args.root))


if __name__ == "__main__":
    main()
