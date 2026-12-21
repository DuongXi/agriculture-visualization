# Vietnam Rice Data Warehouse — Detailed Table of Contents and Design Outline

## Table of contents — 10 parts

1. **Introduction and Business Questions**
   - Project objectives, stakeholders, and regional scope: Mekong and RR.
   - Business questions U1–U5 and U9: production trends in 1995–2024, regional stability, early warning, disaster impacts, and data reliability.
   - Additional questions about soil, land use, rice prices, costs, and pollution indicators.
   - Expected outputs and success criteria.

2. **Repository Review and Proposed Architecture**
   - Existing components, reusable code, and implementation gaps.
   - Detailed architecture with Mermaid: Kafka ingestion, Spark processing, MinIO storage, Snowflake warehouse, Redis serving, and PostgreSQL metadata.
   - Runtime data flow, Airflow task dependencies, and Bronze/Silver/Gold publication.
   - Execution prerequisites, failure recovery, and current run-readiness gaps.

3. **Data Sources and Collection**
   - Mekong/RR statistics, NASA data, weather, and hydrology.
   - Soil, salinity, flooding, usable land, fertilizer, and pesticide data.
   - Domestic/global rice prices, monetary costs, pollution indicators, and source availability.

4. **Raw Data, Metadata, and Governance**
   - Original-file storage, naming conventions, and ingestion manifests.
   - Source catalog, data dictionary, versions, and lineage.
   - Ownership, access, retention, and recovery.

5. **Silver Schema for Mekong and RR Rice Data**
   - Table grain, province identifiers/names, coordinates, and year.
   - Regional seasons, planting/harvest months, calendars, and historical boundaries.
   - Area, production, yield, sunshine, rainfall, humidity, temperature, and source fields.

6. **Silver Schema for NASA and Supplementary Data**
   - Solar irradiance, average/maximum/minimum temperature, humidity, corrected precipitation, and root-zone soil wetness.
   - Salinity intrusion, water level, consecutive dry days, fertilizer/pesticide usage, soil, and land observations.
   - Price/cost tables, native observation grain, units, and provenance.

7. **ETL, Data Quality, and Integration**
   - Extraction, cleaning, unit conversion, validation, and missing-data handling.
   - Province mapping, season alignment, spatial matching, and environmental enrichment.
   - Deduplication, source revisions, quarantine, retries, and backfills.

8. **Data Warehouse, Summary Data, and OLAP**
   - Star schema with shared dimensions and eight Gold tables mapped to use cases.
   - Original-boundary production and a separate target 34-province reporting table.
   - Province-season and region-year summaries with weighted yield.
   - Slice, dice, roll-up, drill-down, pivot, and analytical SQL.

9. **Reporting, Data Storytelling, and Optional Data Mining**
   - Dashboards for production trends, Mekong/RR comparisons, environment, and economics.
   - Visual narrative linking evidence to business questions and decisions.
   - Proposed three-class crop-loss risk classification for U3, reproducible feature/fold definitions, and optional yield regression.
   - Baseline evaluation, uncertainty, warning-threshold validation, and limitations.

10. **Implementation, Evaluation, and Final Demonstration**
    - Milestones, dependencies, deployment, and monitoring.
    - Data-quality checks, replay verification, and dashboard reconciliation.
    - Requirement coverage, deliverables, demonstration, and future work.

## Scope and review status

This outline is ready for structure review against your requirements. The supporting notes below expand the 10-part outline; their numbering is separate from the report parts. A synthetic Docker reference is being implemented; real-source integration and full analytical delivery remain pending.

This is the proposed report and implementation outline for integrating rice-production, environmental, soil, and economic data for **Đồng bằng sông Cửu Long (Mekong Delta)** and **Đồng bằng sông Hồng (Red River Delta, RR)**. Other northern provinces are an extension with an explicit geographic membership list; they must not automatically be classified as RR.

The deliverable is a reproducible path from original data to managed analytical tables, OLAP reports, and a visual story that answers business questions. All agricultural tables, source connectors, and dashboards described here are **proposed**, unless identified as existing repository foundations. Source availability, actual column mappings, historical coverage, and units require confirmation from supplied files and provider metadata.

## 1. Business questions to drive the report

### Business questions by user and decision

| # | Người dùng | Câu hỏi | Quyết định hỗ trợ |
|---|---|---|---|
| U1 | Cục Trồng trọt, Sở Nông nghiệp | Diện tích, năng suất, sản lượng từng tỉnh, từng vụ biến động thế nào 1995–2024? | Theo dõi, phát hiện tỉnh suy giảm |
| U2 | Nhà hoạch định | ĐBSH và ĐBSCL khác nhau thế nào về năng suất, cơ cấu vụ, độ ổn định? | Phân bổ đầu tư giữa hai vùng |
| U3 | Cán bộ khuyến nông | Tỉnh, vụ nào có nguy cơ mất mùa? Dấu hiệu báo trước là gì? | Cảnh báo sớm, chuẩn bị giống và vật tư |
| U4 | Bộ Nông nghiệp và Môi trường, ngành thủy lợi | Hạn mặn 2016 và 2020 làm ĐBSCL mất bao nhiêu sản lượng? Tỉnh nào dễ tổn thương nhất? | Ưu tiên công trình ngăn mặn |
| U5 | Ban Phòng chống thiên tai | Mưa bão tháng 8–9 (như bão Yagi 2024) ảnh hưởng vụ Mùa ĐBSH ra sao? Ngưỡng cảnh báo là bao nhiêu? | Thu hoạch sớm, chuẩn bị tiêu úng |
| U9 | Chuyên viên phân tích | Tỉnh, năm, nguồn nào thiếu dữ liệu hoặc không đáng tin? | Ghi chú giới hạn khi báo cáo |

These are requested analytical questions, not established findings. The target study period is 1995–2024; verify actual coverage separately for each source, province, and season. For U4/U5, distinguish observed production shortfalls against a declared baseline from losses attributable to a hazard. Warning thresholds require a defined lead time, outcome, and held-out validation before operational use.

Use-case IDs are preserved as supplied. U6, U7, U8, U10, U11, and U12 appear in the proposed Gold table mappings below, but their full user/question/decision definitions have not yet been supplied. Keep those mappings provisional.

### Additional analytical questions and visual outputs

