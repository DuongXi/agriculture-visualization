"""Service-free ETL regression checks for source contracts and stage ordering."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

from etl.common import digest
from etl.extract.rice import parse_rice_csv, read_rice_file
from etl.pipelines.batch import run_batch
from etl.pipelines.streaming import ingest_microbatch
from etl.transform.rice import normalize_rice
from etl.transform.seasonal import build_climate_rows, build_fixture_quality_rows, validate_production_yields
from etl.transform.weather import validate_weather

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "src/tests/fixtures/rice_pipeline/rice.csv"


class EtlTransformTests(unittest.TestCase):
    def rice(self):
        return next(iter(parse_rice_csv(FIXTURE.read_bytes())))

    def weather(self, **changes):
        return {
            "event_id": "event1",
            "province_code": "P1",
            "event_time": "2024-01-15T00:00:00Z",
            "mean_temperature": 26,
            "rainfall": 10,
            "relative_humidity": 70,
            "source_dataset": "synthetic_weather",
            **changes,
        }

    def production(self, **changes):
        return {
            "province_code": "P1",
            "year": 2024,
            "season": "demo",
            "month_start": 1,
            "month_end": 4,
            "area": 1000,
            "production": 6000,
            "yield": 6,
            "source_dataset": "synthetic_rice",
            **changes,
        }

    def observation(self, month, year=2024, **changes):
        return {**self.weather(), "event_time": datetime(year, month, 15, tzinfo=timezone.utc), **changes}

    def test_extract_preserves_original_bytes_and_parses_bom(self):
        name, content = read_rice_file(FIXTURE)
        self.assertEqual(name, "rice.csv")
        self.assertEqual(content, FIXTURE.read_bytes())
        self.assertEqual(len(list(parse_rice_csv(b"\xef\xbb\xbf" + content))), 2)

    def test_names_keep_vietnamese_accents_and_remove_extra_whitespace(self):
        row = normalize_rice({**self.rice(), "province_name": "  Tỉnh   Mẫu  "})
        self.assertEqual(row["province_name"], "Tỉnh Mẫu")
        self.assertIsInstance(row["year"], int)

    def test_invalid_rice_values_are_rejected(self):
        for change in [
            {"area_ha": "0"},
            {"production_thousand_tonnes": "-1"},
            {"month_start": "13"},
            {"latitude": "nan"},
            {"year": "0"},
            {"region_code": "unknown"},
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                normalize_rice({**self.rice(), **change})

    def test_real_sources_cannot_be_mislabeled_as_supported(self):
        with self.assertRaisesRegex(ValueError, "reference source contract is synthetic"):
            normalize_rice({**self.rice(), "source_dataset": "nso_gov_vn"})

    def test_weather_validates_types_units_and_timestamp(self):
        valid = validate_weather(self.weather(rainfall="10.5"))
        self.assertEqual(valid["rainfall"], 10.5)
        for change in [
            {"rainfall": -1},
            {"rainfall": True},
            {"mean_temperature": "inf"},
            {"relative_humidity": 101},
            {"event_time": "2024-01-01T00:00:00"},
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_weather(self.weather(**change))

    def test_nonobject_weather_payload_is_rejected(self):
        for payload in [[], None, 42, "string"]:
            with self.subTest(payload=payload), self.assertRaisesRegex(ValueError, "must be an object"):
                validate_weather(payload)

    def test_seasonal_aggregation_filters_province_and_months(self):
        weather = [
            self.observation(1),
            self.observation(2, rainfall=20, mean_temperature=27),
            self.observation(8),
            self.observation(1, province_code="OTHER"),
        ]
        row = build_climate_rows([self.production()], weather, "release")[0]
        self.assertEqual(row["observation_count"], 2)
        self.assertEqual(row["rainfall"], 30)
        self.assertEqual(row["mean_temperature"], 26.5)
        self.assertEqual(row["coverage_status"], "partial_observations")

    def test_cross_year_season_uses_planting_year(self):
        weather = [
            self.observation(11, 2024),
            self.observation(1, 2025),
            self.observation(1, 2024),
            self.observation(11, 2025),
        ]
        row = build_climate_rows([self.production(month_start=11, month_end=2)], weather, "release")[0]
        self.assertEqual(row["observation_count"], 2)

    def test_missing_weather_remains_null(self):
        row = build_climate_rows([self.production()], [], "release")[0]
        self.assertIsNone(row["rainfall"])
        self.assertIsNone(row["source_dataset"])
        self.assertEqual(row["coverage_status"], "missing")

    def test_yield_reconciliation_rejects_inconsistent_labels(self):
        validate_production_yields([self.production()])
        with self.assertRaisesRegex(ValueError, "Yield reconciliation"):
            validate_production_yields([self.production(**{"yield": 5})])

    def test_fixture_quality_grain_and_release(self):
        rows = build_fixture_quality_rows([self.production(), self.production(province_code="P2")], "v1")
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(r["release_id"] == "v1" and r["expected_seasons"] == 1 for r in rows))

    def test_content_identity_is_replayable(self):
        self.assertEqual(digest({"a": 1, "b": 2}), digest({"b": 2, "a": 1}))
        self.assertNotEqual(digest(b"original"), digest(b"revised"))


class EtlPipelineTests(unittest.TestCase):
    def test_invalid_required_source_is_archived_before_rejection(self):
        content = FIXTURE.read_text().replace(",1000,6.0,", ",0,6.0,")
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv") as source:
            source.write(content)
            source.flush()
            with patch("etl.pipelines.batch.preserve_rice_source") as preserve, patch(
                "etl.pipelines.batch.quarantine"
            ) as reject, patch("etl.pipelines.batch.spark_session") as spark, patch(
                "etl.pipelines.batch.publish_rice_snapshot"
            ) as publish:
                with self.assertRaisesRegex(ValueError, "Rice release failed"):
                    run_batch(source.name)
                preserve.assert_called_once()
                reject.assert_called_once()
                spark.assert_not_called()
                publish.assert_not_called()

    def test_batch_cleans_up_spark_when_silver_publication_fails(self):
        spark = Mock()
        with patch("etl.pipelines.batch.preserve_rice_source", return_value="s3://bronze/source"), patch(
            "etl.pipelines.batch.spark_session", return_value=spark
        ), patch("etl.pipelines.batch.transform_rice"), patch(
            "etl.pipelines.batch.publish_rice_snapshot", side_effect=RuntimeError("sink failed")
        ):
            with self.assertRaisesRegex(RuntimeError, "sink failed"):
                run_batch(FIXTURE)
            spark.stop.assert_called_once()

    def test_stream_progress_is_not_advanced_when_silver_fails(self):
        record = {
            "payload": json.dumps(EtlTransformTests().weather()),
            "topic": "rice_weather",
            "partition": 0,
            "offset": 1,
        }
        row = Mock()
        row.asDict.return_value = record
        frame = Mock()
        frame.collect.return_value = [row]
        with patch("etl.pipelines.streaming.archive_weather_records", return_value="archive") as archive, patch(
            "etl.pipelines.streaming.publish_weather_records", side_effect=RuntimeError("sink failed")
        ), patch("etl.pipelines.streaming.record_stream_progress") as progress:
            with self.assertRaisesRegex(RuntimeError, "sink failed"):
                ingest_microbatch(frame, 0)
            archive.assert_called_once_with([record])
            progress.assert_not_called()

    def test_stream_quarantines_invalid_json_and_loads_valid_records(self):
        valid = {
            "payload": json.dumps(EtlTransformTests().weather()),
            "topic": "rice_weather",
            "partition": 0,
            "offset": 1,
        }
        invalid = {**valid, "payload": "[]", "offset": 2}
        rows = [Mock(), Mock()]
        for row, data in zip(rows, [valid, invalid]):
            row.asDict.return_value = data
        frame = Mock()
        frame.collect.return_value = rows
        with patch("etl.pipelines.streaming.archive_weather_records", return_value="archive"), patch(
            "etl.pipelines.streaming.quarantine"
        ) as reject, patch("etl.pipelines.streaming.publish_weather_records") as publish, patch(
            "etl.pipelines.streaming.refresh_current_conditions"
        ), patch(
            "etl.pipelines.streaming.record_stream_progress"
        ) as progress:
            ingest_microbatch(frame, 0)
            self.assertEqual(len(publish.call_args.args[0]), 1)
            reject.assert_called_once_with(invalid, "Weather payload must be an object")
            progress.assert_called_once_with([valid, invalid])

    def test_cli_help_and_argument_validation_do_not_require_services(self):
        environment = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
        result = subprocess.run(
            [sys.executable, "-m", "etl.pipelines", "--help"],
            env=environment,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("warehouse", result.stdout)
        invalid = subprocess.run(
            [sys.executable, "-m", "etl.pipelines", "stream", "--input", "unused"],
            env=environment,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(invalid.returncode, 2)
        self.assertIn("only for batch", invalid.stderr)


if __name__ == "__main__":
    unittest.main()
