# Agricultural Data Platform Architecture

## Document Structure

This document is organized into eight sections:

1. **Context** — the agricultural domain, data sources, and repository background.
2. **Problem Statement** — the operational and data-management problems to solve.
3. **Purpose and Outcomes** — the target platform and expected results.
4. **Method** — the implementation approach and source contracts.
5. **Review of the Existing Project** — reusable platform capabilities and MVP scope.
6. **Workbook Evaluation** — strengths, risks, limitations, and intended use of the bootstrap dataset.
7. **Data Journey and Runtime Flow** — the story of how real-time and batch data move through validation, fusion, analytics, decision support, and visualization.
8. **Hadoop Batch Platform Requirements** — the required Hadoop profile, HDFS storage, YARN execution, MapReduce workload, integration boundaries, and acceptance criteria.

## 1. Context

Agricultural managers need a reliable view of soil and environmental conditions to monitor fields, identify abnormal conditions, plan interventions, and evaluate which crops are compatible with current conditions. The available information currently comes from sources with different frequencies, formats, units, and levels of reliability:

- An RS-485 7-in-1 probe produces frequent local soil measurements.
- WeatherAPI supplies live ambient humidity for a geographic location.
- BAMIS supplies rainfall information at a monthly and geographic-area level.
- `New Final DataSet Without Sulphur.xlsx` supplies labelled examples associating soil and weather features with 22 crops.

The existing repository provides a general-purpose end-to-end data-platform foundation. It already contains Kafka, Spark, Airflow, MinIO, PostgreSQL, InfluxDB, Grafana, MLflow, and API components, but its current sensor flow is generic demonstration code. The agricultural project will specialize and simplify that foundation around field monitoring, data management, analysis, and governed crop recommendations.

## 2. Problem Statement

The system must transform disconnected observations into trustworthy, traceable, and decision-ready agricultural information. This requires solving several related problems:

1. **Heterogeneous ingestion:** soil readings arrive from an RS-485 device, humidity from a live web API, rainfall from a monthly BAMIS product, and training examples from an Excel workbook.
2. **Time and location alignment:** a soil reading cannot be safely combined with weather or rainfall unless all values refer to the correct field, geographic area, and relevant observation period.
3. **Unknown or inconsistent units:** the workbook does not identify N/P/K units, its rainfall column is named `Rainfall(cm)`, and the physical probe contract is not yet documented.
4. **Data quality and reliability:** sensors can disconnect, drift, repeat readings, report impossible values, or buffer late events; external sources can be stale or unavailable.
5. **Missing operational context:** the workbook has no farm, field, device, timestamp, calibration, source, or quality metadata and therefore cannot serve as the production observation model.
6. **Model generalization:** a balanced, curated training table can produce optimistic offline accuracy without proving that recommendations generalize across farms, fields, seasons, or future observations.
7. **Decision accountability:** managers need to understand data freshness, quality flags, alert status, recommendation reasons, and the model/data version behind every result.

The main product problem is therefore not merely predicting a crop label. It is building a governed data system that can support monitoring and analysis first, then produce recommendations only when the underlying observations are sufficiently complete, fresh, valid, and within the model's supported domain.

## 3. Purpose and Outcomes

Build an end-to-end platform that collects field and weather observations, preserves their provenance, fuses them by field and observation time, and serves farm-management dashboards, alerts, analysis, and crop recommendations.

Expected outcomes are:

- A current and historical view of soil N, P, K, pH, temperature, and moisture by field.
- Environmental context using live humidity and monthly rainfall without hiding differences in observation frequency.
- Visible device health, source freshness, missing data, and quality issues.
- Traceable alerts and management actions.
- Reproducible analytical datasets and baseline crop-recommendation experiments.
- Recommendations that include confidence, reasons, data/model versions, and an explicit no-recommendation outcome.

## 4. Method

The implementation will use an incremental, evidence-driven method:

