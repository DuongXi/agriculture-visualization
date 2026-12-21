# 9. Quality, replay, and repair

[Methodology index](../methodology.md) · [Next: implementation and verification](../implementation-and-verification.md)

## Find the earliest boundary where the result becomes wrong

| Symptom | Inspect or change | Evidence after repair |
|---|---|---|
| API records never arrive | Proposed collector, authentication reference, pages, retry and source availability | Archived page count, expected source release and checksum |
| Rice is rejected as non-synthetic | [transform/rice.py](../../src/etl/transform/rice.py) and new provider contract | Provider-specific valid/invalid samples; original source identity retained |
| Provincial totals disappear after source B runs | Selected snapshot in [load/silver.py](../../src/etl/load/silver.py), [extract/warehouse.py](../../src/etl/extract/warehouse.py) | One combined A/B snapshot with both sources and no duplicate grain |
| Production is 1,000 times too large or small | Unit mapping in the provider adapter and rice transform | Hand-calculated ha/tonne/yield example |
| Totals multiply after joining weather | Native weather grain and seasonal aggregation in [transform/seasonal.py](../../src/etl/transform/seasonal.py) | Production grain and totals unchanged by weather enrichment |
| Weather never reaches Silver | Kafka payload contract, streaming logs, quarantine and checkpoint/progress | Valid event present; malformed event rejected with reason |
| Rice data loads but Gold does not change | DAG trigger/task states, selected rice version, release derivation | Successful publish and expected selected release |
| Gold is correct but the chart is wrong | [main.py](../../src/main.py), output API and frontend filters/units | API rows and chart totals reconcile to published SQL views |
| Redis is stale | [load/cache.py](../../src/etl/load/cache.py) and durable Gold/weather data | Cache refresh succeeds; durable values remain the reference |
| SQL column/constraint errors | [migrations](../../migrations), runner registry, explicit loader columns | Additive migration passes on fresh and upgraded databases |

Inspect the modular deployment with:

```bash
bash scripts/stack.sh ps -a
bash scripts/stack.sh logs --tail 100 storage-init streaming airflow-scheduler
```

Read-only metadata checks include `metadata.datasets`, `metadata.quarantine`,
`metadata.stream_progress`, `gold.releases`, and `gold.current_release`. Absence
of a new release may be correct if a required input failed validation.

## Important limits in current replay/version behavior

**Silver rice versions currently hash only the original file bytes.** Changing
normalization code while replaying the same bytes can overwrite derived Parquet
at the same object key while SQL conflict handling retains old rows. An input
hash alone is not a complete processing version.

**Gold release hashing includes the fixed `transform_version: 1` value** in
[pipelines/warehouse.py](../../src/etl/pipelines/warehouse.py). A corrected
calculation with identical input and unchanged version can retain earlier facts
because loaders ignore conflicting keys. Algorithm changes must change the
derivation version and prove the resulting release contains recalculated facts.

The production design should version input selections, transformation code,
configuration, unit mappings, geography, and calendars together. This fuller
version identity and safe Silver reprocessing are proposed work. Dimension
inserts also ignore existing keys: changing a province label does not
automatically correct dimension history or implement historical boundaries.

## Repair one component without losing the evidence

1. Identify the source version, raw object, affected keys, and current published release. Preserve the failing input with credentials removed from diagnostic samples.
2. Reproduce the error at the narrowest boundary. Fix extraction for missing pages, transformation for incorrect units, or loading for publication errors.
3. Add a meaningful regression case using the expected business result. Keep business rules out of Docker YAML and SQL definitions out of Python deployment wrappers.
4. Apply a new tracked SQL migration if the schema changes. Introduce the required derivation version when results change; address the Silver version limitation before reprocessing corrected logic.
5. Reprocess the selected input, compare counts/keys/totals, and publish only after checks pass. The current CLI accepts a mounted local rice file through `batch --input`; it has no generic API/Bronze replay command yet.
6. Verify the published views and reporting API agree, then refresh downstream caches. Retain the earlier release and provenance for comparison.

Restarting a container alone does not rerun the manual batch DAG. Changing
environment values normally needs container recreation; adding dependencies
needs an image rebuild. Deleting volumes discards recovery evidence and is not
the normal way to fix a record.

## Existing verification boundaries

| Tests / implementation | What they help verify |
|---|---|
| [test_etl.py](../../src/tests/test_etl.py) | Contracts, normalization, seasonal behavior, and other service-free ETL logic |
| [test_migration_runner.py](../../src/tests/test_migration_runner.py), [test_postgres_migrations.py](../../src/tests/test_postgres_migrations.py) | Migration tracking and PostgreSQL constraints; inspect live-DB prerequisites |
| [test_warehouse_sql.py](../../src/tests/test_warehouse_sql.py) | Release publication and warehouse SQL against a configured database |
| [test_warehouse_server.py](../../src/tests/test_warehouse_server.py) | Dashboard server behavior |
| [streaming.py](../../src/e2e/streaming.py) and [verify_pipeline.sh](../../scripts/verify_pipeline.sh) | Synthetic acceptance path through running services and restart/replay |

For the service-free ETL checks:

```bash
PYTHONPATH=src python -m unittest discover -s src/tests -p test_etl.py -v
```

Idempotent keys and checkpoints reduce duplicate writes on retry. They do not
provide one global transaction across Kafka, MinIO, PostgreSQL, Redis, and
Snowflake. Inspect partial durable writes and retry the identified unit of work;
do not treat a cache failure as proof that the warehouse transaction failed.
