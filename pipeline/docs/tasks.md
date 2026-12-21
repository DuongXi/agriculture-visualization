# Rice warehouse review and implementation plan

**Implementation in progress.** This review covers the four [notebooks](../src/notebooks/README.md), [schema reference](../src/notebooks/SCHEMAS.md), [team downloads](../dataset/Bronze/), [existing ETL](../src/etl/README.md) and [report](../docs/report/report.md). It includes Compose validation and tests against disposable PostgreSQL. The Docker stack passed the report demo and team weather checks. Live APIs and notebooks were not rerun.

**Management question** — Which provinces had lower rice yield than in the same season a year earlier, and how much rain fell during those seasons?

**Assessment** — The team can start replaying weather data now. I found no verified provincial rice area and production series by season in the supplied Bronze inventory. Historical yield comparisons depend on obtaining that series, resolving province identities and choosing a crop calendar. Keep the synthetic demonstration separate from historical releases.

See the [current report](report/report.md) for the implemented workflow and test results. The review below describes the earlier baseline and remaining work.

## Evidence and risks

| Evidence | Consequence |
|---|---|
| Notebook 01 creates synthetic rice for An Giang. Its optional API path fetches NASA POWER and Open-Meteo for one point. Steps 02–04 archive bytes, clean with pandas and write local CSVs. Gold uses NASA. | The saved results test arithmetic and file contracts. Two seasons in 2024 cannot establish a year-over-year decline. |
| The 4,680 rows in `nasa_power_weather_monthly_1995_2024.csv` cover 13 province names. All 4,680 name/year/month keys and PRECTOTCORR values match rows in `Copy of nasa_power.csv` (24,192 rows, 63 names, 1995–2026). | Archive both downloads. Select one version per observation, verify units and aggregation, and restrict published harvest years to 1995–2024. Never add the two files together. |
| Both ZIPs under `Environment/` contain 38 CSVs each with 11,019 distinct dates per file from 1994-11-01 through 2024-12-31. Open-Meteo includes precipitation_sum. The inspected NASA cache header has wetness and radiation. | Profile values and missing codes independently of date counts. Open-Meteo is a candidate for daily rainfall including the start of winter–spring 1995. The monthly NASA series starts too late for that full window. |
| The environmental CSVs cover 25 northern and 13 southern names. `Province/` includes current and legacy lists. `Events/` includes boundary changes. | Verify the Red River Delta subset and historical codes. A current coordinate or a northern location alone cannot establish membership. |
| `Season/mua_vu.xlsx` combines Mekong summer–autumn and autumn–winter. The NHESS workbook lists them separately. The first workbook overlaps November in the Mekong and June in the Red River Delta. | Match the rice source's season definitions. Preserve overlap in documented per-season windows and avoid counting the same days twice in regional time totals. |
| [Seasonal ETL](../src/etl/transform/seasonal.py) treats year as planting year and expects one fixture season. Notebook 04 uses harvest year. The schema calls production in thousand tonnes `yield`, while Spark uses `yield` for t/ha. | Explicitly map years and units before combining sources. Both mismatches can produce plausible but incorrect results. |
| [Batch](../src/etl/pipelines/batch.py) reads local rice. [Streaming](../src/etl/pipelines/streaming.py) collects Kafka microbatches on the driver and archives serialized envelopes. [Bronze storage](../src/etl/load/bronze.py) already preserves rice bytes. | Reuse the modular stack. Add a raw input contract and independent MinIO replay. Avoid collecting historical datasets on the driver. |
| Report §1 describes a sample system. §§2–6 are outlines. The schema lists 13 Silver and 11 Gold targets. | Track each table as delivered, blocked or deferred. Weather archives alone do not prove complete historical coverage. |

## Developer handoff from the second review

**Decision** — Extend the modular rice stack. The repository has enough context for offline ingestion, staging, schema work and a fixture-backed warehouse. Historical publication still depends on business definitions and source evidence. The names below are proposed where no migration exists.