1. **Define source contracts.** Confirm the probe register map, N/P/K units, sampling interval, WeatherAPI location mapping, BAMIS format/geography, rainfall units, and update schedules before implementing transformations.
2. **Preserve raw evidence.** Store immutable device frames, API responses, BAMIS payloads, and workbook versions before cleaning or fusion so every result can be replayed and audited.
3. **Normalize without losing provenance.** Convert accepted inputs into versioned canonical events containing source time, ingestion time, field/device identity, units, calibration version, source identifiers, and quality flags.
4. **Validate in layers.** Apply schema checks, physical sensor limits, source freshness, deduplication, device-specific calibration rules, and domain checks. Quarantine invalid observations while retaining the original payload.
5. **Fuse by field and event time.** Use the soil event as the trigger, select the most recent acceptable humidity observation for the same field coordinates, and join the BAMIS value for the field's geographic area and calendar month.
6. **Separate operational and analytical storage.** Keep immutable and curated history in MinIO, recent time series in InfluxDB, and management entities, alerts, recommendations, and audit state in PostgreSQL.
7. **Deliver descriptive analytics first.** Establish dashboards, source freshness, field trends, threshold alerts, and data-quality monitoring before deploying predictive recommendations.
8. **Build an explainable baseline.** Treat the Excel workbook as a versioned bootstrap dataset, investigate suspicious values, use stratified evaluation, report per-crop results, and reject out-of-distribution inputs.
9. **Validate with real field outcomes.** Collect planting cycles, agronomist decisions, interventions, yield, and quality feedback. Evaluate future models on unseen fields, seasons, geographies, and time periods.
10. **Release through measurable gates.** Promote each pipeline and model version only after its data-quality, replay, observability, and evaluation acceptance criteria pass.

The initial sources are:

- RS-485 7-in-1 soil probe: nitrogen (N), phosphorus (P), potassium (K), pH, soil temperature, and soil moisture.
- WeatherAPI: live ambient humidity.
- BAMIS: monthly rainfall.
- `New Final DataSet Without Sulphur.xlsx`: offline crop-recommendation reference/training data.

## 5. Review of the Existing Project

The repository is a broad demonstration platform with Kafka, Spark, Airflow, MinIO, PostgreSQL, InfluxDB, Grafana, MLflow, and several additional stores. Its current streaming contract is only:

```text
event_id, timestamp, device_id, reading_value
```

The current producer generates random readings, Spark applies a single threshold, and the validation example checks order data. Those pieces are scaffolding, not an agricultural domain implementation.

Useful foundations to retain:

- Kafka for durable event ingestion and replay.
- Spark Structured Streaming for validation, normalization, fusion, and derived metrics.
- MinIO for immutable raw data and curated Parquet datasets.
- InfluxDB for recent time-series queries and Grafana dashboards.
- PostgreSQL for farms, fields, devices, crop plans, alerts, recommendations, and audit state.
- Airflow for BAMIS ingestion, backfills, workbook imports, quality reports, and model training.
- MLflow later, once a defensible training and evaluation process exists.

Components such as MongoDB, Elasticsearch, Snowflake, Kubernetes are optional for the MVP. They should be added only for a demonstrated requirement.

## 6. Workbook Evaluation

`New Final DataSet Without Sulphur.xlsx` contains one sheet with 3,300 rows and nine columns:

```text
N, P, K, pH, Temp(°C), Humidity(%), Moisture(%), Rainfall(cm), Crop
```

### Strengths

- No missing values.
- No exact duplicate rows.
- 22 crop labels with 150 rows per crop.
- All eight predictors are numeric and immediately usable for exploratory modelling.

### Risks and limitations

- It is a labelled crop-recommendation table, not a real-time observation table. It has no event time, ingestion time, device, field, farm, location, source, calibration, or quality metadata.
- Rows are stored in 22 contiguous crop blocks. Any train/test split must shuffle or stratify; production evaluation should ultimately split by field and time, which this workbook cannot support.
- Perfect class balance and crop-specific value bands suggest a curated or generated dataset. Accuracy on a random holdout will not establish field performance.
- `P=444` in a Bean row is an extreme value and likely a transcription or unit issue. It must be quarantined or confirmed, not silently clipped.
- The `Rainfall(cm)` values range from 40 to 250. If these are monthly centimetres, the upper values are implausibly large for normal use; BAMIS commonly needs an explicit unit conversion. Confirm whether the intended unit is millimetres, centimetres, or a derived agronomic range.
- N/P/K units are absent. Confirm the RS-485 register map and whether readings are mg/kg, ppm, or another unit.
- The workbook humidity represents a model feature, but WeatherAPI humidity is an external observation. They are not interchangeable until location, time, sampling, and units are aligned.
- Statistical outliers are not automatically errors: crop groups intentionally occupy different ranges. Validation must combine physical limits, sensor specifications, and crop-domain rules rather than global IQR filtering.

