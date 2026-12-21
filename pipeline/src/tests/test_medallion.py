"""Receipt durability, duplicate delivery and rejection checks."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from etl.extract.team import digest, message
from src.kafka.consumer import handle
from src.kafka.topics import receipt_key
from storage.objects import Store


def test_bronze_receipt_is_repeatable_and_bound_to_bytes(tmp_path):
    bronze = Store(str(tmp_path / "bronze"))
    event = SimpleNamespace(
        partition=0, offset=12, value=json.dumps(message("daily", "demo", "daily.csv", b"data")).encode()
    )
    key = receipt_key(0, 12, digest(event.value))
    handle(event, tmp_path, bronze, Mock())
    manifest = json.loads(bronze.get(key))["manifest"]
    handle(event, tmp_path, bronze, Mock())
    assert json.loads(bronze.get(key))["manifest"] == manifest
    assert bronze.replay(manifest)[1] == b"data"
    assert key != receipt_key(0, 12, digest(b"other"))


def test_bad_reference_is_quarantined_but_storage_failure_propagates(tmp_path):
    bronze, quarantine = Store(str(tmp_path / "bronze")), Store(str(tmp_path / "quarantine"))
    record = message("daily", "approved", "daily.csv", b"expected", inline=False)
    event = SimpleNamespace(partition=0, offset=13, value=json.dumps(record).encode())
    (tmp_path / "daily.csv").write_bytes(b"changed")
    handle(event, tmp_path, bronze, quarantine)
    key = receipt_key(0, 13, digest(event.value))
    assert "error" in json.loads(bronze.get(key))
    assert quarantine.get("rejected/" + digest(event.value)) == event.value
    fail = Mock()
    fail.land.side_effect = IOError("store down")
    with pytest.raises(IOError):
        handle(event, tmp_path, fail, quarantine)
