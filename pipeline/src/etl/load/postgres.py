"""Load dimensions, Gold facts, lineage, and the release pointer in one transaction.

The caller owns the transaction. Schema definitions remain in migrations.
"""

PRODUCTION_COLUMNS = (
    "release_id",
    "province_code",
    "year",
    "region_code",
    "season",
    "area",
    "production",
    "yield",
    "source_dataset",
    "quality_status",
    "missing_reason",
)
CLIMATE_COLUMNS = (
    "release_id",
    "province_code",
    "year",
    "season",
    "rainfall",
    "mean_temperature",
    "relative_humidity",
    "observation_count",
    "source_dataset",
    "coverage_status",
)
QUALITY_COLUMNS = (
    "release_id",
    "source_dataset",
    "province_code",
    "year",
    "expected_seasons",
    "observed_seasons",
    "missing_percent",
    "quality_status",
)


def _insert_row(cursor, table, columns, row):
    # Table/column names are fixed internal constants; all data is parameterized.
    cursor.execute(
        f"INSERT INTO {table} ({','.join(columns)}) VALUES ({','.join(['%s'] * len(columns))}) "
        "ON CONFLICT DO NOTHING",
        [row[column] for column in columns],
    )


def publish_gold_rows(cursor, release, source, production, climates, qualities, weather_count):
    from psycopg2.extras import Json

    for row in production:
        cursor.execute(
            """INSERT INTO gold.dim_province (province_code,province_name,region_code)
               VALUES (%s,%s,%s) ON CONFLICT DO NOTHING""",
            (row["province_code"], row["province_name"], row["region_code"]),
        )
        cursor.execute("INSERT INTO gold.dim_year (year) VALUES (%s) ON CONFLICT DO NOTHING", (row["year"],))
        cursor.execute(
            "INSERT INTO gold.dim_season (region_code,season) VALUES (%s,%s) ON CONFLICT DO NOTHING",
            (row["region_code"], row["season"]),
        )
        _insert_row(
            cursor,
            "gold.production_rows",
            PRODUCTION_COLUMNS,
            {
                **row,
                "release_id": release,
                "quality_status": "synthetic_fixture",
                "missing_reason": None,
            },
        )
    for row in climates:
        _insert_row(cursor, "gold.climate_rows", CLIMATE_COLUMNS, row)
    for row in qualities:
        _insert_row(cursor, "gold.quality_rows", QUALITY_COLUMNS, row)
    manifest = {
        "rice_version": source["version"],
        "raw_uri": source["raw_uri"],
        "weather_events": weather_count,
        "supported_tables": ["gold_rice_production", "gold_agroclimate_season", "gold_data_quality"],
        "unavailable_tables": [
            "gold_rice_production_34",
            "gold_hazard_events",
            "gold_ml_features",
            "gold_land_use_transition",
            "gold_risk_profile",
        ],
    }
    cursor.execute(
        "INSERT INTO gold.releases (release_id,input_manifest) VALUES (%s,%s) ON CONFLICT DO NOTHING",
        (release, Json(manifest)),
    )
    cursor.execute(
        """INSERT INTO gold.current_release (singleton,release_id) VALUES (TRUE,%s)
           ON CONFLICT (singleton) DO UPDATE SET release_id=EXCLUDED.release_id""",
        (release,),
    )
