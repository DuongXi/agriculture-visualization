"""Preserve original evidence before parsing or validation."""
import json

from etl.common import digest
from src.main import s3


def preserve_rice_source(filename, content, version):
    key = f"rice/{version}/{filename}"
    s3().put_object(Bucket="bronze", Key=key, Body=content)
    return f"s3://bronze/{key}"


def archive_weather_records(records):
    identifier = digest(records)
    s3().put_object(
        Bucket="bronze",
        Key=f"weather/{identifier}.json",
        Body=json.dumps(records).encode(),
    )
    return identifier
