# 4. Schemas, databases, and metadata

[Methodology index](../methodology.md) · [Next: data layers](bronze-silver-gold.md)

## Four terms that describe different things

| Term | Meaning in this project | Example |
|---|---|---|
| Database | A named database on a server | PostgreSQL `rice` for application data; `airflow` for orchestration metadata |
| Schema | A namespace grouping related SQL objects | `metadata`, `silver`, `gold` inside the application database |
| Table schema | Columns, data types, keys, and constraints | `silver.rice` has a year, area, production, yield, and a composite key |
| Metadata | Information explaining data or processing | Source version, raw-object URI, checksum, rejection reason, migration version |

A fact table stores measures at a stated grain. A dimension describes those
measures. A view is a saved SQL query over tables; it need not store a second
copy of the data.

## Current PostgreSQL objects

| Objects | Grain / meaning | Read or update through |
|---|---|---|
| `metadata.schema_migrations` | One applied application migration | [postgres/migrations.py](../../src/postgres/migrations.py) |
| `metadata.datasets` | One currently selected version per dataset name | Silver loader; the rice name is currently fixed to `rice` |
| `metadata.quarantine` | One retained rejection per record hash | Quarantine loader |
| `metadata.stream_progress` | Highest durable offset per Kafka topic/partition | Streaming Silver loader |
| `silver.rice` | Dataset version × province × year × season | Batch Silver loader |
| `silver.weather` | One event ID | Streaming Silver loader |
| `gold.dim_province`, `dim_year`, `dim_season` | Reference province/year/region-season descriptions | Gold loader |
| `gold.production_rows` | Release × province × year × season | Versioned production measures |
| `gold.climate_rows` | Same release/province/year/season | Seasonal environmental measures and observation coverage |
| `gold.quality_rows` | Release × source × province × year | Reference expected/observed counts and missing percentage |
| `gold.releases` | One input manifest per release | Gold publication |
| `gold.current_release` | One selected release | Changed within the Gold publication transaction |

Published views are `gold.gold_rice_production`,
`gold.gold_agroclimate_season`, `gold.gold_data_quality`, and
`gold.region_summary`. Business queries should normally read these views so
they select the published release, rather than summing all historical storage rows.

The schemas are defined in
[002_create_rice_pipeline.sql](../../migrations/postgres/002_create_rice_pipeline.sql).
The additive constraints are in
[003_enforce_rice_integrity.sql](../../migrations/postgres/003_enforce_rice_integrity.sql).

## How metadata follows a record today

The original CSV bytes produce a SHA-256 version. Bronze uses that identity in
the object path. Silver records carry `dataset_version` and `source_dataset`;
its manifest links the raw object to the Parquet snapshot. The selected source
version appears in `metadata.datasets`. Gold stores a release ID and an input
manifest; its published views join the selected release pointer.

Weather events additionally retain the received payload. Bronze envelopes
contain the Kafka topic, partition, and offset. Rejection evidence is stored in
the quarantine bucket/table. Airflow task/run state is in the separate Airflow
database. These are complementary records; none is a complete source catalog alone.

## Metadata required for the three-API extension

Add a reviewed design for source contracts, provider releases, retrieval pages,
availability times, geographic/calendar versions, transformation versions,
expected coverage, and lineage between outputs and contributing source records.
Tables such as a source catalog or multi-source run manifest are **proposed**,
not existing objects merely because this guide names their responsibilities.

The current reference does not implement a full history of administrative
boundaries, a complete NASA observation model, or all requested agronomic
variables. Its province dimension inserts fixture identities and does not
implement historical dimension changes. A production design must resolve these
before mixing historical province definitions or converting to a new geography.

## Change a schema safely

1. Define the new column's meaning, unit, grain, null policy, and source.
2. Add a new numbered PostgreSQL migration; do not edit an already applied file.
3. Register the application migration in the runner's explicit ordered list.
4. Update transformation output, loader column mappings, and dependent views.
5. Add tests for valid data, invalid data, upgrade, and rollback.
6. Backfill a declared new processing version before switching consumers.

The runner checks applied file hashes and commits changes transactionally. An
existing invalid row can block an upgrade; the migration does not silently
delete it. Database creation is a separate psql bootstrap. MySQL and Snowflake
scripts must be executed only against their own engines.

See the [migration inventory and verification limits](../MIGRATIONS.md) for full details.