### Where to read first

1. [SCHEMAS.md](../src/notebooks/SCHEMAS.md) transcribes [Material.docx](../dataset/Material.docx). Use it for field names, expected units and the 13 Silver and 11 Gold logical targets. Check the working examples in [03 Silver](../src/notebooks/03_silver.ipynb) and [04 Gold](../src/notebooks/04_gold.ipynb). Neither defines the deployed database.
2. [002_create_rice_pipeline.sql](../migrations/postgres/002_create_rice_pipeline.sql) defines the actual PostgreSQL tables and views. [003_enforce_rice_integrity.sql](../migrations/postgres/003_enforce_rice_integrity.sql) adds constraints and an index. [Schemas and metadata](../docs/methodology/schemas-and-metadata.md) describes the reference model.
3. [Migration runner](../src/postgres/migrations.py) applies 000 for the registry and explicitly lists 002 through 005. Add numbered migrations starting at 006, register each in `APPLICATION_MIGRATIONS`, and update migration tests. Editing previously applied files breaks checksum verification. Keep 001 for Airflow database setup.
4. [ETL entry points](../src/etl/pipelines/__main__.py) expose bootstrap, batch, stream, stream-health and warehouse. Follow the [DAG](../src/airflow/rice_pipeline.py), [Silver writer](../src/etl/load/silver.py), [warehouse reader](../src/etl/extract/warehouse.py) and [Gold writer](../src/etl/load/postgres.py) to trace runtime behavior.

### Repository and Docker audit

| Area | Current behavior | Work for developers |
|---|---|---|
| `src/etl/extract`, `transform`, `load`, `pipelines`, `runtime` | Batch reads a local CSV, archives it and passes in-memory rows to Spark. Stream reads Kafka text events. Warehouse fetches all weather via SQL and loops in Python. | Add source adapters, Bronze manifest reader, Spark preparation and seasonal aggregation. Keep orchestration thin. |
| `src/airflow` | Only rice_pipeline.py is mounted in the modular scheduler. Manual rice_batch → publish_warehouse. Streaming runs independently. | Add a historical DAG with an explicit input snapshot, readiness checks, validation and publish tasks. Support backfill by selected harvest years and rerun by manifest ID. |
| `src/kafka`, `src/spark`, `src/airflow` and the legacy notebook | Separate examples. The modular verifier produces synthetic Kafka messages. | Implement the real producer as a job under `src/etl`. Do not assume a legacy service feeds the rice topic. |
| `src/main.py`, `frontend/warehouse.html`, `src/bi_dashboards` | Local warehouse viewer exists outside modular Compose. | Regression-test its SQL and displayed units. Add the decline comparison and document the BI connection. |
| `src/snowflake`, `src/etl/load/snowflake.py`, `src/great_expectations` | Optional integrations, examples or stubs. | Use PostgreSQL for the report. Track external parity and production monitoring separately. Enforce quality in the publishing path. |
| `src/notebooks`, `src/tests` | Local teaching workflow and reference tests. | Share small redistributable fixtures for every adapter. Keep generated work and large downloads outside the image. |

**Compose inventory** — [deploy/compose.yaml](../deploy/compose.yaml) has 13 default services and two tools. PostgreSQL, MinIO, ZooKeeper, Kafka, Redis, Spark master and worker, streaming, Bronze worker, Airflow webserver and scheduler run continuously. Storage and Airflow initialization exit on success. The tools profile supplies pipeline-job and pipeline-check.