| Question | Measures and comparison | Suggested visual | Decision supported |
|---|---|---|---|
| How have rice area, production, and yield changed? | Area in ha, production in tonnes, yield in t/ha; year-over-year changes | Time series with separate units; province map | Identify changes in production capacity |
| How do Mekong and RR differ by season? | Region-specific seasons, production shares, weighted yield | Small multiples and season comparison table | Compare production patterns and harvest timing |
| Which weather conditions are associated with low yield? | Seasonal rain, sunshine, temperature, humidity, yield anomaly | Scatterplots and year-season heatmaps | Prioritize investigation of weather exposure |
| Where do salinity, dry spells, or flooding overlap rice production? | Exposure duration/intensity, affected area, observed yield | Exposure maps and aligned timelines | Prioritize inspection and adaptation analysis |
| How do soil pH, salinity, and usable land vary? | Measurements at their actual locations/dates; land-category area | Maps and distribution plots | Locate evidence gaps and areas needing assessment |
| How do prices and costs change economic outcomes? | Comparable paddy prices, gross revenue, observed costs, margin scenarios | Price trends and cost breakdown | Support procurement and cost planning |
| Which findings are adequately supported? | Source freshness, completeness, matching coverage, revision status | Coverage matrix and quality cards | Decide what can be reported and what needs collection |

Associations are not evidence that weather, fertilizer, or pesticides caused a yield change. A claim of causation needs an appropriate study design. Economic estimates must identify product, market, currency, time basis, and assumptions.

## 2. Repository Review and Proposed Architecture

The proposed system combines **historical batch integration with event ingestion**. Airflow coordinates source collection and warehouse refreshes; Kafka buffers incoming observations and release notifications; Spark normalizes and integrates data; MinIO retains Bronze/Silver evidence; Snowflake is the primary Gold warehouse for OLAP and BI; Redis caches application responses; PostgreSQL retains operational metadata and Airflow state in separate databases/schemas. PostgreSQL may be used as an explicitly selected local Gold alternative when Snowflake is unavailable, with separate validation; the two are not simultaneous authoritative warehouses. This section describes the target execution design; the repository's current order/sensor examples do not yet implement this rice flow.

### 2.1 Existing repository and reusable foundations

| Existing file | Observed role | Proposed use or gap |
|---|---|---|
| [README.md](../README.md), [ARCHITECTURE.md](ARCHITECTURE.md) | Platform overview and architecture documentation | Context for component reuse; verify agricultural behavior in code separately |
| [docker-compose.yaml](../deploy/docker-compose.yaml), [docker-compose.lite.yaml](../deploy/docker-compose.lite.yaml) | Local infrastructure definitions | Select the services required by the MVP |
| [batch_ingestion_dag.py](../src/airflow/batch_ingestion_dag.py) | Extracts MySQL orders, validates, and stages batch data | Pattern for orchestration; rice and NASA ingestion must be added |
| [spark_batch_job.py](../src/spark/spark_batch_job.py) | Transforms and validates order data | Reuse processing setup; implement agricultural parsing and joins |
| [init_warehouse.sql](../migrations/postgres/legacy/001_create_orders_warehouse.sql) | PostgreSQL order/sensor dimensions, facts, and summaries | Reference structure; rice-specific DDL is missing |
| [Snowflake warehouse SQL](../migrations/snowflake/legacy/001_create_orders_warehouse.sql), [warehouse_transform_dag.py](../src/airflow/warehouse_transform_dag.py) | Snowflake warehouse structures and ETL with PostgreSQL fallback paths | Primary target Gold warehouse; agricultural loads and local-alternative behavior need separate validation |
| [bi_dashboard.py](../src/bi_dashboards/bi_dashboard.py) | Order/sensor analytical queries and BI export integration | Replace or extend queries with rice metrics; design the agricultural report |
| [producer.py](../src/kafka/producer.py), [spark_streaming_job.py](../src/spark/spark_streaming_job.py) | Synthetic sensor producer and streaming example | Add agricultural event schemas, replay policy, idempotent sinks, and late-event handling |
| [snowflake_connector.py](../src/snowflake/snowflake_connector.py) | Connection, query, and loading helpers | Reuse connection patterns; add validated agricultural staging and release publication |
| [raw_data_validation.py](../src/great_expectations/expectations/raw_data_validation.py) | Validation example | Add agricultural schema, unit, uniqueness, and integration checks |
| [requirements.md](requirements.md) | Earlier field-sensor and crop-recommendation requirements | Related background; this outline defines a regional rice warehouse scope |
| [agriculture-lakehouse-research.md](agriculture-lakehouse-research.md) | Field-season rice-yield research plan | Keep regional statistical analysis distinct from field-level forecasting |
| [Data lake guide](process/data-lake.md), [Data warehouse guide](process/data-warehouse.md) | Conceptual storage/modeling material | Support the report's architecture and OLAP explanation |

The crop-label workbook in the repository is not a province-season rice-production dataset. Provincial statistics also do not supply field-level harvest labels. This outline adds no source-access or model-accuracy claims.

### 2.2 Target architecture

```mermaid
flowchart TB
    subgraph SOURCES["Data sources"]
        RICE["Mekong and RR statistics: files or APIs"]
        NASA["NASA and station weather observations"]
        EXTRA["Hazards, soil, land use, inputs, prices and costs"]
        REF["Versioned province crosswalks and season calendars"]
    end

    AF["Airflow: schedule, dependencies, retries and run IDs"]
    ING["Source collectors: download and register releases"]
    LIVE["Weather, salinity and water-level event producers"]
    K[("Kafka: observations and release notifications")]
    ARCHIVE["Spark ingestion: archive events with topic and offset"]
    B[("MinIO Bronze: immutable original objects")]
    JOB["Spark jobs: parse, normalize and validate"]
    Q[("MinIO quarantine: rejected rows and reasons")]
    S[("MinIO Silver: normalized Parquet snapshots")]
    ALIGN["Spark: province and season alignment"]
    STG[("Snowflake staging: candidate dimensions and Gold tables")]
    CHECK["SQL checks: keys, counts, units and totals"]
    G[("Snowflake Gold: published star schema and summaries")]
    BI["Grafana or selected BI client: read-only SQL"]
    API["Application query service: release-aware cache-aside"]
    CACHE[("Redis: cached responses with expiry")]
    USERS["U1-U5 and U9: trends, comparisons, risk and quality"]
    ML["Optional versioned ML features and evaluated models"]
    META[("PostgreSQL metadata: sources, runs, quality and lineage")]

    RICE --> ING
    NASA --> ING
    EXTRA --> ING
    ING --> B
    ING -->|"Notify after Bronze commit"| K
    LIVE --> K
    K -->|"Observation topics"| ARCHIVE
    K -.->|"Release notification dispatcher"| AF
    ARCHIVE -->|"Durable raw event batches"| B
    B --> JOB
    REF --> JOB
    JOB -->|"Rejected records"| Q
    JOB -->|"Accepted or flagged records"| S
    S --> ALIGN
    REF --> ALIGN
    ALIGN --> STG
    STG --> CHECK
    CHECK -->|"Checks pass: publish transaction"| G
    G --> BI
    BI --> USERS
    G -->|"Query on cache miss"| API
    API <-->|"Read and populate cache"| CACHE
    API --> USERS
    G --> ML

    AF -.->|"Run collector tasks"| ING
    AF -.->|"Submit transformation jobs"| JOB
    AF -.->|"Submit integration jobs"| ALIGN
    AF -.->|"Run checks and publication"| CHECK
    ING -.-> META
    JOB -.-> META
    ALIGN -.-> META
    CHECK -.-> META
    META -.->|"Coverage and quality views"| BI
```

