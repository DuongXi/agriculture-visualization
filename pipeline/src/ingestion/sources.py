"""Select fixed read-only sources. Never accept arbitrary paths from DAG parameters."""
from src.main import PIPELINE_ROOT
from etl.extract.team import message
from src.kafka.producer import Producer

DOWNLOADS = PIPELINE_ROOT / "dataset/Bronze"
WEATHER = {
    "nasa-monthly": "nasa_power_weather_monthly_1995_2024.csv",
    "open-cache": "Environment/cache_open_meteo_backup.zip",
}


def enqueue(mode, point=None):
    queue = Producer()
    try:
        if mode == "api":
            from etl.extract.point import refresh

            if not isinstance(point, dict) or set(point) != {"province", "latitude", "longitude", "start", "end"}:
                raise ValueError("Supply province, latitude, longitude, start and end in point")
            return refresh(queue, **point)
        if mode == "team":
            files = WEATHER
        elif mode in ("demo", "approved"):
            files = {"harvest": "approved/harvest.csv", "daily": "approved/daily.csv"}
        else:
            raise ValueError("unsupported input mode")
        keys = []
        for source, name in files.items():
            path = PIPELINE_ROOT / "fixtures" / name if mode == "demo" else DOWNLOADS / name
            data = path.read_bytes()
            record = message(source, mode, name, data, inline=mode == "demo" or len(data) < 500000)
            keys.append(queue.land(record))
        return keys
    finally:
        queue.close()
