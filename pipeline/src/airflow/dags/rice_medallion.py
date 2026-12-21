"""Airflow owns dependencies. Kafka delivery and Spark processing are separate."""
import os
from datetime import datetime, timedelta, timezone

from airflow.decorators import dag, task
from airflow.operators.python import get_current_context


@task
def submit(mode):
    from ingestion.sources import enqueue

    return enqueue(mode, get_current_context()["dag_run"].conf.get("point"))


@task
def bronze(keys):
    from storage.receipts import await_manifests

    return await_manifests(keys)


@task
def silver(manifests, mode):
    import json

    from storage.objects import Store
    from spark.silver import prepare

    result = prepare(manifests, mode)
    run_id = get_current_context()["run_id"]
    Store("s3://silver").put(f"runs/{mode}/{run_id}.json", json.dumps(result).encode())
    return result


@task
def gold(summary):
    from spark.gold import publish

    return publish(summary)


def workflow(mode):
    @dag(
        dag_id="rice_" + mode,
        schedule=(os.getenv("RICE_TEAM_SCHEDULE") or None) if mode == "team" else None,
        catchup=False,
        max_active_runs=1,
        start_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        tags=["rice", mode],
        default_args={"retries": 1, "retry_delay": timedelta(seconds=15), "execution_timeout": timedelta(minutes=30)},
    )
    def pipeline():
        keys = bronze(submit(mode))
        if mode != "api":
            snapshot = silver(keys, mode)
            if mode != "team":
                gold(snapshot)

    return pipeline()


rice_demo = workflow("demo")
rice_approved = workflow("approved")
rice_team = workflow("team")
rice_api = workflow("api")