Solid arrows represent data movement. Dashed arrows represent orchestration or metadata exchange. The synthetic reference implements a subset of the ingestion, transformation, and publication paths; real-source connectors, the complete Gold model, and BI views remain to be implemented. The optional ML branch is gated by verified labels and evaluation; it does not block descriptive reports.

Bronze and Silver are storage zones in MinIO; Gold is a SQL warehouse in Snowflake. PostgreSQL stores operational metadata; Redis stores disposable derived responses. These names describe responsibilities rather than three databases that all contain identical records. Source files and native observations remain available even when a seasonal enrichment cannot be produced.

### 2.3 Component responsibilities and execution boundary

| Component | What runs there | Input → output | Implementation decision |
|---|---|---|---|
| Airflow scheduler/task runtime | Source ingestion, run registration, dependency checks, job submission, SQL publication | Source/run configuration → task state and run manifest | Reuse orchestration patterns; add agricultural DAGs |
| Spark submission runtime | Spark driver with Python dependencies, S3A/JDBC connectors, network access, and the same job/config versions as workers | Submitted application → distributed job | Use the consolidated runtime with explicit driver networking, dependencies, and job mounts; the modular reference supplies this invocation boundary |
| Spark master/workers | Scheduling and execution of parsing, normalization, spatial/time aggregation, and feature preparation | Bronze/configurations → Silver snapshots and candidate warehouse rows | Use object storage for durable inter-task handoff; distribute required job resources and dependencies |
| MinIO | Immutable source objects, Silver Parquet snapshots, quarantine, and manifests | Original bytes and processed datasets → versioned objects | Create explicit zone prefixes/buckets and enforce run-specific writes |
| Kafka | Agricultural observation topics and committed-release notifications | Events → replayable ingestion batches | Keep large historical files in MinIO; configure keys, retention, offsets, schema versions, and dead-letter handling |
| Snowflake warehouse | Dimensions, eight proposed Gold tables, staging, release catalog, and analytical views | Validated candidate rows → published warehouse release | Primary analytical authority; use a configured cloud account and a bounded loading/compute policy |
| Redis | Cached application query results and optional current-condition summaries | Published release/query → expiring cache entry | Include release ID, filters, and authorization scope in keys; recover from warehouse data on misses |
| PostgreSQL metadata | Run registry, source catalog, quality detail, and lineage; separately managed Airflow metadata | Task evidence → operational/audit records | Isolate Airflow and application metadata; explicitly select a local Gold alternative only when required |
| Quality checks | Spark/Great Expectations validation plus SQL reconciliation | Rows and metrics → accepted/flagged/rejected results and publication decision | Distinguish row-level rejection from a dataset-level failure |
| Grafana or selected BI client | Production, regional comparison, environmental, and quality pages | Published SQL views → visuals for business questions | Configure a Snowflake-capable BI connection and rice dashboards; existing monitoring screens are not these reports |
| Metadata and operational monitoring | Source releases, lineage, coverage, run duration, failures, and freshness | Task/job observations → audit records and operational views | Persist run evidence; configure suitable metrics exporters if Prometheus is used |

Airflow passes object URIs, checksums, version IDs, Kafka offset ranges, and job IDs between tasks. It must not move whole datasets through XCom or rely on a Spark container's `/tmp` file being visible inside an Airflow task. A successful submission means the remote application completed successfully, not merely that it was queued.

### 2.4 How one data run executes

Two ingestion paths converge on the same curated data contract:

- **Historical/statistical batch:** source file/API → MinIO Bronze → Spark normalization → Silver → Snowflake staging/checks → Gold → BI. After Bronze commit, a collector may publish a Kafka notification containing its URI/checksum. The historical file itself does not need to pass through Kafka.
- **Incoming observations:** event producer → Kafka → durable Bronze archive → normalization/Silver → scheduled seasonal aggregation → Snowflake Gold. Redis can serve explicitly labeled provisional current conditions through an application service; those values must not be confused with a published seasonal Gold release.

Kafka consumers archive an event envelope with `event_id`, source/schema version, observation/ingestion timestamps, location identity, topic, partition, and offset. Checkpoint only after durable output; use deterministic batch identities and sink deduplication so replay does not create duplicate facts. A manifest-notification consumer must fetch the referenced object rather than archive the notification as a weather observation. Event-time windows, late arrivals, and revised seasonal aggregates need explicit rules. Continuous consumers run as supervised services/jobs, while Airflow schedules backfills and analytical publication.

The proposed DAG name is `rice_warehouse_batch`; this name is a design proposal, not an existing runnable DAG. It accepts a source release or historical range, an immutable configuration version, and a new `run_id`. Historical backfills cover available records within the requested 1995–2024 study period. Later refreshes are triggered by new or revised source releases; ingestion frequency follows each source's actual publication schedule.