Conclusion: use the workbook as a versioned bootstrap dataset for exploration and a baseline classifier. Do not treat it as ground truth for production recommendations without field-labelled outcomes and agronomist review.

## 7. Data Journey and Runtime Flow

### 7.1 Story: one observation from field to decision

1. The RS-485 probe measures soil N, P, K, pH, temperature, and moisture at the configured interval.
2. The edge collector reads the Modbus registers, assigns the farm, field, device, observation time, unit, calibration version, and event ID, then buffers the event locally if the network is unavailable.
3. When connectivity is available, the collector publishes the soil event to Kafka. Kafka provides ordering within the device partition, retry support, and replayable history.
4. A separate API connector polls WeatherAPI for live humidity using the field coordinates. It preserves both the provider observation time and local fetch time, then publishes a weather event to Kafka.
5. Airflow retrieves monthly rainfall from BAMIS on schedule. The original response or file is stored in the MinIO bronze zone before any conversion or cleaning.
6. Spark Structured Streaming consumes soil and weather topics. It validates schemas, normalizes accepted units, removes duplicate event IDs, detects stale readings, and attaches quality flags.
7. Every accepted or rejected source payload remains traceable. Valid canonical records enter the silver zone; invalid records enter quarantine with a reason and a link to the raw payload.
8. The fusion process uses a soil event as the anchor. It selects the newest acceptable humidity observation for the same field and the BAMIS rainfall record for the field's geographic area and calendar month.
9. The fused observation is written to MinIO for reproducible analysis, InfluxDB for recent time-series queries, and PostgreSQL for field status, alerts, recommendations, and audit records.
10. The decision service first checks completeness, freshness, physical validity, and supported model range. A failed gate produces a clear `no recommendation` result instead of forcing a prediction.
11. If the gates pass, the registered ML model ranks suitable crops. Deterministic agronomic rules and configured safety thresholds filter the result.
12. The AI explanation layer converts the validated model result, important features, and rule outcomes into plain-language decision support. It does not invent missing evidence or override a failed safety gate.
13. The manager sees current conditions, trends, alerts, recommendation confidence, reasons, and data freshness through the dashboard. Their accept, reject, or defer action is stored as feedback for later evaluation and retraining.

### 7.2 Complete data flow

```text
+----------------------------- DATA SOURCES ------------------------------+
|                                                                         |
|  RS-485 probe       WeatherAPI          BAMIS          Excel/history    |
|  N, P, K, pH,       live humidity       rainfall       labelled crops   |
|  temp, moisture          |              monthly             |           |
+---------+-----------------+------------------+---------------+-----------+
          |                 |                  |               |
          v                 v                  v               v
  [Edge collector]   [API connector]    [Airflow jobs]  [Airflow import]
          |                 |                  |               |
          +--------+--------+                  +-------+-------+
                   |                                   |
                   v                                   v
          [Kafka event topics]                 [MinIO bronze]
                   |                                   |
                   v                                   v
        [Spark streaming pipeline]             [Spark batch jobs]
                   |                                   |
                   +---------------+-------------------+
                                   |
                                   v
                   [Validate, normalize, deduplicate]
                                   |
                          +--------+--------+
                          | Valid?          |
                          +---+----------+---+
                              | Yes      | No
                              v          v
                       [Canonical]   [Quarantine +
                          events]     quality issue]
                              |
                              v
                  [Field + event-time fusion]
                              |
                 +------------+-------------+
                 |            |             |
                 v            v             v
          [MinIO silver/  [InfluxDB]   [PostgreSQL]
           gold history]   time series  management state
                 |            |             |
                 +------------+-------------+
                              |
                              v
                 [Feature and analytics layer]
                              |
                              v
               [Quality and safety decision gate]
                              |
                    +---------+---------+
                    |                   |
                  Pass                 Fail
                    |                   |
                    v                   v
             [ML recommendation]  [No recommendation
                    |              + reason/action]
                    v                   |
             [Rule validation]          |
                    |                   |
                    +---------+---------+
                              |
                              v
                   [AI-supported explanation]
                              |
                              v
               [Warehouse / analytics queries]
                              |
                 +------------+-------------+
                 |                          |
                 v                          v
        [Grafana/BI dashboard]       [Alerts/notifications]
                 |
                 v
        [Manager action + feedback]
                 |
                 v
       [PostgreSQL audit + future retraining]
```

