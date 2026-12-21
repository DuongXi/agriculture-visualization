"""Optional bounded daily refresh for one point."""
import json
import time
from datetime import date
import requests
from etl.extract.team import message, digest


def refresh(store, province, latitude, longitude, start, end, get=requests.get):
    if not (
        -90 <= latitude <= 90
        and -180 <= longitude <= 180
        and 0 <= (date.fromisoformat(end) - date.fromisoformat(start)).days < 31
    ):
        raise ValueError("expected valid coordinates and 1–31 days")
    point = dict(latitude=latitude, longitude=longitude)
    queries = {
        "power": (
            "https://power.larc.nasa.gov/api/temporal/daily/point",
            dict(
                **point,
                parameters="T2M,T2M_MAX,T2M_MIN,RH2M,PRECTOTCORR,GWETROOT,GWETTOP,ALLSKY_SFC_SW_DWN",
                community="AG",
                format="JSON",
                start=start.replace("-", ""),
                end=end.replace("-", ""),
                **{"time-standard": "UTC"},
            ),
        ),
        "open-meteo": (
            "https://archive-api.open-meteo.com/v1/archive",
            dict(
                **point,
                start_date=start,
                end_date=end,
                timezone="Asia/Ho_Chi_Minh",
                daily="precipitation_sum,temperature_2m_max",
            ),
        ),
    }
    keys = []
    for source, (url, params) in queries.items():
        for attempt in range(3):
            body = b""
            status = None
            try:
                response = get(url, params=params, timeout=(10, 90))
                body, status = response.content, response.status_code
                response.raise_for_status()
                payload = json.loads(body)
                if source == "power":
                    payload["properties"]["parameter"]["PRECTOTCORR"]
                    units = {k: v["units"] for k, v in payload["parameters"].items()}
                else:
                    payload["daily"]["precipitation_sum"]
                    units = payload["daily_units"]
            except (requests.RequestException, ValueError, TypeError, KeyError, AttributeError) as exc:
                evidence = message(source, "point-v1", source + ".json", body)
                evidence.update(params=params, status=status, error=str(exc), attempt=attempt + 1, province=province)
                blob = json.dumps(evidence).encode()
                store.put("errors/" + digest(blob) + ".json", blob)
                if attempt == 2:
                    raise
                time.sleep(2**attempt)
                continue
            record = message(source, "point-v1", source + ".json", body)
            record.update(url=url, params=params, status=status, units=units, province=province)
            keys.append(store.land(record, None))
            break
    return keys
