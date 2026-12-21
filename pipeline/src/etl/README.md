# Rice ETL: where to start

Start with the [Docker walkthrough](../../README.md#run-the-rice-warehouse) and [Airflow report DAGs](../airflow/dags/rice_medallion.py).

| Package under src/etl | Responsibility |
|---|---|
| ingestion | Select read-only files or request a weather point |
| kafka | Submit jobs and persist delivery receipts after verifying Bronze bytes |
| minio | Wait for the exact Kafka delivery and return its manifest |
| quality | Enforce the harvest and daily weather contracts |
| spark | Replay Bronze, write Parquet to MinIO and join daily weather to harvests |
| warehouse | Resolve versioned dimensions, reconcile seasonal facts and switch releases in one transaction |

Kafka and MinIO modules live under `etl` to avoid shadowing third-party Python clients. The scheduled team import uses driver-local Spark for ZIP extraction and year-partitioned output. The demo and approved DAGs use the configured Spark cluster through S3A. The API DAG stops after archiving the responses.

## Separate streaming reference

See [src/e2e/](../e2e/) for acceptance checks against running services.

Read the pipeline entry points first. They coordinate clearly separated source,
transformation, and storage modules:

```text
src/etl/
├── extract/
│   ├── rice.py          # Read local CSV bytes and parse source rows
│   ├── weather.py       # Read Kafka event envelopes
│   └── warehouse.py     # Select Silver records for warehouse publication
├── transform/
│   ├── rice.py          # Normalize names/units and derive yield with Spark
│   ├── weather.py       # Validate timestamps, measurements, and payload shape
│   └── seasonal.py      # Align weather to rice seasons; derive climate/quality rows
├── load/
│   ├── bronze.py        # Preserve original inputs before validation
│   ├── silver.py        # Publish normalized snapshots, events, and stream progress
│   ├── postgres.py      # Load dimensions/facts and select the published release
│   ├── snowflake.py     # Publish the configured external warehouse target
│   ├── cache.py         # Refresh disposable Redis values
│   ├── quarantine.py    # Store rejected input and its reason
│   └── migrations.py    # Apply tracked application SQL migrations
├── pipelines/
│   ├── batch.py         # CSV → Bronze → validation/Spark → Silver
│   ├── streaming.py     # Kafka → raw archive → validation → Silver/cache
│   ├── warehouse.py     # Silver → seasonal transforms → Gold → regional cache
│   ├── bootstrap.py     # Initialize buckets, migrations, and Kafka topic
│   └── __main__.py      # Command-line entry point
├── runtime/             # Spark session and Airflow initialization adapters
├── connections.py       # Lazy clients and SQL transaction boundaries
└── common.py            # Content hashes and runtime paths
```

The Airflow DAG is [rice_pipeline.py](../airflow/rice_pipeline.py). Its task IDs
remain `rice_batch` and `publish_warehouse`, under `rice_batch_warehouse`.
Streaming is a continuously supervised Docker service. The legacy order/sensor
examples under `src/spark/`, `src/kafka/`, and the other Airflow DAGs are separate.

## Execution flow

| Pipeline | Extract | Transform | Load |
|---|---|---|---|
| Batch | Read the source CSV and preserve its original bytes | Validate source rows, normalize Vietnamese names, convert thousand tonnes to tonnes, calculate t/ha | Silver Parquet/manifest, SQL rice detail, and selected source version |
| Streaming | Read Kafka payload/topic/partition/offset envelopes | Validate JSON objects, timezone-aware timestamps, and measurements | Bronze archive, valid Silver events, quarantine, Redis values, and durable progress |
| Warehouse | Read the selected Silver rice version and weather history | Reconcile yield, select province/season windows, compute climate and fixture quality summaries | Dimensions, versioned Gold rows, input manifest, release pointer, and regional Redis summaries |

The source hash identifies replays. Bad required rice data is archived and
quarantined before publication fails. Stream progress advances after successful
durable writes. Gold publication runs in a database transaction; cache warming
follows commit. Sparse weather remains labeled as partial coverage.

## Commands

From the repository root, after starting the reference deployment:

```bash
bash scripts/stack.sh run --rm --use-aliases pipeline-job python -m etl.pipelines batch
bash scripts/stack.sh run --rm --use-aliases pipeline-job python -m etl.pipelines warehouse
bash scripts/stack.sh --profile streaming up -d --wait streaming
bash scripts/stack.sh logs --tail 100 streaming
make deploy-verify
```

To inspect available commands without starting services:

```bash
PYTHONPATH=src python -m etl.pipelines --help
PYTHONPATH=src python -m unittest discover -s src/tests -p test_etl.py -v
```

## Implemented scope and missing work

This is a **synthetic reference pipeline**. Rice extraction reads a local file;
Kafka receives observations from a separately configured producer. Real
Mekong/RR statistical connectors, NASA downloads, provider-specific source
mappings, and verified historical coverage are not implemented. No placeholder
connector is presented as working.

Three Gold outputs are supported: production, seasonal agroclimate, and data
quality. The release manifest lists the remaining five proposed outputs as
unavailable. Full Docker/Spark/Kafka execution and real Snowflake execution have
not been verified in this refactor. Service-free regression tests and isolated
PostgreSQL warehouse tests cover the code paths identified in their reports.

See [deployment instructions](../../docs/deployment/docker-services.md) and the
[migration review](../../docs/methodology/MIGRATIONS.md) for runtime and schema details.
