# 5. Bronze, Silver, Gold, and their storage locations

[Methodology index](../methodology.md) · [Next: processing](processing-and-orchestration.md)

## Why retain several layers?

Bronze preserves what was received. Silver makes observations consistent and
usable for integration. Gold presents governed measures for analysis. Metadata
connects the stages. Keeping these responsibilities separate allows a corrected
transformation to be rebuilt from evidence without downloading historical data again.

| Layer | Current location | Example content | Responsible code |
|---|---|---|---|
| Bronze | MinIO bucket `bronze` | Original rice CSV bytes; received Kafka envelopes | [load/bronze.py](../../src/etl/load/bronze.py) |
| Silver rice | MinIO `silver` plus PostgreSQL `silver.rice` | Canonical units, normalized province names, versioned records | [load/silver.py](../../src/etl/load/silver.py) |
| Silver weather | MinIO `silver` JSON plus PostgreSQL `silver.weather` | Validated canonical events with payload/source identity | Silver loader |
| Gold | PostgreSQL `gold`; optional configured Snowflake `GOLD` | Dimensions, versioned measures, published views | [load/postgres.py](../../src/etl/load/postgres.py), [load/snowflake.py](../../src/etl/load/snowflake.py) |
| Quarantine | MinIO `quarantine` and `metadata.quarantine` | Rejected input plus reason | [load/quarantine.py](../../src/etl/load/quarantine.py) |
| Cache | Redis | Latest weather payloads and release-specific regional summaries | [load/cache.py](../../src/etl/load/cache.py) |

There is no required PostgreSQL `bronze` schema in the current model. Raw data
lives in object storage. Redis is a rebuildable serving aid, not the archive or
warehouse of record. Snowflake does not automatically replace local Silver.

## Object examples from the implemented code

```text
bronze/
  rice/<content-hash>/<filename>
  weather/<microbatch-envelope-hash>.json

silver/
  rice/<content-hash>/data.parquet
  rice/<content-hash>/manifest.json
  weather/<microbatch-envelope-hash>.json

quarantine/
  records/<record-hash>.json
```

These are bucket/key conventions, not repository folders. The runtime fixture
is mounted into `/opt/pipeline/fixtures/`; source code lives under `src/etl/`.
Changing the location of Python files does not move stored datasets.

## Follow the same data through the layers

For an invented 1,000 ha / 6 thousand-tonne rice row:

1. Bronze retains the received column names, values, encoding, and original bytes.
2. Silver represents production as 6,000 tonnes and yield as 6 t/ha while retaining source identity.
3. Gold exposes the accepted province-season production row under a published release.
4. A regional summary sums compatible area and production, then calculates weighted yield.
5. The dashboard reads the published view and shows the data's quality and coverage.

Invalid row values can be quarantined while the original complete file remains
in Bronze. A wholly unreadable file can fail before rows are available to
quarantine; its archived bytes and task logs remain the diagnostic evidence.

## What changes for three APIs

Preserve each provider response/page separately with source identity, request
scope, release/retrieval metadata, and completion status. Build normalized
datasets from a declared set of those inputs. Publish a combined rice version
only after the selected A/B inputs are known. Store provider weather at its
native grain before creating province-season aggregates.

The current batch pipeline writes a snapshot directly from a local file; it
does not yet provide a command to reprocess an arbitrary Bronze API release.
That replay entry point must be implemented alongside the collectors.

## Versioning and publication boundaries

SQL Gold publication is transactional within its database. MinIO, PostgreSQL,
Snowflake, and Redis do not share a transaction. A loader can fail between
object writes and SQL commit, so recovery needs manifests and idempotent keys.
The Silver object manifest is not proof that every downstream SQL publication succeeded.

Current rice snapshot identity uses input bytes only. A changed transformation
with the same bytes can reuse the same key and skip SQL conflicts; it is not a
complete processing-version scheme. Before production replay of changed rules,
introduce identities containing input, code, and configuration versions and
publish new derived objects rather than overwriting an old derived snapshot.
See [repair and replay](quality-replay-and-repair.md) for the same issue at Gold.

Completion evidence: preserved originals, traceable normalized records, a
manifest of contributing versions, reconciled totals, and a visible published
release that survives a failed refresh.
