CREATE SCHEMA IF NOT EXISTS metadata;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;
CREATE TABLE IF NOT EXISTS metadata.datasets (
  name TEXT PRIMARY KEY, version TEXT NOT NULL, raw_uri TEXT NOT NULL,
  row_count INTEGER NOT NULL, updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS metadata.quarantine (
  record_hash TEXT PRIMARY KEY, payload JSONB NOT NULL, reason TEXT NOT NULL,
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS metadata.stream_progress (
  topic TEXT NOT NULL, partition_id INTEGER NOT NULL, end_offset BIGINT NOT NULL,
  PRIMARY KEY (topic, partition_id)
);
CREATE TABLE IF NOT EXISTS silver.rice (
  dataset_version TEXT NOT NULL, province_code TEXT NOT NULL,
  province_name TEXT NOT NULL, region_code TEXT NOT NULL,
  latitude DOUBLE PRECISION, longitude DOUBLE PRECISION, year INTEGER NOT NULL,
  season TEXT NOT NULL, month_start INTEGER NOT NULL, month_end INTEGER NOT NULL,
  area DOUBLE PRECISION NOT NULL CHECK (area > 0),
  production DOUBLE PRECISION NOT NULL CHECK (production >= 0),
  yield DOUBLE PRECISION NOT NULL CHECK (yield >= 0), source_dataset TEXT NOT NULL,
  PRIMARY KEY (dataset_version, province_code, year, season)
);
CREATE TABLE IF NOT EXISTS silver.weather (
  event_id TEXT PRIMARY KEY, province_code TEXT NOT NULL,
  event_time TIMESTAMPTZ NOT NULL, mean_temperature DOUBLE PRECISION NOT NULL,
  rainfall DOUBLE PRECISION NOT NULL CHECK (rainfall >= 0),
  relative_humidity DOUBLE PRECISION NOT NULL CHECK (relative_humidity BETWEEN 0 AND 100),
  source_dataset TEXT NOT NULL, payload JSONB NOT NULL
);
CREATE TABLE IF NOT EXISTS gold.dim_province (
  province_code TEXT PRIMARY KEY, province_name TEXT NOT NULL,
  region_code TEXT NOT NULL, boundary_version TEXT NOT NULL DEFAULT 'synthetic_demo'
);
CREATE TABLE IF NOT EXISTS gold.dim_season (
  region_code TEXT NOT NULL, season TEXT NOT NULL,
  PRIMARY KEY (region_code, season)
);
CREATE TABLE IF NOT EXISTS gold.dim_year (year INTEGER PRIMARY KEY);
CREATE TABLE IF NOT EXISTS gold.production_rows (
  release_id TEXT NOT NULL,
  province_code TEXT REFERENCES gold.dim_province(province_code),
  year INTEGER REFERENCES gold.dim_year(year), region_code TEXT NOT NULL,
  season TEXT NOT NULL, area DOUBLE PRECISION NOT NULL,
  production DOUBLE PRECISION NOT NULL, yield DOUBLE PRECISION NOT NULL,
  source_dataset TEXT NOT NULL, quality_status TEXT NOT NULL, missing_reason TEXT,
  PRIMARY KEY (release_id, province_code, year, season),
  FOREIGN KEY (region_code, season) REFERENCES gold.dim_season(region_code, season)
);
CREATE TABLE IF NOT EXISTS gold.climate_rows (
  release_id TEXT NOT NULL, province_code TEXT NOT NULL, year INTEGER NOT NULL,
  season TEXT NOT NULL, rainfall DOUBLE PRECISION, mean_temperature DOUBLE PRECISION,
  relative_humidity DOUBLE PRECISION, observation_count INTEGER NOT NULL,
  source_dataset TEXT, coverage_status TEXT NOT NULL,
  PRIMARY KEY (release_id, province_code, year, season)
);
CREATE TABLE IF NOT EXISTS gold.quality_rows (
  release_id TEXT NOT NULL, source_dataset TEXT NOT NULL, province_code TEXT NOT NULL,
  year INTEGER NOT NULL, expected_seasons INTEGER NOT NULL, observed_seasons INTEGER NOT NULL,
  missing_percent DOUBLE PRECISION NOT NULL, quality_status TEXT NOT NULL,
  PRIMARY KEY (release_id, source_dataset, province_code, year)
);
CREATE TABLE IF NOT EXISTS gold.releases (
  release_id TEXT PRIMARY KEY, published_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  input_manifest JSONB NOT NULL
);
CREATE TABLE IF NOT EXISTS gold.current_release (
  singleton BOOLEAN PRIMARY KEY DEFAULT TRUE CHECK (singleton),
  release_id TEXT NOT NULL REFERENCES gold.releases(release_id)
);
CREATE OR REPLACE VIEW gold.gold_rice_production AS
  SELECT p.* FROM gold.production_rows p JOIN gold.current_release r USING (release_id);
CREATE OR REPLACE VIEW gold.gold_agroclimate_season AS
  SELECT c.* FROM gold.climate_rows c JOIN gold.current_release r USING (release_id);
CREATE OR REPLACE VIEW gold.gold_data_quality AS
  SELECT q.* FROM gold.quality_rows q JOIN gold.current_release r USING (release_id);
CREATE OR REPLACE VIEW gold.region_summary AS
  SELECT region_code, year, SUM(area) AS area, SUM(production) AS production,
         SUM(production) / NULLIF(SUM(area), 0) AS yield
  FROM gold.gold_rice_production GROUP BY region_code, year;
