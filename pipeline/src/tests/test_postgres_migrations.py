"""Live migration checks against an explicitly selected disposable container.

Run with MIGRATION_TEST_CONTAINER set to an isolated PostgreSQL audit container.
No project databases or volumes are used. No Python database driver is needed.
"""
import os
from pathlib import Path
import subprocess
import unittest
import uuid

ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS = ROOT / "migrations/postgres"
CONTAINER = os.getenv("MIGRATION_TEST_CONTAINER")


@unittest.skipUnless(CONTAINER, "Set MIGRATION_TEST_CONTAINER to a disposable PostgreSQL container")
class PostgresMigrationTests(unittest.TestCase):
    @classmethod
    def sql(cls, statement, database=None, success=True):
        result = subprocess.run(
            ["docker", "exec", "-i", CONTAINER, "psql", "-X", "-U", "postgres", "-d",
             database or cls.database, "-v", "ON_ERROR_STOP=1", "-At"],
            input=statement, text=True, capture_output=True, timeout=30,
        )
        if success and result.returncode:
            raise AssertionError(result.stderr)
        if not success and not result.returncode:
            raise AssertionError("Invalid data was accepted")
        return result.stdout.strip()

    @classmethod
    def setUpClass(cls):
        cls.database = "migration_audit_" + uuid.uuid4().hex[:10]
        cls.sql("CREATE DATABASE " + cls.database, database="postgres")
        cls.schema = "\n".join((MIGRATIONS / name).read_text() for name in
                               ("002_create_rice_pipeline.sql", "003_enforce_rice_integrity.sql"))
        cls.sql("BEGIN;\n" + cls.schema + "\nCOMMIT;")
        # Exercise the actual publisher's facts-before-release insertion order.
        cls.sql("""BEGIN;
            INSERT INTO gold.dim_province VALUES ('P1','Tỉnh mẫu','MEKONG','synthetic_demo');
            INSERT INTO gold.dim_year VALUES (2024);
            INSERT INTO gold.dim_season VALUES ('MEKONG','demo'),('RR','demo');
            INSERT INTO gold.production_rows VALUES
                ('good','P1',2024,'MEKONG','demo',1000,6000,6,'synthetic_test','accepted',NULL);
            INSERT INTO gold.climate_rows VALUES
                ('good','P1',2024,'demo',30,26.5,75,2,'synthetic_weather','partial_observations');
            INSERT INTO gold.quality_rows VALUES ('good','synthetic_test','P1',2024,1,1,0,'accepted');
            INSERT INTO gold.releases (release_id,input_manifest) VALUES ('good','{}');
            INSERT INTO gold.current_release VALUES (TRUE,'good');
            COMMIT;""")

    @classmethod
    def tearDownClass(cls):
        cls.sql("DROP DATABASE " + cls.database, database="postgres")

    def test_schema_replay_preserves_published_data(self):
        self.sql("BEGIN;\n" + self.schema + "\nCOMMIT;")
        self.assertEqual(self.sql("SELECT count(*) FROM gold.gold_rice_production"), "1")
        self.assertEqual(self.sql("SELECT yield FROM gold.region_summary"), "6")

    def test_bootstrap_database_creation_is_idempotent(self):
        script = (MIGRATIONS / "001_create_airflow_database.sql").read_text()
        self.sql(script)
        self.sql(script)
        self.assertEqual(self.sql("SELECT count(*) FROM pg_database WHERE datname='airflow'"), "1")

    def test_silver_rejects_invalid_month(self):
        self.sql("""INSERT INTO silver.rice VALUES
                 ('v','P1','Tỉnh mẫu','MEKONG',10,105,2024,'demo',13,4,1000,6000,6,'synthetic_test');""",
                 success=False)

    def test_silver_rejects_invalid_coordinates(self):
        self.sql("""INSERT INTO silver.rice VALUES
                 ('v','P1','Tỉnh mẫu','MEKONG',100,105,2024,'demo',1,4,1000,6000,6,'synthetic_test');""",
                 success=False)

    def test_silver_rejects_invalid_yield(self):
        self.sql("""INSERT INTO silver.rice VALUES
                 ('v','P1','Tỉnh mẫu','MEKONG',10,105,2024,'demo',1,4,1000,6000,5,'synthetic_test');""",
                 success=False)

    def test_weather_rejects_nonfinite_rain(self):
        self.sql("""INSERT INTO silver.weather VALUES
                 ('bad','P1','2024-01-01T00:00Z',26,'NaN',75,'synthetic_test','{}');""",
                 success=False)

    def test_weather_rejects_invalid_humidity(self):
        self.sql("""INSERT INTO silver.weather VALUES
                 ('bad','P1','2024-01-01T00:00Z',26,10,101,'synthetic_test','{}');""",
                 success=False)

    def test_gold_rejects_unrecorded_release_at_commit(self):
        self.sql("""BEGIN; INSERT INTO gold.production_rows VALUES
                 ('missing','P1',2024,'MEKONG','demo',1000,6000,6,'synthetic_test','accepted',NULL);
                 COMMIT;""", success=False)
        self.assertEqual(self.sql("SELECT release_id FROM gold.current_release"), "good")

    def test_gold_rejects_negative_area(self):
        self.sql("""INSERT INTO gold.production_rows VALUES
                 ('bad','P1',2024,'MEKONG','demo',-1000,6000,6,'synthetic_test','accepted',NULL);""",
                 success=False)

    def test_gold_rejects_province_region_mismatch(self):
        self.sql("""INSERT INTO gold.production_rows VALUES
                 ('bad','P1',2024,'RR','demo',1000,6000,6,'synthetic_test','accepted',NULL);""",
                 success=False)

    def test_climate_requires_matching_production_grain(self):
        self.sql("""INSERT INTO gold.climate_rows VALUES
                 ('good','P1',2024,'unmatched',NULL,NULL,NULL,0,NULL,'missing');""", success=False)

    def test_climate_rejects_inconsistent_coverage(self):
        self.sql("""UPDATE gold.climate_rows SET observation_count=0
                 WHERE release_id='good';""", success=False)

    def test_quality_reconciles_missing_percentage(self):
        self.sql("UPDATE gold.quality_rows SET expected_seasons=2 WHERE release_id='good';", success=False)

    def test_failed_publication_preserves_current_release(self):
        self.sql("""BEGIN;
                 INSERT INTO gold.releases (release_id,input_manifest) VALUES ('bad','{}');
                 UPDATE gold.current_release SET release_id='bad';
                 INSERT INTO gold.production_rows VALUES
                 ('bad','P1',2024,'MEKONG','demo',1000,6000,5,'synthetic_test','accepted',NULL);
                 COMMIT;""", success=False)
        self.assertEqual(self.sql("SELECT release_id FROM gold.current_release"), "good")
        self.assertEqual(self.sql("SELECT count(*) FROM gold.releases WHERE release_id='bad'"), "0")

    def test_legacy_warehouse_schema_replays_without_duplicate_dates(self):
        script = (MIGRATIONS / "legacy/001_create_orders_warehouse.sql").read_text()
        self.sql(script)
        self.sql(script)
        self.assertEqual(self.sql("SELECT count(*) FROM dim_date"), "1096")
        self.sql("""INSERT INTO dim_customers (customer_id) VALUES (42);
                 INSERT INTO fact_orders (order_id,customer_key,date_key,order_amount)
                 SELECT 42,customer_key,20240101,10 FROM dim_customers WHERE customer_id=42;""")
        self.sql("""INSERT INTO fact_orders (order_id,customer_key,date_key,order_amount)
                 SELECT 42,customer_key,20240101,10 FROM dim_customers WHERE customer_id=42;""", success=False)
        self.assertEqual(self.sql("SELECT count(*) FROM fact_orders WHERE order_id=42"), "1")


if __name__ == "__main__":
    unittest.main()
