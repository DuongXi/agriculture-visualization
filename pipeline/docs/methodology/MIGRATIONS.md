# Database migration review and usage

SQL is separated by engine and purpose. Never execute every file recursively
against one database: PostgreSQL, MySQL, and Snowflake use different dialects.
The `legacy/` scripts support existing order/sensor examples and are not rice
warehouse migrations.

```text
migrations/
├── postgres/
│   ├── 000_migration_registry.sql
│   ├── 001_create_airflow_database.sql
│   ├── 002_create_rice_pipeline.sql
│   ├── 003_enforce_rice_integrity.sql
│   └── legacy/001_create_orders_warehouse.sql
├── mysql/
│   └── 001_create_legacy_source.sql
└── snowflake/
    ├── 001_create_rice_warehouse.sql
    └── legacy/001_create_orders_warehouse.sql
```

## Database targets

| Context | Database / schemas | Execution path |
|---|---|---|
| Local rice reference | PostgreSQL `${POSTGRES_DB}`, default `rice`; `metadata`, `silver`, `gold` schemas | `storage-init` calls the transactional application migration runner |
| Airflow metadata | Separate PostgreSQL database `airflow` | The PostgreSQL image runs `postgres/001_create_airflow_database.sql` on a fresh volume; `airflow db migrate` creates Airflow's own tables |
| Legacy PostgreSQL demo | `${POSTGRES_DB}`, normally `processed_db`; public schema | Legacy Compose explicitly mounts `postgres/legacy/001_create_orders_warehouse.sql` |
| Legacy MySQL source | `${MYSQL_DATABASE}`, normally `source_db` | Legacy/CI Compose explicitly mount `mysql/001_create_legacy_source.sql` |
| Rice Snowflake target | Configured `${SNOWFLAKE_DATABASE}`, default `PIPELINE_DB`; `GOLD` schema | `snowflake_load.py` executes `snowflake/001_create_rice_warehouse.sql` before its publication transaction |
| Legacy Snowflake demo | `PIPELINE_DB`; `ANALYTICS`, `STAGING`, `RAW` | Manual, privileged setup using the separately named legacy script |

The Airflow database bootstrap contains the **psql-specific** `\gexec` command.
Database creation is not a transactional application migration. Do not send
that script through the Python cursor migration runner or wrap it in a SQL
transaction. Existing PostgreSQL volumes do not automatically rerun Docker
entrypoint initialization scripts.

## PostgreSQL application migrations

`src/postgres/migrations.py` applies the registry bootstrap, then migrations
002 and 003. It serializes concurrent initializers with an advisory lock and
records version, SHA-256 checksum, and application time in
`metadata.schema_migrations`. Schema changes and registry inserts commit in one
transaction. Repeating an applied migration is a no-op; changing its contents
raises an error. Add a new numbered migration for future changes.

Migration 003 upgrades existing reference tables without deleting data. It adds
checks for geographic/calendar fields, finite measures, yield reconciliation,
weather values, quality percentages, release references, and matching
province/region relationships. Seasonal climate rows must reference an actual
production row at the same release/province/year/season grain. Deferred release
foreign keys support the publisher's facts-before-release insertion order.

If existing records violate a new constraint, startup fails and the migration
transaction rolls back. Review/correct those records explicitly; the migration
does not silently remove them. A valid untracked reference schema can be adopted
and upgraded by the runner.

## Current rice table inventory

| Schema | Objects | Purpose |
|---|---|---|
| PostgreSQL `metadata` | `schema_migrations`, `datasets`, `quarantine`, `stream_progress` | Migration history, selected source versions, rejected records, and durable stream progress |
| PostgreSQL `silver` | `rice`, `weather` | Normalized synthetic province-season records and native weather events |
| PostgreSQL `gold` | `dim_province`, `dim_year`, `dim_season` | Shared dimensions for the reference data |
| PostgreSQL `gold` | `production_rows`, `climate_rows`, `quality_rows` | Versioned detail behind published views |
| PostgreSQL `gold` | `releases`, `current_release` | Input manifests and atomic selection of the visible release |
| PostgreSQL/Snowflake Gold | `gold_rice_production`, `gold_agroclimate_season`, `gold_data_quality`, `region_summary` | Published production, environmental, quality, and regional analytical views |
| Snowflake `GOLD` | `DIM_PROVINCE`, `DIM_YEAR`, `DIM_SEASON`, `RELEASES`, `CURRENT_RELEASE`, `PRODUCTION_ROWS`, `CLIMATE_ROWS`, `QUALITY_ROWS` | Matching reference warehouse structure; data arrives through the publisher |

Snowflake DDL is now stored in SQL rather than duplicated as Python table
definitions. The publisher executes trusted repository SQL with the connector's
[`execute_stream` API](https://docs.snowflake.com/en/developer-guide/python-connector/python-connector-api#execute_stream),
then performs validated DML publication. DDL remains outside the publication
transaction. Snowflake standard-table key declarations are descriptive; the
publisher checks key uniqueness, grain matching, and dimensions explicitly.
The Snowflake file is a bootstrap script, not a checksum-tracked upgrade system.

The complete proposed warehouse is **not yet implemented**. Five Gold outputs
remain unavailable in the release manifest: target-geography conversion,
hazards, ML features, land transitions, and risk profiles. Real NASA variable
contracts, full requested weather/soil/management fields, boundary histories,
and verified 1995–2024 coverage are also pending. Do not infer completion from
the existence of the three executable reference views.

## Legacy scripts retained and corrected

- MySQL seed rows have explicit IDs and do not duplicate or overwrite existing
  rows on replay. The misleading reference to a separate `dbt` schema was removed.
- The legacy PostgreSQL warehouse remains available because existing DAGs and
  BI examples still reference its order/customer/device tables. Unique indexes
  protect order IDs and non-null sensor event IDs from duplicate fact loading.
- The legacy Snowflake script creates its referenced `PIPELINE_ROLE` before
  grants and leaves its aggregation task suspended until explicitly enabled.
  Its compute/database creation is separate from the rice target bootstrap.

No database or user data is dropped by these migrations.

## Verification and limits

The review executed PostgreSQL schema/upgrade tests using disposable PostgreSQL
16 containers built from an already installed image. Checks cover bootstrap
replay, valid publication order, invalid-value rejection, key relationships,
missing-percentage reconciliation, unchanged-output replay, rollback, checksum
tracking, and upgrade of existing schemas. The deployment currently pins
PostgreSQL 15; these tests do not replace a full pipeline run on that image.

The optional live tests require an explicitly selected disposable target:

```bash
MIGRATION_TEST_CONTAINER=<audit-container> \
  python -m unittest discover -s src/tests -p test_postgres_migrations.py -v

PYTHONPATH=src MIGRATION_TEST_DSN='<disposable PostgreSQL connection string>' \
  python -m unittest discover -s src/tests -p test_migration_runner.py -v
```

The DSN tests require `psycopg2`, already declared in the project requirements.
They create and remove temporary test databases on the supplied server. Without
these environment variables, the live tests skip. MySQL and Snowflake were
reviewed for contract/path consistency but were not executed in this session.
