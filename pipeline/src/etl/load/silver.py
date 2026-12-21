"""Publish normalized Silver snapshots and replay-safe native weather events."""
import io
import json

from src.main import s3, transaction

RICE_COLUMNS = (
    "province_code",
    "province_name",
    "region_code",
    "latitude",
    "longitude",
    "year",
    "season",
    "month_start",
    "month_end",
    "area",
    "production",
    "yield",
    "source_dataset",
)


def publish_rice_snapshot(frame, version, raw_uri):
    if frame.count() > 100000:
        raise ValueError("Reference driver export limit exceeded; implement distributed export")
    normalized = frame.toPandas()
    buffer = io.BytesIO()
    normalized.to_parquet(buffer, index=False)
    key = f"rice/{version}/data.parquet"
    s3().put_object(Bucket="silver", Key=key, Body=buffer.getvalue())
    rows = normalized.to_dict("records")
    s3().put_object(
        Bucket="silver",
        Key=f"rice/{version}/manifest.json",
        Body=json.dumps(
            {
                "version": version,
                "rows": len(rows),
                "raw_uri": raw_uri,
                "data_uri": f"s3://silver/{key}",
                "synthetic": True,
            }
        ).encode(),
    )
    columns = ("dataset_version",) + RICE_COLUMNS
    with transaction() as connection, connection.cursor() as cursor:
        for row in rows:
            cursor.execute(
                "INSERT INTO silver.rice ("
                + ",".join(columns)
                + ") VALUES ("
                + ",".join(["%s"] * len(columns))
                + ") ON CONFLICT DO NOTHING",
                [version] + [row[column] for column in RICE_COLUMNS],
            )
        cursor.execute(
            """INSERT INTO metadata.datasets (name,version,raw_uri,row_count) VALUES ('rice',%s,%s,%s)
               ON CONFLICT (name) DO UPDATE SET version=EXCLUDED.version, raw_uri=EXCLUDED.raw_uri,
               row_count=EXCLUDED.row_count, updated_at=now()""",
            (version, raw_uri, len(rows)),
        )
    return len(rows)


def publish_weather_records(accepted, identifier):
    from psycopg2.extras import Json

    with transaction() as connection, connection.cursor() as cursor:
        for row in accepted:
            cursor.execute(
                """INSERT INTO silver.weather
                   (event_id,province_code,event_time,mean_temperature,rainfall,relative_humidity,source_dataset,payload)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (event_id) DO NOTHING""",
                (
                    row["event_id"],
                    row["province_code"],
                    row["event_time"],
                    row["mean_temperature"],
                    row["rainfall"],
                    row["relative_humidity"],
                    row["source_dataset"],
                    Json(row),
                ),
            )
    s3().put_object(Bucket="silver", Key=f"weather/{identifier}.json", Body=json.dumps(accepted).encode())


def record_stream_progress(records):
    progress = {}
    for record in records:
        key = (record["topic"], record["partition"])
        progress[key] = max(progress.get(key, -1), record["offset"])
    with transaction() as connection, connection.cursor() as cursor:
        for (topic, partition), offset in progress.items():
            cursor.execute(
                """INSERT INTO metadata.stream_progress (topic,partition_id,end_offset) VALUES (%s,%s,%s)
                   ON CONFLICT (topic,partition_id) DO UPDATE SET
                   end_offset=GREATEST(metadata.stream_progress.end_offset,EXCLUDED.end_offset)""",
                (topic, partition, offset),
            )
