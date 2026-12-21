"""Selected Silver -> seasonal transforms -> transactional Gold -> Redis summaries."""
import logging
import os

from etl.common import digest
from src.main import transaction
from etl.extract.warehouse import read_warehouse_inputs
from etl.load.cache import refresh_regional_summaries
from etl.load.postgres import publish_gold_rows
from etl.transform.seasonal import build_climate_rows, build_fixture_quality_rows, validate_production_yields

log = logging.getLogger(__name__)


def run_warehouse():
    from psycopg2.extras import RealDictCursor

    with transaction() as connection, connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(714002)")
        cursor.execute(
            "SELECT input_manifest->>'mode' AS mode FROM gold.current_release JOIN gold.releases USING(release_id)"
        )
        current = cursor.fetchone()
        if current and current["mode"] == "approved":
            raise ValueError("Fixture publication cannot replace an approved release")
        source, production, weather = read_warehouse_inputs(cursor)
        release = digest({"rice": production, "weather": weather, "transform_version": 1})
        validate_production_yields(production)
        climates = build_climate_rows(production, weather, release)
        qualities = build_fixture_quality_rows(production, release)
        publish_gold_rows(cursor, release, source, production, climates, qualities, len(weather))
        target = os.getenv("WAREHOUSE_TARGET", "postgres")
        if target == "snowflake":
            from etl.load.snowflake import publish

            publish(release, production, climates, qualities)
        elif target != "postgres":
            raise ValueError("WAREHOUSE_TARGET must be postgres or snowflake")
    refresh_regional_summaries(release)
    log.info("Warehouse published release %s with %s production rows", release, len(production))
    return release
