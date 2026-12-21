# Rice warehouse operations guide

[Quick start](../../README.md#usage)

## Choose a workflow

| Airflow DAG | How to start it | Last stage | What to expect |
|---|---|---|---|
| `rice_demo` | `bash scripts/stack.sh run --rm --no-deps pipeline-check python -m e2e.medallion demo` after startup | Gold | Verified with three synthetic harvests and six weather observations. Start here. |
| `rice_team` | `make rice-team` with the team downloads | Silver | Verified with 4,680 NASA monthly and 418,722 Open-Meteo daily records. The current Gold release stays unchanged. |
| `rice_api` | Trigger in Airflow with a point and dates | Bronze | Archives provider JSON. Tests used mock responses. |
| `rice_approved` | Trigger in Airflow with reviewed CSVs | Gold | Publishes historical results when the required inputs are available. |

## Read the Gold views

The [warehouse migrations](../../migrations/postgres/) define the dimensions, facts and current-release views. Use the same release, province, harvest year and season when joining production and climate records.

| PostgreSQL view | Question it answers |
|---|---|
| `gold.gold_rice_production` | How many hectares and tonnes were recorded, and what was the yield in tonnes per hectare? |
| `gold.gold_agroclimate_season` | How much rain was observed, and how many days have valid weather measurements? |
| `gold.province_yield_decline` | Did yield fall from the previous year under comparable boundaries, calendar and area basis? |
| `gold.region_season_summary` | What was the regional yield when total tonnes are divided by total hectares? |
| `gold.gold_data_quality` | How many expected seasons are missing for each province and year? |

## Run the rice warehouse

For a first run, use the [bundled demo inputs](../../src/tests/fixtures/rice_pipeline/approved/). You can run the entire demo without team downloads or provider credentials.

### 1. Start the stack and run the demo

The quick start works without GNU Make. Some optional workflows below use Make shortcuts. Use Bash and a running Docker Engine with Docker Compose v2.20.0 or newer for Compose `include` support. Run these commands from the project root, where `Makefile` and `deploy/` are located. The first build needs internet access. Docker provides Python, Java, Spark and the database clients.

```bash
docker info >/dev/null
docker compose version
bash scripts/stack.sh config --quiet
bash scripts/stack.sh up -d --build --wait --wait-timeout 300
bash scripts/stack.sh ps -a
bash scripts/stack.sh run --rm --no-deps pipeline-check python -m e2e.medallion demo
```

- **Configuration.** [scripts/stack.sh](../../scripts/stack.sh) uses [deploy/compose.yaml](../../deploy/compose.yaml) and falls back to [deploy/.env.example](../../deploy/.env.example) when `deploy/.env` is absent. To customize credentials or ports, copy the example to `deploy/.env` before the first start. Keep `WAREHOUSE_TARGET=postgres`. Use the example credentials only for private local development.
- **Startup.** The Compose up command builds the runtime, starts dependencies and waits for readiness. The `storage-init` and `airflow-init` containers should exit with code 0. The other 10 services should remain running. Starting the stack alone does not publish a report.
- **Execution.** The demo command unpauses and triggers the [rice_demo DAG](../../src/airflow/dags/rice_medallion.py), waits for `submit → bronze → silver → gold`, then checks Kafka delivery metadata, MinIO objects and PostgreSQL results. There is no need to start a producer or consumer manually.

### 2. Verify the result

Look for **`"status": "PASS"`** with a run ID and release hash. The demo reads three harvests and six daily observations. Inspect the current release directly inside PostgreSQL.

```bash
bash scripts/stack.sh exec -T postgres sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
SELECT count(*) AS harvests, sum(production) AS tonnes
FROM gold.gold_rice_production;

SELECT province_code, year, season, prior_yield_t_ha, yield_t_ha,
       difference_t_ha, rainfall_mm, rainfall_days, expected_days
FROM gold.province_yield_decline
WHERE decline IS TRUE;
SQL
```

Expect **3 harvests totaling 17,000 tonnes** and one decline.

| Province | Year | Season | Prior t/ha | Current t/ha | Change t/ha | Observed rain | Valid days |
|---|---:|---|---:|---:|---:|---:|---:|
| DEMO_AG | 2024 | s1 | 7 | 6 | −1 | 11 mm | 3 of 152 |

Only three days have rainfall observations. The 11 mm figure measures those days alone. This example demonstrates incomplete coverage and cannot support a historical conclusion.

| Service | Default address | What to inspect |
|---|---|---|
| Airflow | [localhost:8080](http://localhost:8080) | Open `rice_demo` and inspect each task log. Sign in with `AIRFLOW_ADMIN_USER` and `AIRFLOW_ADMIN_PASSWORD`. |
| MinIO | [localhost:9001](http://localhost:9001) | Check `bronze/raw/`, `bronze/receipts/`, `silver/runs/demo/` and `silver/warehouse/`. Use `MINIO_ROOT_USER` and `MINIO_ROOT_PASSWORD`. |
| Spark | [localhost:8081](http://localhost:8081) | Look for the registered worker and the `RiceSilver` and `RiceGold` applications. |
| PostgreSQL | `127.0.0.1:5433` | Connect to database `rice` with `POSTGRES_USER` and `POSTGRES_PASSWORD`. |

### 3. View the dashboard

**Power BI Desktop.** Follow the [Power BI setup](../../docs/report/powerbi/README.md) and paste [RiceSeasons.pq](../../docs/report/powerbi/RiceSeasons.pq) into a blank query. Set the database credentials inside Power BI and refresh after publication. The SQL was checked against PostgreSQL. Power BI Desktop rendering is unverified.

**Optional browser dashboard.** With Python 3.11 available on the host, run this in another terminal from the project root.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install psycopg2-binary==2.9.9
python src/main.py
```

Open [localhost:8000](http://localhost:8000). If you changed `POSTGRES_EXPOSE_PORT`, pass the matching port to the host process, for example `POSTGRES_PORT=15433 python src/main.py`. Press Ctrl+C to stop the dashboard.

### 4. Run other inputs

Keep the stack running. Choose the workflow for the data you have. These workflows are independent of the first demo.

#### Team weather downloads → Silver

```bash
test -r dataset/Bronze/nasa_power_weather_monthly_1995_2024.csv &&
test -r dataset/Bronze/Environment/cache_open_meteo_backup.zip &&
bash scripts/stack.sh run --rm --no-deps pipeline-check python -m e2e.medallion team
```

If either file is missing, place the team download at the exact path shown. Keep both files unchanged through Bronze ingestion. The worker reads them from a read-only mount. The [verified run](../../docs/report/runs.json) accepted 4,680 NASA monthly rows and 418,722 Open-Meteo daily rows. Check `silver/runs/team/` in MinIO. The team DAG stops at provisional Silver and leaves the current Gold release unchanged. For recurring imports, set `RICE_TEAM_SCHEDULE` in `deploy/.env`, rerun `bash scripts/stack.sh up -d --build --wait --wait-timeout 300` and unpause `rice_team`.

#### Optional weather API → Bronze

In Airflow, unpause `rice_api`, choose **Trigger DAG w/ config** and supply a point and a range of 1–31 days.

```json
{"point":{"province":"An Giang","latitude":10.38,"longitude":105.43,"start":"2024-01-01","end":"2024-01-03"}}
```

The API workflow requires outbound internet access. It archives NASA POWER and Open-Meteo JSON in Bronze. Live provider responses still need validation.

#### Reviewed harvests and daily weather → Gold

Use this workflow only after verifying source units, historical boundaries and crop calendars. Supply both files with the same headers and column order as the [CSV examples](../../src/tests/fixtures/rice_pipeline/approved/).

- `dataset/Bronze/approved/harvest.csv` needs one row per province, harvest year and season. Include the area basis, hectares, tonnes, expected season count, boundary version, calendar version and inclusive harvest window. Province validity ends on the first excluded day.
- `dataset/Bronze/approved/daily.csv` needs one row per province, boundary version and local day. Use mm, °C and percent. Leave missing measurements blank. Reserve `DEMO_` codes for synthetic data.

Unpause and trigger `rice_approved` in Airflow. A successful run selects the new Gold release. Repeat the SQL checks in step 2 using the expected totals for the reviewed files. The demo cannot replace an approved release. Verified 1995–2024 harvest files are still required for historical analysis.

### 5. Replay from MinIO

After a successful demo, run this from the same project root. The temporary container mounts only the source code. It reads the latest demo manifest, verifies the Bronze payloads and recomputes the harvest totals without mounting either input CSV.

```bash
env_file="${PIPELINE_ENV_FILE:-deploy/.env}"
if [ ! -f "$env_file" ]; then env_file=deploy/.env.example; fi
mounts=(-v "$PWD/src/main.py:/opt/pipeline/src/main.py:ro")
for package in etl ingestion kafka postgres quality spark storage e2e; do
  mounts+=(-v "$PWD/src/$package:/opt/pipeline/src/$package:ro")
done
docker run --rm --network "${COMPOSE_PROJECT_NAME:-e2e-rice}_pipeline" \
  --env-file "$env_file" -e MINIO_ENDPOINT=http://minio:9000 \
  -e PYTHONPATH=/opt/pipeline/src:/opt/pipeline "${mounts[@]}" \
  --entrypoint python e2e-rice-runtime:local -m e2e.replay
```

Expect `Verified replay from MinIO without original files` followed by the release hash. To repeat the full workflow through PostgreSQL, run `bash scripts/stack.sh run --rm --no-deps pipeline-check python -m e2e.medallion demo` again. Unchanged demo inputs reuse the release.

### 6. Troubleshoot and stop

```bash
bash scripts/stack.sh ps -a
bash scripts/stack.sh logs --tail 80 storage-init airflow-init bronze-worker airflow-scheduler spark-worker
```

| Symptom | Action |
|---|---|
| Compose rejects `include` | Check `docker compose version` and update the Compose plugin. |
| Port already in use | Change `AIRFLOW_PORT`, `SPARK_UI_PORT`, `MINIO_CONSOLE_PORT` or `POSTGRES_EXPOSE_PORT` in `deploy/.env`, then rerun `bash scripts/stack.sh up -d --build --wait --wait-timeout 300`. |
| MinIO image pull denied | Set `MINIO_IMAGE` to an accessible compatible image in `deploy/.env`, then rerun `bash scripts/stack.sh up -d --build --wait --wait-timeout 300`. The verified run used a cached image pinned by digest. |
| Bronze task fails | Check the worker logs and MinIO quarantine bucket. Correct missing or changed inputs and trigger a fresh run. |
| No Gold records | Check the Airflow Gold task and the selected DAG. Only `rice_demo` and `rice_approved` in the report workflow publish Gold. |

Stop the stack while retaining its data volumes.

```bash
bash scripts/stack.sh --profile '*' down
```

Run `bash scripts/stack.sh up -d --build --wait --wait-timeout 300` to start it again. The older `make deploy-verify` command checks a separate streaming fixture and can select a different synthetic release.

## Further reading

- [ETL source guide](../../src/etl/README.md) and [schema reference](../../src/notebooks/SCHEMAS.md)
- [Management report](../../docs/report/report.md), [recorded runs](../../docs/report/runs.json) and [presentation](../../docs/methodology/PRESENTATION_STORY.md)
- [Archived order and sensor platform](../../docs/deployment/legacy-platform.md) uses a separate Compose file and may compete for the same ports.

<details>
<summary>Optional local weather replay without Docker</summary>

Use Python 3.11, the project requirements, PySpark 3.5.3 and JDK 17. From the repository root, activate the environment and set JAVA_HOME to the JDK directory. The default import reads the smaller NASA monthly CSV. Each import prints a manifest key. Replay needs only the object store and that key.

```bash
export PYTHONPATH=src
python -m etl.extract.team > /tmp/team-inventory.csv
key=$(python -m etl.pipelines.team import)
python -m etl.pipelines.team replay "$key"
daily=$(python -m etl.pipelines.team import Environment/cache_open_meteo_backup.zip --source open-cache)
python -m etl.pipelines.team replay "$daily"
python -m pytest src/tests/test_team.py
```

Local objects go to `work/bronze` and year-partitioned Parquet to `work/silver/v1/<manifest-key-hash>`. Supply a fresh `--output` directory when repeating a replay. Set `--version` on revised imports. The driver stages individual ZIP members locally. Use this path for the selected trusted downloads only. The two NASA exports overlap. Only the smaller schema is enabled for replay.

An optional online request archives JSON for up to 31 days. It does not publish weather facts.

```bash
python -m etl.pipelines.team refresh "An Giang" --point 10.38 105.43 2024-01-01 2024-01-03
```

Use `make rice-team` for the integrated path. The Compose worker already consumes `team_raw`. Keep files unchanged until the Bronze task succeeds. Inspect the quarantine bucket for rejected messages and resubmit corrected sources. Storage failures leave the offset uncommitted. See [validation notes](../../docs/report/report.md).

</details>
