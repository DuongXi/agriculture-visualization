"""Opt-in publication to a real Snowflake account; no automatic local fallback."""
import json
import os
import re
from pathlib import Path


def publish(release, production, climates, qualities):
    import snowflake.connector

    required = (
        "SNOWFLAKE_ACCOUNT",
        "SNOWFLAKE_USER",
        "SNOWFLAKE_PASSWORD",
        "SNOWFLAKE_DATABASE",
        "SNOWFLAKE_WAREHOUSE",
        "SNOWFLAKE_ROLE",
    )
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        raise ValueError("Snowflake target requires: " + ", ".join(missing))
    database = os.environ["SNOWFLAKE_DATABASE"]
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", database):
        raise ValueError("Use an unquoted Snowflake database identifier")
    conn = snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        database=database,
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        role=os.environ["SNOWFLAKE_ROLE"],
        login_timeout=30,
        network_timeout=60,
    )
    production_rows = [
        dict(
            release_id=release,
            province_code=r["province_code"],
            year=r["year"],
            region_code=r["region_code"],
            season=r["season"],
            area=r["area"],
            production=r["production"],
            yield_value=r["yield"],
            source_dataset=r["source_dataset"],
            quality_status="synthetic_fixture",
            missing_reason=None,
        )
        for r in production
    ]
    tables = {"PRODUCTION_ROWS": production_rows, "CLIMATE_ROWS": climates, "QUALITY_ROWS": qualities}
    production_keys = {(r["province_code"], r["year"], r["season"]) for r in production}
    climate_keys = {(r["province_code"], r["year"], r["season"]) for r in climates}
    quality_keys = {(r["source_dataset"], r["province_code"], r["year"]) for r in qualities}
    # DDL precedes the DML publication transaction (Snowflake DDL commits).
    try:
        cur = conn.cursor()
        if not production or len(production_keys) != len(production):
            raise ValueError("Empty or duplicate production keys")
        if climate_keys != production_keys or len(climate_keys) != len(climates):
            raise ValueError("Climate rows must match production grain")
        if len(quality_keys) != len(qualities):
            raise ValueError("Duplicate quality keys")
        migration = Path("/opt/pipeline/migrations/snowflake/001_create_rice_warehouse.sql")
        with migration.open() as script:
            for result_cursor in conn.execute_stream(script, remove_comments=True):
                result_cursor.close()
        cur.execute("BEGIN")
        for row in production:
            cur.execute(
                """MERGE INTO DIM_PROVINCE t USING (
                        SELECT %s AS PROVINCE_CODE, %s AS PROVINCE_NAME, %s AS REGION_CODE) s
                        ON t.PROVINCE_CODE=s.PROVINCE_CODE
                        WHEN NOT MATCHED THEN INSERT VALUES
                        (s.PROVINCE_CODE,s.PROVINCE_NAME,s.REGION_CODE,'synthetic_demo')""",
                (row["province_code"], row["province_name"], row["region_code"]),
            )
            cur.execute(
                """MERGE INTO DIM_YEAR t USING (SELECT %s AS YEAR) s ON t.YEAR=s.YEAR
                        WHEN NOT MATCHED THEN INSERT VALUES (s.YEAR)""",
                (row["year"],),
            )
            cur.execute(
                """MERGE INTO DIM_SEASON t USING (SELECT %s AS REGION_CODE,%s AS SEASON) s
                        ON t.REGION_CODE=s.REGION_CODE AND t.SEASON=s.SEASON
                        WHEN NOT MATCHED THEN INSERT VALUES (s.REGION_CODE,s.SEASON)""",
                (row["region_code"], row["season"]),
            )
            cur.execute(
                "SELECT COUNT(*) FROM DIM_PROVINCE WHERE PROVINCE_CODE=%s AND REGION_CODE=%s",
                (row["province_code"], row["region_code"]),
            )
            if cur.fetchone()[0] != 1:
                raise ValueError("Province dimension must contain one matching region")
        manifest = json.dumps(
            {"rice_versions": sorted({r["dataset_version"] for r in production}), "supported_tables": list(tables)}
        )
        cur.execute(
            """INSERT INTO RELEASES SELECT %s,CURRENT_TIMESTAMP(),PARSE_JSON(%s)
                    WHERE NOT EXISTS (SELECT 1 FROM RELEASES WHERE RELEASE_ID=%s)""",
            (release, manifest, release),
        )
        for name, rows in tables.items():
            cur.execute(f"DELETE FROM {name} WHERE RELEASE_ID=%s", (release,))
            if rows:
                cur.executemany(
                    f"INSERT INTO {name} VALUES ({','.join(['%s']*len(rows[0]))})", [list(row.values()) for row in rows]
                )
            cur.execute(f"SELECT COUNT(*) FROM {name} WHERE RELEASE_ID=%s", (release,))
            if cur.fetchone()[0] != len(rows):
                raise ValueError(f"Snowflake {name} row count mismatch")
        cur.execute("SELECT SUM(AREA), SUM(PRODUCTION) FROM PRODUCTION_ROWS WHERE RELEASE_ID=%s", (release,))
        totals = cur.fetchone()
        if (
            abs(float(totals[0]) - sum(r["area"] for r in production)) > 1e-6
            or abs(float(totals[1]) - sum(r["production"] for r in production)) > 1e-6
        ):
            raise ValueError("Snowflake totals do not reconcile")
        cur.execute("DELETE FROM CURRENT_RELEASE")
        cur.execute("INSERT INTO CURRENT_RELEASE VALUES (TRUE,%s)", (release,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
