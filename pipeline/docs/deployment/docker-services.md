# 7. Docker services

[Methodology index](methodology.md) · [Next: warehouse and reporting](methodology/warehouse-and-reporting.md)

## Services are tools used by pipeline steps

A service is a running process, such as a database or scheduler. A pipeline
step is work, such as fetching a page or calculating yield. Starting a database
does not cause it to fetch API data. Several pipeline steps can use one service,
and a step can read one service and write to another.

The modular entry point is [deploy/compose.yaml](../deploy/compose.yaml).
Its sixteen service definitions are in [deploy/services](../deploy/services).

| Service | Role and data responsibility | Lifetime / trigger |
|---|---|---|
| `postgres` | Stores rice/weather Silver detail, metadata, Gold, and a separate Airflow database | Persistent server |
| `minio` | Stores original Bronze objects, Silver objects, and quarantine | Persistent server |
| `zookeeper` | Supports this deployment's Kafka broker coordination | Persistent server; no rice transformation |
| `kafka` | Retains weather messages for consumers | Persistent broker; needs a producer |
| `kafka-ui` | Read-only browser for Kafka topics and messages on localhost:8082 | Optional `kafka-ui` profile |
| `redis` | Caches latest weather and regional summaries | Persistent service; cached values are disposable |
| `storage-init` | Creates buckets/topic and applies application migrations | One-time initialization job |
| `spark-master` | Allocates Spark cluster work | Persistent cluster coordinator |
| `spark-worker` | Executes Spark tasks submitted by a driver | Persistent worker |
| `bronze-worker` | Consumes Kafka records and writes Bronze objects and receipts | Persistent worker |
| `streaming` | Runs Kafka weather ingestion, validation, and writes | Optional Spark application, enabled with `--profile streaming` |
| `airflow-init` | Migrates Airflow metadata and creates the initial admin | One-time initialization job |
| `airflow-webserver` | Shows DAGs, task states, and trigger controls | Persistent UI/API service |
| `airflow-scheduler` | Schedules/runs task processes using LocalExecutor | Persistent scheduler; rice DAG is manual |
| `pipeline-job` | Invokes batch or warehouse CLI commands | On-demand `tools` profile |
| `pipeline-check` | Runs synthetic acceptance checks | On-demand `tools` profile |

Thus a normal startup has ten long-running services and two initialization jobs;
the streaming worker and two tools run on demand. None of these services is currently an
HTTP collector for the proposed three providers.

## Startup order versus data flow

Compose dependencies wait for prerequisites: PostgreSQL/MinIO/Kafka/Redis precede
storage initialization; the Spark worker and initialization precede application
jobs; Airflow initialization precedes its webserver and scheduler. These are
startup checks. They do not prove that a source has arrived or a Gold release
has been published. Data flow is shown in the [main methodology](methodology.md).

The Spark driver runs inside the invoking Airflow task, `pipeline-job`, or
`streaming` container. It submits computation to master/worker and also performs
driver-side reads and writes. One-off Spark jobs use `--use-aliases` so executors
can resolve the configured driver hostname.

## Commands from the repository root

```bash
make deploy-config
make deploy-core
bash scripts/stack.sh ps -a
bash scripts/stack.sh logs --tail 100 storage-init bronze-worker airflow-scheduler
```

Configuration validation checks Compose structure. Startup builds images and
starts services. Neither command is an end-to-end data acceptance check.

Run the existing reference batch followed by warehouse publication:

```bash
bash scripts/stack.sh run --rm --use-aliases pipeline-job python -m etl.pipelines batch
bash scripts/stack.sh run --rm --use-aliases pipeline-job python -m etl.pipelines warehouse
```

Alternatively, unpause and trigger the existing Airflow DAG:

```bash
bash scripts/stack.sh exec airflow-webserver airflow dags unpause rice_batch_warehouse
bash scripts/stack.sh exec airflow-webserver airflow dags trigger rice_batch_warehouse
```

These commands process the bundled reference input. Real API requests still
require collectors, adapters, source configuration, and integration tasks.

## Files, networking, and persistence

- [Dockerfile](../Dockerfile) defines named image targets; `deploy/` holds service YAML.
- [scripts/stack.sh](../scripts/stack.sh) selects the modular Compose stack and environment file.
- [deploy/.env.example](../deploy/.env.example) documents local defaults. Keep credentials out of source contracts and reports.
- Inside Docker, PostgreSQL is `postgres:5432`. On the host, its default exposed port is `127.0.0.1:5433`. Inside a container, `localhost` means that container.
- Named volumes retain databases, objects, Kafka records, Redis data, checkpoints, and logs. `make deploy-down` retains these volumes. Volume deletion is a data reset, not a normal repair.
- ETL Python, fixtures, and migrations are mounted into the runtime. New Python dependencies require an image rebuild; environment changes require container recreation.

Snowflake is an external warehouse, not a Docker container. The local dashboard
is started separately with `make warehouse`; it is not one of the fourteen
services. MySQL, MongoDB, InfluxDB, MLflow, and monitoring examples elsewhere in
the repository belong to other configurations. Legacy `make up`, `make status`,
and `make trigger-batch` target the older stack; use the modular commands above.
