"""Live checks for version tracking and rollback on a disposable PostgreSQL DSN."""
import os
import shutil
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from postgres.migrations import APPLICATION_MIGRATIONS, apply_postgres_migrations

ROOT = Path(__file__).resolve().parents[2]
DSN = os.getenv("MIGRATION_TEST_DSN")


@unittest.skipUnless(DSN, "Set MIGRATION_TEST_DSN to a disposable local PostgreSQL server")
class MigrationRunnerTests(unittest.TestCase):
    def setUp(self):
        import psycopg2
        from psycopg2 import sql

        self.database = "runner_" + uuid.uuid4().hex[:10]
        self.admin = psycopg2.connect(DSN)
        self.admin.autocommit = True
        with self.admin.cursor() as cursor:
            cursor.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.database)))
        self.connection = psycopg2.connect(DSN, dbname=self.database)
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        shutil.copytree(ROOT / "migrations/postgres", self.root / "postgres")

    def tearDown(self):
        from psycopg2 import sql

        self.connection.close()
        with self.admin.cursor() as cursor:
            cursor.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(self.database)))
        self.admin.close()
        self.directory.cleanup()

    def scalar(self, statement):
        with self.connection, self.connection.cursor() as cursor:
            cursor.execute(statement)
            return cursor.fetchone()[0]

    def test_apply_records_versions_and_replay_changes_nothing(self):
        apply_postgres_migrations(self.connection, self.root)
        self.assertEqual(self.scalar("SELECT count(*) FROM metadata.schema_migrations"), len(APPLICATION_MIGRATIONS))
        before = self.scalar(
            "SELECT string_agg(version || checksum || applied_at::text, ',' ORDER BY version) FROM metadata.schema_migrations"
        )
        apply_postgres_migrations(self.connection, self.root)
        after = self.scalar(
            "SELECT string_agg(version || checksum || applied_at::text, ',' ORDER BY version) FROM metadata.schema_migrations"
        )
        self.assertEqual(before, after)

    def test_report_publisher_replay_and_rollback(self):
        from datetime import date
        from types import SimpleNamespace

        import psycopg2
        from postgres.publisher import publish_release

        apply_postgres_migrations(self.connection, self.root)
        summary = dict(
            release="approved-run",
            mode="approved",
            transform="v1",
            inputs={
                name: dict(sha256=letter * 64, manifest=name, accepted=1)
                for name, letter in [("daily", "a"), ("harvest", "b")]
            },
        )
        row = SimpleNamespace(
            province_code="AG",
            region_code="MEKONG",
            province_name="An Giang",
            boundary_version="v1",
            valid_from=date(2000, 1, 1),
            valid_to=None,
            season="s1",
            year=2024,
            start_date=date(2023, 11, 1),
            end_date=date(2024, 3, 31),
            calendar_version="v1",
            expected_seasons=2,
            area_basis="planted",
            area_ha=1000,
            production_t=6000,
            yield_t_ha=6,
            rainfall=2,
            mean_temperature=None,
            relative_humidity=None,
            observation_count=1,
            coverage_status="partial_observations",
            expected_days=152,
            rainfall_days=1,
            temperature_days=0,
            humidity_days=0,
        )
        with patch("src.main.db", side_effect=lambda: psycopg2.connect(DSN, dbname=self.database)), patch(
            "postgres.publisher.refresh_regional_summaries"
        ):
            for _ in range(2):
                self.assertEqual(publish_release(summary, [row]), "approved-run")
            with self.assertRaisesRegex(ValueError, "Demo"):
                publish_release(dict(summary, mode="demo", release="demo-run"), [row])
            with self.assertRaisesRegex(ValueError, "reconciliation"):
                publish_release(dict(summary, release="broken"), [])
        self.assertEqual(self.scalar("SELECT count(*) FROM gold.releases"), 1)
        self.assertEqual(self.scalar("SELECT count(*) FROM gold.production_rows"), 1)
        self.assertEqual(self.scalar("SELECT missing_percent FROM gold.gold_data_quality"), 50)
        self.assertEqual(self.scalar("SELECT release_id FROM gold.current_release"), "approved-run")

    def test_changed_applied_file_is_rejected(self):
        apply_postgres_migrations(self.connection, self.root)
        path = self.root / "postgres/002_create_rice_pipeline.sql"
        path.write_text(path.read_text() + "\nCREATE TABLE public.unreviewed_change (id int);\n")
        with self.assertRaisesRegex(ValueError, "Applied migration changed"):
            apply_postgres_migrations(self.connection, self.root)
        self.assertIsNone(self.scalar("SELECT to_regclass('public.unreviewed_change')"))

    def test_failing_migration_rolls_back_schema_and_registry(self):
        path = self.root / "postgres/003_enforce_rice_integrity.sql"
        path.write_text("CREATE TABLE public.partial_upgrade (id int); SELECT 1/0;")
        with self.assertRaises(Exception):
            apply_postgres_migrations(self.connection, self.root)
        self.assertIsNone(self.scalar("SELECT to_regclass('public.partial_upgrade')"))
        self.assertIsNone(self.scalar("SELECT to_regclass('silver.rice')"))
        self.assertIsNone(self.scalar("SELECT to_regclass('metadata.schema_migrations')"))

    def test_existing_untracked_schema_can_be_upgraded(self):
        with self.connection, self.connection.cursor() as cursor:
            cursor.execute((self.root / "postgres/002_create_rice_pipeline.sql").read_text())
        apply_postgres_migrations(self.connection, self.root)
        self.assertEqual(self.scalar("SELECT count(*) FROM metadata.schema_migrations"), len(APPLICATION_MIGRATIONS))

    def test_upgrade_preserves_previously_published_release(self):
        with patch("postgres.migrations.APPLICATION_MIGRATIONS", APPLICATION_MIGRATIONS[:2]):
            apply_postgres_migrations(self.connection, self.root)
        with self.connection, self.connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO gold.dim_year VALUES (2024);
                INSERT INTO gold.dim_province VALUES ('P','Province','RR');
                INSERT INTO gold.dim_season VALUES ('RR','spring');
                INSERT INTO gold.releases (release_id,input_manifest) VALUES ('old','{}');
                INSERT INTO gold.production_rows VALUES
                    ('old','P',2024,'RR','spring',1000,6000,6,'test','valid',NULL);
                INSERT INTO gold.climate_rows VALUES
                    ('old','P',2024,'spring',30,26,75,2,'test','partial_observations');
                INSERT INTO gold.current_release VALUES (true,'old');
            """
            )
        apply_postgres_migrations(self.connection, self.root)
        self.assertEqual(self.scalar("SELECT release_id FROM gold.gold_rice_production"), "old")
        self.assertEqual(self.scalar("SELECT yield FROM gold.region_summary"), 6)
        self.assertEqual(self.scalar("SELECT rainfall_mm FROM gold.gold_agroclimate_season"), 30)
        self.assertIsNone(self.scalar("SELECT rainfall_mm_day FROM gold.gold_agroclimate_season"))

    def test_historical_grains_and_comparison(self):
        import psycopg2

        apply_postgres_migrations(self.connection, self.root)
        with self.connection, self.connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO metadata.source_snapshot
                VALUES ('v','test','1',repeat('a',64),'s3://bronze/test','1','run','verified');
                INSERT INTO silver.province_history
                    (snapshot_id,province_code,province_name,region_code,boundary_version,valid_from)
                VALUES ('v','P','Province','RR','b1','2000-01-01');
                INSERT INTO silver.season_calendar
                    (snapshot_id,calendar_version,region_code,season_id,season_name,
                     month_plant,month_harvest,window_start_month,window_end_month)
                VALUES ('v','v1','RR','s','Spring',1,6,1,6);
                INSERT INTO silver.harvest_window VALUES
                    (1,2023,'2023-01-01','2023-06-30'),(1,2024,'2024-01-01','2024-06-30');
                INSERT INTO gold.dim_year VALUES (2023),(2024);
                INSERT INTO gold.dim_province VALUES ('P','Province','RR','b1');
                INSERT INTO gold.dim_season VALUES ('RR','s');
                INSERT INTO gold.releases (release_id,input_manifest) VALUES ('r','{}');
                INSERT INTO gold.production_rows VALUES
                    ('r','P',2023,'RR','s',1000,6000,6,'test','valid',NULL,1,1,'planted'),
                    ('r','P',2024,'RR','s',1000,5000,5,'test','valid',NULL,1,1,'planted');
                INSERT INTO gold.climate_rows VALUES
                    ('r','P',2024,'s',30,NULL,NULL,2,'test','partial_observations',182,2,0,0);
                INSERT INTO gold.current_release VALUES (true,'r');
                INSERT INTO gold.environment_rows (release_id,province_key,region_code,year,period_grain)
                VALUES ('r',1,'RR',2024,'annual');
            """
            )
        self.assertEqual(self.scalar("SELECT yield_qt_ha FROM gold.gold_rice_production WHERE year=2024"), 50)
        self.assertEqual(self.scalar("SELECT rainfall_mm_day FROM gold.gold_agroclimate_season"), 15)
        self.assertEqual(self.scalar("SELECT difference_t_ha FROM gold.province_yield_decline WHERE decline"), -1)
        self.assertIsNone(self.scalar("SELECT decline FROM gold.province_yield_decline WHERE year=2023"))
        for invalid in (
            "INSERT INTO gold.environment_rows SELECT * FROM gold.environment_rows",
            "UPDATE gold.climate_rows SET rainfall_days=0",
            "UPDATE gold.climate_rows SET coverage_status='complete'",
            "INSERT INTO silver.province_history "
            "(snapshot_id,province_code,province_name,region_code,boundary_version,valid_from) "
            "VALUES ('v','P','Province','RR','b2','2010-01-01')",
        ):
            with self.subTest(sql=invalid), self.assertRaises(psycopg2.IntegrityError):
                with self.connection, self.connection.cursor() as cursor:
                    cursor.execute(invalid)

    def test_invalid_existing_data_is_preserved_and_upgrade_fails(self):
        with self.connection, self.connection.cursor() as cursor:
            cursor.execute((self.root / "postgres/002_create_rice_pipeline.sql").read_text())
            cursor.execute(
                """INSERT INTO silver.rice VALUES
                           ('v','P1','Tỉnh mẫu','MEKONG',10,105,2024,'demo',13,4,1000,6000,6,'synthetic_test')"""
            )
        with self.assertRaises(Exception):
            apply_postgres_migrations(self.connection, self.root)
        self.assertEqual(self.scalar("SELECT month_start FROM silver.rice"), 13)
        self.assertIsNone(self.scalar("SELECT to_regclass('metadata.schema_migrations')"))

    def seed_warehouse_inputs(self):
        apply_postgres_migrations(self.connection, self.root)
        with self.connection, self.connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO metadata.datasets (name,version,raw_uri,row_count)
                           VALUES ('rice','v1','s3://bronze/synthetic',2)"""
            )
            for code, region, area, production, yield_value in [
                ("P1", "MEKONG", 1000, 6000, 6),
                ("P2", "RR", 800, 4000, 5),
            ]:
                cursor.execute(
                    """INSERT INTO silver.rice VALUES
                               ('v1',%s,'Tỉnh mẫu',%s,10,105,2024,'demo',1,4,%s,%s,%s,'synthetic_test')""",
                    (code, region, area, production, yield_value),
                )
                for month, rain, temperature in [(1, 10, 26), (2, 20, 27)]:
                    cursor.execute(
                        """INSERT INTO silver.weather VALUES
                                   (%s,%s,%s,%s,%s,75,'synthetic_weather','{}')""",
                        (f"{code}-{month}", code, f"2024-{month:02d}-15T00:00:00Z", temperature, rain),
                    )

    def test_refactored_warehouse_publishes_and_replays(self):
        import psycopg2

        from etl.pipelines.warehouse import run_warehouse

        self.seed_warehouse_inputs()
        with patch("src.main.db", side_effect=lambda: psycopg2.connect(DSN, dbname=self.database)), patch(
            "etl.pipelines.warehouse.refresh_regional_summaries"
        ), patch.dict(os.environ, {"WAREHOUSE_TARGET": "postgres"}):
            release = run_warehouse()
            self.assertEqual(run_warehouse(), release)
        self.assertEqual(self.scalar("SELECT count(*) FROM gold.production_rows"), 2)
        self.assertEqual(self.scalar("SELECT sum(production) FROM gold.gold_rice_production"), 10000)
        self.assertEqual(self.scalar("SELECT sum(area) FROM gold.gold_rice_production"), 1800)
        self.assertEqual(
            self.scalar(
                "SELECT count(*) FROM gold.gold_agroclimate_season WHERE rainfall=30 AND mean_temperature=26.5"
            ),
            2,
        )
        self.assertEqual(self.scalar("SELECT count(*) FROM gold.gold_data_quality"), 2)

    def test_cloud_failure_rolls_back_refactored_local_publication(self):
        import psycopg2

        from etl.pipelines.warehouse import run_warehouse

        self.seed_warehouse_inputs()
        with patch("src.main.db", side_effect=lambda: psycopg2.connect(DSN, dbname=self.database)), patch(
            "etl.pipelines.warehouse.refresh_regional_summaries"
        ) as refresh, patch.dict(os.environ, {"WAREHOUSE_TARGET": "postgres"}):
            release = run_warehouse()
            with self.connection, self.connection.cursor() as cursor:
                cursor.execute("UPDATE silver.weather SET mean_temperature=28 WHERE event_id='P1-1'")
            refresh.reset_mock()
            with patch.dict(os.environ, {"WAREHOUSE_TARGET": "snowflake"}), patch(
                "etl.load.snowflake.publish", side_effect=RuntimeError("cloud unavailable")
            ):
                with self.assertRaisesRegex(RuntimeError, "cloud unavailable"):
                    run_warehouse()
            refresh.assert_not_called()
        self.assertEqual(self.scalar("SELECT release_id FROM gold.current_release"), release)
        self.assertEqual(self.scalar("SELECT count(*) FROM gold.releases"), 1)
        self.assertEqual(self.scalar("SELECT count(*) FROM gold.production_rows"), 2)


if __name__ == "__main__":
    unittest.main()
