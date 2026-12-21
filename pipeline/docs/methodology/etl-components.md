# 3. Read the ETL as separate components

[Methodology index](../methodology.md) · [Next: schemas and metadata](schemas-and-metadata.md)

ETL means **Extract, Transform, Load**. Pipelines coordinate those operations;
Airflow decides when a pipeline task should run. A storage loader should not
need to know a provider's pagination format, and a pure transformation should
not need a live database connection.

## Component boundaries

| Component | Input | Responsibility | Output | Main files |
|---|---|---|---|---|
| Extract rice | Local file path | Read original bytes; parse CSV rows | Filename, bytes, source dictionaries | [extract/rice.py](../../src/etl/extract/rice.py) |
| Extract weather | Configured Kafka topic | Read envelopes and offsets | Streaming DataFrame | [extract/weather.py](../../src/etl/extract/weather.py) |
| Extract warehouse inputs | SQL cursor and selected source version | Read normalized source detail | Production/weather records and source metadata | [extract/warehouse.py](../../src/etl/extract/warehouse.py) |
| Transform rice | Source dictionaries | Validate, normalize names/types, derive canonical units | Spark frame | [transform/rice.py](../../src/etl/transform/rice.py) |
| Transform weather | Parsed event object | Check required fields, timezone, finite values, units already canonical | Accepted event | [transform/weather.py](../../src/etl/transform/weather.py) |
| Transform integration | Production and weather detail | Select season windows, reconcile yield, derive reference summaries | Climate/quality rows | [transform/seasonal.py](../../src/etl/transform/seasonal.py) |
| Load Bronze | Received source bytes/envelopes | Preserve original evidence | MinIO object reference | [load/bronze.py](../../src/etl/load/bronze.py) |
| Load Silver | Normalized frame/events | Publish snapshots and replay-safe SQL detail | Silver objects, tables, selected version | [load/silver.py](../../src/etl/load/silver.py) |
| Load Gold | Validated dimensional rows | Insert dimensions/facts and select visible release | Warehouse release | [load/postgres.py](../../src/etl/load/postgres.py), [load/snowflake.py](../../src/etl/load/snowflake.py) |
| Supporting loads | Rejections or published measures | Quarantine, metadata, Redis refresh | Diagnostic evidence and disposable cache | [load/quarantine.py](../../src/etl/load/quarantine.py), [load/cache.py](../../src/etl/load/cache.py) |

## Follow the batch pipeline

Read [pipelines/batch.py](../../src/etl/pipelines/batch.py) from top to bottom:

1. Extract the local filename and bytes.
2. Hash the original content and preserve it in Bronze.
3. Parse rows and validate their contract and natural-key uniqueness.
4. If required data is invalid, quarantine evidence and fail publication.
5. Start Spark and derive area, production, and yield columns.
6. Publish the Silver snapshot and selected dataset version.
7. Stop Spark, including when publication fails.

The current rice validator deliberately accepts only the synthetic contract.
Real APIs need provider adapters and real-source quality rules while retaining
their actual source identities. Relabeling real records as synthetic is not an
implementation of a provider contract.

## Follow the streaming pipeline

Read [pipelines/streaming.py](../../src/etl/pipelines/streaming.py): read Kafka,
archive the received envelopes, validate each payload, quarantine invalid rows,
write valid events to Silver, refresh latest-condition caches, and record durable
stream progress. The streaming service repeats microbatches and retains a checkpoint.

The pipeline handles events already supplied to Kafka. A new API collector or
producer must still fetch and map provider data before that point.

## Follow the warehouse pipeline

Read [pipelines/warehouse.py](../../src/etl/pipelines/warehouse.py): acquire the
publication lock, read selected Silver inputs, calculate an input fingerprint,
validate/aggregate, load Gold, optionally load Snowflake, commit local SQL, and
refresh regional caches. Current seasonal transforms execute as Python functions.

The caller controls the SQL transaction; loaders should not independently commit
individual Gold tables. This protects a compatible publication from partial loading.

## How to change one component

For a changed response header, change the provider adapter. For wrong units,
change the transformation. For a new SQL column, add a migration and update
the loader's explicit column mapping. For a new schedule, change Airflow. For
a wrong chart query, change the serving/query component after verifying Gold.

Start with the smallest failing input example and its test. For a full code map
and runnable command names, see the [ETL source guide](../../src/etl/README.md).
