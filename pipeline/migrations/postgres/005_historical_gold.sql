-- Versioned dimensions share the immutable Silver reference keys. Keep the
-- original code-level dimensions for the existing dashboard and fixture loader.
CREATE VIEW gold.dim_province_version AS
  SELECT p.*, valid_from <= current_date AND (valid_to IS NULL OR current_date < valid_to) AS active
  FROM silver.province_history p;
CREATE VIEW gold.dim_season_version AS SELECT * FROM silver.season_calendar;

CREATE TABLE gold.release_inputs (
  release_id text REFERENCES gold.releases DEFERRABLE INITIALLY DEFERRED,
  snapshot_id text REFERENCES metadata.source_snapshot,
  PRIMARY KEY (release_id, snapshot_id)
);

ALTER TABLE gold.production_rows
  ADD COLUMN province_key bigint,
  ADD COLUMN calendar_key bigint,
  ADD COLUMN area_basis text CHECK (area_basis IN ('planted','harvested')),
  ADD COLUMN is_extreme boolean,
  ADD CHECK (num_nonnulls(province_key, calendar_key, area_basis) IN (0,3)),
  ADD FOREIGN KEY (province_key, province_code, region_code)
    REFERENCES silver.province_history (province_key, province_code, region_code),
  ADD FOREIGN KEY (calendar_key, region_code, season)
    REFERENCES silver.season_calendar (calendar_key, region_code, season_id),
  ADD FOREIGN KEY (calendar_key, year) REFERENCES silver.harvest_window;

-- Preserve the old event-count contract when expected_days is absent.
-- Historical count fields count distinct days, independently for each metric.
ALTER TABLE gold.climate_rows
  ADD COLUMN expected_days integer CHECK (expected_days > 0),
  ADD COLUMN rainfall_days integer,
  ADD COLUMN temperature_days integer,
  ADD COLUMN humidity_days integer,
  ADD COLUMN t2m_max_c silver.measure,
  ADD COLUMN t2m_min_c silver.measure,
  ADD COLUMN sunshine_hours silver.measure CHECK (sunshine_hours >= 0),
  ADD COLUMN rainfall_mm_silver silver.measure CHECK (rainfall_mm_silver >= 0),
  ADD COLUMN rh_pct_silver silver.percent,
  ADD COLUMN t2m_mean_c_silver silver.measure,
  ADD CHECK (t2m_min_c <= t2m_max_c),
  DROP CONSTRAINT climate_valid_coverage,
  ADD CONSTRAINT climate_valid_coverage CHECK (
    observation_count >= 0 AND
    ((observation_count = 0 AND coverage_status = 'missing')
      OR (observation_count > 0 AND coverage_status IN ('partial_observations','complete')
          AND source_dataset IS NOT NULL AND length(source_dataset) > 0))
    AND CASE WHEN expected_days IS NULL THEN
      num_nonnulls(rainfall_days, temperature_days, humidity_days) = 0
      AND num_nonnulls(rainfall, mean_temperature, relative_humidity) =
          CASE WHEN observation_count = 0 THEN 0 ELSE 3 END
    ELSE
      num_nonnulls(rainfall_days, temperature_days, humidity_days) = 3
      AND observation_count <= expected_days
      AND rainfall_days BETWEEN 0 AND observation_count
      AND temperature_days BETWEEN 0 AND observation_count
      AND humidity_days BETWEEN 0 AND observation_count
      AND observation_count <= rainfall_days + temperature_days + humidity_days
      AND (rainfall IS NOT NULL) = (rainfall_days > 0)
      AND (mean_temperature IS NOT NULL) = (temperature_days > 0)
      AND (relative_humidity IS NOT NULL) = (humidity_days > 0)
      AND (coverage_status = 'complete') =
          (least(rainfall_days, temperature_days, humidity_days) = expected_days)
    END
  );

