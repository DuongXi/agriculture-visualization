// Power Query M. Set credentials in Power BI's data source settings.
let
    Server = "127.0.0.1:5433",
    Database = "rice",
    RiceSeasons = PostgreSQL.Database(Server, Database, [Query = "
        SELECT p.release_id, p.quality_status, p.province_code,
               coalesce(v.province_name,d.province_name) AS province_name,
               p.region_code, p.year AS harvest_year, p.season, p.area_basis,
               p.area AS area_ha, p.production AS production_t, p.yield AS yield_t_ha,
               y.prior_yield_t_ha, y.difference_t_ha, y.decline,
               c.rainfall_mm, c.rainfall_days, c.expected_days, c.coverage_status,
               c.t2m_mean_c, c.rh_pct,
               CASE WHEN c.rainfall_days = c.expected_days THEN c.rainfall_mm END AS complete_rainfall_mm
        FROM gold.gold_rice_production p
        JOIN gold.dim_province d ON d.province_code = p.province_code
        LEFT JOIN gold.dim_province_version v ON v.province_key = p.province_key
        LEFT JOIN gold.province_yield_decline y
          ON (y.release_id,y.province_code,y.year,y.season) = (p.release_id,p.province_code,p.year,p.season)
        LEFT JOIN gold.gold_agroclimate_season c
          ON (c.release_id,c.province_code,c.year,c.season) = (p.release_id,p.province_code,p.year,p.season)
    "])
in
    RiceSeasons