```mermaid
flowchart TD
    START["Register run and freeze source/config versions"]
    R["Collect rice release"]
    W["Collect available weather and hazard releases"]
    RAW["Preserve Bronze objects and checksums"]
    N["Normalize and validate native observations"]
    PASS{"Required dataset checks pass?"}
    FAIL["Record failure and quarantine evidence; retain last published release"]
    SILVER["Commit complete Silver snapshot manifest"]
    PROD["Select authoritative rice records"]
    CLIMATE["Aggregate environmental data by province and season"]
    JOIN["Join at province-year-season grain and record coverage"]
    STAGE["Load Snowflake staging: dimensions and candidate Gold tables"]
    VALID{"Gold reconciliation passes?"}
    PUBLISH["Publish selected tables and release ID in one transaction"]
    REPORT["Refresh BI and switch Redis cache namespace to published release"]
    OPTIONAL["Build ML snapshot only when label and cutoff gates pass"]

    START --> R
    START --> W
    R --> RAW
    W --> RAW
    RAW --> N --> PASS
    PASS -->|"No"| FAIL
    PASS -->|"Yes"| SILVER
    SILVER --> PROD
    SILVER --> CLIMATE
    PROD --> JOIN
    CLIMATE --> JOIN
    JOIN --> STAGE --> VALID
    VALID -->|"No"| FAIL
    VALID -->|"Yes"| PUBLISH
    PUBLISH --> REPORT
    PUBLISH --> OPTIONAL
```

The weather/hazard branch registers an explicit unavailable/stale result when an optional source cannot be collected. The DAG may still publish supported rice statistics under an agreed coverage policy. A missing required rice release or an invalid required schema blocks publication. Missing optional features remain NULL with reasons and coverage flags; they must not silently become zero or disappear through an inner join.

| Step | Processing performed | Durable result / gate |
|---|---|---|
| 1. Register inputs | Identify releases, source availability, province/boundary mappings, season calendars, code version, and requested period | `pipeline_run` and immutable input manifest |
| 2. Preserve originals | Store original file/API response bytes before parsing or validation; calculate checksum | Bronze object URI, source release ID, and fetch timestamp |
| 3. Normalize each source | Parse sheets/headers, retain Vietnamese accents, convert years/units, map province/season identifiers, and retain native observation times | Accepted/flagged rows and rejected rows linked to source records |
| 4. Publish Silver snapshot | Write versioned rice and native weather/hazard/other observation datasets; validate counts and schemas | Complete snapshot manifest; incomplete prefixes are not selected for consumption |
| 5. Align observations | Resolve source revisions, select calendar windows, perform documented spatial mapping, and aggregate environmental measures | Province-season enrichment with contributing sources, method, and valid coverage |
| 6. Build candidate Gold | Load dimensions before facts; build supported Gold tables and summaries from fixed input versions | Run-scoped staging data with unique keys and referential checks |
| 7. Reconcile and publish | Check grain, row counts, coverage, geography, and production/area/yield identities | Atomic warehouse release; failed checks preserve the prior release |
| 8. Serve and evaluate | Query published views, refresh BI extracts, display release/freshness, and optionally prepare model snapshots | Reconciled visuals, quality report, and separately versioned modeling evidence |

For example, a rice source row containing a province name, statistical year, region-specific season, area, and production first becomes a canonical Silver record. Weather observations are aggregated over that row's documented planting-to-harvest window and geographic mapping. The original production record remains one row after enrichment. Its measurements enter `gold_rice_production`; seasonal climate enters `gold_agroclimate_season`; quality results enter `gold_data_quality`. U1/U2 query production views, U3 consumes eligible climate/features, U4/U5 combine dated hazard evidence with production/climate summaries, and U9 queries quality views.

### 2.5 Gold publication, dependencies, and recovery

| Output | Required dependencies | Publication condition |
|---|---|---|
| `gold_rice_production` | Verified rice statistics, authoritative-source rules, province/year/season dimensions | Unique province-year-season keys, compatible units, and valid missing reasons |
| `gold_rice_production_34` | Core production and a verified versioned target-geography crosswalk | Mapping completeness and mass-balance checks; unsupported allocations remain flagged/unpublished |
| `gold_agroclimate_season` | Native weather observations, spatial mapping, regional season calendars | Measure-specific aggregation and recorded time/spatial coverage |
| `gold_hazard_events` | Verified dated hazard observations and hazard-type definitions | Annual summary reconciles with retained event-level evidence |
| `gold_land_use_transition` | Comparable land-category observations and transition/change definitions | Consistent boundary, category, period, and denominator |
| `gold_risk_profile` | Sufficient compatible historical production and defined risk metrics | Fixed period, minimum coverage, and documented thresholds |
| `gold_data_quality` | Expected source coverage, row/rule outcomes, and source comparisons | Known denominators and traceable reasons, including unavailable sources |
| `gold_ml_features` | Published production/climate plus approved labels, forecast cutoffs, and fold rules | Reproducible snapshot, train-only fitted preprocessing, and leakage checks |

A run publishes a declared set of supported tables, rather than waiting indefinitely for every optional source. The release manifest lists each table version, its dependencies, unavailable outputs, and the business questions it can support. Views that combine tables must select compatible input versions; consumers must not silently combine a new production release with incompatible old climate or risk results.

Write MinIO objects to immutable run-specific locations, then commit a manifest only when the snapshot is complete. For Snowflake, create/load run-scoped staging and candidate objects before publication; use an explicit DML transaction to update versioned serving rows and the warehouse-local release pointer. Keep schema-changing DDL outside that publication transaction. Serving views select the published release so multiple Gold tables become visible consistently. MinIO, Snowflake, PostgreSQL, and Redis do not share one transaction: Snowflake references an already complete Silver manifest; metadata synchronization and cache warming occur after warehouse commit and are retryable. Failed runs leave unselected objects available for diagnosis and retry.

Retries use the same source identity/checksum and stable record keys. A retry must not append duplicate facts. A provider correction creates a new release and rebuilds the affected partitions and dependent summaries. Record accepted, flagged, rejected, duplicate, and superseded counts using explicit accounting rules. Published dashboards retain the last successful release and show its age when a refresh fails. Redis keys include the published warehouse release ID, query/filter hash, and access scope, with an explicit TTL. On a cache miss or Redis outage, the query service reads the authoritative warehouse subject to its capacity limits. A cache failure must not roll back a committed Gold release, and Redis is not the only store of quality results or hazard history.

### 2.6 Deployment and run-readiness review

The requested deployment includes local MinIO, Kafka, Redis, PostgreSQL metadata, Airflow, Spark submission/master/workers, and a BI client, plus a configured external Snowflake account. Snowflake is not a Docker service in this design. Add a query service for Redis caching and suitable metrics exporters where needed. MongoDB, InfluxDB, Elasticsearch, MLflow, and other API capabilities remain extensions. The existing lite override disables the synthetic Kafka producer and is not a completed deployment profile for this agricultural design.