- Bootstrap prepares the Bronze, Silver and quarantine buckets and the rice_weather and team_raw topics. The team files are mounted read-only for ingestion. The pipeline runtime includes the Hadoop S3A connector.
- [Run the report workflow](../README.md#run-the-rice-warehouse) to verify Airflow submission, durable Kafka receipts, MinIO replay, Spark jobs and dashboard publication. The older streaming verifier uses separate synthetic inputs.
- The [Docker validation record](report/report.md#docker-validation-record) documents the separate scope of team weather and synthetic harvest results.

### Silver design and source mapping

The original reference schema had only `silver.rice` keyed by dataset_version, province_code, year and season, plus `silver.weather` keyed by event_id. MinIO holds rice Parquet with a manifest and accepted weather JSON. Keep the event table as a stream input. The following 13 logical targets may require multiple physical tables. Use typed, versioned Parquet in MinIO for Spark and expose selected relational tables to PostgreSQL consumers. Designate a single manifest as the authority for each published snapshot.

| Logical target → proposed Silver relation | One record within a source version | Input relative to dataset/Bronze and remaining work |
|---|---|---|
| Regional rice → rice (extend) | Province version × harvest year × season | Missing verified file. Preserve source area basis, production and source-reported climate separately. |
| NASA weather → weather_daily | Provider × location × local day | Notebook 01 responses or Environment cache ZIP members. Add weather_monthly for the two root NASA CSVs. Map observations to provinces explicitly. |
| Province → province_history | Source code × validity interval | Province workbooks, Compare_coordinates.csv and Events boundary chronology. Resolve aliases, splits and mergers. |
| Season → season_calendar | Region × season ID × calendar version | Season workbooks. Standardize seaon_id to season_id. Materialize dated harvest windows for joins. |
| Regional environment → environment_region | Province × period × indicator | Environment north/south provincial CSVs. Preserve annual, monthly and seasonal periods. Pivot only after uniqueness checks. |
| National environment → environment_national | Country × period × indicator | Environment/vietnam_national_series.csv. Map national units and series names. |
| Soil map → soil_polygon | Map version × gid | VNsoil GeoJSON or shapefile. Select one representation, verify CRS and province assignment. |
| Provincial economy → economy_province | Province × period × indicator | Economic/gsopxweb PX files. Resolve encoding, labels and poverty standard. |
| Exchange rates → exchange_year | Country × year | Confirm VND/USD and inflation sources, base period and missing years. |
| National economy → economy_year | Country × year × indicator | Economic FAOSTAT, FPMA and other approved series. Verify CPI and deflation basis. |
| Trade → trade_year | Country × year × commodity × indicator | Economic FAOSTAT, USDA and VFA. Keep raw market, frequency and rice product basis before annualizing. |
| Events → events | Event ID | Four Events CSVs. Deduplicate descriptions, retain provenance and normalize affected locations separately. |
| SoilGrids → soil_measurement | Province × property × depth × mask | Soilgrid TIFFs and manifest. Need province geometry and crop mask for zonal statistics. Confirm depth weighting and scaling. |

**Additional inputs** — Treat MekongSalinity as a separate candidate for a station and period table pending station geography and unit definitions. Reconcile Economic/MANIFEST.csv with the actual Vietnam trade extract and zipped VFA weekly file before automating imports. The broader [requirements](../docs/requirements.md) also discuss sensors, crop recommendations and Hadoop. This plan prioritizes the rice report and leaves those separate objectives outside its completion criteria.

**Types and controls** — Keep codes as text, dates as DATE, event timestamps as TIMESTAMPTZ, harvest years as integers and measured values as finite numbers with explicit units. Carry source ID, input hash, transformation version, run ID and quality flags. Use an unambiguous period key with a grain discriminator. Reject overlapping validity intervals and ambiguous source revisions. Test parity of Parquet and SQL counts and totals.

### Gold dimensions, facts and marts

Keep the existing PostgreSQL release model. The 11 rows below map the notebook targets to warehouse objects. Physical tables hold history. Current-release views serve consumers. Retain the existing year dimension and quality facts in addition to the 11 targets.

| Business target | Object and status | Grain and measures |
|---|---|---|
| Province | Extend gold.dim_province | One dated province version with surrogate key, source code, name, region, coordinates, valid_from, valid_to and active flag. |
| Season | Extend gold.dim_season | Region × season × calendar version. Include label, planting and harvest months, window bounds and cross-year rule. |
| Rice production | gold.production_rows → gold.gold_rice_production exists | Release × province version × harvest year × season version. Area ha, production t and yield t/ha. Expose kha, kt and quintals/ha as named conversions. Define the extreme flag before use. |
| Regional environment | Proposed gold.environment_rows | Release × province version × period. Aggregate each indicator according to its unit. Keep seasonal, monthly and annual filters explicit. |
| Seasonal climate | gold.climate_rows → gold.gold_agroclimate_season exists | Same keys as production. Rainfall total and daily rate, temperature mean and extremes, humidity and per-metric coverage. Sunshine hours need their own source. |
| National economics | Proposed gold.economic_year_rows → gold.gold_economic_year | Release × year. Prices, CPI, exchange rate, input cost ratios and exports. |
| Provincial economics | Proposed gold.economic_province_year_rows → gold.gold_economic_province_year | Release × province version × year. Income, poverty, GRDP and derived rice revenue with documented price basis. |
| Event coverage | Proposed gold.event_coverage bridge | Release × event × affected geography × effective interval. Use existence checks for filtering to prevent duplicate production totals. |
| Event descriptions | Proposed gold.dim_events | One canonical event ID per definition version with name, domain and impacts. |
| SoilGrids | Proposed gold.soil_profile | Province version × soil snapshot. Pivot approved property, mask and depth measures for BI. |
| Soil map | Proposed gold.soil_map | Map snapshot × polygon ID with soil type and centroid. Use a weighted bridge for polygons spanning provinces if required. |

- `gold.dim_year` already holds calendar years. Use it for harvest year and annual facts. Resolve versioned province and season keys before loading facts. Preserve historical labels on rerun.
- `gold.quality_rows` → `gold.gold_data_quality` tracks release, source, province and year. Derive expected seasons from the calendar and eligible roster, including missing harvests. `gold.region_summary` already computes weighted annual yield. Add a regional season view and a province decline view with prior-year and coverage fields.
- `gold.releases` and `gold.current_release` control visibility. Extend the manifest to pin weather, geography, calendars, selected revisions and transformation version. Stage and validate all rows before switching the pointer. Retain old views and column units for [src/main.py](../src/main.py).
- Join production and climate on the full fact key including release. Compare the same season at year minus one within the same release only where geography and calendar are comparable. Never sum annual economics repeated across seasons. Keep multi-event and polygon joins outside the production aggregation.

### Critical implementation dependencies

1. **Remove fixture coupling through explicit source contracts.** [Rice normalization](../src/etl/transform/rice.py) rejects non-synthetic sources. Silver hardcodes synthetic metadata and the Gold loader stamps synthetic quality. Preserve fixture behavior in a separate mode. Add tests that real-mode inputs cannot mix with fixtures.
2. **Support incomplete measurements.** [Weather validation](../src/etl/transform/weather.py), silver.weather and 003 require temperature, rainfall and humidity together for observed events. A rainfall-only daily observation needs its own Silver contract and revised Gold checks. Test that valid rain survives missing humidity. Existing climate rows require matching production, so weather-only runs must be able to stop successfully in Silver.
3. **Scale the historical path.** The rice writer caps export at 100,000 rows and calls toPandas. Each 38-file cache contains 418,722 dated rows. Avoid reusing the rice export or SQL fetch-all loop for daily history. Partition Spark work by source and year, deduplicate before joining, and stage bounded fact aggregates for SQL publication.
4. **Prove each handoff.** First land a real team file and verify its hash. Then reconcile a Silver partition against the file. Next publish a two-year fixture through dimensions, facts and views. Finally rerun with verified harvest data, compare a source row by hand, and confirm rollback leaves the previous view results intact.


## Work in dependency order

**5 of 20 main tasks complete.** The checkpoints below record verified parts of larger tasks separately. The demonstration and historical release remain open.

### 1. Establish the input contracts

- [x] Registered in [team inventory](../dataset/team_inventory.csv) via `python -m etl.extract.team`. Register each team download with owner, provider, original URL or manual provenance, permission, retrieval date, update method, format, units, grain, coverage and checksum. Record unknowns. Treat `dataset/Bronze/` as read-only input.
- [ ] Obtain a verified rice file or provider export for both deltas with province, region, harvest year, season, planted or harvested area basis, area unit, production unit and revision. Check a known harvest against the provider. Keep unmatched seasons explicit.
- [ ] Approve a dated province crosswalk and regional calendar. Document source codes, aliases, effective dates, mergers, season windows and any aggregation of split harvests. Reject ambiguous matches.
- [ ] Map all schema targets to source files and owners. Prioritize province, season, rice and weather. Inventory Economic, Events, MekongSalinity, Soilgrid and VNsoil separately with their native grains and dependencies before adding enrichment joins.

### 2. Collect once and replay through Kafka and MinIO

- [x] Extend Python under `src/etl/extract/` and `src/etl/pipelines/`. Default to offline import of selected team files. Support additions and revisions without modifying originals. Keep fixtures opt-in for demonstrations.
- [ ] Provide a small optional API run for one province and date range using notebook 01's NASA POWER daily point and Open-Meteo archive requests. Capture coordinates, parameter names, date bounds, time convention, units and response status. Use bounded retries and timeouts. Archive error evidence separately. Test with recorded responses.
- [x] Publish small raw responses through Kafka with source ID, version, filename, retrieval time, byte size and SHA-256. For large team archives, send a manifest referencing a shared read-only, versioned file. Verify availability and hash before accepting it. Retain referenced files until ingestion succeeds.
- [ ] Have the consumer persist exact bytes and a manifest under a content-addressed MinIO Bronze key. Record topic, partition and offset. Verify the stored hash before acknowledging success. Quarantine malformed inputs with reasons. Test restart after upload and before checkpoint, repeat delivery, changed bytes under the same name and missing references.
- [x] Demonstrate an offline rebuild from a selected MinIO manifest with the API and original download folder unavailable.

### 3. Build Silver with PySpark

- [ ] Add format-specific readers for the selected CSV, ZIP members, XLSX references and API JSON. Preserve original files in Bronze. Use explicit Spark schemas and distributed transformations under `src/etl/transform/`. Publish versioned Silver Parquet, lineage and reject counts via `src/etl/load/`.
- [x] Normalize rice to hectares and tonnes. Multiply thousand-unit inputs by 1,000 once. Require positive area and nonnegative production. Derive t/ha as tonnes divided by hectares and quintals/ha as ten times t/ha.
- [ ] Keep daily and monthly weather separate. Resolve revisions per provider, location, date or month, and variable. Validate time zone, fill values, ranges and precipitation semantics. Select a documented primary source for each metric. Preserve gaps as nulls and never expand monthly observations into invented daily rows.
- [ ] Reconcile parsed rows to accepted, duplicate, superseded and rejected counts. Record source version and reason for every exception. Block publication on unresolved required keys or conflicting facts.

### 4. Publish and verify Gold

- [ ] Use Spark to join dated province and season dimensions to Silver. Build `gold_rice_production` and `gold_agroclimate_season` at one row per province, harvest year and season per release. For s1 harvest 2024 under the notebook calendar, include November 2023 through March 2024.
- [ ] Sum verified daily precipitation in mm, average valid daily temperature and humidity, and expose valid versus expected days per metric. Flag partial and missing windows. Keep harvests with missing weather. Check join cardinality and reconcile totals before transactional PostgreSQL publication via the existing warehouse loader and migrations.
- [x] Verified in [Python](../src/etl/transform/harvest.py) and the [Gold comparison view](../migrations/postgres/005_historical_gold.sql). Compare only the same province and season in consecutive years with comparable boundaries and units. Return both yields, difference, rainfall, coverage and release ID. Flag gaps. Calculate regional yield from summed production divided by summed area.
- [x] Add tests under `src/tests/`. Reproduce saved synthetic s1/s2 values of 6 and 5 t/ha and 304 and 488 mm at 2 mm/day. Add a two-year decline, missing prior year, leap day, boundary change, duplicates, invalid area, missing rain and failed publication. Verify the prior release remains readable after failure.

### 5. Document and demonstrate

- [ ] Update the root [README](../README.md) with prerequisites, environment template, read-only mounts, build, service readiness, offline import, optional API refresh, replay, SQL checks, logs and shutdown. Document a tested `docker run` invocation for the Python job on the Compose network. Use [deploy/compose.yaml](../deploy/compose.yaml) for dependencies. Validate `make deploy-config`, `make deploy-core`, `make deploy-verify` and `make deploy-down`. Extend verification beyond the existing fixture.
- [ ] Complete [report.md](../docs/report/report.md) after validation. Update §1 diagram and status, §2 provider inventory and measured gaps, §3 ingestion and recovery, §4 keys, units, mappings and release reconciliation, §5 mart definitions and refresh checks, and §6 a reproducible comparison with limitations. Label proposed BI work and synthetic examples. Avoid attributing yield changes to rainfall alone.
- [ ] Attach run identifiers, source hashes, row counts, rejects, coverage, test results and a sample query result to the report. Verify a clean run and unchanged replay produce identical business rows. Show a revised input creates a traceable release.

**Completion rule** — Close the demonstration when the documented Docker run, replay and synthetic checks pass. Close the historical analysis only when verified rice and weather overlap for comparable consecutive harvests and the report identifies actual coverage and remaining gaps. Keep unchecked items open until evidence is available.

## Implementation checkpoints

- [x] Applied historical Silver and Gold migrations 004 and 005 on disposable PostgreSQL 16. Verified migration replay and continued access to the previously published release after upgrade.
- [x] Verified the SQL comparison with synthetic harvests. Yield fell from 6 to 5 t/ha. The first year had no decline flag. Rainfall remained available with missing temperature and humidity.
- [x] Verified that overlapping province versions, duplicate environment rows and inconsistent coverage fail database constraints.
- [x] Reran the suite with disposable PostgreSQL 16. [**79 passed, 15 skipped**](../docs/report/pytest-results.txt). Skipped container checks remain unverified.

- [x] Generated the 106-file inventory and recorded unknown metadata. See [inventory](../dataset/team_inventory.csv).
- [x] Verified local Bronze replay after removing the original test file, changed bytes, repeat delivery and corruption.
- [x] Reconciled 4,680 monthly and 418,722 daily keys in Spark with no rejected rows. Both Open-Meteo header variants are handled.
- [x] Added optional point capture with bounded retries and separate error evidence. Mocked provider responses passed. Recorded live response validation remains open.
- [x] Verified the synthetic calendar, weighted yield, missing day, boundary and prior-year cases. Existing disposable PostgreSQL rollback test passed.
- [x] Validated make deploy-config with the read-only input mount.
- [x] Started the isolated modular stack using a digest-pinned MinIO image. Both [Airflow checks](report/runs.json) passed. Replayed Bronze from a separate container without input mounts.
- [x] Verified the historical publisher with a disposable PostgreSQL 15.10 instance. The final repository test run passed 90 tests. Seven legacy tests reference missing modules. The Power BI SQL query returned three demo harvests.
- [ ] Validate live API responses, reviewed historical files, historical boundary geometry and a Power BI Desktop refresh.
- [ ] Finish the remaining unchecked contracts, readers, revision selection, dated Spark joins, SQL publication and report evidence before historical release.
