-- Applied once by etl.load.migrations, after 003. PostgreSQL 15+.
-- Each snapshot identifies one immutable source revision and transformation.
CREATE EXTENSION IF NOT EXISTS btree_gist;
CREATE DOMAIN silver.measure AS double precision
  CHECK (VALUE > '-Infinity'::float8 AND VALUE < 'Infinity'::float8);
CREATE DOMAIN silver.percent AS silver.measure CHECK (VALUE BETWEEN 0 AND 100);
CREATE DOMAIN silver.month_number AS smallint CHECK (VALUE BETWEEN 1 AND 12);

CREATE TABLE metadata.source_snapshot (
  snapshot_id text PRIMARY KEY,
  source_dataset text NOT NULL,
  source_version text NOT NULL,
  sha256 text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
  raw_uri text NOT NULL,
  transform_version text NOT NULL,
  run_id text NOT NULL,
  quality_status text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (source_dataset, source_version, transform_version)
);

-- Validity is [valid_from, valid_to). Different source revisions may overlap.
CREATE TABLE silver.province_history (
  province_key bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  snapshot_id text NOT NULL REFERENCES metadata.source_snapshot,
  province_code text NOT NULL,
  province_name text NOT NULL,
  region_code text NOT NULL,
  boundary_version text NOT NULL,
  latitude silver.measure CHECK (latitude BETWEEN -90 AND 90),
  longitude silver.measure CHECK (longitude BETWEEN -180 AND 180),
  valid_from date NOT NULL,
  valid_to date CHECK (valid_to > valid_from),
  UNIQUE (province_key, province_code, region_code),
  UNIQUE (province_key, region_code),
  EXCLUDE USING gist (snapshot_id WITH =, province_code WITH =,
                      daterange(valid_from, valid_to, '[)') WITH &&)
);

CREATE TABLE silver.season_calendar (
  calendar_key bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  snapshot_id text NOT NULL REFERENCES metadata.source_snapshot,
  calendar_version text NOT NULL,
  region_code text NOT NULL,
  season_id text NOT NULL,
  season_name text NOT NULL,
  month_plant silver.month_number NOT NULL,
  month_harvest silver.month_number NOT NULL,
  window_start_month silver.month_number NOT NULL,
  window_end_month silver.month_number NOT NULL,
  crosses_year boolean GENERATED ALWAYS AS (window_start_month > window_end_month) STORED,
  UNIQUE (snapshot_id, calendar_version, region_code, season_id),
  UNIQUE (calendar_key, region_code, season_id),
  UNIQUE (calendar_key, region_code)
);

CREATE TABLE silver.harvest_window (
  calendar_key bigint REFERENCES silver.season_calendar,
  harvest_year integer CHECK (harvest_year BETWEEN 1 AND 9999),
  start_date date NOT NULL,
  end_date date NOT NULL,
  PRIMARY KEY (calendar_key, harvest_year),
  CHECK (start_date <= end_date AND extract(year FROM end_date) = harvest_year
         AND extract(year FROM start_date) >= harvest_year - 1)
);

-- Legacy fixtures keep all new keys null. Historical loads resolve all three.
ALTER TABLE silver.rice
  ADD COLUMN snapshot_id text REFERENCES metadata.source_snapshot,
  ADD COLUMN province_key bigint,
  ADD COLUMN calendar_key bigint,
  ADD COLUMN area_basis text CHECK (area_basis IN ('planted','harvested')),
  ADD COLUMN sunshine_hours silver.measure CHECK (sunshine_hours >= 0),
  ADD COLUMN rainfall_mm silver.measure CHECK (rainfall_mm >= 0),
  ADD COLUMN rh_pct silver.percent,
  ADD COLUMN t2m_mean_c silver.measure,
  ADD CHECK (num_nonnulls(snapshot_id, province_key, calendar_key, area_basis) IN (0,4)),
  ADD FOREIGN KEY (province_key, province_code, region_code)
    REFERENCES silver.province_history (province_key, province_code, region_code),
  ADD FOREIGN KEY (calendar_key, region_code, season)
    REFERENCES silver.season_calendar (calendar_key, region_code, season_id),
  ADD FOREIGN KEY (calendar_key, year) REFERENCES silver.harvest_window;