### 7.3 Real-time flow

The real-time path supports field monitoring and alerts. It should continue operating when an external API is temporarily unavailable; missing context is represented explicitly rather than replaced by an invented value.

```text
RS-485 probe
    |
    v
Edge collector -- offline --> Local buffer -- reconnect --> Kafka: soil-events
                                                               |
WeatherAPI --> API connector ----------------------------> Kafka: weather-events
                                                               |
                                                               v
                                                    Spark Structured Streaming
                                                               |
                                          +--------------------+-------------------+
                                          |                    |                   |
                                          v                    v                   v
                                    MinIO raw/silver      Event-time fusion   Quality metrics
                                                               |                   |
                                                               v                   v
                                                     InfluxDB + PostgreSQL   Prometheus/Grafana
                                                               |
                                                               v
                                                     API + live dashboard
                                                               |
                                                               v
                                                     Alerts and manager action
```

### 7.4 Batch flow

The batch path handles monthly rainfall, Excel imports, historical backfills, daily summaries, feature generation, model training, and repeatable evaluation.

```text
Airflow schedule or approved manual trigger
    |
    +--> BAMIS monthly fetch -----------+
    +--> Excel dataset import ----------+--> MinIO bronze, immutable versions
    +--> Historical field backfill -----+                |
                                                        v
                                           Great Expectations checks
                                                        |
                                               +--------+--------+
                                               | Pass?           |
                                               +---+---------+---+
                                                   | Yes     | No
                                                   v         v
                                             Spark batch   Quarantine + report
                                                   |
                                                   v
                                        MinIO silver/gold datasets
                                                   |
                                  +----------------+----------------+
                                  |                                 |
                                  v                                 v
                         PostgreSQL warehouse              Model-ready features
                                                                    |
                                                                    v
                                                          Train and evaluate ML
                                                                    |
                                                                    v
                                                          MLflow registry gate
                                                                    |
                                                           approved model only
                                                                    |
                                                                    v
                                                           Decision service
```

### 7.5 ML and AI decision flow

ML supplies a ranked prediction from validated numeric features. AI supplies a grounded explanation of that result. A manager remains responsible for operational action until the system has been validated for the intended farms, seasons, and crops.

```text
Fused field snapshot
    |
    v
[Required features complete and fresh?]
    | No ------------------------------------> No recommendation: missing/stale data
    |
   Yes
    |
    v
[Values physically valid and inside supported model domain?]
    | No ------------------------------------> No recommendation: investigate data
    |
   Yes
    |
    v
Registered ML model --> ranked crops + confidence + feature contribution
    |
    v
Agronomic rules and policy checks
    | Fail ----------------------------------> No recommendation: rule violation
    |
   Pass
    |
    v
AI explanation grounded in model output and source evidence
    |
    v
Dashboard --> manager accepts / rejects / defers
    |
    v
Feedback and eventual field outcome --> evaluation dataset --> controlled retraining
```

### 7.6 Visualization responsibilities

- **Grafana:** sensor freshness, N/P/K/pH/moisture trends, source availability, alert counts, pipeline latency, Kafka lag, and infrastructure health.
- **BI dashboard:** field comparisons, seasonal summaries, crop suitability analysis, recommendation performance, intervention history, and yield/outcome reporting.
- **Management application:** farms, fields, devices, current conditions, alerts, recommendation review, acknowledgement, and feedback.
- **MLflow:** experiment comparison, metrics, parameters, dataset/model versions, and promotion status for technical users.

The dashboard must display observation time, source age, quality state, and model version alongside each recommendation. A visually complete card must never hide stale or missing inputs.

## 8. Hadoop Batch Platform Requirements

### 8.1 Decision and scope

