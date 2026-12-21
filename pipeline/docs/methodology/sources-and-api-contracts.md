# 1. Sources and API contracts

[Methodology index](../methodology.md) · [Next: integration](data-integration.md)

## Purpose

A source contract explains what an API response means and how it can be
retrieved repeatedly. The API URL is only one part of that contract. Before
writing ETL, identify the records, units, time basis, geography, releases, and
rules for missing or corrected data.

## What extraction does today

| Source path | Code | Current input |
|---|---|---|
| Rice batch | [extract/rice.py](../../src/etl/extract/rice.py) | A local CSV path; defaults to the bundled synthetic file |
| Weather events | [extract/weather.py](../../src/etl/extract/weather.py) | Kafka messages with `payload`, topic, partition, and offset |
| Warehouse inputs | [extract/warehouse.py](../../src/etl/extract/warehouse.py) | Already normalized PostgreSQL Silver records |

There is no implemented HTTP dataset collector in these modules. The weather
consumer does not call a provider API. The legacy random sensor producer has a
different payload contract and cannot directly stand in for rice weather data.

## Illustrative three-source register

| ID | Intended data | Expected native grain | Status |
|---|---|---|---|
| A | Mekong rice statistics | Province × statistical year × regional season | Awaiting actual API and response |
| B | RR rice statistics | Province × statistical year × regional season | Awaiting actual API and response |
| C | Weather/environmental observations | Provider location/grid × observation interval × variable | Awaiting actual API, product, and response |

These roles are examples based on the project requirements. Confirm or change
them when the user supplies the three sources. A source described as NASA still
needs a specific product, parameter identifiers, resolution, units, and time basis.

## Contract template for each API

| Item | What to record | Why it matters |
|---|---|---|
| Source identity | Provider, dataset/product ID, version, contact, usage permission | Establishes provenance and permitted use |
| Request | Base URL, resource path, parameters, response format | Makes retrieval reproducible |
| Authentication | Mechanism and runtime secret/environment reference | Lets the collector authenticate without embedding credentials in source data |
| Pagination | Page/cursor mechanism, final-page indicator, expected counts | Prevents silently loading only page one |
| Record grain/key | Meaning of one row and its stable provider ID | Supports deduplication and integration |
| Units | Area, production, rain, temperature, humidity, radiation, wetness | Prevents incorrect calculations |
| Geography | Province coding/boundary version or grid/station coordinates | Makes spatial matching possible |
| Time | Observation interval, timezone, statistical-year convention, release time | Separates when a value happened from when it became available |
| Missing/revision rules | Fill values, provisional records, corrections, release identifiers | Preserves meaning across reruns |
| Operations | Publication cadence, rate limits, timeout/retry behavior, coverage | Defines a responsible schedule and completeness checks |

Store a redacted response example and a reviewed mapping with the contract. The
current repository has no implemented three-source configuration loader; a
contract document is not automatically executable configuration.

## Proposed collector responsibilities

1. Build the request from a versioned contract and runtime credentials.
2. Retrieve all pages with explicit timeouts and bounded retries.
3. Record retrieval status, request parameters without credentials, release IDs,
   provider timestamps, and received row/page counts.
4. Preserve original response bytes in Bronze before interpreting data values.
5. Distinguish a valid empty dataset from an error body, failed page, or partial download.
6. Expose durable object references to downstream tasks only after retrieval is complete.

For transient failures, retry the same bounded request. Authentication failures,
unknown schemas, and permanently invalid parameters need diagnosis rather than
unlimited retry. Validate connectivity from the collector's container: a URL
using `localhost` on a laptop refers to a different location inside Docker.

## Where implementation belongs

Add provider-specific collectors under `src/etl/extract/`. Keep field/unit
interpretation in `src/etl/transform/`, object/database writes in
`src/etl/load/`, and dependencies in Airflow/pipeline orchestration. New module
names depend on the actual providers; no working collector is implied by this guide.

Completion evidence: a complete archived response, a reproducible source
release, a mapping example, and a test that detects a missing page or error response.
