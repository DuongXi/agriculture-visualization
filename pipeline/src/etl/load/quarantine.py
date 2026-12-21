"""Retain rejected input and its validation reason in object storage and SQL."""
import json

from etl.common import digest
from src.main import s3, transaction


def quarantine(payload, reason):
    from psycopg2.extras import Json

    identifier = digest(payload)
    body = json.dumps({"payload": payload, "reason": reason}).encode()
    s3().put_object(Bucket="quarantine", Key=f"records/{identifier}.json", Body=body)
    with transaction() as connection, connection.cursor() as cursor:
        cursor.execute(
            """INSERT INTO metadata.quarantine (record_hash,payload,reason)
               VALUES (%s,%s,%s) ON CONFLICT DO NOTHING""",
            (identifier, Json(payload), reason),
        )
