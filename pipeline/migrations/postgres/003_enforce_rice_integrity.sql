-- Additive upgrade for existing reference databases. No data is deleted.
-- Invalid existing rows cause this migration to fail for explicit correction.
DO $migration$
DECLARE
  rule RECORD;
BEGIN
  FOR rule IN
    SELECT * FROM (VALUES
      ('metadata.datasets'::regclass, 'datasets_nonnegative_count',
       'CHECK (row_count >= 0)'),
      ('metadata.stream_progress'::regclass, 'stream_progress_nonnegative',
       'CHECK (partition_id >= 0 AND end_offset >= 0)'),
      ('silver.rice'::regclass, 'rice_valid_geography_calendar',
       'CHECK (region_code IN (''MEKONG'', ''RR'') AND year BETWEEN 1 AND 9999 AND month_start BETWEEN 1 AND 12 AND month_end BETWEEN 1 AND 12 AND latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180)'),
      ('silver.rice'::regclass, 'rice_finite_measures',
       'CHECK (area < ''Infinity''::float8 AND production < ''Infinity''::float8 AND yield < ''Infinity''::float8)'),
      ('silver.rice'::regclass, 'rice_yield_reconciles',
       'CHECK (abs(production - yield * area) <= greatest(0.000001, abs(production) * 0.000000001))'),
      ('silver.weather'::regclass, 'weather_finite_measures',
       'CHECK (rainfall < ''Infinity''::float8 AND mean_temperature > ''-Infinity''::float8 AND mean_temperature < ''Infinity''::float8)'),
      ('gold.dim_province'::regclass, 'province_region_unique',
       'UNIQUE (province_code, region_code)'),
      ('gold.production_rows'::regclass, 'production_valid_measures',
       'CHECK (area > 0 AND area < ''Infinity''::float8 AND production >= 0 AND production < ''Infinity''::float8 AND yield >= 0 AND yield < ''Infinity''::float8 AND abs(production - yield * area) <= greatest(0.000001, abs(production) * 0.000000001))'),
      ('gold.production_rows'::regclass, 'production_province_region_fk',
       'FOREIGN KEY (province_code, region_code) REFERENCES gold.dim_province (province_code, region_code)'),
      ('gold.production_rows'::regclass, 'production_release_fk',
       'FOREIGN KEY (release_id) REFERENCES gold.releases (release_id) DEFERRABLE INITIALLY DEFERRED'),
      ('gold.climate_rows'::regclass, 'climate_production_fk',
       'FOREIGN KEY (release_id, province_code, year, season) REFERENCES gold.production_rows (release_id, province_code, year, season)'),
      ('gold.climate_rows'::regclass, 'climate_valid_coverage',
       'CHECK (observation_count >= 0 AND ((observation_count = 0 AND coverage_status = ''missing'' AND rainfall IS NULL AND mean_temperature IS NULL AND relative_humidity IS NULL) OR (observation_count > 0 AND coverage_status IN (''partial_observations'', ''complete'') AND rainfall IS NOT NULL AND mean_temperature IS NOT NULL AND relative_humidity IS NOT NULL AND source_dataset IS NOT NULL AND length(source_dataset) > 0)))'),
      ('gold.climate_rows'::regclass, 'climate_valid_measures',
       'CHECK (rainfall >= 0 AND rainfall < ''Infinity''::float8 AND mean_temperature > ''-Infinity''::float8 AND mean_temperature < ''Infinity''::float8 AND relative_humidity BETWEEN 0 AND 100)'),
      ('gold.quality_rows'::regclass, 'quality_valid_coverage',
       'CHECK (expected_seasons > 0 AND observed_seasons BETWEEN 0 AND expected_seasons AND missing_percent BETWEEN 0 AND 100 AND abs(missing_percent - 100.0 * (expected_seasons - observed_seasons) / expected_seasons) <= 0.000001)'),
      ('gold.quality_rows'::regclass, 'quality_release_fk',
       'FOREIGN KEY (release_id) REFERENCES gold.releases (release_id) DEFERRABLE INITIALLY DEFERRED'),
      ('gold.quality_rows'::regclass, 'quality_province_fk',
       'FOREIGN KEY (province_code) REFERENCES gold.dim_province (province_code)'),
      ('gold.quality_rows'::regclass, 'quality_year_fk',
       'FOREIGN KEY (year) REFERENCES gold.dim_year (year)'),
      ('gold.releases'::regclass, 'release_manifest_object',
       'CHECK (jsonb_typeof(input_manifest) = ''object'')')
    ) AS rules (table_id, constraint_name, definition)
  LOOP
    IF NOT EXISTS (
      SELECT 1 FROM pg_constraint
      WHERE conrelid = rule.table_id AND conname = rule.constraint_name
    ) THEN
      EXECUTE format('ALTER TABLE %s ADD CONSTRAINT %I %s',
                     rule.table_id, rule.constraint_name, rule.definition);
    END IF;
  END LOOP;
END
$migration$;

CREATE INDEX IF NOT EXISTS weather_province_time_idx
  ON silver.weather (province_code, event_time DESC);
