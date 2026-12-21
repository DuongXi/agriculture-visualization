# Architecture

## Rice warehouse

[![Ingestion and Kafka deliver rice and weather data to MinIO Bronze. Spark validates the data for MinIO Silver and aggregates it for PostgreSQL Gold. Data marts support Power BI reporting. Airflow schedules the pipeline.](../report/architecture.png)](../report/architecture.svg)

[Run the project](../../README.md#run-the-rice-warehouse) · [Report](../report/report.md) · [Run evidence](../report/runs.json) · [Editable SVG](../report/architecture.svg)

The [report DAGs](../../src/airflow/dags/rice_medallion.py) run on the [modular Compose stack](../../deploy/compose.yaml). All four share ingestion. Only the demo and approved workflows publish a PostgreSQL release.

| DAG | Input | Last task | Evidence |
|---|---|---|---|
| `rice_api` | NASA POWER and Open-Meteo point requests | Bronze | Mock provider responses tested. Live capture remains unverified. |
| `rice_team` | Team CSV and ZIP downloads | Silver | 4,680 monthly and 418,722 daily records. Monthly and daily data remain separate. |
| `rice_demo` | Synthetic harvest and weather CSVs | Gold | Three harvests, six weather observations and one yield decline. |
| `rice_approved` | Reviewed harvest and daily CSVs | Gold | The historical run requires verified files, dated geography and crop calendars. |

### Delivery and recovery

```mermaid
sequenceDiagram
    participant A as Airflow tasks
    participant K as Kafka team_raw
    participant W as Bronze worker
    participant M as MinIO
    participant S as Spark
    participant P as PostgreSQL
    A->>K: Submit bytes or a read-only file reference with SHA-256
    K-->>A: Return partition and offset
    K->>W: Deliver message
    W->>W: Resolve source and verify size and hash
    alt Invalid message or changed file
        W->>M: Quarantine message and write rejection receipt
        W->>K: Commit offset
        A->>M: Read receipt and fail Bronze task
    else Valid source
        W->>M: Store and verify payload, manifest and receipt
        W->>K: Commit offset
        A->>M: Read receipt and obtain manifest key
        opt Team, demo or approved input
            A->>M: Replay manifest and verify payload
            A->>S: Validate source records and keys
            S->>M: Write Silver Parquet
            A->>M: Store Silver run manifest
            opt Demo or approved input
                A->>S: Start seasonal aggregation
                S->>M: Read Silver harvest and weather files
                S-->>A: Return seasonal aggregates
                A->>P: Reconcile facts and switch release in one transaction
            end
        end
    end
```

The [worker](../../src/kafka/consumer.py) commits only after durable writes. A storage error leaves the offset available for retry. The [Bronze task](../../src/storage/receipts.py) waits for the receipt matching the partition, offset and message digest. A rejected file needs correction and resubmission.

### Processing and reporting

- [Spark preparation](../../src/spark/silver.py) uses local Spark for the team downloads, including ZIP extraction on the driver. The demo and approved CSV workflows use the Spark cluster with S3A.
- [Seasonal aggregation](../../src/spark/seasonal.py) matches province code, boundary version and inclusive harvest dates. A left join keeps harvests with missing weather. Each metric has its own observed-day count.
- The [publisher](../../src/postgres/publisher.py) checks row counts before changing `gold.current_release`. Redis caches regional summaries after commit. The [local dashboard](../../src/main.py) and [Power BI query](../report/powerbi/RiceSeasons.pq) read PostgreSQL. The SQL was verified independently of Power BI Desktop.
- ZooKeeper supports Kafka. The separate [streaming service](../../src/etl/pipelines/streaming.py) consumes `rice_weather` for the older fixture workflow. The report DAGs use `team_raw`.

---

## Legacy order and sensor architecture

The numbered sections below document the older [demonstration stack](../../deploy/docker-compose.yaml) and its proposed extensions. The rice warehouse uses the modular services described above.

## 1. Overview

This system is an end-to-end data pipeline handling batch ingestion, real-time streaming, data warehousing, ML experiment tracking, and monitoring -- all deployed as 19 containerized services across 5 tiers via Docker Compose, with Kubernetes manifests for production deployment.

**Key design principles:**

- Event-driven architecture with Kafka as the central message bus
- Star-schema data warehouse in **Snowflake** (PostgreSQL fallback for local dev)
- Every persistent service has healthchecks, resource limits, JSON logging with rotation, and management labels
- Persistent volumes for all stateful services
- Multi-stage Docker builds for custom images
- CI/CD via GitHub Actions (lint, test, build, validate, integration)

## 2. System Architecture

```mermaid
graph TB
    subgraph "Data Tier"
        ZK[Zookeeper<br/>:2181]
        KFK[Kafka<br/>:9092]
        MY[MySQL<br/>:3306]
        PG[PostgreSQL<br/>:5432]
        RD[Redis<br/>:6379]
        MG[MongoDB<br/>:27017]
        MN[MinIO<br/>:9000/:9001]
        IX[InfluxDB<br/>:8086]
        MI[minio-init]
    end

    subgraph "Processing Tier"
        SM[Spark Master<br/>:7077/:8081]
        SW[Spark Worker]
        KP[Kafka Producer]
    end

    subgraph "Orchestration Tier"
        AW[Airflow Webserver<br/>:8080]
        AS[Airflow Scheduler]
        AI[airflow-init]
    end

    subgraph "ML Tier"
        ML[MLflow<br/>:5001]
    end

    subgraph "Monitoring Tier"
        PR[Prometheus<br/>:9090]
        GR[Grafana<br/>:3000]
        ES[Elasticsearch<br/>:9200]
    end

    ZK --> KFK
    KP --> KFK
    KFK --> SW
    KFK --> MG
    KFK --> IX
    KFK --> RD
    SM --> SW
    AW --> MY
    AW --> PG
    AW --> MN
    AW --> SM
    AS --> PG
    ML --> PG
    ML --> MN
    PR --> GR
    MI --> MN
    AI --> PG
```

## 3. Data Flow Architecture

### Airflow DAGs

| DAG ID | Schedule | Description |
|--------|----------|-------------|
| `batch_ingestion_dag` | Daily | MySQL → GE validation → MinIO → Spark → PostgreSQL |
| `streaming_monitoring_dag` | Every 15 min | Kafka health check + consumer lag monitoring |
| `warehouse_transform_dag` | Hourly | Stage → Snowflake dimensions → facts → aggregations (PG fallback) |

### 3.1 Batch Pipeline

```
MySQL (source) --> Airflow (batch_ingestion_dag) --> Great Expectations (validate)
    --> MinIO (raw-data bucket) --> Spark (transform + enrich)
    --> PostgreSQL (orders_transformed) + MinIO (processed-data bucket)
```

```mermaid
sequenceDiagram
    participant MY as MySQL
    participant AIR as Airflow
    participant GE as Great Expectations
    participant MN as MinIO
    participant SPK as Spark
    participant PG as PostgreSQL

    AIR->>MY: Extract orders data
    MY-->>AIR: Raw rows
    AIR->>GE: Validate schema & quality
    GE-->>AIR: Validation report
    AIR->>MN: Store raw data (raw-data bucket)
    AIR->>SPK: Submit transform job
    SPK->>MN: Read raw data
    SPK->>PG: Write to orders_transformed
    SPK->>MN: Archive to processed-data bucket
```

### 3.2 Streaming Pipeline

```
Kafka Producer (sensor_readings) --> Kafka --> Spark Streaming
    --> Anomaly Detection --> PostgreSQL (anomalies_stream) + MinIO
```

```mermaid
sequenceDiagram
    participant KP as Kafka Producer
    participant KFK as Kafka
    participant SPK as Spark Streaming
    participant PG as PostgreSQL
    participant MN as MinIO

    loop Every 2s (batch of 10)
        KP->>KFK: Publish sensor_readings
    end
    KFK->>SPK: Consume stream
    SPK->>SPK: Anomaly detection
    SPK->>PG: Write anomalies_stream
    SPK->>MN: Archive results
```

**Proposed Kafka destinations for the legacy stack**

| Sink | Purpose |
|------|---------|
| MongoDB | Document store for semi-structured event data |
| InfluxDB | Time-series storage for IoT sensor metrics |
| Redis | Cache layer for latest readings / fast lookups |

### 3.3 Data Warehouse Pipeline

Batch and streaming outputs feed into the star schema in **Snowflake** (with PostgreSQL fallback for local development). The DAG auto-detects Snowflake configuration via `SNOWFLAKE_ACCOUNT` env var:

```
orders_transformed ----> dim_customers, dim_date, dim_products
                    \--> fact_orders --> agg_daily_orders

anomalies_stream ------> dim_devices, dim_date
                    \--> fact_sensor_readings --> agg_hourly_sensors

Airflow metadata ------> fact_pipeline_runs
```

## 4. Component Details

| # | Service | Image | Port(s) | Tier | Purpose | CPU/Mem Limit |
|---|---------|-------|---------|------|---------|---------------|
| 1 | Zookeeper | confluentinc/cp-zookeeper:7.5.0 | 2181 | Data | Kafka coordination | 0.5 / 512M |
| 2 | Kafka | confluentinc/cp-kafka:7.5.0 | 9092 | Data | Event streaming & message bus | 1.0 / 1G |
| 3 | MySQL | mysql:8.0 | 3306 | Data | Source OLTP database | 1.0 / 1G |
| 4 | PostgreSQL | postgres:15 | 5432 | Data | Staging DB + Airflow metadata + DW fallback | 1.0 / 1G |
| 5 | Redis | redis:7-alpine | 6379 | Data | Caching layer | 0.25 / 256M |
| 6 | MongoDB | mongo:6.0.13 | 27017 | Data | Document store | 0.5 / 512M |
| 7 | MinIO | minio/minio:2024-01-16 | 9000, 9001 | Data | S3-compatible object storage | 0.5 / 512M |
| 8 | InfluxDB | influxdb:2.7 | 8086 | Data | Time-series database | 0.5 / 512M |
| 9 | minio-init | minio/mc:2024-01-16 | -- | Data | Creates raw-data & processed-data buckets | -- |
| 10 | Spark Master | custom (Dockerfile target: spark) | 7077, 8081 | Processing | Spark cluster coordinator | 1.0 / 2G |
| 11 | Spark Worker | custom (Dockerfile target: spark) | -- | Processing | Spark task execution (2 cores, 2G) | 2.0 / 4G |
| 12 | Kafka Producer | custom (Dockerfile target: kafka-producer) | -- | Processing | Generates sensor_readings every 2s | 0.25 / 128M |
| 13 | Airflow Webserver | custom (Dockerfile target: airflow) | 8080 | Orchestration | DAG UI and REST API | 1.0 / 2G |
| 14 | Airflow Scheduler | custom (Dockerfile target: airflow) | -- | Orchestration | DAG scheduling and execution | 1.0 / 2G |
| 15 | airflow-init | custom (Dockerfile target: airflow) | -- | Orchestration | DB migration, user + connection setup | -- |
| 16 | MLflow | ghcr.io/mlflow/mlflow:v2.9.2 | 5001 | ML | Experiment tracking, model registry | 0.5 / 512M |
| 17 | Prometheus | prom/prometheus:v2.48.1 | 9090 | Monitoring | Metrics collection (15d retention) | 0.5 / 512M |
| 18 | Grafana | grafana/grafana:10.2.3 | 3000 | Monitoring | Dashboards and alerting | 0.5 / 256M |
| 19 | Elasticsearch | elasticsearch:8.11.3 | 9200 | Monitoring | Log aggregation and search | 1.0 / 1G |

**Persistent volumes (11):** mysql_data, postgres_data, redis_data, mongodb_data, minio_data, influxdb_data, prometheus_data, grafana_data, elasticsearch_data, airflow_logs, spark_checkpoints

**External service:** Snowflake (cloud data warehouse) -- connected via `snowflake-connector-python`. When `SNOWFLAKE_ACCOUNT` is set, the warehouse DAG stages data from PostgreSQL into Snowflake's `PIPELINE_DB.STAGING` schema, then loads into `ANALYTICS` star schema with clustering keys and automated Snowflake Tasks.

## 5. Data Warehouse Schema

```mermaid
erDiagram
    dim_customers ||--o{ fact_orders : "customer_key"
    dim_date ||--o{ fact_orders : "date_key"
    dim_date ||--o{ fact_sensor_readings : "date_key"
    dim_devices ||--o{ fact_sensor_readings : "device_key"
    dim_date ||--o{ agg_daily_orders : "date_key"
    dim_devices ||--o{ agg_hourly_sensors : "device_key"

    dim_customers {
        int customer_key PK
        int customer_id UK
        varchar customer_name
        varchar customer_segment
        timestamp effective_from
        boolean is_current
    }
    dim_date {
        int date_key PK
        date full_date UK
        int day_of_week
        int month_num
        int quarter
        int year
        boolean is_weekend
    }
    dim_products {
        int product_key PK
        int product_id UK
        varchar product_name
        varchar category
        decimal unit_price
        boolean is_current
    }
    dim_devices {
        int device_key PK
        int device_id UK
        varchar device_name
        varchar device_type
        varchar location
        boolean is_active
    }
    fact_orders {
        bigint order_key PK
        int order_id
        int customer_key FK
        int date_key FK
        decimal order_amount
        int quantity
        decimal net_amount
    }
    fact_sensor_readings {
        bigint reading_key PK
        int device_key FK
        int date_key FK
        double reading_value
        boolean is_anomaly
        double anomaly_score
        timestamp reading_timestamp
    }
    fact_pipeline_runs {
        bigint run_key PK
        varchar dag_id
        varchar run_id
        varchar status
        int records_processed
        int records_failed
    }
    agg_daily_orders {
        int date_key PK
        int total_orders
        decimal total_revenue
        decimal avg_order_value
        int unique_customers
    }
    agg_hourly_sensors {
        bigint id PK
        int device_key FK
        timestamp hour_start
        int reading_count
        double avg_reading
        int anomaly_count
    }
```

SCD Type 2 is used for dim_customers and dim_products (effective_from/effective_to/is_current). The dim_date table is pre-populated for 2024-2026.

## 6. Pipeline Operations and Data Access

Airflow DAGs and shell commands coordinate pipeline execution. Analytical
clients query the warehouse directly. The modular deployment separates Python
logic under `src/`, SQL under `migrations/`, shell entry points under
`scripts/`, and Compose/Docker configuration under `deploy/`.

See [Modular Docker deployment](MODULAR_DEPLOYMENT.md) for reference commands,
source contracts, and the distinction between service health and data-flow
acceptance.

## 7. Monitoring & Observability Stack

```mermaid
graph LR
    subgraph "Services"
        S1[All 17 persistent services]
    end
    subgraph "Collection"
        PR[Prometheus<br/>scrape interval: 15s]
        ES[Elasticsearch<br/>log aggregation]
    end
    subgraph "Visualization"
        GR[Grafana<br/>dashboards + alerts]
    end

    S1 -->|metrics| PR
    S1 -->|JSON logs| ES
    PR --> GR
    ES --> GR
```

| Layer | Tool | Details |
|-------|------|---------|
| Metrics | Prometheus | 15-day retention, scrapes all service endpoints |
| Dashboards | Grafana | Pre-configured with Prometheus datasource, clock panel plugin |
| Log aggregation | Elasticsearch 8.11 | Single-node, security disabled for dev |
| Container logging | Docker json-file driver | 10MB max-size, 3 file rotation on every service |

## 8. Deployment Architecture

### Docker Compose (Primary)

All 19 services run on a single bridge network (`pipeline-network`). Service startup is orchestrated via `depends_on` with `condition: service_healthy` or `service_completed_successfully` for init containers.

**Startup order:** Zookeeper --> Kafka --> MySQL/PostgreSQL/Redis/MongoDB/MinIO/InfluxDB --> minio-init/airflow-init --> Airflow Webserver/Scheduler --> Spark Master --> Spark Worker --> Kafka Producer --> MLflow --> Prometheus --> Grafana --> Elasticsearch

### Kubernetes (Production) -- Multi-Provider

Deployment to any Kubernetes cluster uses the **Helm chart** (`helm/e2e-pipeline/`) with provider-specific value overrides:

```mermaid
graph TB
    subgraph "Helm Chart (helm/e2e-pipeline/)"
        V[values.yaml<br/>Base Config]
        VA[values-aws.yaml<br/>gp3, ALB, ECR]
        VG[values-gcp.yaml<br/>pd-ssd, GCE, GCR]
        VAZ[values-azure.yaml<br/>managed-premium, ACR]
        VOP[values-onprem.yaml<br/>local-path, reduced resources]
    end

    V --> AWS[AWS EKS]
    V --> GCP[GCP GKE]
    V --> AZ[Azure AKS]
    V --> OP[On-Prem K8s]

    VA --> AWS
    VG --> GCP
    VAZ --> AZ
    VOP --> OP
```

The chart includes templates for: namespace, configmap, secrets, airflow (webserver + scheduler), spark (master + worker), and kafka-producer. All infrastructure dependencies (PostgreSQL, MySQL, Redis, MongoDB, Kafka, MinIO, Grafana, Prometheus, Elasticsearch) use Bitnami sub-charts.

The universal deploy script (`scripts/deploy.sh`) provides a single entry point:

| Command | Target |
|---------|--------|
| `make deploy-local` | Docker Compose (19 services, ~18GB) |
| `make deploy-lite` | Docker Compose lite (16 services, ~8GB) |
| `make deploy-k8s` | Any Kubernetes cluster via Helm |
| `make deploy-aws` | AWS EKS (Terraform + Helm) |
| `make deploy-gcp` | GCP GKE via Helm |
| `make deploy-azure` | Azure AKS via Helm |
| `make deploy-onprem` | On-prem K8s (k3s, kubeadm, Rancher) |

### Terraform (AWS Infrastructure)

The `terraform/` directory provisions complete AWS infrastructure:

| File | Resources |
|------|-----------|
| `networking.tf` | VPC, public/private subnets, IGW, NAT Gateway, route tables |
| `eks.tf` | EKS cluster, IAM roles, node group with autoscaling |
| `rds.tf` | PostgreSQL 15 (encrypted, backups, deletion protection, multi-AZ) |
| `s3.tf` | Data lake bucket (versioned, KMS encrypted, lifecycle policies) |
| `security.tf` | 3 security groups (pipeline, EKS, RDS) with VPC-restricted access |
| `ec2.tf` | Optional EC2 instances (conditional via `deploy_ec2` flag) |
| `providers.tf` | Version constraints, S3 backend config, conditional EKS/local auth |
| `variables.tf` | 25+ variables with types, validation, and sensitive markers |

### Raw Kubernetes Manifests

Additional manifests in `kubernetes/` for advanced deployment strategies:

| Manifest | Purpose |
|----------|---------|
| `deployment.yaml` | Separate Deployments with resource limits, probes, ConfigMap, Secret |
| `services.yaml` | ClusterIP and NodePort service definitions |
| `ingress.yaml` | Ingress routing rules (ALB + Nginx) |
| `rollout-canary.yaml` | Argo Rollouts canary deployment strategy |
| `rollout-blue-green.yaml` | Argo Rollouts blue-green deployment strategy |
| `analysis-templates.yaml` | Argo Rollouts analysis for automated rollback |
| `servicemonitors.yaml` | Prometheus ServiceMonitor CRDs |
| `argo-rollouts-install.yaml` | Argo Rollouts controller installation |
| `argo-app.yaml` | ArgoCD Application definition |

### CI/CD Pipeline (GitHub Actions)

```mermaid
graph LR
    A[Push/PR] --> B[Lint<br/>flake8 + black + isort]
    B --> C[Python Tests<br/>pytest]
    B --> D[Docker Build<br/>airflow, spark,<br/>kafka]
    B --> E[Compose Validate<br/>docker compose config]
    C --> F[Integration Test<br/>core services health]
    D --> F
    E --> F
    F --> G[Pipeline Complete]
```

## 9. Security Considerations

| Area | Implementation |
|------|----------------|
| Secrets management | Environment variables via `.env` file (not committed); `.env.example` for templates |
| Network isolation | All services on a single Docker bridge network; no external exposure except mapped ports |
| Database auth | MySQL and PostgreSQL require username/password; MinIO requires access key/secret |
| Kafka security | PLAINTEXT listeners (internal + external); production should use SASL/TLS |
| Elasticsearch | Security disabled (`xpack.security.enabled=false`) for development |
| API error handling | ProblemDetails RFC 7807 responses; no stack traces in production |
| Request tracing | X-Request-ID header propagation via middleware |
| Dependency scanning | Multi-stage Docker builds minimize attack surface |
| Forwarded headers | X-Forwarded-For / X-Forwarded-Proto support for reverse proxy deployments |

## 10. Scalability Considerations

| Component | Scaling Strategy |
|-----------|-----------------|
| Kafka | Add brokers, increase partition count; topic replication factor currently 1 |
| Spark | Add workers via `docker compose up --scale spark-worker=N`; each worker: 2 cores, 2G RAM |
| Kafka Producer | Configurable MESSAGE_FREQUENCY and BATCH_SIZE environment variables |
| Airflow | LocalExecutor (single node); switch to CeleryExecutor or KubernetesExecutor for horizontal scaling |
| PostgreSQL | Vertical scaling via resource limits; read replicas for analytics workloads |
| MinIO | Supports distributed mode with multiple nodes |
| Prometheus | 15-day retention window; federate for longer retention or use Thanos/Cortex |
| Elasticsearch | Single-node dev; add nodes for production cluster |
| Kubernetes | Argo Rollouts with canary/blue-green strategies; ServiceMonitors for auto-scaling metrics |

## 11. Lakehouse Migration Review

### Current state

The repository currently implements a **lake plus warehouse** pattern, not a complete lakehouse:

- MinIO provides S3-compatible object storage with `raw-data` and `processed-data` buckets.
- Spark batch processing reads and writes CSV objects. The batch DAG also loads transformed rows into PostgreSQL.
- Spark Structured Streaming writes raw sensor observations and anomaly results as Parquet objects, and writes anomalies to PostgreSQL.
- Airflow moves prepared data from PostgreSQL into Snowflake when configured; PostgreSQL is the local fallback.
- Snowflake and PostgreSQL hold the query-oriented star schema and aggregations.
- No lakehouse table format or catalog is currently configured. The repository does not show Delta Lake, Iceberg, or Hudi tables, transactional commits, table snapshots/time travel, or governed schema evolution over MinIO.

The existing MinIO + Spark + Kafka foundation is reusable. The main architectural change is to make object storage contain managed, queryable tables, then decide which relational warehouse outputs remain necessary.

### Target architecture

For an agriculture-focused version, use the existing sensor path for field observations and introduce agricultural batch sources such as field boundaries, crop calendars, irrigation events, and weather data.

```mermaid
flowchart LR
    subgraph Sources
        SENS[Field sensors]
        FARM[Farm / field / crop records]
        WX[Weather data]
    end

    SENS --> K[Kafka]
    FARM --> A[Airflow batch ingestion]
    WX --> A
    K --> SP[Apache Spark]
    A --> SP
    SP -->|append raw events/files| BR[MinIO Bronze tables]
    BR -->|validate and standardize| SI[MinIO Silver tables]
    SI -->|business rules and aggregates| GO[MinIO Gold tables]
    GO --> BI[SQL / BI dashboards]
    GO --> ML[MLflow / agronomic models]
    SP -. optional serving sync .-> DW[Snowflake or PostgreSQL]
    CAT[Catalog and governance] --- BR
    CAT --- SI
    CAT --- GO
    ORCH[Airflow orchestration] --> SP
    MON[Prometheus / Grafana] -. monitor .-> SP
    MON -. monitor .-> K
    MON -. monitor .-> ORCH
```

### Recommended first implementation: Delta Lake on MinIO

Delta Lake is a practical first option because the repository already uses Spark and S3-compatible MinIO. Add the Delta Spark dependency and configure Spark's Delta extensions and S3A access. Write Delta tables to MinIO paths instead of treating each output as a standalone CSV or plain Parquet file.

This is a recommendation for the first prototype, not a claim that every S3-compatible store and dependency combination works without validation. Pin compatible Spark, Scala, Delta, Hadoop S3A, and AWS SDK versions together, then validate commit-log and rename/list behavior against the exact MinIO version in this stack. If interoperability with multiple query engines is the leading requirement, evaluate Apache Iceberg instead before committing to a table format.

### Data organization

Use logical zones (which may be bucket prefixes or separate buckets):

| Zone | Purpose | Example agriculture tables |
|---|---|---|
| Bronze | Source-faithful records plus ingestion metadata | `sensor_observations_raw`, `weather_raw`, `farm_records_raw` |
| Silver | Validated, typed, standardized, deduplicated records | `field_observations`, `weather_observations`, `fields`, `crop_plantings`, `irrigation_events` |
| Gold | Business-ready aggregates and features | `field_conditions_hourly`, `soil_moisture_alerts`, `irrigation_daily_summary`, `crop_season_metrics` |

Include event time, ingestion time, source, stable event ID, device ID, field ID, measurement name, value, unit, and location where applicable. Keep event time distinct from processing time to handle late sensor messages. Define table grain explicitly; for example, one row per sensor event or one row per field and hour.

### Migration stages

#### Stage 1: Establish the lakehouse contract

- Choose a table format and pin compatible dependencies. Prototype Delta Lake first; retain Iceberg as an alternative if engine interoperability is a requirement.
- Define MinIO prefixes, table naming, schemas, partition strategy, retention, and ownership.
- Agree on agriculture event fields and stable identifiers before changing producers.
- Keep credentials out of code and avoid using MinIO root credentials from Spark in a production deployment.

#### Stage 2: Convert batch ingestion to Bronze and Silver tables

- Change the batch path from a fixed object key (`orders/orders.csv`) to immutable, run-scoped raw objects or table appends with source and ingestion metadata.
- Replace CSV output in `spark_batch_job.py` with a transactional table write.
- Make processing incremental and rerunnable: avoid truncating the complete PostgreSQL staging table as the mechanism for each load; use stable keys and merge/upsert semantics where needed.
- Preserve Great Expectations checks and record validation outcomes, quarantining bad rows instead of losing the original input.

#### Stage 3: Write streaming data as lakehouse tables

- Change the raw sensor and anomaly streaming sinks from plain Parquet paths to Bronze and Silver/Gold table writes.
- Use durable checkpoint storage that survives container restarts; verify the checkpoint volume and table commit behavior for the selected format.
- Deduplicate by stable event ID and handle late observations with an explicit event-time policy.
- Keep a relational serving sink only where an API or operational consumer needs low-latency access.

#### Stage 4: Add agriculture data and business outputs

- Replace or supplement the generic producer with farm sensor events (for example soil moisture, air temperature, humidity, and rainfall) containing device and field identifiers and units.
- Add scheduled ingestion for weather, field boundaries, crop/planting records, and irrigation events. Store external source snapshots and source metadata in Bronze.
- Build Gold tables for field/hour conditions, irrigation summaries, and alert candidates. Treat irrigation recommendations as advisory outputs until validated against agronomic requirements and ground truth.

#### Stage 5: Update consumers and reduce duplicate storage

- Point dashboards and analytical jobs to Gold tables or a compatible SQL query engine.
- Keep Snowflake as an optional downstream serving warehouse if users need its managed BI performance; load curated Gold data rather than rebuilding all transformations separately.
- Keep PostgreSQL for API metadata, control-plane data, or serving needs; do not use it as the sole persistence layer for the lakehouse tables.
- Retire duplicate CSV/Parquet exports and redundant warehouse transformations only after parity checks show matching counts and business totals.

#### Stage 6: Production readiness

- Add catalog, lineage, schema change policy, data classification, access controls, lifecycle and retention policies.
- Monitor ingestion lag, rejected records, table commit failures, small-file counts, freshness, and storage/query costs.
- Test recovery, replay, idempotency, backfills, and concurrent readers/writers.
- Configure object-store versioning and backups appropriate to the chosen table format; a transaction log is not a substitute for backup or retention policy.

### Repository changes by component

| Component | Current role | Lakehouse migration |
|---|---|---|
| MinIO | Raw and processed object buckets | Store Bronze/Silver/Gold managed tables and durable checkpoints; configure lifecycle and access policies |
| Spark batch | CSV read/transform/write | Read and write selected table format; add incremental, idempotent processing |
| Spark streaming | Kafka to Parquet + PostgreSQL | Stream to transactional Bronze/Silver tables; preserve checkpoint state and event IDs |
| Airflow | Batch and warehouse scheduling | Orchestrate source ingestion, validation, table transforms, compaction/maintenance, and data-quality gates |
| Kafka | Sensor event transport | Publish agriculture observation schema with event ID, event time, device/field, measure, value, and unit |
| Snowflake / PostgreSQL | Star schema and fallback | Optional serving/warehouse destinations fed from Gold; avoid duplicating the canonical lakehouse transformations |
| BI / MLflow | Analytics and experiment tracking | Consume curated Gold tables and versioned feature datasets |
| Monitoring | Service metrics/logs | Add pipeline and table-level freshness, quality, and commit metrics |

### Migration risks and design decisions

- **Object-store compatibility:** validate the chosen table format against the exact MinIO and Spark versions; S3 compatibility alone does not guarantee every commit protocol behaves identically.
- **Format lock-in:** Delta, Iceberg, and Hudi have different metadata and engine ecosystems. Choose based on required readers/writers, not only the Spark writer.
- **Data duplication:** keeping all current PostgreSQL and Snowflake transformations unchanged may create multiple competing truths. Define Gold as canonical and document any serving copies.
- **Replay and duplicates:** Kafka and streaming retries can repeat records. Use stable event IDs and idempotent table writes/merges.
- **Agronomic validity:** sensor thresholds and irrigation logic depend on crop, soil, location, and calibration. Do not infer universal thresholds from the current generic anomaly threshold.
- **Scope and resources:** lakehouse dependencies and catalog services increase the local stack footprint. Add only what the first working end-to-end scenario needs.

### Acceptance criteria for calling the project a lakehouse

The migration is complete enough to describe the project as a lakehouse when:

1. At least one batch and one streaming dataset are persisted as managed transactional tables on MinIO.
2. Table writes support safe retries and readers do not observe partially written table states.
3. A documented Bronze-to-Silver-to-Gold transformation can be rerun and validated.
4. Table schema, ownership, source, and freshness are discoverable.
5. A consumer successfully queries curated agricultural outputs, and counts/totals reconcile with source data.
6. Checkpoints, recovery, late events, retention, and access controls have documented behavior.

Until these criteria are implemented and verified, describe the current repository as a data lake plus warehouse prototype, with a documented lakehouse migration path.