| Observed repository gap | Effect on execution | Work required before an end-to-end rice run |
|---|---|---|
| Custom image recipes are consolidated in the root `Dockerfile` | Each Compose/CI build must select the correct named target and root context | Validate target names, source COPY paths, mounts, and SQL initialization paths |
| Legacy batch DAG invokes `/opt/spark_jobs/spark_batch_job.py` without the corresponding Airflow job mount | Installing Spark alone does not provide that job file | Use the modular invocation boundary or explicitly mount/package the legacy job before running it |
| Existing batch flow uses local `/tmp` handoffs and overwrite paths | Cross-container execution and retries cannot rely on those files | Exchange durable object URIs and run manifests instead |
| Existing jobs, validation rules, SQL, and BI exports are order/sensor oriented | Starting infrastructure does not produce rice tables | Add agricultural collectors, schemas, transformations, Gold publication, and report queries |
| Prometheus configuration includes health/JSON endpoints as scrape targets | Those targets do not establish working Prometheus-format metrics | Configure supported metric endpoints/exporters and validate actual scraping |
| Kafka examples use generic random readings and demo streaming policies | They do not establish durable agricultural replay or seasonal correction behavior | Define real contracts, retention/checkpoints, raw archival, and idempotent loading |
| Redis example caches sensor readings rather than analytical queries | Adding Redis does not automatically accelerate existing BI SQL | Add a query service, cache-aside behavior, scoped/versioned keys, TTL, and outage fallback |
| Snowflake helpers and SQL target order/sensor tables | Account configuration alone does not create agricultural Gold outputs | Add agricultural DDL/loading, bounded cloud compute configuration, publication transactions, and reconciliation; use local staging plus connector upload, not an assumed direct Snowflake-to-local-MinIO read |
| Agricultural sources, calendars, crosswalks, and three-class labels are not verified in this outline | Required joins, coverage, and predictive outputs cannot yet be demonstrated | Confirm real input samples and freeze their contracts before implementation |

**Run-readiness conclusion:** the architecture defines how the data will run after these implementation gaps are resolved. The original review identified gaps in the legacy stack. The modular reference is now being implemented separately; its execution and acceptance scope are documented in [Modular Docker deployment](MODULAR_DEPLOYMENT.md). Completion requires a real source-to-dashboard demonstration with reconciled counts, an unchanged-output retry, a failed-publication recovery case, and visible source/coverage metadata. Starting the existing stack alone is not acceptance evidence.

### 2.7 Evaluation: data management versus analytical use

This phase establishes the **data platform and descriptive analytical foundation**: ingest, preserve, normalize, integrate, govern, publish Gold, and verify OLAP/report queries. Part 2 describes its architecture; Parts 3–8 specify source/storage/ETL/warehouse contracts; Part 9 develops visual stories and optional models; Part 10 verifies the full delivery. Architecture alone does not answer the business questions, estimate attributable disaster losses, or validate an early-warning model.

| Requested technology | Purpose in this design | Value to assess | Acceptance evidence |
|---|---|---|---|
| Kafka | Decouple incoming observations and announce committed source releases | Useful for frequent updates/replay; annual statistical files still use batch ingestion | Restart/replay a consumer without losing archived records or duplicating final outputs |
| Redis | Reduce repeated application-query work | Adds a service/cache lifecycle; use only measured query needs | Compare cache hit/miss latency, verify new-release visibility, and demonstrate correct behavior during outage |
| Snowflake | Serve conformed Gold tables, SQL summaries, OLAP, and BI | Adds external-account/network/compute dependencies | Reconcile Gold totals with fixed Silver inputs, verify release consistency, and record query latency and cloud usage |

These components are now included in the target architecture. Their agricultural integrations remain proposed. Evaluate them by correctness, recovery behavior, latency, and operational cost rather than by the number of tools included. U1/U2/U9 can be demonstrated with historical Gold data; U3 needs verified forecasting inputs/labels, and U4/U5 need dated hazard evidence and defensible comparison methods.

### 2.8 Code, migrations, deployment, and command layout

- `src/etl/`: Python jobs, validation, Snowflake publication, initialization, and reference verification.
- `src/airflow/rice_pipeline.py`: orchestration DAG.
- `src/tests/fixtures/rice_pipeline/`: explicitly synthetic source files.
- `migrations/`: numbered SQL initialization scripts.
- `scripts/`: shell entry points, including `stack.sh` and `verify_pipeline.sh`.
- `deploy/`: Compose entry point, one YAML per service, and deployment environment settings. The single root `Dockerfile` defines named image targets.

The reference commands and verification limits are in [Modular Docker deployment](MODULAR_DEPLOYMENT.md). Keep application code and SQL out of deployment configuration; service files mount the required source and migration directories.

## 3. Proposed storage solution and data flow

| Option | Benefit | Trade-off | Proposed role |
|---|---|---|---|
| PostgreSQL warehouse with retained original files | Simple SQL serving and fewer services | Raw heterogeneous files and reprocessing need explicit organization | Small-data alternative |
| MinIO Bronze/Silver plus Snowflake Gold | Preserves original evidence and provides an analytical SQL serving layer | Requires manifests, cloud connectivity, and compute management | Selected target with Kafka ingestion, Redis response caching, and PostgreSQL metadata |
| Transactional table-format lakehouse | Can support stronger table versioning and larger analytical workloads | Additional catalog, compatibility, and operational work | Later extension if justified; not an existing rice capability |

Proposed flow: **files/APIs or Kafka observations → MinIO Bronze + metadata → Spark normalization → Silver → geography/calendar enrichment → Snowflake Gold → OLAP/BI and Redis-backed application queries → narrative findings**. Airflow coordinates batch execution and publication.

Use batch ingestion for statistical files and scheduled environmental downloads. Kafka handles event feeds and release notifications; Redis caches serving results. Snowflake is the primary target Gold warehouse. An explicitly selected PostgreSQL-only local Gold configuration is a development alternative and must pass the same semantic checks; do not treat it as automatic synchronized failover.

| Layer | Contents | Management rule |
|---|---|---|
| Bronze / raw data | Original CSV/XLSX/JSON and provider responses | Immutable objects identified by source, ingestion run, and checksum |
| Silver / integrated detail | Normalized rice, weather, soil, exposure, price, and cost records | Explicit grain, units, keys, quality status, and lineage |
| Gold / warehouse | Conformed dimensions, facts, governed analytical views | Resolve source precedence before combining totals |
| Summary data | Province-season, region-year, and other documented aggregates | Rebuild from versioned detail; retain refresh/run identifiers |
| Metadata | Source catalog, manifests, schemas, mappings, quality results, lineage | Connect every output to input objects and transformation version |