-- Append columns so existing named columns and their units remain stable.
CREATE OR REPLACE VIEW gold.gold_rice_production AS
  SELECT p.*, p.province_code AS province_id, p.season AS season_id,
         p.region_code AS region, p.year::text || '_' || p.season AS year_season,
         p.area / 1000 AS area_kha, p.production / 1000 AS production_kt,
         p.yield * 10 AS yield_qt_ha
  FROM gold.production_rows p JOIN gold.current_release r USING (release_id);

CREATE OR REPLACE VIEW gold.gold_agroclimate_season AS
  SELECT c.*, c.province_code AS province_id, c.season AS season_id,
         c.rainfall AS rainfall_mm, c.rainfall / nullif(c.rainfall_days, 0) AS rainfall_mm_day,
         c.mean_temperature AS t2m_mean_c, c.relative_humidity AS rh_pct,
         p.province_key, p.calendar_key
  FROM gold.climate_rows c JOIN gold.current_release r USING (release_id)
  JOIN gold.production_rows p USING (release_id, province_code, year, season);

CREATE TABLE gold.environment_rows (
  release_id text NOT NULL REFERENCES gold.releases DEFERRABLE INITIALLY DEFERRED,
  province_key bigint NOT NULL,
  region_code text NOT NULL,
  year integer NOT NULL REFERENCES gold.dim_year,
  period_grain text NOT NULL,
  month silver.month_number,
  calendar_key bigint,
  climatic_water_deficit_mm silver.measure,
  consecutive_dry_days integer CHECK (consecutive_dry_days >= 0),
  heat_stress_days integer CHECK (heat_stress_days >= 0),
  reference_et0_mm silver.measure,
  root_zone_soil_wetness_rate silver.measure,
  soil_moisture_rootzone_m3_m3 silver.measure,
  soil_moisture_surface_m3_m3 silver.measure,
  solar_radiation_total_mj_m2 silver.measure,
  surface_soil_wetness_rate silver.measure,
  vpd_max_kpa silver.measure,
  FOREIGN KEY (province_key, region_code) REFERENCES silver.province_history (province_key, region_code),
  FOREIGN KEY (calendar_key, region_code) REFERENCES silver.season_calendar (calendar_key, region_code),
  CHECK ((period_grain = 'annual' AND month IS NULL AND calendar_key IS NULL)
      OR (period_grain = 'monthly' AND month IS NOT NULL AND calendar_key IS NULL)
      OR (period_grain = 'seasonal' AND month IS NULL AND calendar_key IS NOT NULL)),
  UNIQUE NULLS NOT DISTINCT (release_id, province_key, year, period_grain, month, calendar_key)
);

CREATE TABLE gold.economic_year_rows (
  release_id text REFERENCES gold.releases DEFERRABLE INITIALLY DEFERRED,
  year integer REFERENCES gold.dim_year,
  paddy_farmgate_vnd_kg silver.measure,
  paddy_farmgate_real_vnd_kg_2010 silver.measure,
  rice5_viet_fob_usd_t silver.measure,
  rice5_viet_is_imputed boolean,
  rice5_thai_fob_usd_t silver.measure,
  urea_world_usd_t silver.measure,
  urea_paddy_ratio silver.measure,
  vnd_per_usd silver.measure CHECK (vnd_per_usd > 0),
  cpi_2010_100 silver.measure,
  rice_export_qty_kt silver.measure,
  rice_export_value_musd silver.measure,
  export_unit_value_usd_t silver.measure,
  PRIMARY KEY (release_id, year)
);

CREATE TABLE gold.economic_province_year_rows (
  release_id text REFERENCES gold.releases DEFERRABLE INITIALLY DEFERRED,
  province_key bigint,
  year integer REFERENCES gold.dim_year,
  region_code text NOT NULL,
  income_per_capita_month_kvnd silver.measure,
  income_agri_share_pct silver.percent,
  poverty_rate_pct silver.percent,
  poverty_standard text,
  grdp_per_capita_mvnd silver.measure,
  rice_revenue_mvnd_ha silver.measure,
  rice_revenue_total_bn_vnd silver.measure,
  PRIMARY KEY (release_id, province_key, year),
  FOREIGN KEY (province_key, region_code) REFERENCES silver.province_history (province_key, region_code)
);

