"""Derive seasonal context and reference quality rows without writing data."""
import math


def validate_production_yields(production):
    for row in production:
        if not math.isclose(row["yield"] * row["area"], row["production"], abs_tol=1e-6):
            raise ValueError("Yield reconciliation failed")


def build_climate_rows(production, weather, release):
    climates = []
    for row in production:
        # The synthetic calendar contract defines year as the planting year.
        start = (row["year"], row["month_start"])
        end = (row["year"] + (row["month_end"] < row["month_start"]), row["month_end"])
        selected = [
            observation
            for observation in weather
            if observation["province_code"] == row["province_code"]
            and start <= (observation["event_time"].year, observation["event_time"].month) <= end
        ]
        count = len(selected)
        climates.append(
            {
                "release_id": release,
                "province_code": row["province_code"],
                "year": row["year"],
                "season": row["season"],
                "rainfall": sum(w["rainfall"] for w in selected) if count else None,
                "mean_temperature": sum(w["mean_temperature"] for w in selected) / count if count else None,
                "relative_humidity": sum(w["relative_humidity"] for w in selected) / count if count else None,
                "observation_count": count,
                "source_dataset": ",".join(sorted({w["source_dataset"] for w in selected})) or None,
                "coverage_status": "partial_observations" if count else "missing",
            }
        )
    return climates


def build_fixture_quality_rows(production, release):
    """The fixture declares one expected season per province/year, not real coverage."""
    groups = {}
    for row in production:
        key = (row["source_dataset"], row["province_code"], row["year"])
        groups[key] = groups.get(key, 0) + 1
    return [
        {
            "release_id": release,
            "source_dataset": source,
            "province_code": province,
            "year": year,
            "expected_seasons": 1,
            "observed_seasons": count,
            "missing_percent": 0.0,
            "quality_status": "synthetic_fixture",
        }
        for (source, province, year), count in groups.items()
    ]
