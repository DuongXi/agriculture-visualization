"""Exercise pipeline initialization without running external services."""

from unittest.mock import patch

from src import main


def test_airflow_init_keeps_existing_admin(monkeypatch):
    monkeypatch.setattr("sys.argv", ["main.py", "airflow-init"])
    monkeypatch.setenv("AIRFLOW_ADMIN_USER", "admin")
    with patch.object(main.subprocess, "run") as run, patch.object(
        main.subprocess, "check_output", return_value='[{"username": "admin"}]'
    ):
        main.main()
    run.assert_called_once_with(["airflow", "db", "migrate"], check=True)


def test_bootstrap_initializes_pipeline_services():
    with patch.object(main, "s3") as storage, patch.object(main, "db") as db, patch(
        "postgres.migrations.apply_postgres_migrations"
    ) as migrate, patch("src.kafka.topics.create_topics") as topics:
        main.bootstrap()
    assert [call.kwargs["Bucket"] for call in storage.return_value.head_bucket.call_args_list] == [
        "bronze",
        "silver",
        "quarantine",
    ]
    migrate.assert_called_once_with(db.return_value, main.PIPELINE_ROOT / "migrations")
    db.return_value.close.assert_called_once_with()
    topics.assert_called_once_with()
