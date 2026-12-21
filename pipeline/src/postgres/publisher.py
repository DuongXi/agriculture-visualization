"""Load bounded seasonal results and switch the dashboard release atomically."""
from etl.common import digest
from src.main import transaction
from etl.load.cache import refresh_regional_summaries


def _snapshot(cursor, summary, name):
    item = summary["inputs"][name]
    source = summary["mode"] + "_" + name
    key = digest([source, item["sha256"], summary["transform"]])
    cursor.execute(
        """INSERT INTO metadata.source_snapshot
        (snapshot_id,source_dataset,source_version,sha256,raw_uri,transform_version,run_id,quality_status)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (snapshot_id) DO NOTHING""",
        (
            key,
            source,
            item["sha256"],
            item["sha256"],
            "s3://bronze/" + item["manifest"],
            summary["transform"],
            summary["release"],
            summary["mode"],
        ),
    )
    cursor.execute("INSERT INTO gold.release_inputs VALUES (%s,%s)", (summary["release"], key))
    return key


def _dimensions(cur, row, snapshot):
    code, region, season = row.province_code, row.region_code, row.season
    cur.execute(
        """INSERT INTO gold.dim_province (province_code,province_name,region_code,boundary_version)
        VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
        (code, row.province_name, region, row.boundary_version),
    )
    cur.execute("INSERT INTO gold.dim_season VALUES (%s,%s) ON CONFLICT DO NOTHING", (region, season))
    cur.execute("INSERT INTO gold.dim_year VALUES (%s) ON CONFLICT DO NOTHING", (row.year,))
    cur.execute(
        """SELECT province_key FROM silver.province_history WHERE snapshot_id=%s
        AND province_code=%s AND region_code=%s AND boundary_version=%s AND province_name=%s
        AND valid_from=%s AND valid_to IS NOT DISTINCT FROM %s""",
        (snapshot, code, region, row.boundary_version, row.province_name, row.valid_from, row.valid_to),
    )
    province = cur.fetchone()
    if not province:
        cur.execute(
            """INSERT INTO silver.province_history
            (snapshot_id,province_code,region_code,boundary_version,province_name,valid_from,valid_to)
            VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING province_key""",
            (snapshot, code, region, row.boundary_version, row.province_name, row.valid_from, row.valid_to),
        )
        province = cur.fetchone()
    months = row.start_date.month, row.end_date.month
    cur.execute(
        """INSERT INTO silver.season_calendar
        (snapshot_id,calendar_version,region_code,season_id,season_name,month_plant,month_harvest,
         window_start_month,window_end_month) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
        ON CONFLICT (snapshot_id,calendar_version,region_code,season_id)
        DO UPDATE SET season_name=excluded.season_name
        WHERE season_calendar.window_start_month=excluded.window_start_month
          AND season_calendar.window_end_month=excluded.window_end_month RETURNING calendar_key""",
        (snapshot, row.calendar_version, region, season, season, *months, *months),
    )
    calendar = cur.fetchone()
    if not calendar:
        raise ValueError("Conflicting season months for one calendar version")
    cur.execute(
        """INSERT INTO silver.harvest_window VALUES (%s,%s,%s,%s)
        ON CONFLICT (calendar_key,harvest_year) DO NOTHING""",
        (calendar[0], row.year, row.start_date, row.end_date),
    )
    cur.execute(
        """SELECT 1 FROM silver.harvest_window WHERE calendar_key=%s AND harvest_year=%s
        AND start_date=%s AND end_date=%s""",
        (calendar[0], row.year, row.start_date, row.end_date),
    )
    if not cur.fetchone():
        raise ValueError("Conflicting harvest dates")
    return province[0], calendar[0]


def publish_release(summary, rows):
    from psycopg2.extras import Json

    release, mode = summary["release"], summary["mode"]
    if mode not in ("demo", "approved"):
        raise ValueError("Unreviewed data cannot publish")
    status = "synthetic_fixture" if mode == "demo" else "approved"
    with transaction() as conn, conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(714002)")
        cur.execute("SELECT input_manifest->>'mode' FROM gold.current_release JOIN gold.releases USING(release_id)")
        current = cur.fetchone()
        if current and current[0] == "approved" and mode == "demo":
            raise ValueError("Demo cannot replace approved data")
        cur.execute("SELECT 1 FROM gold.releases WHERE release_id=%s", (release,))
        if cur.fetchone():
            # The two synthetic walkthroughs share one current-release view.
            if mode == "demo" and current and current[0] is None:
                cur.execute("UPDATE gold.current_release SET release_id=%s", (release,))
            else:
                return release  # A late retry never rolls back a newer approved release.
        else:
            cur.execute(
                "INSERT INTO gold.releases (release_id,input_manifest) VALUES (%s,%s)", (release, Json(summary))
            )
            snapshot = _snapshot(cur, summary, "harvest")
            _snapshot(cur, summary, "daily")
            coverage = {}
            count = 0
            for row in rows:
                province, calendar = _dimensions(cur, row, snapshot)
                key = release, row.province_code, row.year, row.season
                cur.execute(
                    """INSERT INTO gold.production_rows
                    (release_id,province_code,year,season,region_code,area,production,yield,source_dataset,
                     quality_status,province_key,calendar_key,area_basis)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (
                        *key,
                        row.region_code,
                        row.area_ha,
                        row.production_t,
                        row.yield_t_ha,
                        mode + "_harvest",
                        status,
                        province,
                        calendar,
                        row.area_basis,
                    ),
                )
                cur.execute(
                    """INSERT INTO gold.climate_rows
                    (release_id,province_code,year,season,rainfall,mean_temperature,relative_humidity,
                     observation_count,source_dataset,coverage_status,expected_days,rainfall_days,temperature_days,humidity_days)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (
                        *key,
                        row.rainfall,
                        row.mean_temperature,
                        row.relative_humidity,
                        row.observation_count,
                        mode + "_daily",
                        row.coverage_status,
                        row.expected_days,
                        row.rainfall_days,
                        row.temperature_days,
                        row.humidity_days,
                    ),
                )
                pair = row.province_code, row.year
                expected, seen = coverage.get(pair, (row.expected_seasons, 0))
                if expected != row.expected_seasons or seen >= expected:
                    raise ValueError("Inconsistent expected season count")
                coverage[pair] = expected, seen + 1
                count += 1
            if not count or count != summary["inputs"]["harvest"]["accepted"]:
                raise ValueError("Harvest reconciliation failed")
            for (code, year), (expected, seen) in coverage.items():
                cur.execute(
                    """INSERT INTO gold.quality_rows
                    (release_id,source_dataset,province_code,year,expected_seasons,observed_seasons,
                     missing_percent,quality_status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (
                        release,
                        mode + "_harvest",
                        code,
                        year,
                        expected,
                        seen,
                        100 * (expected - seen) / expected,
                        status,
                    ),
                )
            cur.execute(
                """INSERT INTO gold.current_release VALUES (true,%s)
                ON CONFLICT (singleton) DO UPDATE SET release_id=excluded.release_id""",
                (release,),
            )
    refresh_regional_summaries(release)
    return release
