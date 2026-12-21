"""Shared ETL identifiers."""
import hashlib
import json


def digest(value):
    data = value if isinstance(value, bytes) else json.dumps(value, sort_keys=True, default=str).encode()
    return hashlib.sha256(data).hexdigest()
