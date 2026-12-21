#!/usr/bin/env python3
"""Rice pipeline runtime and read-only local dashboard.

Run from the repository root: python src/main.py [--port 8000]
The default database settings match deploy/.env.example and the modular stack.
"""

import argparse
from contextlib import contextmanager
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import os
import subprocess
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


PIPELINE_ROOT = Path(os.getenv("PIPELINE_ROOT", "/opt/pipeline"))
ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "frontend" / "warehouse.html"
LOG = logging.getLogger(__name__)


def db():
    import psycopg2

    return psycopg2.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=10,
    )


@contextmanager
def transaction():
    connection = db()
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def query(sql, args=None):
    from psycopg2.extras import RealDictCursor

    with transaction() as connection, connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(sql, args)
        return [dict(row) for row in cursor.fetchall()]


def s3():
    import boto3

    return boto3.client(
        "s3",
        endpoint_url=os.environ["MINIO_ENDPOINT"],
        aws_access_key_id=os.environ["MINIO_ROOT_USER"],
        aws_secret_access_key=os.environ["MINIO_ROOT_PASSWORD"],
        region_name="us-east-1",
    )


def bootstrap():
    from botocore.exceptions import ClientError

    from postgres.migrations import apply_postgres_migrations
    from src.kafka.topics import create_topics

    client = s3()
    for bucket in ("bronze", "silver", "quarantine"):
        try:
            client.head_bucket(Bucket=bucket)
        except ClientError as exc:
            if exc.response["Error"]["Code"] not in ("404", "NoSuchBucket"):
                raise
            client.create_bucket(Bucket=bucket)
    connection = db()
    try:
        apply_postgres_migrations(connection, PIPELINE_ROOT / "migrations")
    finally:
        connection.close()
    create_topics()
    LOG.info("Storage, SQL schemas and Kafka topic initialized")


def airflow_init():
    """Migrate Airflow and create the administrator if needed."""
    subprocess.run(["airflow", "db", "migrate"], check=True)
    users = json.loads(subprocess.check_output(["airflow", "users", "list", "--output", "json"], text=True))
    username = os.environ["AIRFLOW_ADMIN_USER"]
    if not any(user["username"] == username for user in users):
        subprocess.run(
            [
                "airflow",
                "users",
                "create",
                "--username",
                username,
                "--password",
                os.environ["AIRFLOW_ADMIN_PASSWORD"],
                "--firstname",
                "Local",
                "--lastname",
                "Administrator",
                "--role",
                "Admin",
                "--email",
                "admin@example.invalid",
            ],
            check=True,
        )


def load_environment(path):
    """Read simple KEY=VALUE settings without overriding exported variables."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def dashboard_query(statement, params=()):
    import psycopg2
    from psycopg2.extras import RealDictCursor

    with psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
        port=os.getenv("POSTGRES_PORT", "5433"),
        dbname=os.getenv("POSTGRES_DB", "rice"),
        user=os.getenv("POSTGRES_USER", "pipeline"),
        password=os.getenv("POSTGRES_PASSWORD", "local_pipeline"),
        connect_timeout=3,
    ) as connection:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute("SET TRANSACTION READ ONLY")
            cursor.execute(statement, params)
            return [dict(row) for row in cursor.fetchall()]


def read_warehouse(path, parameters, run_query=dashboard_query):
    """Return the current published release only, with bounded row counts."""
    if path == "/api/summary":
        release = run_query(
            "SELECT r.release_id, r.published_at FROM gold.releases r " "JOIN gold.current_release c USING (release_id)"
        )
        regions = run_query(
            "SELECT region_code, year, area, production, yield "
            "FROM gold.region_summary ORDER BY year DESC, region_code"
        )
        quality = run_query(
            "SELECT count(*) AS records, coalesce(sum(observed_seasons), 0) AS observed_seasons "
            "FROM gold.gold_data_quality"
        )
        return {"release": release[0] if release else None, "regions": regions, "quality": quality[0]}

    tables = {
        "/api/production": (
            "SELECT province_code, year, season, region_code, area, production, yield, quality_status "
            "FROM gold.gold_rice_production ORDER BY year DESC, province_code, season LIMIT %s"
        ),
        "/api/climate": (
            "SELECT province_code, year, season, rainfall, mean_temperature, relative_humidity, "
            "observation_count, coverage_status FROM gold.gold_agroclimate_season "
            "ORDER BY year DESC, province_code, season LIMIT %s"
        ),
        "/api/quality": (
            "SELECT source_dataset, province_code, year, expected_seasons, observed_seasons, "
            "missing_percent, quality_status FROM gold.gold_data_quality "
            "ORDER BY year DESC, province_code LIMIT %s"
        ),
    }
    if path not in tables:
        raise KeyError(path)
    try:
        limit = int(parameters.get("limit", ["100"])[0])
    except ValueError as exc:
        raise ValueError("limit must be an integer from 1 to 500") from exc
    if not 1 <= limit <= 500:
        raise ValueError("limit must be an integer from 1 to 500")
    return {"rows": run_query(tables[path], (limit,))}


def json_default(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    raise TypeError(f"Cannot serialize {type(value).__name__}")


def make_handler(run_query=dashboard_query):
    class WarehouseHandler(BaseHTTPRequestHandler):
        def send_bytes(self, status, content_type, body):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def send_json(self, status, data):
            self.send_bytes(status, "application/json; charset=utf-8", json.dumps(data, default=json_default).encode())

        def do_GET(self):
            request = urlsplit(self.path)
            if request.path == "/":
                self.send_bytes(200, "text/html; charset=utf-8", PAGE.read_bytes())
                return
            if request.path == "/health":
                try:
                    run_query("SELECT 1 AS ok")
                except Exception:
                    LOG.exception("Warehouse health check failed")
                    self.send_json(503, {"status": "unavailable"})
                else:
                    self.send_json(200, {"status": "ok"})
                return
            if request.path.startswith("/api/"):
                try:
                    result = read_warehouse(request.path, parse_qs(request.query), run_query)
                except KeyError:
                    self.send_json(404, {"error": "Unknown endpoint"})
                except ValueError as exc:
                    self.send_json(400, {"error": str(exc)})
                except Exception:
                    LOG.exception("Warehouse query failed")
                    self.send_json(
                        503, {"error": "Warehouse unavailable; start the modular stack and publish a release"}
                    )
                else:
                    self.send_json(200, result)
                return
            self.send_json(404, {"error": "Not found"})

    return WarehouseHandler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", nargs="?", choices=["dashboard", "airflow-init"], default="dashboard")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--env-file", type=Path)
    args = parser.parse_args()
    if args.command == "airflow-init":
        airflow_init()
        return

    env_file = args.env_file or ROOT / "deploy" / ".env"
    if not env_file.exists() and args.env_file is None:
        env_file = ROOT / "deploy" / ".env.example"
    load_environment(env_file)
    logging.basicConfig(level=logging.INFO)
    server = ThreadingHTTPServer((args.host, args.port), make_handler())
    print(f"Agricultural warehouse: http://{args.host}:{server.server_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
