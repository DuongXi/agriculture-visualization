"""Trigger a report DAG and verify its persisted results inside pipeline-check."""
import argparse
import json
import os

import requests

from src.main import query, s3
from storage.objects import Store
from e2e.streaming import run_dag


def verify(mode):
    session = requests.Session()
    session.auth = (os.environ["AIRFLOW_ADMIN_USER"], os.environ["AIRFLOW_ADMIN_PASSWORD"])
    run = run_dag(session, "rice_" + mode)
    summary = json.loads(Store("s3://silver").get(f"runs/{mode}/{run}.json"))
    assert summary["mode"] == mode
    for name, item in summary["inputs"].items():
        record, _ = Store("s3://bronze").replay(item["manifest"])
        assert record["delivery"]["topic"] == "team_raw" and record["sha256"] == item["sha256"]
        s3().head_object(Bucket="silver", Key=item["path"].removeprefix("s3a://silver/") + "/_SUCCESS")
        print(name, item["accepted"], item["path"])
    if mode == "demo":
        rows = query(
            """SELECT * FROM gold.province_yield_decline WHERE decline AND release_id=%s""", (summary["release"],)
        )
        assert len(rows) == 1
        r = rows[0]
        assert (r["prior_yield_t_ha"], r["yield_t_ha"], r["rainfall_mm"]) == (7, 6, 11)
        assert (r["rainfall_days"], r["expected_days"]) == (3, 152)
        assert query("SELECT count(*) n FROM gold.gold_rice_production")[0]["n"] == 3
    print(json.dumps({"status": "PASS", "run": run, "release": summary["release"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["demo", "team"])
    verify(parser.parse_args().mode)