CREATE TABLE gold.dim_events (
  event_key bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  event_id text NOT NULL,
  definition_version text NOT NULL,
  event_name text NOT NULL,
  domain text NOT NULL,
  impact_rice_prod text,
  impact_economic text,
  impact_environment text,
  UNIQUE (event_id, definition_version)
);

CREATE TABLE gold.event_coverage (
  release_id text NOT NULL REFERENCES gold.releases DEFERRABLE INITIALLY DEFERRED,
  event_key bigint NOT NULL REFERENCES gold.dim_events,
  province_key bigint NOT NULL REFERENCES silver.province_history,
  issue_year integer NOT NULL CHECK (issue_year BETWEEN 1 AND 9999),
  end_year integer CHECK (end_year BETWEEN issue_year AND 9999),
  eff_month silver.month_number,
  UNIQUE NULLS NOT DISTINCT (release_id, event_key, province_key, issue_year, eff_month, end_year)
);

-- One pivoted profile per province and selected soil snapshot.
CREATE TABLE gold.soil_profile (
  release_id text,
  snapshot_id text,
  province_key bigint REFERENCES silver.province_history,
  cropland_share_pct silver.percent,
  phh2o_0_5cm_all_ph silver.measure,
  phh2o_0_5cm_cropland_ph silver.measure,
  phh2o_5_15cm_all_ph silver.measure,
  phh2o_5_15cm_cropland_ph silver.measure,
  phh2o_15_30cm_all_ph silver.measure,
  phh2o_15_30cm_cropland_ph silver.measure,
  phh2o_0_30cm_all_ph silver.measure,
  phh2o_0_30cm_cropland_ph silver.measure,
  soc_0_5cm_all_g_kg silver.measure,
  soc_0_5cm_cropland_g_kg silver.measure,
  soc_5_15cm_all_g_kg silver.measure,
  soc_5_15cm_cropland_g_kg silver.measure,
  soc_15_30cm_all_g_kg silver.measure,
  soc_15_30cm_cropland_g_kg silver.measure,
  soc_0_30cm_all_g_kg silver.measure,
  soc_0_30cm_cropland_g_kg silver.measure,
  clay_0_5cm_all_pct silver.percent,
  clay_0_5cm_cropland_pct silver.percent,
  clay_5_15cm_all_pct silver.percent,
  clay_5_15cm_cropland_pct silver.percent,
  clay_15_30cm_all_pct silver.percent,
  clay_15_30cm_cropland_pct silver.percent,
  clay_0_30cm_all_pct silver.percent,
  clay_0_30cm_cropland_pct silver.percent,
  sand_0_5cm_all_pct silver.percent,
  sand_0_5cm_cropland_pct silver.percent,
  sand_5_15cm_all_pct silver.percent,
  sand_5_15cm_cropland_pct silver.percent,
  sand_15_30cm_all_pct silver.percent,
  sand_15_30cm_cropland_pct silver.percent,
  sand_0_30cm_all_pct silver.percent,
  sand_0_30cm_cropland_pct silver.percent,
  nitrogen_0_5cm_all_g_kg silver.measure,
  nitrogen_0_5cm_cropland_g_kg silver.measure,
  nitrogen_5_15cm_all_g_kg silver.measure,
  nitrogen_5_15cm_cropland_g_kg silver.measure,
  nitrogen_15_30cm_all_g_kg silver.measure,
  nitrogen_15_30cm_cropland_g_kg silver.measure,
  nitrogen_0_30cm_all_g_kg silver.measure,
  nitrogen_0_30cm_cropland_g_kg silver.measure,
  cec_0_5cm_all_cmol_kg silver.measure,
  cec_0_5cm_cropland_cmol_kg silver.measure,
  cec_5_15cm_all_cmol_kg silver.measure,
  cec_5_15cm_cropland_cmol_kg silver.measure,
  cec_15_30cm_all_cmol_kg silver.measure,
  cec_15_30cm_cropland_cmol_kg silver.measure,
  cec_0_30cm_all_cmol_kg silver.measure,
  cec_0_30cm_cropland_cmol_kg silver.measure,
  PRIMARY KEY (release_id, snapshot_id, province_key),
  FOREIGN KEY (release_id, snapshot_id) REFERENCES gold.release_inputs DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE gold.soil_map (
  release_id text,
  snapshot_id text,
  gid bigint,
  province_key bigint NOT NULL REFERENCES silver.province_history,
  soil_type text NOT NULL,
  centroid_lat silver.measure CHECK (centroid_lat BETWEEN -90 AND 90),
  centroid_lon silver.measure CHECK (centroid_lon BETWEEN -180 AND 180),
  distance_km silver.measure CHECK (distance_km >= 0),
  PRIMARY KEY (release_id, snapshot_id, gid),
  FOREIGN KEY (release_id, snapshot_id) REFERENCES gold.release_inputs DEFERRABLE INITIALLY DEFERRED,
  FOREIGN KEY (snapshot_id, gid) REFERENCES silver.soil_polygon
);

CREATE VIEW gold.gold_economic_year AS
  SELECT e.* FROM gold.economic_year_rows e JOIN gold.current_release USING (release_id);

CREATE VIEW gold.gold_economic_province_year AS
  SELECT e.*, p.province_code AS province_id, e.region_code AS region
  FROM gold.economic_province_year_rows e JOIN gold.current_release USING (release_id)
  JOIN silver.province_history p USING (province_key);

CREATE VIEW gold.gold_environment_region AS
  SELECT e.*, p.province_code AS province_id, s.season_id
  FROM gold.environment_rows e JOIN gold.current_release USING (release_id)
  JOIN silver.province_history p USING (province_key)
  LEFT JOIN silver.season_calendar s USING (calendar_key);

CREATE VIEW gold.gold_event_coverage AS
  SELECT e.*, d.event_id, p.province_code AS affected_id
  FROM gold.event_coverage e JOIN gold.current_release USING (release_id)
  JOIN gold.dim_events d USING (event_key)
  JOIN silver.province_history p USING (province_key);

CREATE VIEW gold.gold_soil_profile AS
  SELECT s.*, p.province_code AS province_id
  FROM gold.soil_profile s JOIN gold.current_release USING (release_id)
  JOIN silver.province_history p USING (province_key);

CREATE VIEW gold.gold_soil_map AS
  SELECT s.*, p.province_code AS province_id
  FROM gold.soil_map s JOIN gold.current_release USING (release_id)
  JOIN silver.province_history p USING (province_key);

CREATE VIEW gold.region_season_summary AS
  SELECT release_id, region_code, year, season, calendar_key, area_basis,
         sum(area) AS area_ha, sum(production) AS production_t,
         sum(production) / nullif(sum(area), 0) AS yield_t_ha
  FROM gold.gold_rice_production
  GROUP BY release_id, region_code, year, season, calendar_key, area_basis;

-- Exact previous year only. Missing history or changed definitions yield no
-- comparison. Joining through the release and full harvest key avoids fan-out.
CREATE VIEW gold.province_yield_decline AS
  SELECT p.release_id, p.province_code, p.region_code, p.year, p.season,
         p.yield AS yield_t_ha, old.yield AS prior_yield_t_ha,
         p.yield - old.yield AS difference_t_ha,
         p.yield < old.yield AS decline,
         c.rainfall_mm, c.rainfall_days, c.expected_days, c.coverage_status
  FROM gold.gold_rice_production p
  LEFT JOIN gold.production_rows old
    ON old.release_id = p.release_id AND old.province_code = p.province_code
   AND old.year = p.year - 1 AND old.season = p.season
   AND old.province_key = p.province_key AND old.calendar_key = p.calendar_key
   AND old.area_basis = p.area_basis
  LEFT JOIN gold.gold_agroclimate_season c
    ON c.release_id = p.release_id AND c.province_code = p.province_code
   AND c.year = p.year AND c.season = p.season;
