"""Read the selected Silver rice version and weather detail in a SQL transaction."""


def read_warehouse_inputs(cursor):
    cursor.execute("SELECT version,raw_uri FROM metadata.datasets WHERE name='rice'")
    source = cursor.fetchone()
    if not source:
        raise ValueError("Run rice batch before warehouse publication")
    cursor.execute(
        "SELECT * FROM silver.rice WHERE dataset_version=%s ORDER BY province_code,year,season",
        (source["version"],),
    )
    production = [dict(row) for row in cursor.fetchall()]
    cursor.execute("SELECT * FROM silver.weather ORDER BY event_id")
    weather = [dict(row) for row in cursor.fetchall()]
    return dict(source), production, weather