The platform shall provide a Hadoop deployment profile for distributed historical processing, on-premise scale-out, and demonstration of the Hadoop ecosystem. Hadoop is an extension of the agricultural batch path; it does not replace Kafka, Spark Structured Streaming, MinIO, InfluxDB, PostgreSQL, or the management API.

The standard MVP may run without the Hadoop profile when data volume and infrastructure do not justify a distributed cluster. Enabling the profile must not change the canonical agricultural event contracts or the behaviour of the real-time monitoring path.

The Hadoop profile shall include:

- Hadoop Common as the shared runtime and configuration layer.
- HDFS NameNode and persistent DataNodes.
- YARN ResourceManager and NodeManagers.
- MapReduce JobHistory Server.
- HDFS and YARN health checks, persistent volumes, metrics, logs, and documented recovery procedures.
- Airflow integration for scheduling, retries, backfills, and publishing batch status.
- Spark access to HDFS for large-scale transformations and feature generation.

### 8.2 Technology responsibilities

| Technology | Required responsibility |
|---|---|
| Kafka | Durable real-time soil and weather event transport |
| Spark Structured Streaming | Real-time validation, event-time fusion, and derived observations |
| MinIO | Immutable source archive, interchange files, MLflow artifacts, and cloud-compatible object storage |
| HDFS | Distributed storage for large historical partitions and batch working datasets |
| YARN | Resource allocation and execution control for Hadoop batch workloads |
| MapReduce | A bounded offline aggregation or file-compaction workload |
| Spark Batch | Primary batch transformation, feature engineering, and analytical processing |
| Airflow | Orchestration of ingestion, validation, HDFS loading, processing, publication, and backfills |
| InfluxDB | Recent time-series queries and operational sensor visualization |
| PostgreSQL | Farm management entities, alerts, recommendations, audit records, and serving summaries |
| MLflow | Experiment tracking, model lineage, evaluation evidence, and approved model versions |
| Prometheus and Grafana | Hadoop, Spark, Kafka, pipeline, and application monitoring |

Spark remains the preferred engine for agricultural transformations and ML feature preparation. MapReduce shall not duplicate a transformation already owned by Spark merely to increase technology count.

### 8.3 Deployment topology

The local Hadoop profile shall contain at minimum one NameNode, one DataNode, one ResourceManager, one NodeManager, and one JobHistory Server. A production-like environment shall use multiple DataNodes, an explicit replication policy, persistent storage, and documented NameNode recovery.

```text
                         +--------------------+
                         |   Airflow scheduler |
                         +----------+---------+
                                    |
                                    v
+------------------+     +----------+---------+     +------------------+
| MinIO raw archive| --> | HDFS landing zone  | --> | HDFS curated zone|
+------------------+     +----------+---------+     +---------+--------+
                                    |                         |
                         +----------+----------+              |
                         |                     |              |
                         v                     v              v
                  Spark batch on YARN   MapReduce on YARN   ML features
                         |                     |              |
                         +----------+----------+              |
                                    |                         |
                                    v                         v
                         Validated batch outputs       MLflow training
                                    |                         |
                                    +------------+------------+
                                                 |
                                                 v
                                      PostgreSQL/BI serving
```

HDFS paths shall be configurable and organized by data zone, source, schema version, and event date. A recommended structure is:

```text
/agriculture/landing/{source}/schema_version={n}/event_date=YYYY-MM-DD/
/agriculture/curated/fused_observations/event_date=YYYY-MM-DD/
/agriculture/aggregates/daily_field_summary/event_date=YYYY-MM-DD/
/agriculture/features/{feature_set_version}/snapshot_date=YYYY-MM-DD/
/agriculture/quarantine/{source}/reason={reason}/event_date=YYYY-MM-DD/
```

### 8.4 Batch execution flow

The Hadoop batch path shall operate as follows:

1. Airflow starts a scheduled run or an approved backfill.
2. The ingestion task selects immutable source objects and records their checksums, schema versions, and watermarks.
3. Data is copied to an idempotent HDFS landing partition.
4. Schema and quality checks run before transformation. Failed records are quarantined with reasons; the source object remains unchanged.
5. Spark performs normalization, joins, historical fusion, feature engineering, and curated Parquet output.
6. MapReduce performs its assigned daily aggregation or compaction job.
7. Output validation verifies row counts, partition completeness, schema, checksums, and quality thresholds.
8. Approved outputs are published to HDFS curated paths, PostgreSQL or Snowflake summaries, and versioned ML feature snapshots.
9. Airflow records source watermarks, input/output counts, failures, job IDs, durations, and publication state.

