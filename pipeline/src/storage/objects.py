"""Same object layout for local replay and S3-compatible storage."""
import json
from pathlib import Path
from etl.extract.team import digest, resolve


class Store:
    def __init__(self, location):
        self.location = location
        self.client = None
        if location.startswith("s3://"):
            from src.main import s3

            self.client = s3()
            self.bucket = location[5:]

    def get(self, key):
        if self.client:
            return self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read()
        path = (Path(self.location) / key).resolve()
        path.relative_to(Path(self.location).resolve())
        return path.read_bytes()

    def put(self, key, data):
        if self.client:
            self.client.put_object(Bucket=self.bucket, Key=key, Body=data)
        else:
            path = Path(self.location) / key
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        if digest(self.get(key)) != digest(data):
            raise IOError("object verification failed")

    def land(self, record, root, **delivery):
        data = resolve(record, root)
        prefix = "raw/" + digest(data)
        self.put(prefix + "/payload", data)
        manifest = {k: v for k, v in record.items() if k != "body"}
        manifest["delivery"] = delivery
        blob = json.dumps(manifest, sort_keys=True).encode()
        key = prefix + "/" + digest(blob) + ".json"
        self.put(key, blob)
        return key

    def replay(self, key):
        blob = self.get(key)
        record = json.loads(blob)
        prefix = "raw/" + record["sha256"]
        if key != prefix + "/" + digest(blob) + ".json":
            raise ValueError("manifest integrity failure")
        data = self.get(prefix + "/payload")
        if len(data) != record["size"] or digest(data) != record["sha256"]:
            raise ValueError("payload integrity failure")
        return record, data
