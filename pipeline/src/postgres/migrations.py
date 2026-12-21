"""Transactional, checksum-tracked PostgreSQL application migrations.

Database creation is a separate psql-only bootstrap. This runner never scans
other engines' directories or runs legacy demonstration schemas.
"""
import hashlib
from pathlib import Path

APPLICATION_MIGRATIONS = (
    "002_create_rice_pipeline.sql",
    "003_enforce_rice_integrity.sql",
    "004_historical_silver.sql",
    "005_historical_gold.sql",
)


def apply_postgres_migrations(connection, root):
    with connection, connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(714001)")
        cursor.execute((Path(root) / "postgres/000_migration_registry.sql").read_text())
        for version in APPLICATION_MIGRATIONS:
            content = (Path(root) / "postgres" / version).read_bytes()
            checksum = hashlib.sha256(content).hexdigest()
            cursor.execute("SELECT checksum FROM metadata.schema_migrations WHERE version=%s", (version,))
            previous = cursor.fetchone()
            if previous:
                if previous[0] != checksum:
                    raise ValueError(f"Applied migration changed: {version}; add a new migration instead")
                continue
            cursor.execute(content.decode())
            cursor.execute(
                "INSERT INTO metadata.schema_migrations (version,checksum) VALUES (%s,%s)", (version, checksum)
            )