All tasks shall be safe to retry. Re-running the same batch ID with the same inputs must not create duplicate records or conflicting partitions.

### 8.5 Required MapReduce workload

The first MapReduce job shall produce daily field summaries from validated sensor records. This use case demonstrates distributed mapping and reduction while remaining separate from model training.

```text
Input record:
  field_id, observed_at, N, P, K, pH,
  soil_temperature_c, soil_moisture_pct, quality_flags

Map key:
  field_id + observation_date

Map value:
  numeric measurements + validity indicator

Reduce output:
  reading_count
  valid_reading_count
  invalid_reading_count
  minimum, maximum, average for each measurement
  first_observed_at and last_observed_at
  completeness percentage
```

The output shall use a typed, splittable analytical format such as Parquet rather than one CSV file per run. The job shall support partitioned input, deterministic output, counters for rejected records, and automated comparison with a known test fixture.

### 8.6 Integration and configuration requirements

- Hadoop endpoints, HDFS paths, replication factors, users, memory limits, and YARN queues shall be supplied through configuration rather than hard-coded values.
- Spark shall support both `s3a://` MinIO paths and `hdfs://` paths without changing agricultural schemas.
- The Python HDFS client dependency shall be pinned and included in the runtime that performs WebHDFS operations.
- Docker Compose shall expose Hadoop through a named profile so the normal lightweight stack can start without it.
- Kubernetes shall define workloads as well as services; a service definition without a matching NameNode, DataNode, or YARN workload is incomplete.
- Hadoop service names and ports shall be consistent across Docker Compose, Kubernetes, Airflow, Spark, Python clients, monitoring, and documentation.
- Airflow shall capture the YARN application ID and MapReduce job ID for traceability.
- Small streaming files shall be compacted before long-term analytical use to protect NameNode memory and batch performance.

### 8.7 Data, security, and operational controls

- Loading an entire MongoDB collection into process memory is prohibited; extraction shall page or stream records using a recorded watermark.
- Raw data shall never be silently overwritten. Corrections create a new version with lineage to the original record.
- Development may use simple authentication only on an isolated network. Production deployment requires an approved authentication, authorization, encryption, and secrets-management design.
- HDFS permissions shall separate ingestion, processing, serving, and administrative identities.
- Monitoring shall cover HDFS capacity, missing or failed DataNodes, under-replicated blocks, NameNode health, YARN queue saturation, failed applications, MapReduce duration, and batch freshness.
- Alerts shall identify the affected service, batch ID, source partition, last successful watermark, and recommended operator action.
- Backup and recovery procedures shall cover NameNode metadata and any HDFS data that is not reproducibly recoverable from MinIO or another authoritative source.

### 8.8 Acceptance criteria

The Hadoop profile is complete only when all of the following are demonstrated:

1. Docker Compose can start and stop the Hadoop profile without changing the default real-time stack.
2. NameNode, DataNode, ResourceManager, NodeManager, and JobHistory health checks pass.
3. A versioned agricultural dataset can be loaded into HDFS and read back with matching row count and checksum.
4. Spark can read from and write to HDFS using the same canonical schemas used with MinIO.
5. The daily field-summary MapReduce job produces correct deterministic results for an automated fixture.
6. Airflow can run, retry, backfill, and audit the full HDFS batch workflow.
7. Re-running an already successful batch does not duplicate data.
8. Invalid records are quarantined with reasons and do not disappear from lineage.
9. Prometheus and Grafana expose Hadoop capacity, availability, replication, YARN, and job metrics.
10. The operational runbook demonstrates recovery from one failed DataNode in a multi-DataNode environment.
11. Documentation clearly distinguishes Hadoop Common, HDFS, YARN, MapReduce, Spark, and the Hadoop S3A connector.

### 8.9 Current implementation gaps

The main Compose stack does not define Hadoop services, the Python HDFS dependency is not installed, the Kubernetes configuration defines only a legacy-style NameNode service, and no MapReduce job or automated Hadoop test exists. These gaps shall be resolved before Hadoop is listed as an operational production capability.