-- Daily totals and monthly totals have separate keys. Only verified values
-- belong in rainfall_mm. Keep the original precipitation text for audit.
CREATE TABLE silver.weather_daily (
  snapshot_id text REFERENCES metadata.source_snapshot,
  location_id text,
  period date,
  province_key bigint NOT NULL REFERENCES silver.province_history,
  latitude silver.measure CHECK (latitude BETWEEN -90 AND 90),
  longitude silver.measure CHECK (longitude BETWEEN -180 AND 180),
  original_precipitation text,
  rainfall_mm silver.measure CHECK (rainfall_mm >= 0),
  t2m_mean_c silver.measure,
  t2m_min_c silver.measure,
  t2m_max_c silver.measure,
  rh_pct silver.percent,
  solar_irradiance_mj_m2 silver.measure,
  root_zone_soil_wetness silver.measure,
  quality_status text NOT NULL,
  PRIMARY KEY (snapshot_id, location_id, period),
  CHECK (t2m_min_c <= t2m_max_c)
);
CREATE INDEX weather_daily_province_period ON silver.weather_daily (province_key, period);

CREATE TABLE silver.weather_monthly (
  snapshot_id text REFERENCES metadata.source_snapshot,
  location_id text,
  period date CHECK (extract(day FROM period) = 1),
  province_key bigint NOT NULL REFERENCES silver.province_history,
  latitude silver.measure CHECK (latitude BETWEEN -90 AND 90),
  longitude silver.measure CHECK (longitude BETWEEN -180 AND 180),
  original_precipitation text,
  rainfall_mm silver.measure CHECK (rainfall_mm >= 0),
  t2m_mean_c silver.measure,
  t2m_min_c silver.measure,
  t2m_max_c silver.measure,
  rh_pct silver.percent,
  solar_irradiance_mj_m2 silver.measure,
  root_zone_soil_wetness silver.measure,
  quality_status text NOT NULL,
  PRIMARY KEY (snapshot_id, location_id, period),
  CHECK (t2m_min_c <= t2m_max_c)
);
CREATE INDEX weather_monthly_province_period ON silver.weather_monthly (province_key, period);

-- Long-form indicator tables retain source units and explicit missing values.
-- NULLS NOT DISTINCT prevents duplicate annual rows with a null month.
CREATE TABLE silver.environment_region (
  snapshot_id text NOT NULL REFERENCES metadata.source_snapshot,
  province_key bigint NOT NULL REFERENCES silver.province_history,
  year integer NOT NULL CHECK (year BETWEEN 1 AND 9999),
  period_grain text NOT NULL,
  month silver.month_number,
  calendar_key bigint REFERENCES silver.season_calendar,
  indicator text NOT NULL,
  value silver.measure,
  unit text NOT NULL,
  data_status text NOT NULL,
  missing_reason text,
  note text,
  CHECK (value IS NOT NULL OR missing_reason IS NOT NULL),
  CHECK ((period_grain = 'annual' AND month IS NULL AND calendar_key IS NULL)
      OR (period_grain = 'monthly' AND month IS NOT NULL AND calendar_key IS NULL)
      OR (period_grain = 'seasonal' AND month IS NULL AND calendar_key IS NOT NULL)),
  UNIQUE NULLS NOT DISTINCT (snapshot_id, province_key, year, period_grain, month, calendar_key, indicator)
);

CREATE TABLE silver.environment_national (
  snapshot_id text NOT NULL REFERENCES metadata.source_snapshot,
  country_code text NOT NULL,
  year integer NOT NULL CHECK (year BETWEEN 1 AND 9999),
  period_grain text NOT NULL,
  month silver.month_number,
  indicator text NOT NULL,
  value silver.measure,
  unit text NOT NULL,
  data_status text NOT NULL,
  missing_reason text,
  note text,
  CHECK (value IS NOT NULL OR missing_reason IS NOT NULL),
  CHECK ((period_grain = 'annual' AND month IS NULL)
      OR (period_grain = 'monthly' AND month IS NOT NULL)),
  UNIQUE NULLS NOT DISTINCT (snapshot_id, country_code, year, period_grain, month, indicator)
);

