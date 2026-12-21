"""Validate the two canonical, reviewed CSV contracts before publication."""
from pyspark.sql import functions as F

HARVEST = """province_code string, province_name string, region_code string, boundary_version string,
valid_from date, valid_to date, season string, calendar_version string, year int, start_date date,
end_date date, area_basis string, area_ha double, production_t double, expected_seasons int"""
DAILY = """province_code string, boundary_version string, day date, rainfall_mm double,
temperature_c double, humidity_pct double"""


def read_checked(spark, uri, source, demo):
    rice = source == "harvest"
    schema = HARVEST if rice else DAILY
    df = spark.read.csv(
        uri,
        schema=schema,
        header=True,
        enforceSchema=False,
        mode="FAILFAST",
        ignoreLeadingWhiteSpace=True,
        ignoreTrailingWhiteSpace=True,
    )
    checks = (
        ("startswith(province_code,'DEMO_')" if demo else "NOT startswith(province_code,'DEMO_')")
        + """
      AND length(boundary_version)>0 AND length(province_code)>0 AND """
    )
    if rice:
        keys = ["province_code", "year", "season"]
        checks += """length(province_name)>0 AND length(season)>0 AND length(calendar_version)>0
        AND region_code IN ('MEKONG','RR') AND area_basis IN ('planted','harvested')
        AND year BETWEEN 1995 AND 2024 AND year(end_date)=year AND start_date<=end_date
        AND year(start_date)>=year-1 AND valid_from<=start_date AND (valid_to IS NULL OR valid_to>end_date)
        AND area_ha>0 AND area_ha<1e12 AND production_t>=0 AND production_t<1e12
        AND production_t/area_ha < 1e12 AND expected_seasons > 0"""
    else:
        keys = ["province_code", "boundary_version", "day"]
        checks += """day IS NOT NULL AND coalesce(rainfall_mm,temperature_c,humidity_pct) IS NOT NULL
        AND (rainfall_mm IS NULL OR rainfall_mm BETWEEN 0 AND 1e6)
        AND (temperature_c IS NULL OR temperature_c BETWEEN -100 AND 100)
        AND (humidity_pct IS NULL OR humidity_pct BETWEEN 0 AND 100)"""
    total, distinct, valid = df.agg(
        F.count("*"), F.countDistinct(*keys), F.sum(F.when(F.expr(checks), 1).otherwise(0))
    ).first()
    if not total or total != distinct or total != valid:
        raise ValueError(f"{source}: {total} rows, {distinct} unique, {valid} valid")
    return df, total
