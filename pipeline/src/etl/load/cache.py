"""Refresh disposable Redis values after durable storage has succeeded."""
import json
import logging
import os

from src.main import query

log = logging.getLogger(__name__)


def refresh_current_conditions(provinces):
    import redis

    try:
        cache = redis.Redis(host=os.environ["REDIS_HOST"], socket_connect_timeout=3, socket_timeout=3)
        for province in provinces:
            latest = query(
                "SELECT payload FROM silver.weather WHERE province_code=%s ORDER BY event_time DESC,event_id DESC LIMIT 1",
                (province,),
            )[0]["payload"]
            cache.setex(f"rice:weather:latest:{province}", 3600, json.dumps(latest))
    except redis.RedisError:
        log.exception("Redis refresh failed; durable weather data remains available")


def refresh_regional_summaries(release):
    import redis

    try:
        cache = redis.Redis(host=os.environ["REDIS_HOST"], socket_connect_timeout=3, socket_timeout=3)
        for row in query("SELECT * FROM gold.region_summary ORDER BY region_code,year"):
            cache.setex(f"rice:{release}:region:{row['region_code']}:{row['year']}", 3600, json.dumps(row))
        cache.set("rice:published_release", release)
    except redis.RedisError:
        log.exception("Cache warming failed; use the published warehouse directly")