CREATE TABLE silver.economy_province (
  snapshot_id text NOT NULL REFERENCES metadata.source_snapshot,
  province_key bigint NOT NULL REFERENCES silver.province_history,
  year integer NOT NULL CHECK (year BETWEEN 1 AND 9999),
  period_grain text NOT NULL,
  month silver.month_number,
  indicator text NOT NULL,
  value silver.measure,
  unit text NOT NULL,
  data_status text NOT NULL,
  missing_reason text,
  note text,
  CHECK (value IS NOT NULL OR missing_reason IS NOT NULL),
  CHECK ((period_grain = 'annual' AND month IS NULL)
      OR (period_grain = 'monthly' AND month IS NOT NULL)),
  UNIQUE NULLS NOT DISTINCT (snapshot_id, province_key, year, period_grain, month, indicator)
);

CREATE TABLE silver.economy_year (
  snapshot_id text NOT NULL REFERENCES metadata.source_snapshot,
  country_code text NOT NULL,
  year integer NOT NULL CHECK (year BETWEEN 1 AND 9999),
  indicator text NOT NULL,
  value silver.measure,
  unit text NOT NULL,
  data_status text NOT NULL,
  missing_reason text,
  note text,
  CHECK (value IS NOT NULL OR missing_reason IS NOT NULL),
  UNIQUE (snapshot_id, country_code, year, indicator)
);

CREATE TABLE silver.trade_year (
  snapshot_id text NOT NULL REFERENCES metadata.source_snapshot,
  country_code text NOT NULL,
  year integer NOT NULL CHECK (year BETWEEN 1 AND 9999),
  commodity text NOT NULL,
  indicator text NOT NULL,
  value silver.measure,
  unit text NOT NULL,
  data_status text NOT NULL,
  missing_reason text,
  note text,
  CHECK (value IS NOT NULL OR missing_reason IS NOT NULL),
  UNIQUE (snapshot_id, country_code, year, commodity, indicator)
);

CREATE TABLE silver.exchange_year (
  snapshot_id text REFERENCES metadata.source_snapshot,
  country_code text,
  year integer CHECK (year BETWEEN 1 AND 9999),
  inflation_pct silver.measure,
  vnd_per_usd silver.measure CHECK (vnd_per_usd > 0),
  missing_reason text,
  data_status text NOT NULL,
  note text,
  PRIMARY KEY (snapshot_id, country_code, year)
);

CREATE TABLE silver.events (
  snapshot_id text REFERENCES metadata.source_snapshot,
  event_id text,
  event_name text NOT NULL,
  domain text NOT NULL,
  issue_year integer NOT NULL CHECK (issue_year BETWEEN 1 AND 9999),
  end_year integer CHECK (end_year BETWEEN issue_year AND 9999),
  eff_month silver.month_number,
  affected_provinces text[],
  affected_regions text[],
  impact_rice_prod text,
  impact_economic text,
  impact_environment text,
  source_org text,
  source_url text,
  PRIMARY KEY (snapshot_id, event_id)
);

CREATE TABLE silver.soil_polygon (
  snapshot_id text REFERENCES metadata.source_snapshot,
  gid bigint,
  province_key bigint REFERENCES silver.province_history,
  soil_type text NOT NULL,
  domsoil text,
  faosoil text,
  centroid_lat silver.measure CHECK (centroid_lat BETWEEN -90 AND 90),
  centroid_lon silver.measure CHECK (centroid_lon BETWEEN -180 AND 180),
  distance_km silver.measure CHECK (distance_km >= 0),
  PRIMARY KEY (snapshot_id, gid)
);

CREATE TABLE silver.soil_measurement (
  snapshot_id text REFERENCES metadata.source_snapshot,
  province_key bigint REFERENCES silver.province_history,
  property text CHECK (property IN ('phh2o','soc','clay','sand','nitrogen','cec')),
  depth_cm text CHECK (depth_cm IN ('0-5','5-15','15-30','0-30')),
  mask text CHECK (mask IN ('all','cropland')),
  value silver.measure,
  unit text NOT NULL,
  n_pixels_250m integer CHECK (n_pixels_250m >= 0),
  n_valid_soil_pixels integer CHECK (n_valid_soil_pixels BETWEEN 0 AND n_pixels_250m),
  valid_pixel_pct silver.percent,
  cropland_share_pct silver.percent,
  cropland_mask_source text,
  PRIMARY KEY (snapshot_id, province_key, property, depth_cm, mask)
);