Example raw-object convention: `bronze/source_dataset=<id>/ingestion_date=<date>/run_id=<id>/<original_file>`. Choose Silver partitions after profiling data size; avoid one tiny file per province-season. Keep rejected rows and reason codes linked to the raw object.

## 4. Silver rice table contract

Proposed physical tables: `silver.mekong_rice` and `silver.rr_rice`, exposed through `silver.rice_province_season` with an explicit `region_code`. Use the same column meanings across both tables while retaining region-specific season mappings.

**Observation grain:** one province boundary version × statistical year × regional rice season × source dataset × source release. Retain revisions in Silver. A selected-current view resolves revisions and duplicate publications to one authoritative observation per province/year/season before Gold totals are calculated. Annual totals and all-season rows have a different grain and must be separated or explicitly excluded from seasonal sums.

| Column | Proposed type | Meaning and transformation rule |
|---|---|---|
| `province_code` | text | Stable identifier within an identified administrative coding system; do not join on display name alone |
| `province_name` | text | Tên tỉnh/thành chuẩn hóa: retain Vietnamese accents, normalize Unicode, trim/collapse whitespace, apply reviewed spelling/alias mappings; preserve original name in lineage |
| `boundary_version` | text | Administrative geography version used by the source; maintain valid dates and crosswalks |
| `region_code` | text | `MEKONG` or `RR`, assigned through a versioned membership mapping |
| `latitude` | decimal | Representative province latitude in WGS84, with documented method; not a field or weather-station coordinate |
| `longitude` | decimal | Representative province longitude in WGS84, with documented method |
| `year` | integer | Statistical year parsed from `nam`, `Năm`, or a year dimension; preserve the provider's year convention |
| `season` | text | Canonical season label mapped within each region; preserve `season_raw`; verify labels from actual files |
| `month_start` | smallint, nullable | First planting month, 1–12, from a documented regional/provincial calendar |
| `month_end` | smallint, nullable | Last harvest month, 1–12; may be less than `month_start` for a cross-year season |
| `season_start_date` | date, nullable | Dated start of the integration window; include calendar source/version and whether estimated |
| `season_end_date` | date, nullable | Dated end of the integration window; resolve year rollover explicitly |
| `area` | decimal | Canonical area in ha; document whether planted or harvested and retain `area_basis` |
| `production` | decimal | Canonical production in tonnes; required to compute and audit yield |
| `yield` | decimal, nullable | Tonnes/ha, calculated only when matching production and area definitions are available and area > 0 |
| `sunshine_hours` | decimal, nullable | Total sunshine hours over the documented season window, with coverage and aggregation method |
| `rainfall` | decimal, nullable | Total precipitation in mm over the same window; distinguish measured from modeled values |
| `relative_humidity` | decimal, nullable | Mean relative humidity in %, using valid-time coverage and documented weighting |
| `mean_temperature` | decimal, nullable | Mean air temperature in °C over that window, with method and coverage |
| `source_dataset` | text | Rice-statistics source identifier, e.g. `mekong_rice_raw` or `nso_gov_vn`; identifiers do not establish source access |
| `source_release_id` | text | Provider edition/version or a manifest-assigned immutable release identifier |
| `source_record_id` | text | Row/sheet/series reference used to trace the record |
| `ingested_at` | timestamp with time zone | Timestamp of ingestion |
| `raw_object_uri` | text | Reference to preserved original data |
| `quality_status` | text | Accepted, flagged, or quarantined under versioned validation rules |
| `transformation_version` | text | Code/configuration version that produced the record |

`production` must be added even though the initial requested list names only area and yield. Conversion examples:

- Production in **nghìn tấn**, area in **ha**: `yield_t_ha = production_raw * 1000 / area_raw`.
- Production in **nghìn tấn**, area in **nghìn ha**: `yield_t_ha = production_raw / area_raw`.
- Published yield in **tạ/ha**: divide by 10 to obtain t/ha.

Do not divide without reading source units. Do not compute yield against planted area if the intended label requires harvested area and the source cannot support it. For regional totals, calculate `SUM(production) / SUM(compatible_area)`, rather than averaging province yields.

The rice source field alone cannot explain weather enrichment. Add an enrichment lineage table with output record ID, feature name, contributing source record IDs, calendar version, spatial method, aggregation method, valid coverage, and pipeline run ID.

## 5. NASA regional and supplementary data contracts

Store NASA data separately at its supplied grain: **source product/version × location or grid cell × observation interval × source release**. If the input is already regionally aggregated, retain that native region grain. Do not assume that a provider's grid value represents an entire province. Preserve native coordinates, interval, units, variable identifiers, fill-value rules, and release/availability timestamps.

| Requested field | Proposed canonical field | Rule to document before implementation |
|---|---|---|
| Solar irradiance | `solar_irradiance` | Preserve native unit; distinguish irradiance (power/area) from accumulated irradiation (energy/area) before seasonal aggregation |
| `avg_temp` | `mean_temperature` | Convert supported native units to °C; document time averaging |
| `relative_humidity` | `relative_humidity` | Percent after verifying provider scale and definition |
| `corrected_percipitation` | `corrected_precipitation` | Correct the spelling in the canonical schema; distinguish rate from interval accumulation and record correction definition |
| `root_zone_soil_wetness` | `root_zone_soil_wetness` | Preserve product-specific depth, scale, and unit; do not assume it is volumetric moisture or a percentage |
| `max_temp` | `max_temperature` | °C after conversion; distinguish daily maxima from seasonal maximum or mean of daily maxima |
| `min_temp` | `min_temperature` | °C after conversion; distinguish daily minima from seasonal minimum or mean of daily minima |
| `source_dataset` | `source_dataset` | Exact provider/product identifier plus product version |

Include `location_id`, native latitude/longitude, `observation_start`, `observation_end`, `source_release_id`, `available_at`, `ingested_at`, and quality/lineage fields. Actual NASA parameter codes, endpoint, resolution, and units remain to be verified from the selected export/product. Sunshine duration and solar irradiance are separate measurements.

