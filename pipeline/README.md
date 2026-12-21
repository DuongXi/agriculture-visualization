# Rice Data Warehouse

Compare rice yields across seasons in the Mekong and Red River deltas and see how much rainfall was recorded when yields fell. The pipeline combines harvest and weather data in PostgreSQL for analysis in Power BI or a local browser dashboard.

[![Rice production data flows through Kafka, MinIO and Spark to PostgreSQL and a dashboard. Airflow orchestrates the pipeline.](docs/assets/architecture-simple.png)](docs/assets/architecture-simple.png)

## Prerequisites and installation

Install Git, Bash and Docker with Compose v2.20 or newer. Start Docker before running the commands below. The first build needs internet access. Docker provides Python, Java and Spark for the demo.

Clone the repository, or skip this step if you already have a local copy.

```bash
git clone https://github.com/luan-hillne/agricultural-end-to-end.git
cd agricultural-end-to-end
```

From the project root, use the [Docker Compose wrapper](scripts/stack.sh) to validate the configuration and start the services. GNU Make is optional.

```bash
bash scripts/stack.sh config --quiet
bash scripts/stack.sh up -d --build --wait --wait-timeout 300
```

The default stack runs ten services and two setup jobs using six images. The separate weather streaming worker is optional. Start it with `bash scripts/stack.sh --profile streaming up -d --wait streaming`. See [Docker services](docs/deployment/docker-services.md) for the full list.

The stack uses [example settings](deploy/.env.example) for local development. To change ports or credentials, copy that file to `deploy/.env` and edit it before the first start.

<a id="run-the-rice-warehouse"></a>

## Usage

Run the pipeline with the [bundled synthetic data](src/tests/fixtures/rice_pipeline/approved/). No API keys or external datasets are required.

```bash
bash scripts/stack.sh run --rm --no-deps pipeline-check python -m e2e.medallion demo
```

Look for **`"status": "PASS"`**. The demo publishes three harvests totaling 17,000 tonnes. In the sample, yield falls from 7 to 6 tonnes per hectare. Rainfall was recorded on only 3 of 152 days, so the observed 11 mm is a partial total.

- **Inspect Kafka** with `bash scripts/stack.sh up -d kafka-ui`. Open [Kafka UI](http://127.0.0.1:8082) and select **rice → Topics → team_raw → Messages**.
- **Follow the run** in [Airflow](http://localhost:8080) under `rice_demo`. Sign in with `AIRFLOW_ADMIN_USER` and `AIRFLOW_ADMIN_PASSWORD` from your settings.
- **Explore the results** with the [Power BI setup](docs/report/powerbi/README.md) or the [browser dashboard](docs/deployment/rice-warehouse.md#3-view-the-dashboard).
- **Try other inputs** using the [weather and historical data guide](docs/deployment/rice-warehouse.md#4-run-other-inputs). Historical analysis for 1995–2024 requires reviewed harvests, province boundaries and crop calendars.

### Check the team's weather downloads

Airflow sends file metadata to Kafka (`team_raw`). The Bronze worker reads the two weather downloads from the read-only `dataset/Bronze/` mount and stores their original bytes in MinIO. Spark reads those objects and writes Silver Parquet files.

```bash
bash scripts/stack.sh run --rm --no-deps pipeline-check python -m e2e.medallion team
```

A pass verifies delivery and Silver output for the NASA monthly CSV and Open-Meteo ZIP. The `rice_team` DAG leaves PostgreSQL Gold unchanged. After the demo, the dashboard still shows synthetic results. Historical Gold requires [reviewed harvest and daily weather files](docs/deployment/rice-warehouse.md#reviewed-harvests-and-daily-weather--gold).

### Optional browser dashboard

Keep Docker running. With Python 3.11 installed locally, run these commands from the project root. The dashboard has a built-in HTTP server and needs no Uvicorn.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install psycopg2-binary==2.9.9
python src/main.py
```

Open [localhost:8000](http://localhost:8000). Press Ctrl+C to stop the dashboard.

### Stop the services and keep the stored data

```bash
bash scripts/stack.sh --profile '*' down
```

## Project layout and links

| Path | What you’ll find |
| --- | --- |
| [deploy/](deploy/) | Docker Compose services and settings |
| [src/main.py](src/main.py) | Dashboard, shared connections, storage setup and Airflow initialization |
| [src/airflow/dags/](src/airflow/dags/) | Pipeline schedules and tasks |
| [src/kafka/](src/kafka/) | [Topic creation](src/kafka/topics.py), [producer](src/kafka/producer.py) and [consumer](src/kafka/consumer.py) for `team_raw`. [Broker configuration](deploy/services/kafka.yaml) |
| [src/storage/](src/storage/) | MinIO objects and Bronze receipts |
| [src/spark/silver.py](src/spark/silver.py) | Validate Bronze inputs and write Silver datasets |
| [src/spark/gold.py](src/spark/gold.py) | Read Silver datasets and publish Gold through `publish()` |
| [src/spark/seasonal.py](src/spark/seasonal.py) | Seasonal harvest and weather aggregation |
| [src/postgres/publisher.py](src/postgres/publisher.py) | `publish_release()` writes Gold rows and selects the current PostgreSQL release |
| [migrations/postgres/](migrations/postgres/) | [Gold tables](migrations/postgres/002_create_rice_pipeline.sql) and [reporting views](migrations/postgres/005_historical_gold.sql) |
| [src/e2e/](src/e2e/) | End-to-end checks for deployed services, published results and replay |
| [src/tests/](src/tests/) | Tests and sample inputs |

**Where Gold data lives.** By default, PostgreSQL stores the `gold` schema in the `rice` database. The [PostgreSQL service](deploy/services/postgres.yaml) uses the Docker volume `postgres_data` to persist it.

[Architecture](docs/methodology/ARCHITECTURE.md) · [Operations and troubleshooting](docs/deployment/rice-warehouse.md) · [Management report](docs/report/report.md) · [Recorded runs](docs/report/runs.json)

<a id="contributing"></a>

To contribute, open a pull request from a feature branch.

<a id="license"></a>

Licensed under the [MIT License](https://opensource.org/licenses/MIT).
