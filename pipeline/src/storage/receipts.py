"""Pass small manifest references between Airflow tasks."""
import json
import time

from storage.objects import Store


def await_manifests(keys, timeout=180):
    from botocore.exceptions import ClientError

    bronze = Store("s3://bronze")
    deadline = time.monotonic() + timeout
    result = []
    for key in keys:
        while True:
            try:
                receipt = json.loads(bronze.get(key))
                break
            except ClientError as exc:
                if exc.response["Error"]["Code"] not in ("NoSuchKey", "404"):
                    raise
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"Missing Bronze receipt {key}") from exc
                time.sleep(2)
        if "error" in receipt:
            raise ValueError(f"Quarantined input {key}: {receipt['error']}")
        result.append(receipt["manifest"])
    return result