Enrich province-season rice rows only through a documented spatial and calendar mapping. For gridded data, choose a defensible area or rice-area weighting method when polygons are available; a centroid lookup must be labeled as a proxy. A region-only series remains region-level context. Report matched coverage and prevent joins from multiplying rice-production rows. Do not join full-year weather to a seasonal outcome without marking the time mismatch.

| Extension | Separate Silver detail | Candidate province-season enrichment |
|---|---|---|
| `salinity_intrusion` | Location/time, salinity value and unit, method, threshold, exposure extent | Salinity maximum, days above a defined threshold, or affected rice area; do not collapse unlike units into one field |
| `water_level` | Station/time, level in m, vertical datum, location | Defined mean/min/max or flood-exposure duration for an explicitly matched location |
| `consecutive_dry_days` | Daily rainfall with valid-day coverage and threshold configuration | Maximum consecutive valid days below the declared rainfall threshold; missing days interrupt or invalidate runs |
| `fertilizer_usage` | Application/area/time, nutrient or product, dose, unit, completed/planned status | Comparable nutrient kg/ha by season; unknown is NULL |
| `pesticide_usage` | Application/area/time, product/active ingredient, dose and unit | Comparable active-ingredient kg/ha when supported; do not sum incompatible products/units |
| Soil pH and salinity | Sample location/date/depth, method, pH or conductivity/salinity unit | Matched measurements with sample count and age; water and soil salinity remain distinct |
| Flooding and usable land | Event/boundary version, affected land category, area, time | Affected rice area and separately defined usable agricultural land area |
| Domestic/global rice prices | Market/date, paddy or milled rice, grade, currency, unit, trade basis | Comparable price series; retain exchange-rate date/source for currency conversion |
| Monetary/environmental costs | Activity/location/period, monetary amount or physical impact, unit, estimation method | Comparable costs and separately labeled pollution indicators; monetization requires explicit assumptions |

These enrichments may be exposed in the main analysis view when evidence exists. Keep native observations separate and leave unsupported values NULL with a reason. Environmental/pollution costs are not interchangeable with recorded monetary expenses.

## 6. ETL, warehouse, and OLAP specifications to include

The agricultural DAG should preserve source files first, then profile, normalize, validate, and publish. This requires changing the order-oriented example that validates before raw upload. Define idempotency using source release/checksum and stable record keys; reprocessing a release must not append duplicate facts. Provider corrections create a traceable revision and refresh dependent summaries.

Quality checks must cover missing keys, duplicate observations, nonnumeric years, Vietnamese decimal separators, footnotes, subtotal rows, unit conversions, province aliases, coordinate validity, humidity bounds, nonnegative area/production/rainfall, valid season dates, and source-versus-derived yield reconciliation. Missing numeric values are not zero. Statistical outliers require review rather than automatic deletion.

### Gold fact tables and shared dimensions

Giải thích: bảng fact chứa các con số đo được (diện tích, năng suất) hoặc các chỉ số, cờ sự kiện và đặc trưng phân tích; bảng chiều chứa danh mục để mô tả các con số đó (tỉnh, vụ). Các bảng Gold dưới đây là các bảng fact hoặc bảng phân tích dẫn xuất, nối với các bảng chiều phù hợp theo mô hình hình sao (star schema). `gold_ml_features` là bảng phục vụ mô hình, được dẫn xuất từ dữ liệu đã quản lý.

| Bảng | Grain (mỗi dòng là) | Nội dung chính | Use case | Lý do tồn tại |
|---|---|---|---|---|
| `gold_rice_production` | tỉnh × năm × vụ | Diện tích, năng suất, sản lượng, `missing_reason`, cờ chất lượng | U1, U2, U12 | Bảng lõi; mọi phân tích sản xuất đều bắt đầu từ đây |
| `gold_rice_production_34` | tỉnh mới × năm × vụ | Số liệu quy đổi theo hệ địa giới đích 34 tỉnh | U7 | Tách riêng để bảng lõi không bị trộn hai cách chia địa giới |
| `gold_agroclimate_season` | tỉnh × năm × vụ | Thời tiết gộp theo khung vụ của từng vùng, kèm nguồn | U3, U5, U11 | Tính sẵn một lần, mọi phân tích thời tiết dùng chung |
| `gold_hazard_events` | tỉnh × năm × loại sự kiện | Cờ hạn mặn, bão, lũ; độ mặn đo được nếu có | U4, U5 | Sự kiện có cấu trúc khác số liệu liên tục nên để bảng riêng |
| `gold_ml_features` | tỉnh × năm × vụ | Đặc trưng theo quy tắc chống rò rỉ, nhãn 3 lớp, cột `fold` | U3 | Đảm bảo mô hình không bị rò rỉ dữ liệu và ai chạy lại cũng ra cùng kết quả |
| `gold_land_use_transition` | tỉnh × năm | Diện tích lúa, thủy sản, ngô; tỷ lệ chuyển đổi | U6 | Giải thích vì sao diện tích lúa giảm |
| `gold_risk_profile` | tỉnh × giai đoạn | Hệ số biến thiên năng suất, tần suất mất mùa, xu thế | U8 | Tóm tắt rủi ro thành một dòng mỗi tỉnh, dễ xếp hạng |
| `gold_data_quality` | nguồn × tỉnh × năm | % thiếu, lý do thiếu, sai lệch giữa các nguồn, kết quả quy tắc chất lượng | U9, U10 | Biến chất lượng dữ liệu thành dữ liệu có thể trực quan hóa |

Shared dimensions to define in report Part 8:

| Dimension | Meaning and join rule |
|---|---|
| `dim_province` | Province identifier, name, region, boundary version, and effective dates; historical and target-boundary rows use distinct keys |
| `dim_year`, `dim_date` | Statistical year and calendar dates; keep season-year conventions explicit |
| `dim_season` | Region-specific season labels, calendar versions, and planting/harvest windows |
| `dim_source` | Provider, dataset, release, units, and provenance; multiple contributing sources use a lineage bridge |
| `dim_hazard_type` | Hazard classification; event dates and identities remain in underlying detail |
| `dim_period` | Defined start/end years for risk-profile comparisons |
| `dim_market`, `dim_product` | Market, paddy/milled-rice product, grade, currency, and quotation basis for economic extensions |

The supplied references to dimensions in “2.2”, feature rules in “4.2”, and quality rules in “5” are mapped here to report **Part 8** (dimensions), **Parts 7 and 9** (feature preparation/modeling), and **Part 7** (quality rules). The supporting notes use separate numbering; those original subsection references are not existing links in this document.

