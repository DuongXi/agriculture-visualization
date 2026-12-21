# 6. Processing and orchestration

[Methodology index](../methodology.md) · [Next: Docker services](../docker-services.md)

## Who decides, and who computes?

Airflow manages task order, retries, and run state. Spark performs the current
batch DataFrame transformation and Kafka streaming execution. Python functions
perform the current seasonal warehouse calculations. SQL loads and serves the
warehouse. These responsibilities are implemented in different processes.

## Current Airflow run

[rice_pipeline.py](../../src/airflow/rice_pipeline.py) defines the manual DAG
`rice_batch_warehouse` with this dependency:

```mermaid
flowchart LR
    TRIGGER["Manual trigger or verifier"] --> BATCH["rice_batch: run_batch"]
    BATCH --> WAREHOUSE["publish_warehouse: run_warehouse"]
```

`schedule=None` means this DAG has no periodic schedule. It is paused when first
created by the deployment configuration. The verifier unpauses and triggers it.
The streaming service runs independently; the DAG does not start a provider
collector or wait for a declared complete environmental source release.

With the configured LocalExecutor, normal task processes run under the Airflow
scheduler runtime. The webserver provides UI/API access. In a batch task, that
task process starts the Spark driver, which communicates with the Spark cluster.
For the `pipeline-job` CLI path, the driver runs in that one-off container instead.

## Actual computation placement

| Work | Current execution location |
|---|---|
| Read a local rice file, validate row dictionaries, preserve originals | Invoking Python task/job |
| Derive rice production/yield DataFrame columns | Spark driver/executors |
| Export bounded rice data to Pandas/Parquet and call SQL/object clients | Driver process; reference limit is 100,000 rows |
| Read Kafka messages into a streaming DataFrame | Spark streaming application |
| `foreachBatch` validation and database/cache writes | Streaming driver's Python callback; bounded by configured microbatch ingestion |
| Select months, calculate seasonal means/sums, construct Gold rows | Warehouse task/job's Python process |
| Enforce constraints and commit/publish | PostgreSQL; configured cloud load additionally uses Snowflake |

Adding a Spark service does not make every operation distributed. The reference
contains driver-side collection and warehouse reads of weather history. Larger
provider histories require volume profiling and a revised processing strategy.

## Proposed orchestration for three APIs

```mermaid
flowchart TD
    START["Freeze run configuration and source selection"] --> A["Fetch and archive A"]
    START --> B["Fetch and archive B"]
    START --> C["Fetch and archive C"]
    A --> NA["Normalize A"]
    B --> NB["Normalize B"]
    C --> NC["Normalize C at native grain"]
    NA --> RICE["Validate and commit combined A/B rice snapshot"]
    NB --> RICE
    RICE --> JOIN["Integrate selected province-season observations"]
    NC --> JOIN
    JOIN --> CHECK["Reconcile keys, counts, units and coverage"]
    CHECK --> GOLD["Publish compatible Gold release"]
    GOLD --> REPORT["Refresh/report release and freshness"]
```

This DAG is a proposal, not a second implemented DAG. API tasks can run in
parallel when independent. Publication waits for the agreed required-source
policy, not merely for all containers to become healthy.

Choose schedules from source publication cadence and user decisions. Historical
statistics do not become more current by polling every second. Late weather or
corrected statistics must create a traceable revision and refresh affected summaries.

## Failure and retry behavior

A failed required-source task should block a new compatible release. An optional
source can be unavailable only under an explicit partial-publication policy.
Keep the previous published release visible and show its age. Store durable
object references and version IDs between tasks; full datasets do not belong
in Airflow XCom.

Retries repeat an identified unit of work. A successful HTTP status, queued
Spark submission, or green container health check alone does not prove that
validated records reached Gold. See [verification](../implementation-and-verification.md).
