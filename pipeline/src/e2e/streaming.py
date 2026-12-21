"""Acceptance check against running services, real Spark jobs, and Airflow DAGs."""
import argparse
import json
import math
import os
import tempfile
import time
import uuid
from pathlib import Path

import redis
import requests
from kafka import KafkaProducer

from src.main import query, s3
from src.main import transaction as db
from etl.pipelines.batch import run_batch as batch
from etl.pipelines.warehouse import run_warehouse as warehouse


def wait_for(check, description, timeout=300):
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        try:
            result = check()
            if result:
                return result
        except (requests.RequestException, KeyError, IndexError) as exc:
            last = str(exc)
        time.sleep(2)
    raise AssertionError(f"Timeout: {description}; last error: {last}")


def events():
    records = []
    for province, months in (("DEMO_MK", (1, 2)), ("DEMO_RR", (8, 9))):
        for index, month in enumerate(months):
            records.append(
                dict(
                    event_id=f"synthetic-{province}-{month}",
                    province_code=province,
                    event_time=f"2024-{month:02d}-15T00:00:00Z",
                    mean_temperature=26.0 + index,
                    rainfall=10.0 + index * 10,
                    relative_humidity=70.0 + index * 10,
                    source_dataset="synthetic_weather_fixture",
                )
            )
    invalid = {**records[0], "event_id": "synthetic-invalid-rain", "rainfall": -1}
    return records, invalid


def emit(records):
    producer = KafkaProducer(
        bootstrap_servers=os.environ["KAFKA_BROKER"], value_serializer=lambda row: json.dumps(row).encode(), acks="all"
    )
    try:
        offsets = [producer.send(os.environ["KAFKA_TOPIC"], row).get(timeout=30).offset for row in records]
        producer.flush(timeout=30)
        return max(offsets)
    finally:
        producer.close(timeout=30)


def await_offset(offset):
    return wait_for(
        lambda: query("SELECT max(end_offset) AS offset FROM metadata.stream_progress")[0]["offset"] is not None
        and query("SELECT max(end_offset) AS offset FROM metadata.stream_progress")[0]["offset"] >= offset,
        "streaming durable progress",
        180,
    )


def run_dag(session, dag_id="rice_batch_warehouse"):
    base = "http://airflow-webserver:8080/api/v1/dags/" + dag_id
    wait_for(lambda: session.get(base, timeout=10).status_code == 200, "Airflow DAG discovery", 180)
    response = session.patch(base, json={"is_paused": False}, timeout=10)
    response.raise_for_status()
    run_id = "acceptance_" + uuid.uuid4().hex
    response = session.post(
        base + "/dagRuns",
        json={"dag_run_id": run_id, "conf": {"synthetic": dag_id in ("rice_demo", "rice_batch_warehouse")}},
        timeout=10,
    )
    response.raise_for_status()

    def complete():
        response = session.get(base + "/dagRuns/" + run_id, timeout=10)
        response.raise_for_status()
        state = response.json()["state"]
        if state == "failed":
            raise AssertionError(f"Airflow run failed: {run_id}; inspect task logs")
        return state == "success"

    wait_for(complete, "Airflow batch and warehouse execution", 600)
    return run_id


def verify(replay_only=False):
    records, invalid = events()
    await_offset(emit(records + [invalid]))
    assert query("SELECT count(*) AS n FROM silver.weather")[0]["n"] == 4
    assert query("SELECT count(*) AS n FROM metadata.quarantine")[0]["n"] >= 1
    assert s3().list_objects_v2(Bucket="bronze", Prefix="weather/").get("KeyCount", 0) > 0
    cache = redis.Redis(host=os.environ["REDIS_HOST"], decode_responses=True)
    for province in ("DEMO_MK", "DEMO_RR"):
        assert json.loads(cache.get(f"rice:weather:latest:{province}"))["province_code"] == province

    runs = []
    if not replay_only:
        session = requests.Session()
        session.auth = (os.environ["AIRFLOW_ADMIN_USER"], os.environ["AIRFLOW_ADMIN_PASSWORD"])
        runs.append(run_dag(session))
        before = query("SELECT release_id FROM gold.current_release")[0]["release_id"]
        runs.append(run_dag(session))
        assert query("SELECT release_id FROM gold.current_release")[0]["release_id"] == before
        assert query("SELECT count(*) AS n FROM silver.rice")[0]["n"] == 2
        # Bad required source must preserve both selected Silver and published Gold.
        original = Path("/opt/pipeline/fixtures/rice.csv").read_text()
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv") as source:
            source.write(original.replace(",1000,6.0,", ",0,6.0,"))
            source.flush()
            try:
                batch(source.name)
            except ValueError:
                pass
            else:
                raise AssertionError("Invalid source should fail")
        assert query("SELECT release_id FROM gold.current_release")[0]["release_id"] == before
        assert warehouse() == before

    production = query("SELECT * FROM gold.gold_rice_production ORDER BY province_code")
    assert len(production) == 2
    assert all(row["quality_status"] == "synthetic_fixture" for row in production)
    assert math.isclose(sum(r["production"] for r in production), 10000)
    assert math.isclose(sum(r["area"] for r in production), 1800)
    assert math.isclose(sum(r["production"] for r in production) / sum(r["area"] for r in production), 50 / 9)
    assert all(r["yield"] in (5.0, 6.0) for r in production)
    climate = query("SELECT * FROM gold.gold_agroclimate_season ORDER BY province_code")
    assert len(climate) == 2 and all(row["observation_count"] == 2 for row in climate)
    assert all(row["rainfall"] == 30 and row["mean_temperature"] == 26.5 for row in climate)
    assert all(row["coverage_status"] == "partial_observations" for row in climate)
    assert query("SELECT count(*) AS n FROM gold.gold_data_quality")[0]["n"] == 2
    selected = query("SELECT release_id FROM gold.current_release")[0]["release_id"]
    assert cache.get("rice:published_release") == selected
    assert json.loads(cache.get(f"rice:{selected}:region:MEKONG:2024"))["yield"] == 6
    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM gold.production_rows WHERE release_id=%s", (selected,))
        assert cur.fetchone()[0] == 2
    result = {
        "status": "PASS",
        "scope": "synthetic local core",
        "replay_after_restart": replay_only,
        "airflow_runs": runs,
        "rice_rows": 2,
        "weather_rows": 4,
        "production_tonnes": 10000,
        "area_ha": 1800,
        "warehouse_target": os.getenv("WAREHOUSE_TARGET"),
        "release_id": selected,
        "snowflake": "not tested" if os.getenv("WAREHOUSE_TARGET") == "postgres" else "load checked by publisher",
    }
    print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay-only", action="store_true")
    verify(parser.parse_args().replay_only)