Implementation rules for the proposed Gold tables:

- **Production:** select an authoritative source/revision before loading the province-year-season grain. Preserve source lineage and missing reasons. Compute aggregate yield as compatible total production divided by total area.
- **Target geography:** version the crosswalk and target boundary definition for `gold_rice_production_34`. Sum compatible area/production only where mappings are supported, recompute yield, and flag estimates or unmappable records. Never combine original- and target-boundary totals in one sum.
- **Seasonal climate:** document calendar, spatial weighting, coverage, source precedence, and aggregation for every measure. Separate sums, means, and extremes.
- **Hazards:** the requested grain is an annual summary by hazard type, not an individual event. Preserve event-level IDs, dates, severity, and supporting observations in Silver; aggregate repeated events explicitly. U5 needs event dates aligned to the rice season, which an annual flag alone cannot supply.
- **ML features:** publish one dataset version and forecast cutoff per training snapshot, with one row per province-year-season within that snapshot. Define all three class meanings and loss-label thresholds before training; these definitions are pending. Keep future harvest outcomes in labels, fit preprocessing and data-derived thresholds on training folds only, and version feature rules and the time-based fold manifest.
- **Land transition:** document comparable land categories and the denominator for conversion rates. A fall in rice area alongside a rise in aquaculture does not establish a parcel-level conversion; use actual transition evidence or label the result as net area change.
- **Risk profile:** define comparison periods, minimum sample coverage, loss thresholds, trend method, and whether metrics are season-specific or pooled. Use comparable seasons and boundaries; coefficient of variation is undefined when mean yield is zero.
- **Data quality:** define expected-record denominators for missingness, retain season/field/rule detail below the source-province-year summary, and reference both sources when reporting disagreement. Missingness is not zero production.

Keep native weather, soil, price, and cost observations at their documented grains in Silver. Additional economic Gold facts can be added when their source contracts are verified. Maintain `metadata.source_catalog`, `metadata.pipeline_run`, `metadata.quality_result`, and `metadata.lineage` for checksums, versions, counts, and derivation records; they support the Gold tables without changing their declared grains.

Demonstrate OLAP with concrete operations: slice one year/season; dice selected provinces and years; roll up compatible province production to region; drill down region to province and year to season where detail exists; pivot regional season comparisons. Monthly weather does not imply monthly rice-production detail. Aggregate facts separately to a common grain before combining them.

## 7. Visual story and optional mining

Build the report around a sequence: **production change → regional/seasonal differences → environmental context → exposure and economics → decisions and evidence gaps**. Start with validated coverage and headline production metrics. Use a region comparison, then investigate a documented low-yield season through aligned weather/exposure views. Finish with supported findings, plausible explanations to investigate, and collection priorities.

Every page should show units, period, season definition, source/release, coverage, and refresh date. Maps must identify their boundary version. A visual association must not be captioned as a causal effect. A worked example may use illustrative values only if visibly labeled; no findings should be invented before data is loaded.

Data mining follows the warehouse and descriptive report. For U3, the proposed `gold_ml_features` table supports **province-season three-class risk classification**, subject to verified labels and agreed class definitions. Compare against simple historical/majority-class baselines and report per-class precision/recall, macro-F1, confusion matrices, and class counts on future-season holdouts. Evaluate the alert threshold and lead time separately. Optional yield regression should compare against a historical-yield baseline and report MAE/RMSE/bias. Version features, cutoff dates, labels, and folds; assess geographic transfer and prevent future information from entering predictors. Field-level prediction remains a separate research scope requiring field-level labels. Insufficient labels or coverage may limit delivery to descriptive analytics.

## 8. Delivery milestones and acceptance evidence

| Milestone | Depends on | Completion evidence |
|---|---|---|
| M1. Confirm scope and sources | None | Actual source samples, access/coverage register, units, and region/season definitions |
| M2. Implement Bronze and metadata | M1 | Immutable originals, checksums, manifests, and replay references |
| M3. Publish Mekong and RR Silver | M2 | Normalized rice tables, revision selection, province/calendar crosswalks, quality report |
| M4. Integrate environmental observations | M3 plus available weather/NASA data | Native observation tables, spatial/time methods, coverage and cardinality checks |
| M5. Publish Gold and OLAP | M3; M4 for environmental metrics | Fact/dimension DDL, summary definitions, reconciled analytical query results |
| M6. Deliver dashboard and narrative | M5 | Business-question coverage, validated visuals, documented findings and limitations |
| M7. Add supplementary data | Verified source access | Salinity, water, soil, inputs, land, price, and cost integration as available |
| M8. Evaluate optional models | Sufficient verified labels and historical inputs | Frozen evaluation plan, baseline comparison, leakage checks, and honest error report |

Acceptance requires that raw counts reconcile to accepted, quarantined, and documented duplicate/superseded records; reruns do not duplicate outputs; revisions remain traceable; weather joins preserve the rice-table grain; weighted yield reconciles to production and area; historical boundaries and cross-year seasons are handled; and dashboard totals agree with warehouse queries. Record measured results when implementation exists rather than marking this proposal as a completed system.

## Requirement coverage

| User requirement | Report parts / deliverables |
|---|---|
| Design storage, management, integration, and visual storytelling | Parts 1–4 and 7–10; architecture, metadata, ETL, analysis, and narrative |
| Mekong and RR Silver fields and different seasons | Part 5; rice schema, calendar mappings, and unit conversions |
| NASA regional environmental fields | Part 6; native-grain environmental schema; Part 7 for enrichment |
| Salinity, water level, dry days, fertilizer/pesticides | Parts 3, 6, and 7; collection, supplementary schemas, and integration |
| Multi-source warehouse with metadata, raw data, and summaries | Parts 2–4, 7, and 8; storage layers, ETL, dimensional model, and summaries |
| Weather/disaster, soil, land, rice prices, monetary/pollution costs | Parts 1, 3, 6, and 9; business questions, source contracts, schemas, and reports |
| OLAP analysis, reporting, and possible data mining | Parts 8–10; OLAP, dashboards, optional modeling, and evaluation |
| Stakeholder questions U1–U5 and U9, target period 1995–2024 | Part 1 and business-question notes; six user/question/decision entries |
| Eight proposed Gold fact/analytical tables with use-case mappings | Part 8 and Gold table notes; grains, dimensions, lineage, and integration rules |
