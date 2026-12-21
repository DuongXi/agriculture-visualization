"""Validate native weather observations before any sink writes."""
import math
from datetime import datetime


def validate_weather(row):
    if not isinstance(row, dict):
        raise ValueError("Weather payload must be an object")
    for key in ("event_id", "province_code", "event_time", "source_dataset"):
        if not isinstance(row.get(key), str) or not row[key]:
            raise ValueError(f"Missing or invalid {key}")
    when = datetime.fromisoformat(row["event_time"].replace("Z", "+00:00"))
    if when.tzinfo is None:
        raise ValueError("event_time requires timezone")
    for key in ("rainfall", "mean_temperature", "relative_humidity"):
        if isinstance(row.get(key), bool):
            raise ValueError(f"Invalid numeric {key}")
        row[key] = float(row[key])
        if not math.isfinite(row[key]):
            raise ValueError(f"Non-finite {key}")
    if row["rainfall"] < 0 or not 0 <= row["relative_humidity"] <= 100:
        raise ValueError("Invalid rainfall or humidity")
    return row
